import UIPanelViewBase from "../common/UIPanelViewBase";
import UIManager from "../common/UIManager";
import Tool from "../common/Tool";
import ConfigManager from "../logic/ConfigManager";
import panelGameOptimize, { OptimizeOpenOptions } from "./panelGameOptimize";

var KBEngine = require("kbengine");

const {ccclass} = cc._decorator;

/**
 * 优化/巡查进入密码弹窗。
 * 先只弹出密码框，密码校验通过后才打开 panelGameOptimize，避免优化界面先露出。
 */
@ccclass
export default class panelOptimizeEntry extends UIPanelViewBase {

    private options:OptimizeOpenOptions = null;

    onLoad () {
        super.onLoad();
        // 巡查密码框必须压在打开它的玩家资料卡/数据统计等弹窗之上：
        // 它们多数带全屏 BlockInputEvents，层级不够会被挡住输入，表现像界面卡死。
        this.node.zIndex = Tool.PanelBaseZ(this.node) + 3;
        KBEngine.Event.register("OptimizeEntryPasswordUpdated", this, "OnPasswordUpdated");
    }

    start () {
        this.options = this.arrayEx != null && this.arrayEx.length > 0 ? this.arrayEx[0] : null;
        this.SetError("");
        this.SetInput("");
        ConfigManager.getInstance().RefreshOptimizeEntryPassword(true);
        const pwd = this.At("密码面板/密码输入");
        if(pwd != null) {
            pwd.on("editing-return", ()=>{
                this.ConfirmPassword();
            }, this);
        }
    }

    onDestroy () {
        KBEngine.Event.deregister("OptimizeEntryPasswordUpdated", this);
        super.onDestroy();
    }

    private OnPasswordUpdated():void {
        // 配置回包后清掉「正在读取」类错误，用户可直接重试。
        const labelNode = this.At("密码面板/密码错误");
        if(labelNode != null && labelNode.active) {
            const label = labelNode.getComponent(cc.Label);
            if(label != null && label.string.indexOf("正在读取") >= 0)
                this.SetError("");
        }
    }

    public onButtonClick(button:cc.Button):void {
        const name = button == null || button.node == null ? "" : button.node.name;
        if(name === "密码确定") {
            this.ConfirmPassword();
            return;
        }
        if(name === "密码取消") {
            UIManager.getInstance().closePanelByName(this.node.name);
            return;
        }
    }

    private At(path:string):cc.Node {
        return Tool.GetChild(this.node, path);
    }

    private SetInput(text:string):void {
        const node = this.At("密码面板/密码输入");
        if(node == null)
            return;
        const edit = node.getComponent(cc.EditBox);
        if(edit != null)
            edit.string = text;
    }

    private GetInput():string {
        const node = this.At("密码面板/密码输入");
        if(node == null)
            return "";
        const edit = node.getComponent(cc.EditBox);
        return edit == null ? "" : String(edit.string == null ? "" : edit.string).trim();
    }

    private SetError(text:string):void {
        const node = this.At("密码面板/密码错误");
        if(node == null)
            return;
        node.active = text !== "";
        const label = node.getComponent(cc.Label);
        if(label != null)
            label.string = text;
    }

    private ConfirmPassword():void {
        const input = this.GetInput();
        if(input === "") {
            this.SetError("请输入进入密码");
            return;
        }
        const config = ConfigManager.getInstance();
        if(!config.IsOptimizeEntryPasswordLoaded()) {
            this.SetError("正在读取密码配置，请稍后再试");
            config.RefreshOptimizeEntryPassword(true);
            return;
        }
        const expected = config.GetOptimizeEntryPassword();
        if(expected === "") {
            this.SetError("后台未设置进入优化界面密码，请联系管理员");
            return;
        }
        if(input !== expected) {
            this.SetError("密码错误，请重新输入");
            this.SetInput("");
            return;
        }
        const options = this.options;
        this.SetError("");
        this.SetInput("");
        UIManager.getInstance().closePanelByName(this.node.name);
        panelGameOptimize.OpenAuthenticated(options);
    }
}