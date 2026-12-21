import UIPanelViewBase from "../common/UIPanelViewBase";
import Tool from "../common/Tool";
import GameDataManager from "../GameDataManager";
import UIManager from "../common/UIManager";
import {ShowPanelMode, ClosePanelMode} from "../common/GameDef";

const KBEngine = require("kbengine");
const {ccclass} = cc._decorator;

/** 上分/下分共用的命令名；下分用负数金额表达。 */
const SUBMIT_HEADER = "添加_俱乐部_成员_积分";

/**
 * 玩家间赠送专用命令：从**自己账户的积分**里扣、给对方加，不动任何人的额度。
 * 「添加_俱乐部_成员_积分」是代理按额度上下分的口径，用它做赠送不会扣自己，不能混用。
 */
const GIFT_HEADER = "赠送_俱乐部_积分";

/** 私聊页的俱乐部上下分/赠送弹窗。金额单位沿用俱乐部积分接口的整数单位（元）。 */
@ccclass
export default class panelClubGoldPad extends UIPanelViewBase {
    private clubId:string = "";
    private userId:string = "";
    private userName:string = "";
    private amount:cc.EditBox = null;
    private password:cc.EditBox = null;
    /** 已发请求的金额，成功回包时用来拼系统消息。 */
    private submitAmount:number = 0;
    private pending:boolean = false;
    private requestContext:string = "";
    private action:"up"|"down"|"give"|"" = "";
    /** updown：上下分；give：赠送积分（代理没有可用额度时从自己积分里送）。 */
    private mode:"updown"|"give" = "updown";
    /**
     * 入口来源：chat = 私聊页（成功后往会话里插系统通报条）；
     * settings = 俱乐部成员设置的玩家资料弹窗（成功后弹提示框，不往聊天里塞消息）。
     */
    private entry:"chat"|"settings" = "chat";
    /** V16/V17 两套形态需要互换的贴图（打开时从 prefab 当前值缓存，避免丢失 updown 原图）。 */
    private frames:{
        upPanel:cc.SpriteFrame, givePanel:cc.SpriteFrame,
        upClose:cc.SpriteFrame, giveClose:cc.SpriteFrame,
        upInput:cc.SpriteFrame, giveInput:cc.SpriteFrame,
        upDivider:cc.SpriteFrame, giveDivider:cc.SpriteFrame
    } = null;

    onLoad():void {
        super.onLoad();
        this.amount = this.EditBox("金额");
        this.password = this.EditBox("密码");
        KBEngine.Event.register("onHallCommand",this,"onHallCommand");
    }

    start():void {
        let data:any = null;
        try { data = JSON.parse(this.strUserData || "{}"); }
        catch(error) { data = null; }
        this.clubId = String(data && data.clubId || "").trim();
        this.userId = String(data && data.userId || "").trim();
        this.userName = String(data && data.userName || this.userId).trim();
        if(this.amount != null) {
            this.amount.string = "";
            this.amount.inputMode = cc.EditBox.InputMode.NUMERIC;
        }
        if(this.password != null) {
            this.password.string = "";
            this.password.inputMode = cc.EditBox.InputMode.NUMERIC;
        }
        const target = Tool.GetChild(this.node,"bk/目标");
        if(target != null) {
            const label = target.getComponent(cc.Label);
            if(label != null) label.string = this.userName;
        }
        this.mode = data && data.mode === "give" ? "give" : "updown";
        this.entry = data && data.entry === "settings" ? "settings" : "chat";
        this.CaptureFrames();
        this.ApplyMode();
    }

    private CaptureFrames():void {
        const spriteFrame = (path:string):cc.SpriteFrame => {
            const node = Tool.GetChild(this.node,path);
            const sprite = node == null ? null : node.getComponent(cc.Sprite);
            return sprite == null ? null : sprite.spriteFrame;
        };
        this.frames = {
            upPanel:spriteFrame("bk"),
            givePanel:spriteFrame("bk/底板-赠送"),
            upClose:spriteFrame("bk/关闭"),
            giveClose:spriteFrame("bk/模板-关闭赠送"),
            upInput:spriteFrame("bk/金额/BACKGROUND_SPRITE"),
            giveInput:spriteFrame("bk/模板-输入框赠送"),
            upDivider:spriteFrame("bk/饰线-中"),
            giveDivider:spriteFrame("bk/模板-饰线赠送")
        };
    }

