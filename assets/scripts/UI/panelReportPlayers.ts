import UIPanelViewBase from "../common/UIPanelViewBase";
import UIManager from "../common/UIManager";
import { ShowPanelMode, HHHH } from "../common/GameDef";
import GameDataManager from "../GameDataManager";
import Tool from "../common/Tool";
import ConfigManager from "../logic/ConfigManager";
import ImageManager from "../logic/ImageManager";
import PKCardInfoScript from "../logic/PKCardInfoScript";

var KBEngine = require("kbengine");

const {ccclass} = cc._decorator;

export interface ReportPlayersOpenOptions {
    roomId?: string;
    round?: number;
    players?: any[];
}

interface ReportPlayerView {
    id: string;
    name: string;
    state: string;
    bank: string;
    score: number;
    bet: number;
    cards: any[];
    dealtCards: any[];
    revealFlags: string;
    row: cc.Node;
    selected: boolean;
}

/**
 * 牌局回顾 → 伙牌举报弹窗。
 * 列表复用牌局回顾同一份本局玩家数据（手牌、大小、弃牌/开牌与牌下黄/红横线规则一致），
 * 勾选被举报玩家并填写描述后提交到 XuanManager 公开举报接口，由后台校验、按配置扣钻并落库。
 */
@ccclass
export default class panelReportPlayers extends UIPanelViewBase {

    private options: ReportPlayersOpenOptions = null;
    private players: ReportPlayerView[] = [];
    private listContent: cc.Node = null;
    private listScroll: cc.ScrollView = null;
    private editBox: cc.EditBox = null;
    private submitButton: cc.Button = null;
    private rowTemplate: cc.Prefab = null;
    private rowLoading: boolean = false;
    private submitting: boolean = false;
    private submitTimer: any = null;

    public static Open(options: ReportPlayersOpenOptions): void {
        UIManager.getInstance().showPanel("panelReportPlayers", ShowPanelMode.Cover, "", [options || {}]);
    }

    onLoad() {
        super.onLoad();
        // 叠在牌桌（panelGameView）之上，必须抬高 zIndex，避免底层按钮/全屏节点抢走点击。
        this.node.zIndex = Tool.PanelBaseZ(this.node) + 2;
        KBEngine.Event.register("ConsumeStonePriceUpdated", this, "RefreshCostDisplay");
    }

    start() {
        const rawOptions: any = this.arrayEx != null && this.arrayEx.length > 0 ? this.arrayEx[0] : null;
        this.options = rawOptions == null ? {} : rawOptions;
        this.submitting = false;

        const viewport = this.At("面板/列表");
        this.listScroll = viewport == null ? null : viewport.getComponent(cc.ScrollView);
        this.listContent = Tool.GetChild(viewport, "view/content");
        if (this.listContent != null) {
            this.listContent.removeAllChildren();
            this.listContent.setContentSize(608, 452);
            this.listContent.setPosition(0, 226);
        }

        const inputNode = this.At("面板/输入框");
        this.editBox = inputNode == null ? null : inputNode.getComponent(cc.EditBox);
        if (this.editBox != null) {
            this.editBox.string = "";
            this.editBox.maxLength = 200;
            this.editBox.node.on("text-changed", this.OnTextChanged, this);
            this.editBox.node.on("editing-did-ended", this.OnTextChanged, this);
        }
        const submitNode = this.At("面板/提交举报");
        this.submitButton = submitNode == null ? null : submitNode.getComponent(cc.Button);
        this.SetSubmitting(false);

        // 费用与余额实时取后台「钻石消费价格」配置与当前账号钻石；打开弹窗时补拉一次最新配置。
        ConfigManager.getInstance().RefreshConsumePrice(true);
        this.RefreshCostDisplay();
        this.SetLabel("面板/字数", "0 / 200");
        this.UpdateSelectedLabel();

        this.LoadRowTemplate();
    }

    onDestroy() {
        this.ClearSubmitTimer();
        KBEngine.Event.deregister("ConsumeStonePriceUpdated", this);
        super.onDestroy();
    }

    private At(path: string): cc.Node {
        return Tool.GetChild(this.node, path);
    }

