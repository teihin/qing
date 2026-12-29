import UIManager from "../common/UIManager";
import UIPanelViewBase from "../common/UIPanelViewBase";
import Tool from "../common/Tool";
import { ClosePanelMode } from "../common/GameDef";

const {ccclass} = cc._decorator;

/**
 * 管理员解散房间：第二阶段选择「强制解散 / 友好解散」。
 * 房间号由 panelMain 通过 strUserData 传入，选择结果交给 arrayEx[0](mode) 继续走二次确认。
 */
@ccclass
export default class panelRoomDissolve extends UIPanelViewBase {

    onLoad() {
        super.onLoad();
        // 需要被 panelMsgView（zIndex 900）的二次确认盖住。
        this.node.zIndex = 880;
    }

    start() {
        super.start();
        this.RefreshRoomId();
    }

    private RefreshRoomId():void {
        const roomId = this.strUserData == null ? "" : String(this.strUserData).trim();
        const roomLabel = Tool.GetChild(this.node, "bk/房间号");
        const label = roomLabel == null ? null : roomLabel.getComponent(cc.Label);
        if(label != null)
            label.string = roomId === "" ? "房间号：--" : "房间号：" + roomId;
    }

    onButtonClick(button:cc.Button):void {
        const name = button == null || button.node == null ? "" : button.node.name;
        if(name === "强制解散" || name === "友好解散") {
            const callback = this.arrayEx != null && typeof this.arrayEx[0] === "function" ? this.arrayEx[0] : null;
            if(callback == null)
                return;
            callback(name === "强制解散" ? "force" : "friendly");
            return;
        }
        if(name === "关闭" || name === "遮罩") {
            this.Close();
            return;
        }
        super.onButtonClick(button);
    }

    private Close():void {
        UIManager.getInstance().closePanelByName(this.node.name, ClosePanelMode.Normal);
    }
}