    /**
     * 两套形态：
     * updown（V16 玩家上下分）：操作玩家 + 快捷金额 + 上分/下分；
     * give（V17 赠送金币）：赠送对象（头像/昵称/ID）+ 赠送金额 + 交易密码 + 确定赠送。
     * 共用同一 prefab，这里按模式切换底板、贴图、节点显隐/位置/文案。
     */
    private ApplyMode():void {
        const give = this.mode === "give";
        const bk = Tool.GetChild(this.node,"bk");
        const normalTitle = Tool.GetChild(this.node,"bk/标题");
        const giveTitle = Tool.GetChild(this.node,"bk/标题-赠送");
        const up = Tool.GetChild(this.node,"bk/上分");
        const down = Tool.GetChild(this.node,"bk/下分");
        const confirm = Tool.GetChild(this.node,"bk/确认赠送");
        const hint = Tool.GetChild(this.node,"bk/提示");
        if(normalTitle != null) normalTitle.active = !give;
        if(giveTitle != null) giveTitle.active = give;
        if(up != null) up.active = !give;
        if(down != null) down.active = !give;
        if(confirm != null) confirm.active = give;
        if(hint != null) hint.active = !give;
        const giveOnly = ["头像","目标ID标题","目标ID","赠送对象"];
        for(const name of giveOnly) {
            const node = Tool.GetChild(this.node,"bk/" + name);
            if(node != null) node.active = give;
        }
        if(bk != null) {
            for(const child of bk.children) {
                if(child.name.indexOf("金额_") === 0) child.active = !give;
            }
            const panelSprite = bk.getComponent(cc.Sprite);
            if(panelSprite != null && this.frames != null) {
                const frame = give ? this.frames.givePanel : this.frames.upPanel;
                if(frame != null) panelSprite.spriteFrame = frame;
            }
            bk.width = 750;
            bk.height = 866;
            bk.setPosition(0,give ? 0 : 45);
        }
        // 关闭按钮：V17 直径 62（72×72），V16 直径 54（64×64）
        const close = Tool.GetChild(this.node,"bk/关闭");
        if(close != null) {
            const sprite = close.getComponent(cc.Sprite);
            if(sprite != null && this.frames != null) {
                const frame = give ? this.frames.giveClose : this.frames.upClose;
                if(frame != null) sprite.spriteFrame = frame;
            }
            this.SetSize(close,give ? 72 : 64,give ? 72 : 64);
            close.setPosition(give ? 311 : 308.5,give ? 323 : 375);
        }
        // 赠送对象/操作玩家 标题
        const targetTitle = Tool.GetChild(this.node,"bk/目标标题");
        if(targetTitle != null) {
            targetTitle.active = !give;
            targetTitle.setPosition(-293,285);
            this.SetSize(targetTitle,220,26);
            this.SetLabel(targetTitle,"操作玩家",20,26,[224,219,214]);
        }
        const giveTargetTitle = Tool.GetChild(this.node,"bk/赠送对象");
        if(giveTargetTitle != null) giveTargetTitle.active = give;
        // 目标昵称
        const target = Tool.GetChild(this.node,"bk/目标");
        if(target != null) {
            target.setPosition(give ? -85 : -293,give ? 139.5 : 238.5);
            this.SetSize(target,300,give ? 44 : 42);
            const label = target.getComponent(cc.Label);
            if(label != null) {
                label.fontSize = give ? 36 : 34;
                label.lineHeight = give ? 44 : 42;
            }
            this.SetColor(target,give ? [250,247,242] : [248,244,238]);
        }
        // 赠送对象 ID 行
        const idTitle = Tool.GetChild(this.node,"bk/目标ID标题");
        if(idTitle != null) this.SetLabel(idTitle,"ID：",27,31,[252,208,112]);
        const idValue = Tool.GetChild(this.node,"bk/目标ID");
        if(idValue != null) this.SetLabel(idValue,this.userId,27,31,[176,168,160]);
        // 分隔线：V17 在头像下方（y=36），V16 在操作玩家下方（y=202）
        const divider = Tool.GetChild(this.node,"bk/饰线-中");
        if(divider != null) {
            divider.setPosition(give ? 1 : 3,give ? 35 : 202);
            this.SetSize(divider,632,3);
            const dividerSprite = divider.getComponent(cc.Sprite);
            if(dividerSprite != null && this.frames != null) {
                const frame = give ? this.frames.giveDivider : this.frames.upDivider;
                if(frame != null) dividerSprite.spriteFrame = frame;
            }
        }
        // 金额标题 / 赠送金额
        const amountTitle = Tool.GetChild(this.node,"bk/金额标题");
        if(amountTitle != null) amountTitle.setPosition(give ? -308 : -312,give ? -49.5 : 149.5);
        const amountText = Tool.GetChild(this.node,"bk/金额标题/文字");
        if(amountText != null) {
            amountText.setPosition(give ? 23 : 19.5,give ? -2.5 : -1);
            this.SetLabel(amountText,give ? "赠送金额" : "数额",29,give ? 35 : 35,[244,238,230]);
        }
        // 密码标题
        const pwdTitle = Tool.GetChild(this.node,"bk/密码标题");
        if(pwdTitle != null) pwdTitle.setPosition(give ? -308 : -312,give ? -145.5 : 70);
        const pwdText = Tool.GetChild(this.node,"bk/密码标题/文字");
        if(pwdText != null) {
            pwdText.setPosition(give ? 23 : 19.5,give ? -2 : -0.5);
            this.SetLabel(pwdText,"交易密码",29,35,[244,238,230]);
        }
        // 金额输入框
        const amountNode = Tool.GetChild(this.node,"bk/金额");
        if(amountNode != null) {
            amountNode.setPosition(give ? 89 : 91.5,give ? -51.5 : 148);
            this.SetSize(amountNode,give ? 452 : 453,give ? 68 : 62);
            this.StyleInput(amountNode,give,give ? "请输入整数" : "请输入金币数量",
                give ? [250,245,238] : [248,242,232],give ? [192,186,180] : [214,208,202]);
        }
        // 交易密码输入框
        const pwdNode = Tool.GetChild(this.node,"bk/密码");
        if(pwdNode != null) {
            pwdNode.setPosition(give ? 89 : 91.5,give ? -142.5 : 68);
            this.SetSize(pwdNode,give ? 452 : 453,give ? 68 : 62);
            this.StyleInput(pwdNode,give,"请输入交易密码",give ? [250,245,238] : [248,242,232],give ? [192,186,180] : [214,208,202]);
            const eye = Tool.GetChild(this.node,"bk/密码/眼睛");
            if(eye != null) {
                this.SetSize(eye,give ? 52 : 48,give ? 36 : 32);
                eye.setPosition(give ? 192 : 200.5,0);
            }
        }
    }

