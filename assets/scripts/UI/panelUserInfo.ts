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

interface PersonalityDef {
    key:string;
    label:string;
    title:string;
    r:number;
    g:number;
    b:number;
}

/** 4 种性格：当前口径先随机展示一种，文案/配色/图标/雷达图随性格切换。 */
/** 玩家信息备注：存服务端既有哈希表，key 按「自己ID_玩家备注_目标ID」隔离，只由自己的客户端读取。 */
const PERSONAL_REMARK_MAX:number = 30;
const PERSONAL_REMARK_TAG:string = "_玩家备注_";

const PERSONALITIES:PersonalityDef[] = [
    {key:"冷静", label:"冷静", title:"冷静玩家", r:86, g:170, b:255},
    {key:"冷酷", label:"冷酷", title:"冷酷玩家", r:196, g:108, b:255},
    {key:"进取", label:"进取", title:"进取玩家", r:255, g:160, b:64},
    {key:"热血", label:"热血", title:"热血玩家", r:255, g:82, b:90},
];

@ccclass
export default class panelUserInfo extends UIPanelViewBase {

    private player:DrhPlayerLogic = null;
    private bIsVip:boolean = false;
    /** 输赢统计默认遮住，玩家确认扣钻后才显示本次面板内的统计数据。 */
    private statsUnlocked:boolean = false;
    /** 仅自己可见的玩家备注，存服务端哈希表 usr_hash_info。 */
    private personalRemark:string = "";
    private personalRemarkKey:string = "";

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

        const personality = PERSONALITIES[Math.floor(Math.random() * PERSONALITIES.length)];
        this.ApplyPersonality(personality);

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

    /** 切换性格：标题/图标/雷达图/底部四项高亮同步。 */
    private ApplyPersonality(p:PersonalityDef)
    {
        for(let def of PERSONALITIES)
        {
            let icon = Tool.GetChild(this.node,"面板/性格图标_" + def.label);
            if(icon != null)
                icon.active = def.key === p.key;
            let radar = Tool.GetChild(this.node,"面板/雷达图_" + def.label);
            if(radar != null)
                radar.active = def.key === p.key;

            let item = Tool.GetChild(this.node,"面板/性格_" + def.label);
            if(item != null)
            {
                const active = def.key === p.key;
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
                label.string = p.title;
                titleNode.color = new cc.Color(p.r,p.g,p.b);
            }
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
