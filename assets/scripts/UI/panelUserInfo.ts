import UIPanelViewBase from "../common/UIPanelViewBase";
import DrhPlayerLogic from "../logic/DrhPlayerLogic";
import UIManager from "../common/UIManager";
import { ClosePanelMode, ShowPanelMode } from "../common/GameDef";
import Tool from "../common/Tool";
import ImageManager from "../logic/ImageManager";
import GameDataManager from "../GameDataManager";
import Debug from "../common/Debug";
import WebLoadingManager from "../common/WebLoadingManager";
import MobileManager from "../mobile/MobileManager";
import ConfigManager from "../logic/ConfigManager";
import { normalizeRoomClubId, resolveMyRoomClubId } from "../logic/RoomClubContext";

var KBEngine = require("kbengine");
const {ccclass, property} = cc._decorator;

type StyleCode = "calm" | "cold" | "enterprising" | "hotblooded" | "unknown";

interface PersonalityDef {
    code:StyleCode;
    key:string;
    label:string;
    title:string;
    r:number;
    g:number;
    b:number;
}

interface StyleChartData {
    code:StyleCode;
    name:string;
    /** 五维动作占比：丢、休、敲、大、跟；优先由服务端 action_stats 各段/总动作数得到。 */
    foldRate:number;
    restRate:number;
    knockRate:number;
    bigRate:number;
    callRate:number;
}

/** 玩家信息备注：存服务端既有哈希表，key 按「自己ID_玩家备注_目标ID」隔离，只由自己的客户端读取。 */
const PERSONAL_REMARK_MAX:number = 30;
const PERSONAL_REMARK_TAG:string = "_玩家备注_";

/** 性格定稿色板与显示名；数据由服务端 `查询_玩家_性格` 返回，图表按返回比率动态绘制。 */
const PERSONALITIES:PersonalityDef[] = [
    {code:"calm", key:"冷静", label:"冷静", title:"冷静玩家", r:86, g:170, b:255},
    {code:"cold", key:"冷酷", label:"冷酷", title:"冷酷玩家", r:196, g:108, b:255},
    {code:"enterprising", key:"进取", label:"进取", title:"进取玩家", r:255, g:160, b:64},
    {code:"hotblooded", key:"热血", label:"热血", title:"热血玩家", r:255, g:82, b:90},
];

const UNKNOWN_PERSONALITY:PersonalityDef = {
    code:"unknown", key:"", label:"", title:"未评估玩家", r:150, g:160, b:175
};

const STYLE_NAMES:{[code:string]:string} = {
    calm:"冷静",
    cold:"冷酷",
    enterprising:"进取",
    hotblooded:"热血",
    unknown:"未评估"
};

/** 点击性格标题旁「!」时的两条说明；key 与服务端 style 一致，标题按当前性格显示。 */
const STYLE_INTRO_BODIES:{[code:string]:string} = {
    calm:"① 牌型较好时，倾向于跟牌或适当发招。\n② 牌型一般时，倾向于观察局势或选择丢牌。",
    cold:"① 牌型占优时，才会主动发招或跟牌。\n② 牌型较弱时，倾向于果断丢牌，较少冒险。",
    enterprising:"① 牌型较好时，倾向于主动发招、大牌或敲牌。\n② 牌型一般时，也会根据场上局势选择跟牌或发招。",
    hotblooded:"① 风格较为激进，倾向于频繁发招、大牌或敲牌。\n② 即使牌型优势不明显，也有较大概率选择跟牌，较少主动丢牌。"
};

function BuildEmptyStyleData(code:StyleCode = "unknown", name:string = ""):StyleChartData
{
    return {
        code,
        name:name !== "" ? name : STYLE_NAMES[code],
        foldRate:0,
        restRate:0,
        knockRate:0,
        bigRate:0,
        callRate:0
    };
}

@ccclass
export default class panelUserInfo extends UIPanelViewBase {