    /** 同一节点只挂一个渲染组件：Label 用节点 _color 决定字形颜色，这里同步写节点色与组件色。 */
    private SetColor(node:cc.Node,rgb:number[]):void {
        if(node == null) return;
        node.color = new cc.Color(rgb[0],rgb[1],rgb[2]);
        const label = node.getComponent(cc.Label);
        if(label != null) label.node.color = new cc.Color(rgb[0],rgb[1],rgb[2]);
    }

    private SetSize(node:cc.Node,width:number,height:number):void {
        if(node == null) return;
        node.width = width;
        node.height = height;
    }

    private SetLabel(node:cc.Node,text:string,fontSize:number,lineHeight:number,rgb:number[]):void {
        if(node == null) return;
        const label = node.getComponent(cc.Label);
        if(label != null) {
            label.string = text;
            label.fontSize = fontSize;
            label.lineHeight = lineHeight;
        }
        this.SetColor(node,rgb);
    }

    /** 输入框随形态换九宫格底图、尺寸、字号、占位文案与眼睛位置。 */
    private StyleInput(node:cc.Node,give:boolean,placeholder:string,textColor:number[],placeholderColor:number[]):void {
        const bg = Tool.GetChild(node,"BACKGROUND_SPRITE");
        if(bg != null) {
            this.SetSize(bg,node.width,node.height);
            const sprite = bg.getComponent(cc.Sprite);
            if(sprite != null && this.frames != null) {
                const frame = give ? this.frames.giveInput : this.frames.upInput;
                if(frame != null) sprite.spriteFrame = frame;
            }
        }
        const fontSize = 28;
        const textLabel = Tool.GetChild(node,"TEXT_LABEL");
        if(textLabel != null) {
            this.SetLabel(textLabel,this.EditTextOf(textLabel),fontSize,36,textColor);
            this.SetInputInset(textLabel,give ? 29 : 22);
        }
        const placeholderLabel = Tool.GetChild(node,"PLACEHOLDER_LABEL");
        if(placeholderLabel != null) {
            this.SetLabel(placeholderLabel,placeholder,fontSize,36,placeholderColor);
            this.SetInputInset(placeholderLabel,give ? 29 : 22);
        }
        const editBox = node.getComponent(cc.EditBox);
        if(editBox != null) {
            editBox.fontSize = fontSize;
            editBox.placeholderFontSize = fontSize;
            editBox.placeholderFontColor = new cc.Color(placeholderColor[0],placeholderColor[1],placeholderColor[2]);
        }
    }

