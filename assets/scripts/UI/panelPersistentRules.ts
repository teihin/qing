import UIPanelViewBase from "../common/UIPanelViewBase";
import UIManager from "../common/UIManager";
import Tool from "../common/Tool";
import { ClosePanelMode, HHHH } from "../common/GameDef";

const { ccclass, property } = cc._decorator;

const RULES_FONT_SIZE = 24;
const RULES_LINE_HEIGHT = 38;
const RULES_TEXT_WIDTH = 622;
const RULES_CHUNK_SOFT_BREAK = 1200;
const RULES_CHUNK_HARD_BREAK = 4000;

interface RichTagState {
    name: string;
    open: string;
}

interface RichToken {
    kind: string;
    text?: string;
    name?: string;
    open?: string;
}

let cachedRules: { title: string; content: string; version: number } = null;

/**
 * 游戏内「我的 → 常用功能 → 秩序规则」全屏页面。
 * 内容由 XuanManager 后台「秩序规则」模块配置，客户端只读公开接口，
 * 按全屏页面 622 宽文字区、24 字号、38 行高进行 RichText 渲染，并按段落分段创建节点，
 * 避免超长富文本一次塞进单个 RichText 造成卡顿。
 */
@ccclass
export default class panelPersistentRules extends UIPanelViewBase {
    @property(cc.Font)
    rulesFont: cc.Font = null;

    private scrollView: cc.ScrollView = null;
    private contentRoot: cc.Node = null;
    private titleLabel: cc.Label = null;
    private statusLabel: cc.Label = null;
    private loading = false;
    private rendered = false;

    onLoad() {
        super.onLoad();
        this.node.zIndex = 900;
    }

    start() {
        super.start();
        const titlebar = this.node.getChildByName("标题栏");
        const panel = this.node.getChildByName("面板");
        const msgNode = panel == null ? null : Tool.GetChild(panel, "msg");
        this.scrollView = msgNode == null ? null : msgNode.getComponent(cc.ScrollView);
        this.contentRoot = this.scrollView == null ? null : this.scrollView.content;
        const titleNode = titlebar == null ? null : titlebar.getChildByName("标题");
        this.titleLabel = titleNode == null ? null : titleNode.getComponent(cc.Label);
        const statusNode = panel == null ? null : panel.getChildByName("状态");
        this.statusLabel = statusNode == null ? null : statusNode.getComponent(cc.Label);
        this.RequestRules();
    }

    onButtonClick(button: cc.Button) {
        if (button.node.name === "关闭") {
            const manager = UIManager.getInstance();
            const mode = this.node.parent === manager.top ? ClosePanelMode.Top : ClosePanelMode.Normal;
            manager.closePanelByName(this.node.name, mode);
        }
    }

    private SetStatus(text: string, visible: boolean) {
        if (this.statusLabel == null)
            return;
        this.statusLabel.node.active = visible;
        this.statusLabel.string = text || "";
    }

    private RequestRules() {
        if (this.loading || this.rendered)
            return;
        this.loading = true;
        this.SetStatus("正在加载秩序规则…", true);
        if (this.titleLabel != null)
            this.titleLabel.string = "秩序规则";
        if (this.contentRoot != null)
            this.contentRoot.removeAllChildren();

        const request = new XMLHttpRequest();
        let finished = false;
        const finish = (success: boolean, data?: any) => {
            if (finished)
                return;
            finished = true;
            this.loading = false;
            if (!cc.isValid(this.node))
                return;
            if (success && data != null) {
                const title = typeof data.title === "string" && data.title.length > 0 ? data.title : "秩序规则";
                const content = typeof data.content === "string" ? data.content : "";
                cachedRules = { title: title, content: content, version: Number(data.version) || 0 };
                this.RenderRules(title, content);
                return;
            }
            if (cachedRules != null) {
                this.RenderRules(cachedRules.title, cachedRules.content);
                return;
            }
            this.SetStatus("加载失败，请稍后重试", true);
        };

        request.onreadystatechange = () => {
            if (request.readyState !== 4)
                return;
            if (request.status !== 200 && request.status !== 304) {
                finish(false);
                return;
            }
            if (request.status === 304) {
                finish(false);
                return;
            }
            try {
                const parsed = JSON.parse(request.responseText);
                if (parsed != null && parsed.ok === true && parsed.data != null)
                    finish(true, parsed.data);
                else
                    finish(false);
            }
            catch (error) {
                finish(false);
            }
        };
        request.onerror = () => { finish(false); };
        request.ontimeout = () => { finish(false); };
        request.open("GET", "http://" + HHHH + "/xuanmanager/api/game/persistent-rules", true);
        request.timeout = 10000;
        request.send();
    }

