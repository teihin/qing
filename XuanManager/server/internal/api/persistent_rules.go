package api

import (
	"bytes"
	"compress/gzip"
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

// 游戏内「我的 → 常用功能 → 秩序规则」弹窗的富文本内容。
// 后台维护 Cocos Creator 2.4.13 cc.RichText 支持的标签子集，保存前做清洗、
// 长度校验、gzip 压缩和 SHA-256 校验，避免超长内容或特殊字符导致客户端解析异常。
const (
	persistentRulesID           = 1
	persistentRulesTitleDefault = "秩序规则"
	persistentRulesFormat       = "cocos-richtext-v1"
	persistentRulesEncoding     = "gzip"
	persistentRulesMaxChars     = 100000
	persistentRulesMaxRawBytes  = 512 * 1024
	persistentRulesMaxTagCount  = 50000
	persistentRulesMaxDepth     = 16
	persistentRulesAuditAction  = "configuration.persistent_rules.update"
)

type persistentRulesPublic struct {
	Title        string     `json:"title"`
	Content      string     `json:"content"`
	Format       string     `json:"format"`
	Version      uint64     `json:"version"`
	ContentChars int        `json:"contentChars"`
	Empty        bool       `json:"empty"`
	UpdatedAt    *time.Time `json:"updatedAt"`
}

type persistentRulesAdmin struct {
	Title            string     `json:"title"`
	Content          string     `json:"content"`
	Format           string     `json:"format"`
	Encoding         string     `json:"encoding"`
	Version          uint64     `json:"version"`
	ContentChars     int        `json:"contentChars"`
	ContentBytes     int        `json:"contentBytes"`
	CompressedBytes  int        `json:"compressedBytes"`
	CompressionRatio float64    `json:"compressionRatio"`
	SHA256           string     `json:"sha256"`
	Enabled          bool       `json:"enabled"`
	Empty            bool       `json:"empty"`
	UpdatedBy        string     `json:"updatedBy"`
	UpdatedAt        *time.Time `json:"updatedAt"`
	MaxChars         int        `json:"maxChars"`
	MaxBytes         int        `json:"maxBytes"`
}

type updatePersistentRulesRequest struct {
	Title   string `json:"title"`
	Content string `json:"content"`
}

type storedPersistentRules struct {
	Title           string
	ContentGzip     []byte
	Encoding        string
	Format          string
	SHA256          string
	ContentChars    int
	ContentBytes    int
	CompressedBytes int
	Version         uint64
	Enabled         bool
	UpdatedBy       string
	UpdatedAt       time.Time
}

type richTextOpenTag struct {
	name string
	open string
}

var (
	persistentRulesColorOpenRe   = regexp.MustCompile(`^<color=#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})>$`)
	persistentRulesSizeOpenRe    = regexp.MustCompile(`^<size=([0-9]{2,3})>$`)
	persistentRulesOutlineOpenRe = regexp.MustCompile(`^<outline\s+color=#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\s+width=([1-6])>$`)
	persistentRulesPlainOpenRe   = regexp.MustCompile(`^<(b|i|u)>$`)
	persistentRulesCloseRe       = regexp.MustCompile(`^</(color|size|b|i|u|outline)>$`)
	persistentRulesBrRe          = regexp.MustCompile(`^<br\s*/?>$`)
)

func defaultPersistentRulesAdmin() persistentRulesAdmin {
	return persistentRulesAdmin{
		Title:    persistentRulesTitleDefault,
		Format:   persistentRulesFormat,
		Encoding: persistentRulesEncoding,
		Enabled:  true,
		Empty:    true,
		MaxChars: persistentRulesMaxChars,
		MaxBytes: persistentRulesMaxRawBytes,
	}
}

func defaultPersistentRulesPublic() persistentRulesPublic {
	return persistentRulesPublic{
		Title:   persistentRulesTitleDefault,
		Format:  persistentRulesFormat,
		Empty:   true,
		Content: "",
	}
}

func normalizePersistentRulesTitle(value string) string {
	title := strings.TrimSpace(value)
	if title == "" {
		return persistentRulesTitleDefault
	}
	runes := []rune(title)
	if len(runes) > 24 {
		title = string(runes[:24])
	}
	return title
}

func normalizePersistentRulesHexColor(value string) string {
	color := strings.TrimPrefix(strings.TrimSpace(value), "#")
	if len(color) == 3 {
		color = string([]byte{color[0], color[0], color[1], color[1], color[2], color[2]})
	}
	return "#" + strings.ToUpper(color)
}

// sanitizePersistentRulesContent 把后台输入统一成 Cocos RichText 支持的标签子集：
//   - 支持 b/i/u、color、size、outline、br；
//   - 其余标签和孤立尖括号按普通文字转义，防止标签错配/注入；
//   - 换行统一转为 <br/>，制表符转 4 空格，移除控制字符与不可见方向控制字符；
//   - 自动补齐未闭合标签，限制嵌套深度、标签数量和可见字符数。
func sanitizePersistentRulesContent(input string) (string, int, error) {
	if !utf8.ValidString(input) {
		return "", 0, errors.New("秩序规则内容不是有效的 UTF-8 文本")
	}
	normalized := strings.ReplaceAll(input, "\r\n", "\n")
	normalized = strings.ReplaceAll(normalized, "\r", "\n")
	normalized = strings.ReplaceAll(normalized, "\u2028", "\n")
	normalized = strings.ReplaceAll(normalized, "\u2029", "\n")

	var out strings.Builder
	out.Grow(len(normalized) + 32)
	stack := make([]richTextOpenTag, 0, persistentRulesMaxDepth)
	visibleChars := 0
	tagCount := 0

	appendEscapedText := func(text string) error {
		for _, r := range text {
			switch {
			case r == '\n':
				out.WriteString("<br/>")
				visibleChars++
			case r == '\t':
				out.WriteString("    ")
				visibleChars += 4
			case r < 0x20 || r == 0x7F:
				continue
			case r == '\uFEFF' || r == '\u00AD' || (r >= 0x200B && r <= 0x200F) || (r >= 0x202A && r <= 0x202E) || (r >= 0x2060 && r <= 0x206F):
				continue
			case r == '&':
				out.WriteString("&amp;")
				visibleChars++
			case r == '<':
				out.WriteString("&lt;")
				visibleChars++
			case r == '>':
				out.WriteString("&gt;")
				visibleChars++
			default:
				out.WriteRune(r)
				visibleChars++
			}
			if visibleChars > persistentRulesMaxChars {
				return fmt.Errorf("秩序规则内容不能超过 %d 个字符", persistentRulesMaxChars)
			}
		}
		return nil
	}

	for i := 0; i < len(normalized); {
		if normalized[i] != '<' {
			next := strings.IndexByte(normalized[i:], '<')
			if next < 0 {
				if err := appendEscapedText(normalized[i:]); err != nil {
					return "", 0, err
				}
				break
			}
			if err := appendEscapedText(normalized[i : i+next]); err != nil {
				return "", 0, err
			}
			i += next
			continue
		}

		closeIndex := strings.IndexByte(normalized[i:], '>')
		if closeIndex < 0 {
			// 没有闭合的尖括号按普通字符处理。
			if err := appendEscapedText("<"); err != nil {
				return "", 0, err
			}
			i++
			continue
		}
		token := normalized[i : i+closeIndex+1]
		handled := false

		if persistentRulesBrRe.MatchString(token) {
			tagCount++
			if tagCount > persistentRulesMaxTagCount {
				return "", 0, fmt.Errorf("秩序规则富文本标签数量不能超过 %d 个", persistentRulesMaxTagCount)
			}
			out.WriteString("<br/>")
			visibleChars++
			if visibleChars > persistentRulesMaxChars {
				return "", 0, fmt.Errorf("秩序规则内容不能超过 %d 个字符", persistentRulesMaxChars)
			}
			i += closeIndex + 1
			continue
		}

		if m := persistentRulesPlainOpenRe.FindStringSubmatch(token); m != nil {
			tagCount++
			if tagCount > persistentRulesMaxTagCount {
				return "", 0, fmt.Errorf("秩序规则富文本标签数量不能超过 %d 个", persistentRulesMaxTagCount)
			}
			if len(stack) >= persistentRulesMaxDepth {
				if err := appendEscapedText(token); err != nil {
					return "", 0, err
				}
			} else {
				name := strings.ToLower(m[1])
				open := "<" + name + ">"
				stack = append(stack, richTextOpenTag{name: name, open: open})
				out.WriteString(open)
			}
			i += closeIndex + 1
			continue
		}

		if m := persistentRulesColorOpenRe.FindStringSubmatch(token); m != nil {
			tagCount++
			if tagCount > persistentRulesMaxTagCount {
				return "", 0, fmt.Errorf("秩序规则富文本标签数量不能超过 %d 个", persistentRulesMaxTagCount)
			}
			open := "<color=" + normalizePersistentRulesHexColor(m[1]) + ">"
			if len(stack) >= persistentRulesMaxDepth {
				if err := appendEscapedText(token); err != nil {
					return "", 0, err
				}
			} else {
				stack = append(stack, richTextOpenTag{name: "color", open: open})
				out.WriteString(open)
			}
			i += closeIndex + 1
			continue
		}

		if m := persistentRulesSizeOpenRe.FindStringSubmatch(token); m != nil {
			tagCount++
			if tagCount > persistentRulesMaxTagCount {
				return "", 0, fmt.Errorf("秩序规则富文本标签数量不能超过 %d 个", persistentRulesMaxTagCount)
			}
			size, _ := strconv.Atoi(m[1])
			if size < 12 || size > 72 {
				if err := appendEscapedText(token); err != nil {
					return "", 0, err
				}
			} else if len(stack) >= persistentRulesMaxDepth {
				if err := appendEscapedText(token); err != nil {
					return "", 0, err
				}
			} else {
				open := "<size=" + strconv.Itoa(size) + ">"
				stack = append(stack, richTextOpenTag{name: "size", open: open})
				out.WriteString(open)
			}
			i += closeIndex + 1
			continue
		}

		if m := persistentRulesOutlineOpenRe.FindStringSubmatch(token); m != nil {
			tagCount++
			if tagCount > persistentRulesMaxTagCount {
				return "", 0, fmt.Errorf("秩序规则富文本标签数量不能超过 %d 个", persistentRulesMaxTagCount)
			}
			open := "<outline color=" + normalizePersistentRulesHexColor(m[1]) + " width=" + m[2] + ">"
			if len(stack) >= persistentRulesMaxDepth {
				if err := appendEscapedText(token); err != nil {
					return "", 0, err
				}
			} else {
				stack = append(stack, richTextOpenTag{name: "outline", open: open})
				out.WriteString(open)
			}
			i += closeIndex + 1
			continue
		}

		if m := persistentRulesCloseRe.FindStringSubmatch(token); m != nil {
			name := strings.ToLower(m[1])
			matchIndex := -1
			for idx := len(stack) - 1; idx >= 0; idx-- {
				if stack[idx].name == name {
					matchIndex = idx
					break
				}
			}
			if matchIndex >= 0 {
				for len(stack) > matchIndex {
					top := stack[len(stack)-1]
					stack = stack[:len(stack)-1]
					out.WriteString("</" + top.name + ">")
				}
			}
			// 合法的闭合标签即使没有匹配到开标签也直接丢弃，避免残留可见的标签文字。
			handled = true
		}

		if handled {
			i += closeIndex + 1
			continue
		}

		// 未知标签或不匹配的闭合标签：把 '<' 当普通文字，其余内容继续按文本扫描。
		if err := appendEscapedText("<"); err != nil {
			return "", 0, err
		}
		i++
	}

	for len(stack) > 0 {
		top := stack[len(stack)-1]
		stack = stack[:len(stack)-1]
		out.WriteString("</" + top.name + ">")
	}

	result := out.String()
	if len(result) > persistentRulesMaxRawBytes {
		return "", 0, errors.New("秩序规则内容过长，请精简后重试")
	}
	return result, visibleChars, nil
}

func gzipPersistentRulesContent(raw []byte) ([]byte, error) {
	var buf bytes.Buffer
	writer, err := gzip.NewWriterLevel(&buf, gzip.BestCompression)
	if err != nil {
		return nil, err
	}
	if _, err := writer.Write(raw); err != nil {
		_ = writer.Close()
		return nil, err
	}
	if err := writer.Close(); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}

func gunzipPersistentRulesContent(packed []byte) ([]byte, error) {
	reader, err := gzip.NewReader(bytes.NewReader(packed))
	if err != nil {
		return nil, err
	}
	defer reader.Close()
	limited := io.LimitReader(reader, int64(persistentRulesMaxRawBytes)*4+1)
	raw, err := io.ReadAll(limited)
	if err != nil {
		return nil, err
	}
	return raw, nil
}

func persistentRulesSHA256(raw []byte) string {
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

func (s *Server) queryStoredPersistentRules(ctx context.Context) (*storedPersistentRules, error) {
	if s.db == nil {
		return nil, errors.New("数据库未初始化")
	}
	var row storedPersistentRules
	var updatedBy sql.NullString
	err := s.db.QueryRowContext(ctx, `SELECT title, content_gzip, content_encoding, content_format, content_sha256,
content_chars, content_bytes, compressed_bytes, version, enabled, updated_by, updated_at
FROM mgr_persistent_rules WHERE id = ?`, persistentRulesID).Scan(
		&row.Title, &row.ContentGzip, &row.Encoding, &row.Format, &row.SHA256,
		&row.ContentChars, &row.ContentBytes, &row.CompressedBytes, &row.Version, &row.Enabled,
		&updatedBy, &row.UpdatedAt,
	)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	row.UpdatedBy = updatedBy.String
	return &row, nil
}

func (s *Server) currentPersistentRulesAdmin(ctx context.Context) (persistentRulesAdmin, error) {
	row, err := s.queryStoredPersistentRules(ctx)
	if err != nil {
		return defaultPersistentRulesAdmin(), err
	}
	if row == nil {
		return defaultPersistentRulesAdmin(), nil
	}
	raw, err := gunzipPersistentRulesContent(row.ContentGzip)
	if err != nil {
		return defaultPersistentRulesAdmin(), fmt.Errorf("解压秩序规则失败: %w", err)
	}
	state := persistentRulesAdmin{
		Title:           row.Title,
		Content:         string(raw),
		Format:          row.Format,
		Encoding:        row.Encoding,
		Version:         row.Version,
		ContentChars:    row.ContentChars,
		ContentBytes:    row.ContentBytes,
		CompressedBytes: row.CompressedBytes,
		SHA256:          row.SHA256,
		Enabled:         row.Enabled,
		Empty:           len(raw) == 0,
		UpdatedBy:       row.UpdatedBy,
		MaxChars:        persistentRulesMaxChars,
		MaxBytes:        persistentRulesMaxRawBytes,
	}
	if row.ContentBytes > 0 {
		state.CompressionRatio = float64(row.CompressedBytes) / float64(row.ContentBytes)
	}
	updated := row.UpdatedAt
	state.UpdatedAt = &updated
	return state, nil
}

func (s *Server) currentPersistentRulesPublic(ctx context.Context) (persistentRulesPublic, error) {
	row, err := s.queryStoredPersistentRules(ctx)
	if err != nil {
		return defaultPersistentRulesPublic(), err
	}
	if row == nil || !row.Enabled {
		return defaultPersistentRulesPublic(), nil
	}
	raw, err := gunzipPersistentRulesContent(row.ContentGzip)
	if err != nil {
		return defaultPersistentRulesPublic(), fmt.Errorf("解压秩序规则失败: %w", err)
	}
	state := persistentRulesPublic{
		Title:        row.Title,
		Content:      string(raw),
		Format:       row.Format,
		Version:      row.Version,
		ContentChars: row.ContentChars,
		Empty:        len(raw) == 0,
	}
	updated := row.UpdatedAt
	state.UpdatedAt = &updated
	return state, nil
}

// handlePublicPersistentRules 给游戏内「秩序规则」弹窗用的公开只读接口：无需登录。
// Caddy 对 :28800 的 /xuanmanager/* 剥离前缀后转发到本服务 /api/game/persistent-rules。
func (s *Server) handlePublicPersistentRules(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Access-Control-Allow-Origin", "*")
	w.Header().Set("Cache-Control", "no-cache")
	state, err := s.currentPersistentRulesPublic(r.Context())
	if err != nil {
		if s.logger != nil {
			s.logger.Error("read public persistent rules", "error", err)
		}
		writeError(w, http.StatusInternalServerError, "PERSISTENT_RULES_READ_FAILED", "读取秩序规则失败")
		return
	}
	if row, rowErr := s.queryStoredPersistentRules(r.Context()); rowErr == nil && row != nil && row.Enabled {
		etag := fmt.Sprintf(`"pr-%d-%s"`, row.Version, row.SHA256)
		w.Header().Set("ETag", etag)
		if strings.TrimSpace(r.Header.Get("If-None-Match")) == etag {
			w.WriteHeader(http.StatusNotModified)
			return
		}
	} else {
		w.Header().Set("ETag", `"pr-0-empty"`)
	}
	writeData(w, http.StatusOK, state)
}

func (s *Server) handleGetPersistentRules(w http.ResponseWriter, r *http.Request, p principal) {
	state, err := s.currentPersistentRulesAdmin(r.Context())
	if err != nil {
		if s.logger != nil {
			s.logger.Error("read persistent rules", "error", err)
		}
		writeError(w, http.StatusInternalServerError, "PERSISTENT_RULES_READ_FAILED", "读取秩序规则失败")
		return
	}
	writeData(w, http.StatusOK, state)
}

func (s *Server) handleUpdatePersistentRules(w http.ResponseWriter, r *http.Request, p principal) {
	var input updatePersistentRulesRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	title := normalizePersistentRulesTitle(input.Title)
	if len(input.Content) > persistentRulesMaxRawBytes {
		writeError(w, http.StatusBadRequest, "PERSISTENT_RULES_TOO_LONG", fmt.Sprintf("秩序规则内容不能超过 %d KB", persistentRulesMaxRawBytes/1024))
		return
	}
	content, visibleChars, err := sanitizePersistentRulesContent(input.Content)
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_PERSISTENT_RULES", err.Error())
		return
	}
	raw := []byte(content)
	if len(raw) > persistentRulesMaxRawBytes {
		writeError(w, http.StatusBadRequest, "PERSISTENT_RULES_TOO_LONG", fmt.Sprintf("秩序规则内容不能超过 %d KB", persistentRulesMaxRawBytes/1024))
		return
	}
	packed, err := gzipPersistentRulesContent(raw)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "PERSISTENT_RULES_COMPRESS_FAILED", "秩序规则压缩失败")
		return
	}
	before, beforeErr := s.currentPersistentRulesAdmin(r.Context())
	if beforeErr != nil {
		before = defaultPersistentRulesAdmin()
	}

	if s.db == nil {
		writeError(w, http.StatusInternalServerError, "PERSISTENT_RULES_SAVE_FAILED", "保存失败")
		return
	}
	hash := persistentRulesSHA256(raw)
	_, err = s.db.ExecContext(r.Context(), `INSERT INTO mgr_persistent_rules
(id, title, content_gzip, content_encoding, content_format, content_sha256, content_chars, content_bytes, compressed_bytes, version, enabled, updated_by, updated_at, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
ON DUPLICATE KEY UPDATE
  title = VALUES(title),
  content_gzip = VALUES(content_gzip),
  content_encoding = VALUES(content_encoding),
  content_format = VALUES(content_format),
  content_sha256 = VALUES(content_sha256),
  content_chars = VALUES(content_chars),
  content_bytes = VALUES(content_bytes),
  compressed_bytes = VALUES(compressed_bytes),
  version = version + 1,
  enabled = 1,
  updated_by = VALUES(updated_by),
  updated_at = CURRENT_TIMESTAMP`,
		persistentRulesID, title, packed, persistentRulesEncoding, persistentRulesFormat, hash,
		visibleChars, len(raw), len(packed), p.Username)
	if err != nil {
		if s.logger != nil {
			s.logger.Error("save persistent rules", "error", err)
		}
		writeError(w, http.StatusInternalServerError, "PERSISTENT_RULES_SAVE_FAILED", "保存秩序规则失败")
		return
	}
	after, err := s.currentPersistentRulesAdmin(r.Context())
	if err != nil {
		writeError(w, http.StatusInternalServerError, "PERSISTENT_RULES_READ_FAILED", "秩序规则已保存，但回读失败")
		return
	}
	s.audit(r.Context(), &p, persistentRulesAuditAction, "persistent_rules", strconv.Itoa(persistentRulesID),
		map[string]any{"title": title, "version": after.Version, "chars": after.ContentChars, "bytes": after.ContentBytes, "compressedBytes": after.CompressedBytes},
		map[string]any{"title": before.Title, "version": before.Version, "chars": before.ContentChars, "bytes": before.ContentBytes, "compressedBytes": before.CompressedBytes},
		map[string]any{"title": after.Title, "version": after.Version, "chars": after.ContentChars, "bytes": after.ContentBytes, "compressedBytes": after.CompressedBytes},
		0, "", clientIP(r))
	writeData(w, http.StatusOK, after)
}
