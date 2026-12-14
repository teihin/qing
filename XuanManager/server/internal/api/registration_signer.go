package api

import (
	"crypto/ecdsa"
	"log/slog"
	"os"
	"path/filepath"
	"strings"

	"xuanmanager/internal/config"
	"xuanmanager/internal/regsecure"
)

// loadRegistrationSigner 读取或生成注册通道的长期签名密钥。
//
// 生产必须配置 XUAN_REG_SERVER_KEY 或 XUAN_REG_SERVER_KEY_FILE：
//   - 配置了 XUAN_REG_SERVER_KEY：直接用 base64(PKCS8)；
//   - 只配置文件：文件不存在时生成并写入（0600），方便首次部署；
//   - 都没有：生成临时密钥，仅用于开发/测试；重启后客户端 pin 会失效。
func loadRegistrationSigner(cfg config.Config, logger *slog.Logger) (*ecdsa.PrivateKey, string) {
	if value := strings.TrimSpace(cfg.RegServerKey); value != "" {
		if key, err := regsecure.DecodeSigningKey(value); err == nil {
			return key, regsecure.SigningPublicB64(key)
		} else if logger != nil {
			logger.Error("decode XUAN_REG_SERVER_KEY failed", "error", err)
		}
	}

	path := strings.TrimSpace(cfg.RegServerKeyFile)
	if path != "" {
		if data, err := os.ReadFile(path); err == nil {
			if key, err := regsecure.DecodeSigningKey(strings.TrimSpace(string(data))); err == nil {
				return key, regsecure.SigningPublicB64(key)
			} else if logger != nil {
				logger.Error("decode registration key file failed", "path", path, "error", err)
			}
		}
	}

	key, err := regsecure.GenerateSigningKey()
	if err != nil {
		if logger != nil {
			logger.Error("generate registration signing key failed", "error", err)
		}
		return nil, ""
	}
	encoded, err := regsecure.EncodeSigningKey(key)
	if err != nil {
		return key, regsecure.SigningPublicB64(key)
	}
	if path != "" {
		if err := os.MkdirAll(filepath.Dir(path), 0o700); err == nil {
			if err := os.WriteFile(path, []byte(encoded+"\n"), 0o600); err != nil && logger != nil {
				logger.Error("persist registration signing key failed", "path", path, "error", err)
			}
		}
	}
	if logger != nil {
		logger.Warn("registration signing key generated; pin this public key in the client",
			"path", path, "pubkey", regsecure.SigningPublicB64(key))
	}
	return key, regsecure.SigningPublicB64(key)
}