    private RenderRules(title: string, content: string) {
        if (this.titleLabel != null) {
            this.titleLabel.string = title;
            this.titleLabel.node.color = cc.color(241, 215, 160, 255);
        }
        if (this.contentRoot == null || this.scrollView == null)
            return;
        this.contentRoot.removeAllChildren();
        this.rendered = true;

        if (content == null || content.replace(/<br\s*\/?>/gi, "").trim().length === 0) {
            this.SetStatus("暂无秩序规则内容", true);
            this.contentRoot.height = this.scrollView.node.height;
            return;
        }
        this.SetStatus("", false);
        const chunks = this.SplitRichText(content);
        const font = this.rulesFont;
        let index = 0;
        for (let i = 0; i < chunks.length; i++) {
            const chunk = chunks[i];
            if (chunk == null || chunk.length === 0)
                continue;
            const node = new cc.Node("规则段" + (index + 1));
            node.parent = this.contentRoot;
            node.anchorX = 0;
            node.anchorY = 1;
            node.x = -RULES_TEXT_WIDTH / 2 - 12;
            node.y = 0;
            node.color = cc.color(232, 215, 180, 255);
            const richText = node.addComponent(cc.RichText);
            if (font != null) {
                richText.useSystemFont = false;
                richText.font = font;
            } else {
                richText.useSystemFont = true;
                richText.fontFamily = "PingFang SC";
            }
            richText.fontSize = RULES_FONT_SIZE;
            richText.lineHeight = RULES_LINE_HEIGHT;
            richText.maxWidth = RULES_TEXT_WIDTH;
            richText.horizontalAlign = cc.macro.TextAlignment.LEFT;
            richText.handleTouchEvent = false;
            richText.string = chunk;
            index++;
        }
        this.LayoutChunks();
        // 字体异步加载完成后 RichText 会重新排版，下一帧再对齐一次高度。
        this.scheduleOnce(() => {
            if (!cc.isValid(this.node))
                return;
            if (!this.rendered || this.contentRoot == null)
                return;
            this.LayoutChunks();
        }, 0.05);
    }

    private LayoutChunks() {
        if (this.contentRoot == null || this.scrollView == null)
            return;
        let y = 0;
        const children = this.contentRoot.children.slice();
        for (let i = 0; i < children.length; i++) {
            const child = children[i];
            if (child == null)
                continue;
            child.y = -y;
            const lineCount = Math.max(1, Math.round(child.height / RULES_LINE_HEIGHT - 0.14));
            y += lineCount * RULES_LINE_HEIGHT;
        }
        const viewHeight = this.scrollView.node.height;
        this.contentRoot.height = Math.max(y + 8, viewHeight);
        this.contentRoot.y = viewHeight / 2;
        this.scrollView.stopAutoScroll();
        this.scrollView.scrollToTop(0);
    }

