import UIManager from "./common/UIManager";
import { ShowPanelMode } from "./common/GameDef";
import UIResize from "./common/UIResize";
import Debug from "./common/Debug";
import GameDataManager from "./GameDataManager";

const {ccclass, property} = cc._decorator;

/** 常驻底图的节点名，用于幂等判断。 */
const BASE_BG_NAME = "BgBase";

/** 底图与相机清屏共用的深色，和登录页视觉一致。 */
const BASE_BG_COLOR = { r: 11, g: 11, b: 18, a: 255 };

@ccclass
export default class StartGameManager extends cc.Component {

    @property(cc.Node)
    launchAnimNode:cc.Node = null; // 启动动画（login.fire 场景内，先于资源加载显示）

    private _launchAnimOver = false;
    private _enteredGame = false;
    // 冷启动只播一次；热更新后的 cc.game.restart 不重复播。
    private static _launchAnimPlayed = false;

    onLoad () {

        // 先铺底再显示面板：面板切换（更新→登录→大厅）时不会露出相机黑底。
        // 必须在 showPanel 之前执行，否则第一帧仍会闪黑。
        this.ensureBaseBackground();

        cc.debug.setDisplayStats(false);
    }

    start () {
        this.PlayLaunchAnimation();
    }

    /** 启动场景加载完先播 Spine 启动动画，播完才加载更新面板资源。 */
    private PlayLaunchAnimation():void {
        const animNode = this.launchAnimNode != null ? this.launchAnimNode : cc.find("Canvas/启动动画");
        if(StartGameManager._launchAnimPlayed || GameDataManager.getInstance().bLoginSuccess || animNode == null)
        {
            this.FinishLaunchAnimation();
            return;
        }
        const spineNode = animNode.getChildByName("Spine");
        const skeleton = spineNode != null ? spineNode.getComponent(sp.Skeleton) : null;
        if(skeleton == null || skeleton.skeletonData == null)
        {
            this.FinishLaunchAnimation();
            return;
        }
        StartGameManager._launchAnimPlayed = true;

        animNode.active = true;
        skeleton.node.active = true;
        skeleton.setCompleteListener(()=>{
            this.FinishLaunchAnimation();
        });
        const entry = skeleton.setAnimation(0, "animation", false);
        if(entry == null)
        {
            this.FinishLaunchAnimation();
            return;
        }
        // 兜底：骨架异常或完成回调未触发时，也不让启动卡在动画页。
        this.scheduleOnce(()=>{
            this.FinishLaunchAnimation();
        }, 4);
    }

    private FinishLaunchAnimation():void {
        if(this._launchAnimOver)
            return;
        this._launchAnimOver = true;

        const animNode = this.launchAnimNode != null ? this.launchAnimNode : cc.find("Canvas/启动动画");
        if(animNode != null && cc.isValid(animNode))
            animNode.active = false;
        this.EnterGame();
    }

    private EnterGame():void {
        if(this._enteredGame)
            return;
        this._enteredGame = true;

        if(GameDataManager.getInstance().bLoginSuccess)
        {
            Debug.Log("11111111111");
            UIManager.getInstance().showPanel("panelMain",ShowPanelMode.CloseOther);
        }
        else
        {
            Debug.Log("2222222");
            //启动更新窗口
            UIManager.getInstance().showPanel("panelUpdate",ShowPanelMode.CloseOther);
        }

        Debug.Log("进来了！！！！！！！！");
    }

    /**
     * 铺一张常驻全屏底图，并把相机清屏色改成同色。
     *
     * 背景：login 场景相机 clearFlags=7、clearColor 纯黑，且场景里没有任何底图节点。
     * 面板切换瞬间（旧面板已销毁、新面板资源还没加载完）会露出相机清屏色，
     * 表现为闪黑。panelMain.prefab 有 2MB，这个空窗期会更明显。
     *
     * 做法：
     *   1. 在 Canvas 下挂一个 1x1 纯色贴图拉伸的节点，siblingIndex=0 压在最底；
     *   2. 相机 backgroundColor 改成同色，双保险。
     *
     * 幂等：重复进入场景不会重复创建。
     * 注意：节点挂在 Canvas 下而不是 Canvas/Normal，避免被 UIManager 的面板清理逻辑误删。
     */
    private ensureBaseBackground(): void {
        try {
            const canvas = cc.find("Canvas");
            if (!cc.isValid(canvas)) {
                Debug.Error("铺底失败：找不到 Canvas");
                return;
            }

            // 1) 常驻底图
            if (canvas.getChildByName(BASE_BG_NAME) == null) {
                const bg = new cc.Node(BASE_BG_NAME);
                bg.parent = canvas;
                // 压到最底层，任何面板都在它上面
                bg.setSiblingIndex(0);
                // 足够大，任何分辨率都盖得住
                bg.setContentSize(4000, 6000);
                bg.setPosition(0, 0);

                // 1x1 纯色纹理，靠 Sprite 拉伸成满屏色块。
                // 比 Graphics 稳，比加载图片快（不产生 IO）。
                const texture = new cc.Texture2D();
                texture.initWithData(
                    new Uint8Array([BASE_BG_COLOR.r, BASE_BG_COLOR.g, BASE_BG_COLOR.b, BASE_BG_COLOR.a]),
                    cc.Texture2D.PixelFormat.RGBA8888, 1, 1);
                const frame = new cc.SpriteFrame();
                frame.setTexture(texture);

                const sprite = bg.addComponent(cc.Sprite);
                sprite.sizeMode = cc.Sprite.SizeMode.CUSTOM;
                sprite.type = cc.Sprite.Type.SIMPLE;
                sprite.spriteFrame = frame;

                Debug.Log("已铺常驻底图 Canvas/" + BASE_BG_NAME);
            }

            // 2) 相机清屏色同色，兜住极短空窗
            const camera = canvas.getComponent(cc.Camera);
            if (cc.isValid(camera)) {
                camera.backgroundColor = new cc.Color(
                    BASE_BG_COLOR.r, BASE_BG_COLOR.g, BASE_BG_COLOR.b, BASE_BG_COLOR.a);
            }
        }
        catch (error) {
            // 铺底失败不能让启动流程中断
            Debug.Error("铺底异常，已跳过:" + error);
        }
    }

    // update (dt) {}
}
