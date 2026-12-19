import UIPanelViewBase from "../common/UIPanelViewBase";
import UIManager from "../common/UIManager";
import GameDataManager from "../GameDataManager";
import Tool from "../common/Tool";
import { ClosePanelMode } from "../common/GameDef";

const {ccclass, property} = cc._decorator;

@ccclass
export default class panelMsgView extends UIPanelViewBase {


    /**
     * 提示框必须永远压在最上面。
     * 数据统计(基准 0/牌桌 1)/战绩(+2)/俱乐部资料(+1) 这些面板为了让自己的按钮压过牌桌，
     * 都在 Tool.PanelBaseZ 的基础上抬了层级；提示框留在默认 0 就会被它们盖住——
     * 表现是只看到遮罩变暗、框体被面板吃掉（2026-11-06 分组加人后的「温馨提示」即此因）。
     * 这里留一个远高于业务层级的大数，新加弹窗只要低于它就不会再吃掉提示框。
     */
    onLoad () {
        super.onLoad();
        this.node.zIndex = 900;
    }

    start () {
        super.start();

        let isAnnouncement = this.node.name.indexOf("panelNotifyView")>=0;
        if(isAnnouncement)
            this.strUserData = Tool.Base64Decode(this.strUserData);
        this.SetMessage(this.strUserData);

        // 公告弹窗使用独立的“确定 + 右上关闭”Prefab热区，不参与普通弹窗
        // 的单双按钮排版，避免查找V7双按钮节点时因节点不存在而中断初始化。
        if(isAnnouncement)
            return;

        let bk = this.node.getChildByName("bk");
        let confirmButton = bk.getChildByName("确定");
        let cancelButton = bk.getChildByName("取消");
        let dualButtonArt = bk.getChildByName("V7双按钮底");
        let isConfirmation = this.arrayEx != null && typeof this.arrayEx[0] === "function";
        cancelButton.active = isConfirmation;
        // V10 起双按钮自带美术底板，旧的“双按钮底”装饰不再显示。
        if(dualButtonArt != null)
            dualButtonArt.active = false;
        // 按钮纵坐标按容器高度推：底边距 60（含面板底边留白）+ 按钮半高，
        // V10 黑红面板（高 430）与旧提示框都用同一公式，避免各写常量。
        let buttonY = -bk.height / 2 + 60 + confirmButton.height / 2;
        if(isConfirmation)
        {
            let confirmW = confirmButton.width * Math.abs(confirmButton.scaleX);
            let cancelW = cancelButton.width * Math.abs(cancelButton.scaleX);
            let gapX = Math.max(confirmW, cancelW) / 2 + 10;
            confirmButton.x = gapX;
            confirmButton.y = buttonY;
            cancelButton.x = -gapX;
            cancelButton.y = buttonY;
        }
        else
        {
            // 只有确定时按钮居中
            confirmButton.x = 0;
            confirmButton.y = buttonY;
        }

    }

    /**
     * 普通提示框仍使用固定 Label；大厅“游戏公告”Prefab 使用可滚动内容区。
     * 统一在这里赋值并刷新实际文本高度，避免长公告被固定高度裁掉。
     */
    private SetMessage(message:string)
    {
        let messageRoot = this.node.getChildByName("bk").getChildByName("msg");
        let label = messageRoot.getComponent(cc.Label);
        let scrollView = messageRoot.getComponent(cc.ScrollView);
        if(label == null)
        {
            let content = Tool.GetChild(messageRoot,"view/content/msg");
            label = content == null ? null : content.getComponent(cc.Label);
        }
        if(label == null)
            return;

        message = Tool.NormalizeMultilineText(message);
        label.string = message;
        if(scrollView == null || scrollView.content == null)
            return;

        this.scheduleOnce(() =>
        {
            if(!cc.isValid(this.node) || !cc.isValid(label.node) || !cc.isValid(scrollView.node))
                return;
            let forceUpdate = (label as any)._forceUpdateRenderData;
            if(typeof forceUpdate === "function")
                forceUpdate.call(label, true);
            let explicitLineHeight = Math.max(label.lineHeight, message.split("\n").length * label.lineHeight);
            label.node.height = Math.max(label.node.height, explicitLineHeight);
            scrollView.content.height = Math.max(scrollView.node.height, label.node.height + 40);
            scrollView.stopAutoScroll();
            scrollView.scrollToTop(0);
        },0);
    }

    // update (dt) {}

    onButtonClick(button:cc.Button)
    {
        if(button.node.name == "取消" || button.node.name == "确定" || button.node.name == "关闭")
        {
            let callback = this.arrayEx != null && typeof this.arrayEx[0] === "function" ? this.arrayEx[0] : null;
            let confirmed = button.node.name == "确定";
            // ShowPanelMode.Top 的提示框挂在 Canvas/Top，默认 Normal 只查 Canvas/Normal，
            // 因此原来点击确定时节点没有被销毁，表现为按钮无响应并持续挡住聊天界面。
            let manager = UIManager.getInstance();
            let mode = this.node.parent === manager.top ? ClosePanelMode.Top : ClosePanelMode.Normal;
            manager.closePanelByName(this.node.name,mode);
            if(callback != null)
                callback(confirmed);
        }
        else if(button.node.name === "切换账号")
        {
            // 登录状态异常弹窗的“切换账号”与设置页入口共用同一实现：只清密码，保留账号。
            GameDataManager.getInstance().logoutToLogin();
        }
    }
}
