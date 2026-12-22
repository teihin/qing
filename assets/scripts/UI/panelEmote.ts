import UIPanelViewBase from "../common/UIPanelViewBase";
import DrhPlayerLogic from "../logic/DrhPlayerLogic";
import UIManager from "../common/UIManager";
import { ClosePanelMode, ShowPanelMode } from "../common/GameDef";
import Tool from "../common/Tool";
import GameDataManager from "../GameDataManager";
import ConfigManager from "../logic/ConfigManager";

const {ccclass, property} = cc._decorator;

/** 表情弹窗里当前生效的 6 个互动道具，名称同时对应 DaojuManager 已有动画。 */
const EMOTE_PROP_NAMES = ["亲嘴","机枪","炸弹","Nice","抓鸡","鲨鱼"];

@ccclass
export default class panelEmote extends UIPanelViewBase {

    private player:DrhPlayerLogic = null;

    onLoad () {
        super.onLoad();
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
        this.RefreshPropPriceLabels();
    }

    /** 卡片价格跟随后台道具消耗钻石配置。 */
    private RefreshPropPriceLabels()
    {
        let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_PROP);
        for(let name of EMOTE_PROP_NAMES)
        {
            let card = Tool.GetChild(this.node,"面板/" + name);
            if(card == null)
                continue;
            let priceNode = card.getChildByName("价格");
            if(priceNode == null)
                continue;
            let label = priceNode.getComponent(cc.Label);
            if(label != null)
                label.string = String(nCost);
        }
    }

    public onButtonClick(button:cc.Button)
    {
        let btnName = button.node.name;
        if(btnName === "关闭")
        {
            UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
            return;
        }
        if(EMOTE_PROP_NAMES.indexOf(btnName) < 0)
            return;
        if(this.player == null || this.player.info == null)
        {
            UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
            return;
        }
        let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_PROP);
        if(Number(GameDataManager.getAccount().stone) < nCost)
        {
            UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "钻石不足，无法使用道具!");
            return;
        }
        let strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_PROP);
        GameDataManager.getAccount().reqGameCommand(strParam, "玩家_消费_命令");
        GameDataManager.getAccount().reqSay("@@道具@@" + btnName + "@" + this.player.info.strUserID, GameDataManager.getInstance().nSelfPlayerSit);
        UIManager.getInstance().closePanelByName(this.node.name,ClosePanelMode.Normal);
    }

    public onToggleClick(toggle:cc.Toggle)
    {
    }
}