    private player:DrhPlayerLogic = null;
    private bIsVip:boolean = false;
    /** 输赢统计默认遮住，玩家确认扣钻后才显示本次面板内的统计数据。 */
    private statsUnlocked:boolean = false;
    /** 仅自己可见的玩家备注，存服务端哈希表 usr_hash_info。 */
    private personalRemark:string = "";
    private personalRemarkKey:string = "";
    /** 本次「查询_玩家_性格」的请求关联信息，回包按 context + guuid 校验。 */
    private styleRequestContext:string = "";
    private styleRequestUserId:string = "";
    /** 当前展示的性格，点击「!」时按它取对应说明。 */
    private currentStyleDef:PersonalityDef = UNKNOWN_PERSONALITY;

    /** 牌局里的俱乐部以玩家自己的结算俱乐部为准；联盟共享房不能读房间归属的 club_id。 */
    private CurrentRoomClubId():string
    {
        const account:any = GameDataManager.getAccount();
        const reqClubId = this.player && this.player.info ? this.player.info.req_club_id : "";
        return resolveMyRoomClubId(account,reqClubId);
    }

    /** 资料卡/赠送按目标玩家在本房间的入口俱乐部优先，取不到再回退自己的结算俱乐部。 */
    private TargetClubId():string
    {
        const target = this.player && this.player.info ? normalizeRoomClubId(this.player.info.req_club_id) : "";
        const account:any = GameDataManager.getAccount();
        const isSelf = !!(this.player && this.player.info && account && this.player.info.strUserID == account.guuid);
        if(isSelf)
            return resolveMyRoomClubId(account,target);
        return target || this.CurrentRoomClubId();
    }

    onLoad () {
        super.onLoad();
        KBEngine.Event.register("onHallCommand", this, "onHallCommand");
        KBEngine.Event.register("UserHashInfo", this, "OnUserHashInfo");

        let msk = Tool.GetChild(this.node,"msk");
        if(msk != null)
        {
            msk.on(cc.Node.EventType.TOUCH_START,()=>{
                UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
            },this);
        }
        let tipCatcher = Tool.GetChild(this.node,"面板/点击空白关闭性格提示");
        if(tipCatcher != null)
        {
            tipCatcher.on(cc.Node.EventType.TOUCH_START,()=>{
                this.CloseStyleDescription();
            },this);
        }
        let tipBg = Tool.GetChild(this.node,"面板/性格介绍悬浮提示/底板");
        if(tipBg != null)
        {
            // 点在悬浮提示框自身上时不触发空白关闭。
            tipBg.on(cc.Node.EventType.TOUCH_START,()=>{},this);
        }
    }

    start () {
        if(this.arrayEx.length <= 0 || !this.arrayEx[0])
        {
            UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
            return;
        }
        this.player = this.arrayEx[0];

        this.personalRemarkKey = this.BuildPersonalRemarkKey();
        this.RefreshPersonalRemarkName();
        if(this.personalRemarkKey !== "")
            ConfigManager.getInstance().GetOneHashKey(this.personalRemarkKey,this.BuildRemarkContext());
        let idLabel = Tool.GetChild(this.node,"面板/id");
        if(idLabel != null)
            idLabel.getComponent(cc.Label).string = "ID: " + this.player.info.strUserID;

        let img = Tool.GetChild(this.node,"面板/头像/mask/img");
        if(img != null)
        {
            let sprite = img.getComponent(cc.Sprite);
            if (!ImageManager.getInstance().GetImageByName(this.player.info.strUserID, this.player.info.strPhoto, sprite))
            {
                ImageManager.getInstance().AddWaitFreshImage2Catch(this.player.info.strUserID, sprite);
            }
        }

        // 资产胶囊：钻石与金币取目标玩家数据。
        let diamondLabel = Tool.GetChild(this.node,"面板/钻石数");
        if(diamondLabel != null)
        {
            let nDiamond = Number(this.player.info.nDiamondNum);
            diamondLabel.getComponent(cc.Label).string = Number.isFinite(nDiamond) ? String(nDiamond) : "0";
        }
        let goldLabel = Tool.GetChild(this.node,"面板/金币数");
        if(goldLabel != null)
        {
            let nGold = Number(this.player.info.nGoldNum);
            goldLabel.getComponent(cc.Label).string = Number.isFinite(nGold) ? String(nGold) : "0";
        }

        this.RequestPlayerStyle();

        this.UpdateInfo();
        this.RefreshViewButton();
        this.GetVipInfo();
    }

