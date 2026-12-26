import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, jsonBody } from "../api";
import { Button, formatDate, LoadingBlock, PageHeader } from "../components/ui";
import {
  PERSISTENT_RULES_MAX_BYTES,
  PERSISTENT_RULES_MAX_CHARS,
  persistentRulesUtf8Bytes,
  persistentRulesVisibleCharCount,
  renderPersistentRulesPreviewHtml,
  serializePersistentRulesDom,
} from "../persistentRules";
import type { PersistentRulesAdmin } from "../types";

const EDITOR_FONT_SIZES = [18, 20, 22, 24, 26, 28, 30, 32, 36, 40, 44, 48, 56, 64, 72];
const EDITOR_COLORS = ["#F3E2C8", "#FFD98A", "#FF6B6B", "#FFFFFF", "#6FE3D4", "#8FC8FF"];

export default function PersistentRulesPage({ can, notify }: {
  can: (permission: string) => boolean;
  notify: (message: string, kind?: "success" | "error") => void;
}) {
  const [data, setData] = useState<PersistentRulesAdmin | null>(null);
  const [title, setTitle] = useState("秩序规则");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [textColor, setTextColor] = useState("#FFD98A");
  const [fontSize, setFontSize] = useState(24);
  const [outlineWidth, setOutlineWidth] = useState(0);
  const editorRef = useRef<HTMLDivElement | null>(null);
  const savedRangeRef = useRef<Range | null>(null);
  const canUpdate = can("configuration.persistent_rules.update");

  const load = useCallback(async () => {
    try {
      const result = await api<PersistentRulesAdmin>("/api/configuration/persistent-rules");
      setData(result);
      setTitle(result.title || "秩序规则");
      setContent(result.content || "");
    } catch (reason) {
      notify(errorMessage(reason, "秩序规则加载失败"), "error");
    }
  }, [notify]);

  useEffect(() => { void load(); }, [load]);

  const putEditorContent = useCallback((markup: string) => {
    const editor = editorRef.current;
    if (!editor) return;
    editor.innerHTML = renderPersistentRulesPreviewHtml(markup || "");
    savedRangeRef.current = null;
  }, []);

  useEffect(() => {
    if (!data) return;
    putEditorContent(data.content || "");
  }, [data, putEditorContent]);

  const rememberSelection = useCallback(() => {
    const editor = editorRef.current;
    const selection = window.getSelection();
    if (!editor || !selection || selection.rangeCount === 0) return;
    const range = selection.getRangeAt(0);
    if (editor.contains(range.commonAncestorContainer)) savedRangeRef.current = range.cloneRange();
  }, []);

  useEffect(() => {
    document.addEventListener("selectionchange", rememberSelection);
    return () => document.removeEventListener("selectionchange", rememberSelection);
  }, [rememberSelection]);

  const restoreSelection = useCallback((): Selection | null => {
    const editor = editorRef.current;
    if (!editor) return null;
    editor.focus();
    const selection = window.getSelection();
    if (!selection) return null;
    const saved = savedRangeRef.current;
    if (saved && editor.contains(saved.commonAncestorContainer)) {
      selection.removeAllRanges();
      selection.addRange(saved);
    } else {
      const range = document.createRange();
      range.selectNodeContents(editor);
      range.collapse(false);
      selection.removeAllRanges();
      selection.addRange(range);
    }
    return selection;
  }, []);

  const syncFromDom = useCallback(() => {
    const editor = editorRef.current;
    if (!editor) return;
    setContent(serializePersistentRulesDom(editor));
  }, []);

  const insertPlainText = (rawText: string) => {
    const selection = restoreSelection();
    if (!selection || selection.rangeCount === 0) return;
    const range = selection.getRangeAt(0);
    range.deleteContents();
    const lines = rawText.replace(/\r\n?/g, "\n").split("\n");
    const fragment = document.createDocumentFragment();
    lines.forEach((line, index) => {
      if (line) fragment.appendChild(document.createTextNode(line));
      if (index < lines.length - 1) fragment.appendChild(document.createElement("br"));
    });
    const lastNode = fragment.lastChild;
    range.insertNode(fragment);
    const nextRange = document.createRange();
    if (lastNode) nextRange.setStartAfter(lastNode);
    else nextRange.setStart(range.startContainer, range.startOffset);
    nextRange.collapse(true);
    selection.removeAllRanges();
    selection.addRange(nextRange);
    savedRangeRef.current = nextRange.cloneRange();
  };

  const runInlineCommand = (command: string) => {
    if (!canUpdate) return;
    const selection = restoreSelection();
    if (!selection) return;
    document.execCommand("styleWithCSS", false, "false");
    document.execCommand(command, false);
    syncFromDom();
    rememberSelection();
  };

  const applyInlineStyle = (styles: Record<string, string>, label: string) => {
    if (!canUpdate) return;
    const selection = restoreSelection();
    if (!selection || selection.rangeCount === 0) return;
    const range = selection.getRangeAt(0);
    if (range.collapsed) {
      notify(`请先选中要设置${label}的文字`, "error");
      return;
    }
    try {
      const fragment = range.extractContents();
      const span = document.createElement("span");
      Object.entries(styles).forEach(([key, value]) => span.style.setProperty(key, value));
      span.appendChild(fragment);
      range.insertNode(span);
      const nextRange = document.createRange();
      nextRange.selectNodeContents(span);
      selection.removeAllRanges();
      selection.addRange(nextRange);
      savedRangeRef.current = nextRange.cloneRange();
      syncFromDom();
    } catch {
      notify(`设置${label}失败，请重新选中文字后再试`, "error");
    }
  };

  const applyColor = (color: string) => {
    const normalized = color.toUpperCase();
    setTextColor(normalized);
    applyInlineStyle({ color: normalized }, "文字颜色");
  };

  const applyFontSize = (size: number) => {
    setFontSize(size);
    applyInlineStyle({ "font-size": `${size}px` }, "字号");
  };

  const applyOutline = (width: number) => {
    setOutlineWidth(width);
    const stroke = width > 0 ? `${width}px ${textColor}` : "0px transparent";
    applyInlineStyle({ "-webkit-text-stroke": stroke, "paint-order": "stroke fill" }, "描边");
  };

  const clearFormat = () => {
    if (!canUpdate) return;
    const selection = restoreSelection();
    if (!selection || selection.rangeCount === 0) return;
    const range = selection.getRangeAt(0);
    if (range.collapsed) {
      notify("请先选中要清除格式的文字", "error");
      return;
    }
    document.execCommand("styleWithCSS", false, "false");
    document.execCommand("removeFormat", false);
    syncFromDom();
    rememberSelection();
  };

  const normalizedTitle = title.trim() || "秩序规则";
  const visibleChars = useMemo(() => persistentRulesVisibleCharCount(content), [content]);
  const rawBytes = useMemo(() => persistentRulesUtf8Bytes(content), [content]);
  const dirty = data !== null && (normalizedTitle !== data.title || content !== data.content);
  const previewHtml = useMemo(() => renderPersistentRulesPreviewHtml(content), [content]);
  const overLimit = visibleChars > PERSISTENT_RULES_MAX_CHARS || rawBytes > PERSISTENT_RULES_MAX_BYTES;

  const save = async () => {
    const nextContent = editorRef.current ? serializePersistentRulesDom(editorRef.current) : content;
    const nextChars = persistentRulesVisibleCharCount(nextContent);
    const nextBytes = persistentRulesUtf8Bytes(nextContent);
    if (nextChars > PERSISTENT_RULES_MAX_CHARS || nextBytes > PERSISTENT_RULES_MAX_BYTES) {
      notify(`内容超出限制：最多 ${PERSISTENT_RULES_MAX_CHARS} 个字符且不超过 512 KB`, "error");
      return;
    }
    if (!nextContent.trim() && data && !data.empty && !window.confirm("确定清空秩序规则吗？玩家端「秩序规则」将显示暂无内容。")) return;
    setSaving(true);
    try {
      const result = await api<PersistentRulesAdmin>("/api/configuration/persistent-rules", {
        method: "PUT",
        ...jsonBody({ title: normalizedTitle, content: nextContent }),
      });
      setData(result);
      setTitle(result.title);
      setContent(result.content);
      notify(result.empty
        ? "秩序规则已清空"
        : `秩序规则已保存（v${result.version}，压缩后 ${formatBytes(result.compressedBytes)}）`);
    } catch (reason) {
      notify(errorMessage(reason, "秩序规则保存失败"), "error");
    } finally {
      setSaving(false);
    }
  };

  const restoreSaved = () => {
    if (!data) return;
    setTitle(data.title);
    setContent(data.content);
    putEditorContent(data.content);
  };

  return (
    <div className="page-stack">
      <PageHeader eyebrow="PERSISTENT RULES" title="秩序规则" description="在左侧编辑区直接输入和排版文字，右侧实时预览客户端显示效果。" actions={
        <span className={`configuration-status ${data && !data.empty ? "is-enabled" : "is-empty"}`}><i />{data && !data.empty ? `已配置 · v${data.version}` : "当前未配置"}</span>
      } />
      {!data ? <section className="panel"><LoadingBlock label="正在读取秩序规则" /></section> : (
        <div className="configuration-editor-grid persistent-rules-grid">
          <section className="panel configuration-editor">
            <header className="configuration-panel-title">
              <div><span>RICH TEXT EDITOR</span><h2>规则内容</h2><p>所见即所得编辑：直接输入文字、回车换行，选中文字后用工具栏设置加粗、颜色、字号等样式。</p></div>
              <strong className={overLimit ? "is-over" : ""}>{visibleChars} / {PERSISTENT_RULES_MAX_CHARS}</strong>
            </header>
            <div className="configuration-editor__body">
              <div className="persistent-rules-field">
                <label htmlFor="persistent-rules-title">页面标题</label>
                <input id="persistent-rules-title" value={title} maxLength={24} disabled={!canUpdate} onChange={(event) => setTitle(event.target.value)} placeholder="秩序规则" />
                <span>最多 24 个字符，显示在全屏页面顶部。</span>
              </div>

              <div className="persistent-rules-toolbar" role="toolbar" aria-label="文字格式">
                <div className="persistent-rules-toolbar__group">
                  <button type="button" title="加粗选中文字" disabled={!canUpdate} onMouseDown={(event) => event.preventDefault()} onClick={() => runInlineCommand("bold")}><b>B</b> 加粗</button>
                  <button type="button" title="斜体" disabled={!canUpdate} onMouseDown={(event) => event.preventDefault()} onClick={() => runInlineCommand("italic")}><i>I</i> 斜体</button>
                  <button type="button" title="下划线" disabled={!canUpdate} onMouseDown={(event) => event.preventDefault()} onClick={() => runInlineCommand("underline")}><u>U</u> 下划线</button>
                </div>
                <span className="persistent-rules-toolbar__sep" />
                <label className="persistent-rules-toolbar__field">
                  <span>字号</span>
                  <select value={fontSize} disabled={!canUpdate} onChange={(event) => applyFontSize(Number(event.target.value))}>
                    {EDITOR_FONT_SIZES.map((size) => <option key={size} value={size}>{size}</option>)}
                  </select>
                </label>
                <div className="persistent-rules-toolbar__field">
                  <span>文字颜色</span>
                  <div className="persistent-rules-swatches">
                    {EDITOR_COLORS.map((color) => (
                      <button
                        key={color}
                        type="button"
                        className={`persistent-rules-swatch ${textColor === color ? "is-active" : ""}`}
                        style={{ backgroundColor: color }}
                        title={`文字颜色 ${color}`}
                        disabled={!canUpdate}
                        onMouseDown={(event) => event.preventDefault()}
                        onClick={() => applyColor(color)}
                      />
                    ))}
                    <label className="persistent-rules-color-picker" title="自定义颜色">
                      <input type="color" value={textColor} disabled={!canUpdate} onChange={(event) => applyColor(event.target.value)} />
                    </label>
                  </div>
                </div>
                <label className="persistent-rules-toolbar__field">
                  <span>描边</span>
                  <select value={outlineWidth} disabled={!canUpdate} onChange={(event) => applyOutline(Number(event.target.value))}>
                    <option value={0}>无</option>
                    {[1, 2, 3, 4].map((width) => <option key={width} value={width}>{width}px</option>)}
                  </select>
                </label>
                <button type="button" title="清除选中文字的样式" disabled={!canUpdate} onMouseDown={(event) => event.preventDefault()} onClick={clearFormat}>清除格式</button>
              </div>

              <div className="announcement-editor-viewport persistent-rules-editor-viewport">
                <div className="announcement-editor-canvas persistent-rules-editor-canvas">
                  <div className="announcement-editor-canvas__meta">
                    <span>全屏页面 · 所见即所得编辑区</span>
                    <strong>直接输入文字 · 回车换行 · 选区后设置样式</strong>
                  </div>
                  <div
                    ref={editorRef}
                    className={`persistent-rules-editor ${canUpdate ? "" : "is-disabled"}`}
                    contentEditable={canUpdate}
                    suppressContentEditableWarning
                    spellCheck={false}
                    data-placeholder="在这里直接输入秩序规则内容……"
                    onInput={() => syncFromDom()}
                    onKeyDown={(event) => {
                      if (!canUpdate) return;
                      if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                        event.preventDefault();
                        insertPlainText("\n");
                        syncFromDom();
                      }
                    }}
                    onPaste={(event) => {
                      if (!canUpdate) return;
                      const text = event.clipboardData.getData("text/plain");
                      event.preventDefault();
                      if (text) {
                        insertPlainText(text);
                        syncFromDom();
                      }
                    }}
                  />
                </div>
              </div>

              <div className="announcement-format-summary">
                <span>{visibleChars} 个字符</span>
                <span>当前大小 {formatBytes(rawBytes)}</span>
                {data.version > 0 && <span>已保存压缩 {formatBytes(data.compressedBytes)}</span>}
                <p>换行、特殊字符和文字样式都会在保存时自动处理并压缩存储，无需输入任何代码或标记。</p>
              </div>
              {overLimit && <div className="configuration-warning"><span>!</span><p>内容超出上限：最多 {PERSISTENT_RULES_MAX_CHARS} 个字符，且不超过 512 KB。</p></div>}
              <div className="configuration-note"><span>i</span><p>保存后玩家端会按右侧预览的排版显示；长文本会自动分段加载，滚动流畅。</p></div>
              <div className="configuration-editor__actions">
                <p>{canUpdate ? (data.updatedAt ? `最后修改：${formatDate(data.updatedAt)} · ${data.updatedBy || "—"}` : "尚未配置，保存后玩家端即可看到。") : "当前角色只有查看秩序规则权限。"}</p>
                <div>
                  <Button variant="secondary" type="button" disabled={!dirty || saving} onClick={restoreSaved}>恢复已保存</Button>
                  {canUpdate && <Button type="button" disabled={!dirty || saving || overLimit} onClick={() => void save()}>{saving ? "正在保存…" : "保存秩序规则"}</Button>}
                </div>
              </div>
            </div>
          </section>

          <aside className="panel persistent-rules-preview-panel">
            <header><span>CLIENT PREVIEW</span><h2>客户端显示预览</h2><p>按客户端全屏页面实际宽度、字体与行距等比显示，折行位置与玩家端一致。</p></header>
            <div className="persistent-rules-device-wrap">
              <div className="persistent-rules-device-scale">
                <div className="persistent-rules-device">
                  <div className="persistent-rules-device__top">
                    <span className="persistent-rules-device__back">‹</span>
                    <div className="persistent-rules-device__title">{normalizedTitle}</div>
                  </div>
                  <div className="persistent-rules-device__panel">
                    <div className="persistent-rules-device__paper">
                      {content.trim()
                        ? <div className="persistent-rules-device__rich" dangerouslySetInnerHTML={{ __html: previewHtml }} />
                        : <div className="persistent-rules-device__empty">暂未配置秩序规则内容</div>}
                    </div>
                  </div>
                </div>
              </div>
            </div>
            <p className="announcement-preview-spec">全屏页面 · 文字区 622×自适应 · 字号 24 · 行高 38 · 字体 PingFF</p>
            <dl className="configuration-meta">
              <div><dt>当前版本</dt><dd>{data.version > 0 ? `v${data.version}` : "尚未配置"}</dd></div>
              <div><dt>压缩后大小</dt><dd>{data.version > 0 ? formatBytes(data.compressedBytes) : "—"}</dd></div>
              <div><dt>最后修改（北京时间）</dt><dd>{data.updatedAt ? formatDate(data.updatedAt) : "—"}</dd></div>
              <div><dt>操作者</dt><dd>{data.updatedBy || "—"}</dd></div>
            </dl>
            <div className="configuration-note"><span>i</span><p>玩家在「我的 → 常用功能 → 秩序规则」中打开全屏页面阅读。</p></div>
          </aside>
        </div>
      )}
    </div>
  );
}

function errorMessage(reason: unknown, fallback: string) {
  return reason instanceof ApiError ? reason.message : fallback;
}

function formatBytes(bytes: number) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}