    private SetInputInset(node:cc.Node,inset:number):void {
        const widget = node == null ? null : node.getComponent(cc.Widget);
        if(widget == null) return;
        widget.left = inset;
        widget.right = inset;
    }

    private EditTextOf(node:cc.Node):string {
        const label = node == null ? null : node.getComponent(cc.Label);
        return label == null ? "" : label.string;
    }

    onDestroy():void {
        super.onDestroy();
    }

    public onButtonClick(button:cc.Button):void {
        const name = button == null || button.node == null ? "" : button.node.name;
        if(name === "关闭") {
            this.Close();
            return;
        }
        if(name.indexOf("金额_") === 0) {
            const value = name.substr("金额_".length);
            if(this.amount != null) this.amount.string = value;
            return;
        }
        if(name === "确认赠送") {
            this.Submit("give");
            return;
        }
        if(name === "上分") {
            this.Submit("up");
            return;
        }
        if(name === "下分") {
            this.Submit("down");
            return;
        }
        super.onButtonClick(button);
    }

    private Submit(action:"up"|"down"|"give"):void {
        if(this.pending)
            return;
        if(this.clubId === "" || this.userId === "") {
            this.Show("当前聊天对象信息已失效，请重新打开聊天");
            return;
        }
        const amountText = String(this.amount == null ? "" : this.amount.string || "").trim();
        if(!/^[1-9][0-9]*$/.test(amountText)) {
            this.Show("请输入大于 0 的整数金额");
            return;
        }
        const amount = Number(amountText);
        if(!Number.isSafeInteger(amount) || amount <= 0) {
            this.Show("金额超出可操作范围");
            return;
        }
        const pwd = String(this.password == null ? "" : this.password.string || "").trim();
        if(pwd === "") {
            this.Show("请输入交易密码");
            return;
        }
        const account:any = GameDataManager.getAccount();
        if(account == null || typeof account.reqHallCommand !== "function") {
            this.Show("游戏连接尚未就绪，请稍后再试");
            return;
        }
        this.ConfirmThenSubmit(action,amount,pwd);
    }