    private BuildPersonalRemarkKey():string
    {
        const account:any = GameDataManager.getAccount();
        const selfId = account && account.guuid != null ? String(account.guuid) : "";
        const targetId = this.player && this.player.info && this.player.info.strUserID != null ? String(this.player.info.strUserID) : "";
        if(selfId === "" || targetId === "")
            return "";
        // 沿用服务端哈希表，不新增接口；key 含自己ID，只有自己客户端会查询这个键。
        return selfId + PERSONAL_REMARK_TAG + targetId;
    }

    private BuildRemarkContext():string
    {
        return "玩家备注_" + this.personalRemarkKey;
    }

    private RefreshPersonalRemarkName()
    {
        let nameLabel = Tool.GetChild(this.node,"面板/name");
        if(nameLabel == null || !this.player || !this.player.info)
            return;
        let baseName = String(this.player.info.strUserName == null ? "" : this.player.info.strUserName);
        nameLabel.getComponent(cc.Label).string = this.personalRemark === "" ? baseName : (baseName + "(" + this.personalRemark + ")");
    }

    public OnUserHashInfo(strMsg:string)
    {
        if(!cc.isValid(this.node) || this.personalRemarkKey === "")
            return;
        let data:any = null;
        try { data = JSON.parse(strMsg); } catch(error) { return; }
        if(data == null)
            return;
        let info = data["UserHashInfo"];
        if(info == null)
            return;
        let key = info["key"] == null ? "" : String(info["key"]);
        let context = info["context"] == null ? "" : String(info["context"]);
        if(key !== this.personalRemarkKey && context !== this.BuildRemarkContext())
            return;
        this.personalRemark = info["content"] == null ? "" : String(info["content"]).trim();
        this.RefreshPersonalRemarkName();
    }

    private OpenPersonalRemarkModal()
    {
        let modal = Tool.GetChild(this.node,"玩家备注弹窗");
        if(modal == null)
            return;
        let editNode = Tool.GetChild(modal,"面板/玩家设置输入框");
        let edit = editNode == null ? null : editNode.getComponent(cc.EditBox);
        if(edit == null)
            return;
        modal.active = true;
        edit.inputMode = cc.EditBox.InputMode.SINGLE_LINE;
        edit.maxLength = PERSONAL_REMARK_MAX;
        edit.string = this.personalRemark;
        let title = Tool.GetChild(modal,"面板/玩家设置输入标题");
        if(title != null)
            title.getComponent(cc.Label).string = "修改备注";
        let hint = Tool.GetChild(modal,"面板/玩家设置输入框/提示");
        if(hint != null)
            hint.getComponent(cc.Label).string = "请输入备注（最多 " + PERSONAL_REMARK_MAX + " 字）";
    }

    private ClosePersonalRemarkModal()
    {
        let modal = Tool.GetChild(this.node,"玩家备注弹窗");
        if(modal != null)
            modal.active = false;
    }

