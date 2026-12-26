export const PERSISTENT_RULES_MAX_CHARS = 100000;
export const PERSISTENT_RULES_MAX_BYTES = 512 * 1024;

type OpenTag = { name: string; close: string };

const colorOpenRe = /^<color=#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})>$/;
const sizeOpenRe = /^<size=([0-9]{2,3})>$/;
const outlineOpenRe = /^<outline\s+color=#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\s+width=([1-6])>$/;
const plainOpenRe = /^<(b|i|u)>$/;
const closeRe = /^<\/(color|size|b|i|u|outline)>$/;
const brRe = /^<br\s*\/?>$/;

function escapeHtml(value: string): string {
  return value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

/** 服务端会把普通文本中的 & < > 转义后入库，预览与可视化编辑时还原成用户看到的字符。 */
function decodeStoredEntities(value: string): string {
  return value
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&amp;/g, "&");
}

function normalizeColor(value: string): string {
  const color = value.replace(/^#/, "");
  if (color.length === 3) {
    return `#${color[0]}${color[0]}${color[1]}${color[1]}${color[2]}${color[2]}`.toUpperCase();
  }
  return `#${color.toUpperCase()}`;
}

function closeTagHtml(name: string): string {
  if (name === "b") return "</strong>";
  if (name === "i") return "</em>";
  if (name === "u") return "</u>";
  return "</span>";
}

/** 把后台编辑的 Cocos RichText 标记安全转换成预览 DOM；未知标签与尖括号一律按文本转义。 */
export function renderPersistentRulesPreviewHtml(input: string): string {
  const normalized = input.replace(/\r\n?/g, "\n").replace(/\u2028|\u2029/g, "\n");
  let out = "";
  const stack: OpenTag[] = [];

  const appendText = (input: string) => {
    const text = decodeStoredEntities(input);
    let buffer = "";
    const flush = () => {
      if (!buffer) return;
      out += escapeHtml(buffer);
      buffer = "";
    };
    for (const char of text) {
      if (char === "\n") {
        flush();
        out += "<br/>";
      } else if (char === "\t") {
        buffer += "    ";
      } else {
        const code = char.codePointAt(0) ?? 0;
        if (code < 0x20 || code === 0x7f) continue;
        if (code === 0xfeff || code === 0x00ad || (code >= 0x200b && code <= 0x200f) || (code >= 0x202a && code <= 0x202e) || (code >= 0x2060 && code <= 0x206f)) continue;
        buffer += char;
      }
    }
    flush();
  };

  for (let i = 0; i < normalized.length;) {
    if (normalized[i] !== "<") {
      const next = normalized.indexOf("<", i);
      if (next < 0) {
        appendText(normalized.slice(i));
        break;
      }
      appendText(normalized.slice(i, next));
      i = next;
      continue;
    }
    const closeIndex = normalized.indexOf(">", i);
    if (closeIndex < 0) {
      appendText("<");
      i += 1;
      continue;
    }
    const token = normalized.slice(i, closeIndex + 1);

    if (brRe.test(token)) {
      out += "<br/>";
      i = closeIndex + 1;
      continue;
    }

    let handled = false;
    const plainMatch = plainOpenRe.exec(token);
    const colorMatch = colorOpenRe.exec(token);
    const sizeMatch = sizeOpenRe.exec(token);
    const outlineMatch = outlineOpenRe.exec(token);
    const closeMatch = closeRe.exec(token);

    if (plainMatch) {
      const name = plainMatch[1].toLowerCase();
      const html = name === "b" ? "<strong>" : name === "i" ? "<em>" : "<u>";
      out += html;
      stack.push({ name, close: closeTagHtml(name) });
      handled = true;
    } else if (colorMatch) {
      const color = normalizeColor(colorMatch[1]);
      out += `<span style="color:${color}">`;
      stack.push({ name: "color", close: "</span>" });
      handled = true;
    } else if (sizeMatch) {
      const size = Number(sizeMatch[1]);
      if (size >= 12 && size <= 72) {
        out += `<span style="font-size:${size}px">`;
        stack.push({ name: "size", close: "</span>" });
      } else {
        appendText(token);
      }
      handled = true;
    } else if (outlineMatch) {
      const color = normalizeColor(outlineMatch[1]);
      const width = Number(outlineMatch[2]);
      out += `<span style="-webkit-text-stroke:${width}px ${color};paint-order:stroke fill">`;
      stack.push({ name: "outline", close: "</span>" });
      handled = true;
    } else if (closeMatch) {
      const name = closeMatch[1].toLowerCase();
      let index = -1;
      for (let j = stack.length - 1; j >= 0; j -= 1) {
        if (stack[j].name === name) {
          index = j;
          break;
        }
      }
      if (index >= 0) {
        while (stack.length > index) {
          out += stack.pop()!.close;
        }
      }
      handled = true;
    }

    if (handled) {
      i = closeIndex + 1;
      continue;
    }
    appendText("<");
    i += 1;
  }

  while (stack.length > 0) {
    out += stack.pop()!.close;
  }
  return out;
}

/** 去掉受支持的 Cocos RichText 标签后的可见文字长度，用于后台实时字数提示。 */
export function persistentRulesVisibleCharCount(input: string): number {
  const normalized = input.replace(/\r\n?/g, "\n").replace(/\u2028|\u2029/g, "\n");
  let count = 0;
  for (let i = 0; i < normalized.length;) {
    if (normalized[i] === "<") {
      const closeIndex = normalized.indexOf(">", i);
      if (closeIndex >= 0) {
        const token = normalized.slice(i, closeIndex + 1);
        if (plainOpenRe.test(token) || colorOpenRe.test(token) || sizeOpenRe.test(token) || outlineOpenRe.test(token) || closeRe.test(token)) {
          i = closeIndex + 1;
          continue;
        }
        if (brRe.test(token)) {
          count += 1;
          i = closeIndex + 1;
          continue;
        }
      }
    }
    if (normalized[i] === "\t") {
      count += 4;
      i += 1;
      continue;
    }
    const code = normalized.codePointAt(i) ?? 0;
    if (code === 0xfeff || code === 0x00ad || (code >= 0x200b && code <= 0x200f) || (code >= 0x202a && code <= 0x202e) || (code >= 0x2060 && code <= 0x206f)) {
      i += code > 0xffff ? 2 : 1;
      continue;
    }
    count += 1;
    i += code > 0xffff ? 2 : 1;
  }
  return count;
}

export function persistentRulesUtf8Bytes(value: string): number {
  return new TextEncoder().encode(value).length;
}


type PersistentRulesRunStyle = {
  bold: boolean;
  italic: boolean;
  underline: boolean;
  color: string;
  size: number;
  outlineColor: string;
  outlineWidth: number;
};

type PersistentRulesSegment =
  | { kind: "text"; text: string; style: PersistentRulesRunStyle }
  | { kind: "break" };

const PERSISTENT_RULES_BASE_STYLE: PersistentRulesRunStyle = {
  bold: false,
  italic: false,
  underline: false,
  color: "#E8D7B4",
  size: 24,
  outlineColor: "#000000",
  outlineWidth: 0,
};

function normalizeCssColor(value: string): string | null {
  const input = value.trim();
  if (/^#[0-9a-fA-F]{6}$/.test(input)) return input.toUpperCase();
  if (/^#[0-9a-fA-F]{3}$/.test(input)) {
    return `#${input[1]}${input[1]}${input[2]}${input[2]}${input[3]}${input[3]}`.toUpperCase();
  }
  const match = /^rgba?\(\s*(\d{1,3})[\s,]+(\d{1,3})[\s,]+(\d{1,3})(?:[\s,/]+([0-9.]+))?\s*\)$/i.exec(input);
  if (!match) return null;
  if (match[4] !== undefined && Number(match[4]) <= 0) return null;
  const toHex = (part: string) => Math.max(0, Math.min(255, Number(part))).toString(16).padStart(2, "0").toUpperCase();
  return `#${toHex(match[1])}${toHex(match[2])}${toHex(match[3])}`;
}

function readRunStyle(element: Element | null): PersistentRulesRunStyle {
  if (!element || typeof window === "undefined") return PERSISTENT_RULES_BASE_STYLE;
  const computed = window.getComputedStyle(element);
  const weightValue = computed.fontWeight;
  const weight = Number.parseInt(weightValue, 10);
  const bold = Number.isFinite(weight) ? weight >= 600 : /bold/i.test(weightValue);
  const italic = /italic|oblique/i.test(computed.fontStyle);
  const decoration = `${computed.textDecorationLine || ""} ${computed.textDecoration || ""}`;
  const underline = decoration.includes("underline");
  const color = normalizeCssColor(computed.color) || PERSISTENT_RULES_BASE_STYLE.color;
  const parsedSize = Number.parseFloat(computed.fontSize);
  const size = Number.isFinite(parsedSize) && parsedSize > 0 ? Math.max(12, Math.min(72, Math.round(parsedSize))) : PERSISTENT_RULES_BASE_STYLE.size;
  const strokeWidthRaw = computed.getPropertyValue("-webkit-text-stroke-width") || computed.getPropertyValue("text-stroke-width");
  const parsedStrokeWidth = Number.parseFloat(strokeWidthRaw);
  const outlineWidth = Number.isFinite(parsedStrokeWidth) && parsedStrokeWidth > 0.05
    ? Math.max(1, Math.min(6, Math.round(parsedStrokeWidth)))
    : 0;
  const strokeColorRaw = computed.getPropertyValue("-webkit-text-stroke-color") || computed.getPropertyValue("text-stroke-color");
  const outlineColor = normalizeCssColor(strokeColorRaw) || "#000000";
  return { bold, italic, underline, color, size, outlineColor, outlineWidth };
}

function sameRunStyle(left: PersistentRulesRunStyle, right: PersistentRulesRunStyle): boolean {
  return left.bold === right.bold
    && left.italic === right.italic
    && left.underline === right.underline
    && left.color === right.color
    && left.size === right.size
    && left.outlineColor === right.outlineColor
    && left.outlineWidth === right.outlineWidth;
}

function wrapRunWithMarkup(text: string, style: PersistentRulesRunStyle): string {
  let output = text;
  if (style.outlineWidth > 0) output = `<outline color=${style.outlineColor} width=${style.outlineWidth}>${output}</outline>`;
  if (style.color !== PERSISTENT_RULES_BASE_STYLE.color) output = `<color=${style.color}>${output}</color>`;
  if (style.size !== PERSISTENT_RULES_BASE_STYLE.size) output = `<size=${style.size}>${output}</size>`;
  if (style.underline) output = `<u>${output}</u>`;
  if (style.italic) output = `<i>${output}</i>`;
  if (style.bold) output = `<b>${output}</b>`;
  return output;
}

/** 把可视化编辑区（contenteditable）的当前内容还原为 Cocos RichText 支持的标记文本，供后台保存和实时预览。 */
export function serializePersistentRulesDom(root: HTMLElement): string {
  if (!root || !root.textContent || root.textContent.replace(/\u200b/g, "").trim() === "") return "";
  const segments: PersistentRulesSegment[] = [];
  const pushBreak = () => {
    segments.push({ kind: "break" });
  };
  const pushText = (raw: string, style: PersistentRulesRunStyle) => {
    const text = raw.replace(/\u00a0/g, " ").replace(/\u200b/g, "");
    if (!text) return;
    const lines = text.split(/\r\n?|\n/);
    lines.forEach((line, index) => {
      if (index > 0) pushBreak();
      if (!line) return;
      const previous = segments[segments.length - 1];
      if (previous && previous.kind === "text" && sameRunStyle(previous.style, style)) {
        previous.text += line;
      } else {
        segments.push({ kind: "text", text: line, style });
      }
    });
  };
  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      pushText(node.nodeValue || "", readRunStyle(node.parentElement));
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const element = node as HTMLElement;
    const tag = element.tagName;
    if (tag === "BR") {
      pushBreak();
      return;
    }
    if (tag === "DIV" || tag === "P" || tag === "LI") {
      const previous = segments[segments.length - 1];
      if (segments.length > 0 && (!previous || previous.kind !== "break")) pushBreak();
      if (element.childNodes.length === 0) {
        pushBreak();
        return;
      }
      element.childNodes.forEach(walk);
      return;
    }
    element.childNodes.forEach(walk);
  };
  root.childNodes.forEach(walk);

  let output = "";
  for (const segment of segments) {
    if (segment.kind === "break") {
      output += "<br/>";
    } else {
      output += wrapRunWithMarkup(segment.text, segment.style);
    }
  }
  return output;
}