    /**
     * 按 <br/> 与超长文本边界分段；分段时自动补齐/重开当前颜色、字号等标签，
     * 客户端每段仍是合法 RichText，视觉行距保持一致。
     */
    private SplitRichText(content: string): string[] {
        const tokens: RichToken[] = [];
        const normalized = content.replace(/\r\n?/g, "\n");
        let i = 0;
        while (i < normalized.length) {
            if (normalized.charCodeAt(i) !== 60) { // '<'
                const next = normalized.indexOf("<", i);
                if (next < 0) {
                    tokens.push({ kind: "text", text: normalized.slice(i) });
                    break;
                }
                tokens.push({ kind: "text", text: normalized.slice(i, next) });
                i = next;
                continue;
            }
            const closeIndex = normalized.indexOf(">", i);
            if (closeIndex < 0) {
                tokens.push({ kind: "text", text: "<" });
                i++;
                continue;
            }
            const token = normalized.slice(i, closeIndex + 1);
            if (/^<br\s*\/?>$/i.test(token)) {
                tokens.push({ kind: "br" });
                i = closeIndex + 1;
                continue;
            }
            const plain = /^<(b|i|u)>$/i.exec(token);
            if (plain != null) {
                const name = plain[1].toLowerCase();
                tokens.push({ kind: "open", name: name, open: "<" + name + ">" });
                i = closeIndex + 1;
                continue;
            }
            const color = /^<color=#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})>$/i.exec(token);
            if (color != null) {
                tokens.push({ kind: "open", name: "color", open: token });
                i = closeIndex + 1;
                continue;
            }
            const size = /^<size=([0-9]{2,3})>$/i.exec(token);
            if (size != null) {
                tokens.push({ kind: "open", name: "size", open: token });
                i = closeIndex + 1;
                continue;
            }
            const outline = /^<outline\s+color=#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\s+width=([1-6])>$/i.exec(token);
            if (outline != null) {
                tokens.push({ kind: "open", name: "outline", open: token });
                i = closeIndex + 1;
                continue;
            }
            const close = /^<\/(color|size|b|i|u|outline)>$/i.exec(token);
            if (close != null) {
                tokens.push({ kind: "close", name: close[1].toLowerCase() });
                i = closeIndex + 1;
                continue;
            }
            tokens.push({ kind: "text", text: "<" });
            i++;
        }

        const chunks: string[] = [];
        const stack: RichTagState[] = [];
        let buffer = "";
        let count = 0;

        const reopen = (): string => {
            let prefix = "";
            for (let s = 0; s < stack.length; s++)
                prefix += stack[s].open;
            return prefix;
        };
        const closeAll = (): string => {
            let suffix = "";
            for (let s = stack.length - 1; s >= 0; s--)
                suffix += "</" + stack[s].name + ">";
            return suffix;
        };
        const flush = () => {
            if (buffer.length === 0)
                return;
            chunks.push(buffer + closeAll());
            buffer = reopen();
            count = 0;
        };

        for (let t = 0; t < tokens.length; t++) {
            const token = tokens[t];
            if (token.kind === "open") {
                stack.push({ name: token.name, open: token.open });
                buffer += token.open;
                continue;
            }
            if (token.kind === "close") {
                let matchIndex = -1;
                for (let s = stack.length - 1; s >= 0; s--) {
                    if (stack[s].name === token.name) {
                        matchIndex = s;
                        break;
                    }
                }
                if (matchIndex >= 0) {
                    while (stack.length - 1 >= matchIndex) {
                        const top = stack.pop();
                        buffer += "</" + top.name + ">";
                    }
                }
                continue;
            }
            if (token.kind === "br") {
                if (count >= RULES_CHUNK_SOFT_BREAK && buffer.length > 0) {
                    // 分段节点天然换行，这里不再补 <br/>，避免分界处多一空行。
                    flush();
                    continue;
                }
                buffer += "<br/>";
                count++;
                if (count >= RULES_CHUNK_HARD_BREAK)
                    flush();
                continue;
            }
            const chars = Array.from(token.text || "");
            for (let c = 0; c < chars.length; c++) {
                buffer += chars[c];
                count++;
                if (count >= RULES_CHUNK_HARD_BREAK)
                    flush();
            }
        }
        if (buffer.length > 0) {
            const onlyTags = buffer.replace(/<[^>]+>/g, "").length === 0;
            const previousHasContent = chunks.length > 0;
            if (!onlyTags || !previousHasContent)
                chunks.push(buffer + closeAll());
        }
        return chunks;
    }
}