    private SavePersonalRemark()
    {
        let modal = Tool.GetChild(this.node,"玩家备注弹窗");
        if(modal == null || this.personalRemarkKey === "")
            return;
        let editNode = Tool.GetChild(modal,"面板/玩家设置输入框");
        let edit = editNode == null ? null : editNode.getComponent(cc.EditBox);
        let remark = edit == null || edit.string == null ? "" : String(edit.string).trim();
        if(Array.from(remark).length > PERSONAL_REMARK_MAX)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"备注最多 " + PERSONAL_REMARK_MAX + " 个字");
            return;
        }
        this.personalRemark = remark;
        this.RefreshPersonalRemarkName();
        this.ClosePersonalRemarkModal();
        const strParam = JSON.stringify({
            header:"设置_哈希_信息",
            key:this.personalRemarkKey,
            content:remark,
            context:"设置哈希_" + this.personalRemarkKey
        });
        GameDataManager.getAccount().reqAccountCommand(strParam,"");
    }

    /** 打开他人资料页时按目标玩家 ID 单次查询服务端性格接口，不轮询、不批量查询。 */
    private RequestPlayerStyle()
    {
        const info:any = this.player && this.player.info ? this.player.info : null;
        const userId = info && info.strUserID != null ? String(info.strUserID).trim() : "";
        this.styleRequestUserId = userId;
        this.styleRequestContext = (userId === "" || userId === "init") ? "" : "player-style:" + userId;
        // 查询回包前先显示中性未评估，避免闪烁旧版默认性格。
        this.ApplyPersonality(UNKNOWN_PERSONALITY, BuildEmptyStyleData());
        if(this.styleRequestContext === "")
            return;
        const strParam = JSON.stringify({
            header:"查询_玩家_性格",
            user_id:userId,
            context:this.styleRequestContext
        });
        const account:any = GameDataManager.getAccount();
        if(account != null && account.reqHallCommand != null)
            account.reqHallCommand(strParam, "P@" + this.styleRequestContext);
    }

    /** 处理 `查询_玩家_性格` 回包；0x200 直接展示服务端 style/style_name，不在客户端重算。 */
    private OnPlayerStyleResponse(nCode:number, param:string)
    {
        if(!cc.isValid(this.node))
            return;
        let data:any = null;
        try { data = JSON.parse(param); } catch(error) { return; }
        if(data == null || typeof data !== "object")
            return;
        const context = data["context"] == null ? "" : String(data["context"]);
        if(context !== "" && context !== this.styleRequestContext)
            return;
        const result:any = data["result"] != null ? data["result"] : data["ret_result"];

        if(Number(nCode) === 0x200 && result != null)
        {
            const guuid = result["guuid"] == null ? "" : String(result["guuid"]);
            if(guuid !== "" && guuid !== this.styleRequestUserId)
                return;
            this.styleRequestContext = "";
            const rawCode = result["style"] == null ? "" : String(result["style"]).trim();
            const rawName = result["style_name"] == null ? "" : String(result["style_name"]).trim();
            let code:StyleCode = (rawCode === "calm" || rawCode === "cold"
                || rawCode === "enterprising" || rawCode === "hotblooded" || rawCode === "unknown")
                ? rawCode as StyleCode : "unknown";
            // 兼容服务端只回中文标签的情况：style 缺失/异常时用 style_name 反查固定 code。
            if(code === "unknown" && rawCode !== "unknown" && rawName !== "")
            {
                const shortName = rawName.replace(/玩家/g,"");
                for(let key in STYLE_NAMES)
                {
                    if(key !== "unknown" && STYLE_NAMES[key] === shortName)
                    {
                        code = key as StyleCode;
                        break;
                    }
                }
            }
            // 标题固定按 style 的映射显示，避免服务端 style_name 偶发不一致时所有玩家都显示同一性格。
            const name = STYLE_NAMES[code] != null ? STYLE_NAMES[code] : "未评估";
            if(rawName !== "" && rawName.replace(/玩家/g,"") !== name)
            {
                console.warn("[性格查询] style=" + rawCode + " style_name=" + rawName
                    + " 不一致，已按 style 显示：" + name + " user_id=" + this.styleRequestUserId + " guuid=" + guuid);
            }
            const readRate = (key:string):number => {
                const n = Number(result[key]);
                return isFinite(n) ? n : 0;
            };
            // 服务端 action_stats 固定六段「丢,休,敲,跟,大,滚」；雷达展示前五维，
            // 有原始统计时按各动作 / 总动作数计算占比，缺失或异常时回退到返回比率。
            const stats = this.ParseStyleActionStats(result["action_stats"]);
            let totalActions = 0;
            for(let i = 0; i < stats.length; i++)
                totalActions += stats[i];
            const hasStats = totalActions > 0;
            const chartData:StyleChartData = {
                code,
                name,
                foldRate:hasStats ? stats[0] / totalActions : readRate("fold_rate"),
                restRate:hasStats ? stats[1] / totalActions : readRate("rest_rate"),
                knockRate:hasStats ? stats[2] / totalActions : readRate("active_rate"),
                callRate:hasStats ? stats[3] / totalActions : readRate("call_rate"),
                bigRate:hasStats ? stats[4] / totalActions : readRate("participation")
            };
            let def = UNKNOWN_PERSONALITY;
            for(let one of PERSONALITIES)
            {
                if(one.code === code)
                {
                    def = one;
                    break;
                }
            }
            this.ApplyPersonality(def, chartData);
            return;
        }

        this.styleRequestContext = "";
        let errorText = "玩家性格查询失败，请稍后重试！";
        if(result != null && result["error"] != null && String(result["error"]) !== "")
            errorText = String(result["error"]);
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,errorText);
        this.ApplyPersonality(UNKNOWN_PERSONALITY, BuildEmptyStyleData());
    }

    /** 解析 action_stats 六段原始累计串「丢,休,敲,跟,大,滚」；异常项按 0 处理。 */
    private ParseStyleActionStats(raw:any):number[]
    {
        let parts:string[] = [];
        if(Array.isArray(raw))
            parts = raw;
        else if(raw != null && String(raw) !== "")
            parts = String(raw).split(",");
        const stats:number[] = [0,0,0,0,0,0];
        for(let i = 0; i < stats.length && i < parts.length; i++)
        {
            const n = Number(String(parts[i]).trim());
            stats[i] = isFinite(n) && n > 0 ? n : 0;
        }
        return stats;
    }

    /** 切换性格：标题/图标/底部四项高亮同步，雷达图按接口返回的比率动态重绘。 */
    private ApplyPersonality(p:PersonalityDef, data:StyleChartData)
    {
        this.CloseStyleDescription();
        this.currentStyleDef = p;
        for(let def of PERSONALITIES)
        {
            let icon = Tool.GetChild(this.node,"面板/性格图标_" + def.label);
            if(icon != null)
                icon.active = def.code === p.code;
            // 4 张静态雷达图全部隐藏，统一由「雷达图动态」按接口结果实时绘制。
            let radar = Tool.GetChild(this.node,"面板/雷达图_" + def.label);
            if(radar != null)
                radar.active = false;

            let item = Tool.GetChild(this.node,"面板/性格_" + def.label);
            if(item != null)
            {
                const active = def.code === p.code;
                let dot = item.getChildByName("点");
                if(dot != null)
                {
                    dot.opacity = active ? 255 : 150;
                    dot.scale = active ? 1.1 : 0.92;
                }
                let txt = item.getChildByName("文");
                if(txt != null)
                {
                    let label = txt.getComponent(cc.Label);
                    if(label != null)
                    {
                        if(active)
                            txt.color = new cc.Color(p.r,p.g,p.b);
                        else
                            txt.color = new cc.Color(178,178,188);
                    }
                }
            }
        }
        let titleNode = Tool.GetChild(this.node,"面板/性格名");
        if(titleNode != null)
        {
            let label = titleNode.getComponent(cc.Label);
            if(label != null)
            {
                const styleName = data.name !== "" ? data.name : p.title.replace("玩家","");
                label.string = styleName.indexOf("玩家") >= 0 ? styleName : styleName + "玩家";
                titleNode.color = new cc.Color(p.r,p.g,p.b);
            }
        }
        this.DrawStyleChart(data, p);
    }

    private SetChartLabel(chart:cc.Node, name:string, r:number, g:number, b:number)
    {
        let labelNode = chart.getChildByName(name);
        if(labelNode == null)
            return;
        labelNode.color = new cc.Color(r,g,b,255);
        let label = labelNode.getComponent(cc.Label);
        if(label != null)
            label.string = name;
    }

    /** 动态五维雷达图：大、敲、跟、丢、休按服务端动作占比绘制；未知样本绘制中性灰图。 */
    private DrawStyleChart(data:StyleChartData, p:PersonalityDef)
    {
        let chart = Tool.GetChild(this.node,"面板/雷达图动态");
        if(chart == null)
            return;
        let g = chart.getComponent(cc.Graphics);
        if(g == null)
            return;
        chart.active = true;

        // 正五边形雷达：顶部大，顺时针敲、跟、丢、休，五轴到中心距离一致。
        // 外圈放大到 72，配合下方「按最高动作归一」让各性格轮廓铺开，不再挤在中心。
        const radius = 72;
        const axes = [
            {name:"大", value:data.bigRate,    cx:0,       sy:1},
            {name:"敲", value:data.knockRate,  cx:0.95106, sy:0.30902},
            {name:"跟", value:data.callRate,   cx:0.58779, sy:-0.80902},
            {name:"丢", value:data.foldRate,   cx:-0.58779,sy:-0.80902},
            {name:"休", value:data.restRate,   cx:-0.95106,sy:0.30902}
        ];
        const dim = p.code === "unknown";
        const textAlpha = dim ? 200 : 245;
        for(let axis of axes)
            this.SetChartLabel(chart,axis.name,255,255,255);

        g.clear();

        // 底网格：4 层五边形刻度
        const levels = [0.25, 0.5, 0.75, 1];
        for(let i = 0; i < levels.length; i++)
        {
            const k = levels[i];
            g.lineWidth = i === levels.length - 1 ? 1.6 : 1;
            g.strokeColor = new cc.Color(p.r, p.g, p.b, i === levels.length - 1 ? 120 : 62);
            for(let j = 0; j < axes.length; j++)
            {
                const axis = axes[j];
                const x = radius * axis.cx * k;
                const y = radius * axis.sy * k;
                if(j === 0)
                    g.moveTo(x, y);
                else
                    g.lineTo(x, y);
            }
            g.close();
            g.stroke();
        }
        // 五条轴线
        g.lineWidth = 1;
        g.strokeColor = new cc.Color(p.r, p.g, p.b, 135);
        for(let axis of axes)
        {
            g.moveTo(0, 0);
            g.lineTo(radius * axis.cx, radius * axis.sy);
        }
        g.stroke();

        if(!dim)
        {
            const clamp = (v:number):number => Math.max(0, Math.min(1, isFinite(v) ? v : 0));
            // 丢/休本身基数大，直接按占比画会让所有玩家都挤成「上左两角大、其余贴中心」。
            // 改为按本玩家五项中的最高项归一（最高项贴满外圈，其余按相对比例展开），
            // 再做轻度开方（指数 0.72）放大低占比动作，让不同性格的轮廓差异更明显。
            const PROFILE_POWER = 0.72;
            const rates = axes.map(axis => clamp(axis.value));
            let maxRate = 0;
            for(let rate of rates)
                maxRate = Math.max(maxRate, rate);
            const points:{x:number,y:number}[] = [];
            for(let i = 0; i < axes.length; i++)
            {
                const axis = axes[i];
                const relative = maxRate > 0 ? rates[i] / maxRate : 0;
                const v = relative > 0 ? Math.pow(relative, PROFILE_POWER) : 0;
                points.push({x:radius * axis.cx * v, y:radius * axis.sy * v});
            }
            const TracePath = ():void => {
                for(let i = 0; i < points.length; i++)
                {
                    if(i === 0)
                        g.moveTo(points[i].x, points[i].y);
                    else
                        g.lineTo(points[i].x, points[i].y);
                }
                g.close();
            };

            // 外层光晕
            g.lineWidth = 8;
            g.strokeColor = new cc.Color(p.r, p.g, p.b, 46);
            TracePath();
            g.stroke();

            // 内层填充
            g.fillColor = new cc.Color(p.r, p.g, p.b, 105);
            TracePath();
            g.fill();

            // 内层描边
            g.strokeColor = new cc.Color(p.r, p.g, p.b, 255);
            g.lineWidth = 2.4;
            TracePath();
            g.stroke();

            for(let dot of points)
            {
                g.fillColor = new cc.Color(255,255,255,255);
                g.circle(dot.x, dot.y, 4);
                g.fill();
                g.strokeColor = new cc.Color(p.r, p.g, p.b, 255);
                g.lineWidth = 2;
                g.circle(dot.x, dot.y, 4);
                g.stroke();
            }
        }
        else
        {
            // 未评估：中心点与灰色中性提示，不伪装成四类之一。
            g.fillColor = new cc.Color(150,160,175,70);
            g.circle(0, 0, 4);
            g.fill();
            g.strokeColor = new cc.Color(150,160,175,200);
            g.lineWidth = 1.5;
            g.circle(0, 0, 4);
            g.stroke();
        }
        // 标签统一提亮/降亮
        for(let axis of axes)
        {
            let node = chart.getChildByName(axis.name);
            if(node != null)
                node.opacity = textAlpha;
        }
    }

    public UpdateInfo()
    {
        // 未付费时遮住数值，避免先看到真实输赢。
        if(!this.statsUnlocked)
        {
            this.SetStatLabel("数值_总手数","**");
            this.SetStatLabel("数值_总胜率","**");
            this.SetStatLabel("数值_翻牌率","**");
            this.SetStatLabel("数值_胜","-");
            this.SetStatLabel("数值_平","-");
            this.SetStatLabel("数值_负","-");
            return;
        }

        let strParam:string = this.player.info.remark;
        if (strParam == "")
            strParam = "0,0,0,0,0,0,0";
        let arrayParam = strParam.split(',');

        let nWin = Number(arrayParam[0]);
        let nLose = Number(arrayParam[1]);
        let nHe = Number(arrayParam[2]);
        let nTotle = nWin + nLose + nHe;
        let nFanPer = nTotle > 0 ? Number(arrayParam[3]) * 100 / nTotle : 0;
        let nWinPer = nTotle > 0 ? nWin * 100 / nTotle : 0;

        this.SetStatLabel("数值_总手数",nTotle.toString());
        this.SetStatLabel("数值_总胜率",nWinPer.toFixed(1) + "%");
        this.SetStatLabel("数值_翻牌率",nFanPer.toFixed(1) + "%");
        this.SetStatLabel("数值_胜",nWin.toString());
        this.SetStatLabel("数值_平",nHe.toString());
        this.SetStatLabel("数值_负",nLose.toString());
    }

    private SetStatLabel(strNodeName:string,strValue:string)
    {
        let node = Tool.GetChild(this.node,"面板/" + strNodeName);
        let label = node == null ? null : node.getComponent(cc.Label);
        if(label != null)
            label.string = strValue;
    }

    /** 按钮文案跟随后台「看数据」价格；新美术已烘焙「查看胜率」标题与钻石，价格/已解锁由下方文字显示。 */
    private RefreshViewButton()
    {
        let btn = Tool.GetChild(this.node,"面板/查看");
        if(btn == null)
            return;
        let button = btn.getComponent(cc.Button);
        let titleNode = btn.getChildByName("查看标题");
        let priceNode = btn.getChildByName("查看价格");
        let gemNode = btn.getChildByName("查看钻石");
        // 新美术整图已包含标题与钻石，旧标题 Label / 旧钻石图标保持隐藏，避免叠字。
        if(titleNode != null) titleNode.active = false;
        if(gemNode != null) gemNode.active = false;
        if(this.statsUnlocked)
        {
            if(priceNode != null)
            {
                priceNode.active = true;
                let label = priceNode.getComponent(cc.Label);
                if(label != null)
                {
                    label.string = "已解锁";
                    label.fontSize = 16;
                }
                priceNode.color = new cc.Color(190,190,200);
            }
            if(button != null)
                button.interactable = false;
            return;
        }
        let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_LOOK_DATA);
        if(priceNode != null)
        {
            priceNode.active = true;
            let label = priceNode.getComponent(cc.Label);
            if(label != null)
            {
                label.string = nCost > 0 ? ("/ " + nCost + "钻石") : "/ 免费查看";
                label.fontSize = 14;
            }
            priceNode.color = new cc.Color(232,232,236);
        }
        if(button != null)
            button.interactable = true;
    }

    private OnClickViewStats()
    {
        if(this.statsUnlocked)
            return;
        let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_LOOK_DATA);
        if(nCost > 0 && Number(GameDataManager.getAccount().stone) < nCost)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"钻石不足" + nCost + "，无法查看数据！");
            return;
        }
        if(nCost <= 0)
        {
            this.UnlockStats(0);
            return;
        }
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            "查看该玩家的输赢统计将扣除" + nCost + "钻石，是否继续？",[(confirmed:boolean)=>{
                if(confirmed)
                    this.UnlockStats(nCost);
            }]);
    }

    private UnlockStats(nCost:number)
    {
        if(this.statsUnlocked || !cc.isValid(this.node))
            return;
        this.statsUnlocked = true;
        this.UpdateInfo();
        this.RefreshViewButton();
        if(nCost > 0)
        {
            let strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_LOOK_DATA);
            GameDataManager.getAccount().reqHallCommand(strParam, "玩家_消费_命令");
        }
    }

    public onButtonClick(button:cc.Button)
    {
        let btnName = button.node.name;
        if(btnName !== "性格说明热区")
            this.CloseStyleDescription();
        if(btnName === "关闭")
        {
            UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
        }
        else if(btnName === "复制ID")
        {
            let idNode = Tool.GetChild(this.node,"面板/id");
            let strID = idNode == null ? "" : idNode.getComponent(cc.Label).string.trim();
            strID = strID.replace(/^ID:\s*/,"").trim();
            if(strID === "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"玩家ID为空，暂时无法复制！");
                return;
            }
            let copied = MobileManager.getInstance().CopyToPhone(strID);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,copied ? "玩家ID复制成功！" : "玩家ID复制失败，请稍后重试！");
        }
        else if(btnName === "查看")
        {
            this.OnClickViewStats();
        }
        else if(btnName === "表情")
        {
            // 点击「表情」切到独立的互动道具弹窗，保留同一目标玩家。
            let target = this.player;
            if(target == null)
                return;
            UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
            UIManager.getInstance().showPanel("panelEmote",ShowPanelMode.Cover,"",[target]);
        }
        else if(btnName === "赠送")
        {
            const account:any = GameDataManager.getAccount();
            const isSelf = !!(this.player && this.player.info && account && this.player.info.strUserID == account.guuid);
            if(isSelf)
                return;
            const clubId = this.TargetClubId();
            if(clubId === "")
                return;
            const userData = JSON.stringify({userId:this.player.info.strUserID,clubId});
            UIManager.getInstance().showPanel("panelGivePad",ShowPanelMode.Cover,userData);
        }
        else if(btnName === "性格说明热区")
        {
            this.ToggleStyleDescription();
        }
        else if(btnName === "编辑备注")
        {
            this.OpenPersonalRemarkModal();
        }
        else if(btnName === "玩家设置输入关闭" || btnName === "玩家设置输入取消")
        {
            this.ClosePersonalRemarkModal();
        }
        else if(btnName === "玩家设置输入确认")
        {
            this.SavePersonalRemark();
        }
        else if(btnName === "全部")
        {
            return;
        }
    }

    /** 点击性格标题旁「!」：在感叹号右侧切换显示当前性格的悬浮说明。 */
    private ToggleStyleDescription()
    {
        let tip = Tool.GetChild(this.node,"面板/性格介绍悬浮提示");
        if(tip == null)
            return;
        if(tip.active)
        {
            this.CloseStyleDescription();
            return;
        }
        const def = this.currentStyleDef;
        let titleNode = tip.getChildByName("性格标题");
        if(titleNode != null)
        {
            let label = titleNode.getComponent(cc.Label);
            if(label != null)
                label.string = def.title;
            titleNode.color = new cc.Color(def.r,def.g,def.b,255);
        }
        let bodyNode = tip.getChildByName("说明内容");
        if(bodyNode != null)
        {
            let label = bodyNode.getComponent(cc.Label);
            if(label != null)
            {
                let body = STYLE_INTRO_BODIES[def.code];
                label.string = body != null && body !== "" ? body : "该玩家暂无性格评估，完成足够牌局后可查看性格说明。";
            }
        }
        tip.active = true;
        let catcher = Tool.GetChild(this.node,"面板/点击空白关闭性格提示");
        if(catcher != null)
            catcher.active = true;
    }

    private CloseStyleDescription()
    {
        let tip = Tool.GetChild(this.node,"面板/性格介绍悬浮提示");
        if(tip != null && tip.active)
            tip.active = false;
        let catcher = Tool.GetChild(this.node,"面板/点击空白关闭性格提示");
        if(catcher != null && catcher.active)
            catcher.active = false;
    }

    public onToggleClick(toggle:cc.Toggle)
    {
    }

    public GetVipInfo()
    {
        //更新vip信息
        let strParam = "{\"header\":\"玩家_查询_VIP\"}";
        GameDataManager.getAccount().reqHallCommand(strParam, "P@玩家_查询_VIP");
    }

    public onHallCommand(nCode:number, param:string)
    {
        if(param == null)
            return;
        if(typeof param !== "string")
        {
            try { param = JSON.stringify(param); }
            catch(error) { return; }
        }
        if(this.styleRequestContext !== "" && param.indexOf(this.styleRequestContext) >= 0)
        {
            this.OnPlayerStyleResponse(nCode, param);
            return;
        }
        if (param.indexOf("玩家_查询_VIP") >= 0)
        {
            if (nCode == 0x200)
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                this.bIsVip = data["is_vip"] == 1;
                this.UpdateInfo();
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
    }
}