    public RefreshCostDisplay(): void {
        const cost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_REPORT);
        this.SetLabel("面板/费用数值", String(cost));
        this.RefreshBalanceLabel();
    }

    private RefreshBalanceLabel(): void {
        const account = GameDataManager.getAccount();
        const stone = Number(account == null ? 0 : account.stone) || 0;
        this.SetLabel("面板/余额", "当前余额 " + panelReportPlayers.FormatInt(stone) + " 钻石");
    }

    private SetLabel(path: string, text: string): void {
        const node = this.At(path);
        if (node == null) return;
        const label = node.getComponent(cc.Label);
        if (label != null) label.string = text;
    }

    private static FormatInt(value: number): string {
        const n = Math.round(Number(value) || 0);
        return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    }

    private static ParseCards(raw: string): any[] {
        try {
            const arr = JSON.parse(raw);
            return Array.isArray(arr) ? arr : [];
        } catch (e) {
            return [];
        }
    }

    private static ParseNumber(raw: string): number {
        const match = String(raw == null ? "" : raw).match(/-?\d+(?:\.\d+)?/);
        return match == null ? 0 : Number(match[0]);
    }

    private LoadRowTemplate(): void {
        if (this.rowTemplate != null || this.rowLoading) {
            if (this.rowTemplate != null) this.BuildRows();
            return;
        }
        this.rowLoading = true;
        cc.loader.loadRes("Prefabs/举报玩家对象", cc.Prefab, (err: any, prefab: cc.Prefab) => {
            this.rowLoading = false;
            if (!cc.isValid(this.node)) return;
            if (err != null || prefab == null) {
                cc.error("加载伙牌举报玩家行模板失败", err);
                return;
            }
            this.rowTemplate = prefab;
            this.BuildRows();
        });
    }

    private BuildRows(): void {
        if (this.listContent == null || this.rowTemplate == null) return;
        this.listContent.removeAllChildren();
        this.players = [];
        const rawPlayers = this.options != null && Array.isArray(this.options.players) ? this.options.players : [];
        for (let i = 0; i < rawPlayers.length; i++) {
            const raw = rawPlayers[i] || {};
            const remark = raw.remark == null ? "" : String(raw.remark);
            const parts = remark.split("@");
            const cards = panelReportPlayers.ParseCards(parts[1] == null || parts[1].trim() === "" ? "[]" : parts[1]);
            const dealt = panelReportPlayers.ParseCards(parts[7] == null || parts[7].trim() === "" ? "[]" : parts[7]);
            const score = Number(raw.score) || 0;
            const player: ReportPlayerView = {
                id: raw.user_guuid == null ? "" : String(raw.user_guuid),
                name: raw.user_name == null ? "" : String(raw.user_name),
                state: parts[0] == null ? "" : String(parts[0]).trim(),
                bank: parts[6] == null ? "" : String(parts[6]).trim(),
                score: score,
                bet: panelReportPlayers.ParseNumber(parts[2]),
                cards: cards,
                dealtCards: dealt,
                revealFlags: parts[8] == null ? "" : String(parts[8]).trim(),
                row: null,
                selected: false,
            };
            const row = cc.instantiate(this.rowTemplate);
            row.parent = this.listContent;
            row.active = true;
            row.setPosition(0, -42 - i * 90);
            row.name = "举报玩家_" + (player.id || i);
            player.row = row;
            this.FillRow(player);
            const idx = i;
            row.on("click", () => {
                if (this.submitting) return;
                this.SetSelected(idx, !this.players[idx].selected);
            });
            this.players.push(player);
        }
        const totalHeight = Math.max(452, this.players.length * 84 + Math.max(0, this.players.length - 1) * 6);
        this.listContent.setContentSize(608, totalHeight);
        if (this.listScroll != null) this.listScroll.scrollToTop(0, false);
        this.UpdateSelectedLabel();
    }

    private FillRow(player: ReportPlayerView): void {
        const row = player.row;
        if (row == null) return;

        row.getChildByName("name").getComponent(cc.Label).string = player.name;

        // 本局得分：负分绿、正分红，与牌局回顾一致。
        const scoreText = player.score > 0 ? "+" + player.score : String(player.score);
        const scoreLabel = row.getChildByName("meta分").getComponent(cc.Label);
        scoreLabel.string = scoreText;
        scoreLabel.color = player.score > 0 ? cc.color(255, 74, 84, 255)
            : (player.score < 0 ? cc.color(100, 235, 168, 255) : cc.color(255, 242, 216, 255));
        row.getChildByName("meta后缀").getComponent(cc.Label).string = "· 下注 " + player.bet;

        // 头像
        const head = row.getChildByName("head");
        const imgNode = head == null ? null : head.getChildByName("img");
        if (imgNode != null && player.id !== "") {
            const sp = imgNode.getComponent(cc.Sprite);
            if (sp != null && !ImageManager.getInstance().GetImageByName(player.id, "", sp)) {
                ImageManager.getInstance().AddWaitFreshImage2Catch(player.id, sp);
            }
        }

        // 庄标记
        const zhuang = row.getChildByName("庄");
        if (zhuang != null) zhuang.active = player.bank === "庄家";

        // 开牌 / 弃牌 / 休牌标签
        const stateNode = row.getChildByName("state");
        if (stateNode != null) {
            stateNode.active = player.state !== "花牌" && player.state !== "关牌";
            let key = "state_open";
            if (player.state === "休牌") key = "state_rest";
            else if (player.state === "弃牌" || player.state === "关牌") key = "state_discard";
            for (const child of stateNode.children) {
                if (child.name.indexOf("state_") === 0) child.active = child.name === key;
            }
        }

        // 手牌与牌下黄/红横线：完全沿用牌局回顾 setItemInfo 的判定口径。
        const hand = row.getChildByName("手牌");
        if (hand == null) return;
        const handCards = hand.getComponentsInChildren(PKCardInfoScript);
        for (const card of handCards) {
            card.SetFixedBackFrame(null);
            card.ApplyCardBack();
        }
        const initialFirstTwo = player.dealtCards.slice(0, 2);
        const lastCard = player.dealtCards.length === 4 ? player.dealtCards[3] : null;
        for (let n = 0; n < handCards.length; n++) {
            const card = handCards[n];
            const data = player.cards[n];
            if (data == null) {
                card.node.active = false;
                continue;
            }
            card.node.active = true;
            const type = Number(data[0]);
            const num = Number(data[1]);
            card.SetCardValue(type, num, 0);
            const lineNode = card.node.getChildByName("line");
            if (lineNode != null) {
                lineNode.active = false;
                const closed = player.state === "弃牌" || player.state === "关牌" || player.state === "休牌" || player.cards.length < 4;
                if (!closed) {
                    for (const one of initialFirstTwo) {
                        if (Number(one[0]) === type && Number(one[1]) === num) {
                            lineNode.active = true;
                            lineNode.color = cc.color(248, 214, 72, 255);
                            break;
                        }
                    }
                    if (lastCard != null && Number(lastCard[0]) === type && Number(lastCard[1]) === num) {
                        lineNode.active = true;
                        lineNode.color = cc.color(255, 78, 86, 255);
                    }
                }
            }
        }

        // 弃牌：其他玩家的牌背朝上；本人牌保持正面，与牌局回顾一致。
        const account = GameDataManager.getAccount();
        const selfId = account == null || account.guuid == null ? "" : String(account.guuid);
        const closed = player.state === "弃牌" || player.state === "休牌" || player.state === "关牌";
        if (closed && player.id !== selfId) {
            if (handCards.length > 0) handCards[0].ShowFace(1);
            if (handCards.length > 1) handCards[1].ShowFace(1);
        }
        if (player.state === "弃牌" && player.revealFlags.length >= 2) {
            if (player.revealFlags.charAt(0) === "1" && handCards.length > 0) handCards[0].ShowFace(0);
            if (player.revealFlags.charAt(1) === "1" && handCards.length > 1) handCards[1].ShowFace(0);
        }
    }

    private SetSelected(index: number, selected: boolean): void {
        const player = this.players[index];
        if (player == null || player.row == null) return;
        player.selected = selected;
        const normal = player.row.getChildByName("底");
        const active = player.row.getChildByName("选中底");
        if (normal != null) normal.active = !selected;
        if (active != null) active.active = selected;
        const check = player.row.getChildByName("勾选框");
        if (check != null) {
            const off = check.getChildByName("未选");
            const on = check.getChildByName("选中");
            if (off != null) off.active = !selected;
            if (on != null) on.active = selected;
        }
        this.UpdateSelectedLabel();
    }

    private UpdateSelectedLabel(): void {
        let count = 0;
        for (const player of this.players) {
            if (player.selected) count++;
        }
        this.SetLabel("面板/已选", "已选 " + count + " / " + this.players.length);
    }

    private OnTextChanged(arg: any): void {
        let text = "";
        if (typeof arg === "string") text = arg;
        else if (arg != null && arg.string != null) text = String(arg.string);
        else if (this.editBox != null) text = String(this.editBox.string == null ? "" : this.editBox.string);
        const chars = Array.from(text);
        if (chars.length > 200 && this.editBox != null) {
            this.editBox.string = chars.slice(0, 200).join("");
            text = this.editBox.string;
        }
        this.SetLabel("面板/字数", Array.from(text).length + " / 200");
    }

    private GetDescription(): string {
        if (this.editBox == null) return "";
        return String(this.editBox.string == null ? "" : this.editBox.string).trim();
    }

    private ClearSubmitTimer(): void {
        if (this.submitTimer != null) {
            clearTimeout(this.submitTimer);
            this.submitTimer = null;
        }
    }

    private SetSubmitting(busy: boolean): void {
        this.submitting = busy;
        if (!busy) this.ClearSubmitTimer();
        if (this.submitButton != null) {
            this.submitButton.interactable = !busy;
            this.submitButton.node.opacity = busy ? 150 : 255;
        }
    }

    private ShowTip(message: string): void {
        UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, message);
    }

    private CloseSelf(): void {
        UIManager.getInstance().closePanelByName(this.node.name);
    }

    public onButtonClick(button: cc.Button): void {
        const name = button == null || button.node == null ? "" : button.node.name;
        if (name === "关闭" || name === "取消") {
            this.CloseSelf();
            return;
        }
        if (name === "提交举报") {
            this.Submit();
        }
    }

    private Submit(): void {
        if (this.submitting) return;
        const selected: ReportPlayerView[] = [];
        for (const player of this.players) {
            if (player.selected && player.id !== "") selected.push(player);
        }
        if (selected.length === 0) {
            this.ShowTip("请选择要举报的玩家");
            return;
        }
        const description = this.GetDescription();
        if (description === "") {
            this.ShowTip("请输入举报描述");
            return;
        }
        if (Array.from(description).length > 200) {
            this.ShowTip("举报描述不能超过 200 字");
            return;
        }
        const account = GameDataManager.getAccount();
        const reporterId = account == null || account.guuid == null ? "" : String(account.guuid).trim();
        if (reporterId === "") {
            this.ShowTip("登录信息异常，请重新登录后重试");
            return;
        }
        // 钻石是否足够、扣多少均以后台「钻石消费价格」实时配置为准，不在客户端用旧缓存拦截。
        const roomId = this.options != null && this.options.roomId != null && String(this.options.roomId).trim() !== ""
            ? String(this.options.roomId).trim()
            : (account == null || account.roomID == null ? "" : String(account.roomID).trim());
        if (roomId === "") {
            this.ShowTip("房间信息异常，请关闭牌局回顾后重试");
            return;
        }
        const round = this.options != null && Number(this.options.round) > 0
            ? Math.floor(Number(this.options.round))
            : 1;
        const payload = {
            reporterId: reporterId,
            roomId: roomId,
            round: round,
            reportedPlayerIds: selected.map((player) => player.id),
            description: description,
        };
        this.SetSubmitting(true);
        this.ClearSubmitTimer();
        this.submitTimer = setTimeout(() => {
            this.submitTimer = null;
            if (!this.submitting) return;
            this.SetSubmitting(false);
            this.ShowTip("举报提交超时，请稍后重试");
        }, 15000);
        const request = new XMLHttpRequest();
        let finished = false;
        const finish = (success: boolean, message: string, stoneAfter?: number) => {
            if (finished) return;
            finished = true;
            if (!cc.isValid(this.node)) return;
            this.SetSubmitting(false);
            if (success) {
                if (stoneAfter != null && !isNaN(stoneAfter) && account != null) {
                    account.stone = stoneAfter;
                }
                this.CloseSelf();
                this.ShowTip(message === "" ? "举报成功！" : message);
                return;
            }
            this.ShowTip(message === "" ? "举报提交失败，请稍后重试" : message);
        };
        request.onreadystatechange = () => {
            if (request.readyState !== 4) return;
            let parsed: any = null;
            try { parsed = JSON.parse(request.responseText); } catch (e) { parsed = null; }
            if (request.status >= 200 && request.status < 300 && parsed != null && parsed.ok === true) {
                const data = parsed.data || {};
                const message = data.message == null ? "" : String(data.message);
                const stoneAfter = data.stone == null || data.stone === "" ? undefined : Number(data.stone);
                finish(true, message, stoneAfter);
                return;
            }
            let message = "举报提交失败，请稍后重试";
            if (parsed != null && parsed.error != null && parsed.error.message != null && String(parsed.error.message).trim() !== "") {
                message = String(parsed.error.message).trim();
            } else if (request.status === 0) {
                message = "网络异常，请检查网络后重试";
            }
            finish(false, message);
        };
        request.onerror = () => { finish(false, "网络异常，请检查网络后重试"); };
        request.ontimeout = () => { finish(false, "举报提交超时，请稍后重试"); };
        try {
            request.open("POST", "http://" + HHHH + "/xuanmanager/api/game/report-requests", true);
            request.setRequestHeader("Content-Type", "application/json");
            request.timeout = 15000;
            request.send(JSON.stringify(payload));
        } catch (e) {
            finish(false, "举报请求发送失败，请检查网络后重试");
        }
    }
}