    /** 上分/下分是资金操作，先让用户确认目标、方向和金额，再发请求。 */
    private ConfirmThenSubmit(action:"up"|"down"|"give",amount:number,pwd:string):void {
        const verb = action === "up" ? "上分" : (action === "down" ? "下分" : "赠送");
        const target = this.userName !== "" ? this.userName : this.userId;
        const message = action === "give"
            ? "确认赠送给「" + target + "」" + amount + " 积分？这会从你自己的积分里扣"
            : "确认给「" + target + "」" + verb + " " + amount + " 积分？";
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Top,message,[(confirmed:boolean)=>{
            if(confirmed !== true)
                return;
            if(!cc.isValid(this.node) || this.pending)
                return;
            this.DoSubmit(action,amount,pwd);
        }]);
    }

    private DoSubmit(action:"up"|"down"|"give",amount:number,pwd:string):void {
        const account:any = GameDataManager.getAccount();
        if(account == null || typeof account.reqHallCommand !== "function") {
            this.Show("游戏连接尚未就绪，请稍后再试");
            return;
        }
        this.pending = true;
        this.action = action;
        this.submitAmount = amount;
        this.requestContext = "chatgold:" + action + ":" + this.clubId + ":" + this.userId + ":" + Date.now();
        // 上下分走「添加_俱乐部_成员_积分」（代理按额度发筹码），下分把金额取负；
        // 赠送必须走「赠送_俱乐部_积分」：它扣的是自己账户里的积分，不会给别人白送筹码。
        // 「修改_俱乐部_成员_积分」在服务端有问题，不要再用。
        const request:any = {
            header:action === "give" ? GIFT_HEADER : SUBMIT_HEADER,
            club_id:this.clubId,
            user_id:this.userId,
            user_pwd:pwd,
            user_add_gold:action === "down" ? -amount : amount,
            context:this.requestContext
        };
        try {
            account.reqHallCommand(JSON.stringify(request),"P@" + this.requestContext);
        }
        catch(error) {
            this.pending = false;
            this.action = "";
            this.Show("请求发送失败，请稍后重试");
        }
    }

    public onHallCommand(nCode:number,param:string):void {
        if(!this.pending || this.requestContext === "" || param == null)
            return;
        const text = String(param);
        // 俱乐部成员列表那边也在等「添加_俱乐部_成员_积分」的回包（context 为 club:gold:...）：
        // 先排除别人的上下文，否则可能把别人的成功回包当成自己的。
        if(text.indexOf(this.requestContext) < 0 && text.indexOf("club:gold:") >= 0)
            return;
        // 旧服回包不带 context，只能靠命令名兜底，仍由 pending 防止重复处理。
        // 赠送和上下分是两条不同命令，兜底也必须按当前动作区分，不能串。
        const expectedHeader = this.action === "give" ? GIFT_HEADER : SUBMIT_HEADER;
        if(text.indexOf(this.requestContext) < 0 && text.indexOf(expectedHeader) < 0)
            return;
        this.pending = false;
        const action = this.action;
        this.action = "";
        if(nCode === 0x200 || nCode === 0x500) {
            const amount = this.submitAmount;
            const balance = this.BalanceFrom(param);
            // 带上被操作人，大厅据此刷新成员列表行与玩家设置卡里的积分。
            KBEngine.Event.fire("ClubGoldGiftChanged",this.clubId,this.userId);
            if(this.entry === "settings") {
                // 成员设置入口没有聊天上下文，用提示框给结果，也不再往会话里插系统通报。
                this.Close();
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    action === "down" ? "下分成功！积分已更新" :
                    action === "give" ? "赠送成功！积分已更新" : "上分成功！积分已更新");
                return;
            }
            // 私聊入口的成功反馈交给聊天页的系统消息条，不再单独弹提示框打断输入。
            KBEngine.Event.fire("ClubGoldNotice",{
                clubId:this.clubId,
                userId:this.userId,
                userName:this.userName,
                action:action,
                amount:amount,
                balance:balance
            });
            this.Close();
            return;
        }
        const error = this.ErrorFrom(param);
        if(error.indexOf("请先设置交易密码") >= 0) {
            this.Close();
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Top,error,[(confirmed:boolean)=>{
                if(confirmed) KBEngine.Event.fire("OpenInitTransactionPassword");
            }]);
            return;
        }
        this.Show(error);
    }

    /** 成功回包里如果带了变更后的积分，用它写系统消息；没有就返回 NaN，由聊天页省略那段。 */
    private BalanceFrom(param:string):number {
        const keys = ["club_gold","user_gold","after_gold","left_gold","gold","score","balance"];
        try {
            const data:any = JSON.parse(param);
            for(const src of [data && data.result,data]) {
                if(src == null || typeof src !== "object")
                    continue;
                for(const key of keys) {
                    if(!(key in src))
                        continue;
                    const value = Number(src[key]);
                    if(isFinite(value) && value >= 0)
                        return value;
                }
            }
        }
        catch(error) {
            // 回包不是 JSON 时直接降级
        }
        return NaN;
    }

    private ErrorFrom(param:string):string {
        try {
            const data:any = JSON.parse(param);
            const result:any = data && data.result;
            return String((result && result.error) || data.error || "操作失败，请稍后重试");
        }
        catch(error) {
            return "操作失败，请稍后重试";
        }
    }

    private EditBox(name:string):cc.EditBox {
        const node = Tool.GetChild(this.node,"bk/" + name);
        return node == null ? null : node.getComponent(cc.EditBox);
    }

    private Close():void {
        this.pending = false;
        this.requestContext = "";
        this.action = "";
        UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Top);
    }

    private Show(text:string):void {
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Top,text);
    }
}
