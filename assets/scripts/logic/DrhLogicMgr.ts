import panelGameView from "../UI/panelGameView";
import DrhPlayerLogic from "./DrhPlayerLogic";
import { PlayerPos, DrhPlayerInfo, ShowPanelMode, PlayerState } from "../common/GameDef";
import Debug from "../common/Debug";
import GameDataManager from "../GameDataManager";
import Tool from "../common/Tool";
import UIManager from "../common/UIManager";
import ImageManager from "./ImageManager";
import GpsManager from "./GpsManager";
import MobileManager from "../mobile/MobileManager";
import ScrollViewEx from "../common/ScrollViewEx";
import QueueMatchManager from "./QueueMatchManager";
import RoomCountdown from "./RoomCountdown";
import { setMyRoomClubId } from "./RoomClubContext";

var KBEngine = require("kbengine");

const {ccclass, property} = cc._decorator;

Array.prototype["Clear"] = function(){

}

@ccclass
export default class DrhLogicMgr extends cc.Component {

    MAX_PLAYER = 8; //房间最大人数

    public playingView:panelGameView = null;
    arrayPlayer = new Array<DrhPlayerLogic>();
    arrayInfo = new Array<DrhPlayerInfo>();

    public nSelfIndex = 0; //自己所在房间位置
    public strGameState = ""; //当前房间状态
    public strCreatorID = ""; //创建者ID
    public strCreatorName = ""; //创建者名字
    public strMsgRoomID = ""; //消息来源房间号
    public strClubID = ""; //俱乐部ID
    /** 最近一次 PlayerList 的本池本底皮余额/全部底皮合计，单位元；奖池弹窗无权限时兜底显示。 */
    public lastRewardPool = "";
    public lastTotalRewardMoney = "";

    public game_round = "0";
    public round_count = "0";
    public txtTime:cc.Label;

    strRoomDipi:string = "";
    strRoomName:string = "";
    strRoomTime:string = "";

    public strStartTime = ""; //开始时间
    public strEndTime = ""; //结束时间
    public bShowOverAnimate = false;  //结算动画进行中
    /**
     * 本手是否已经打完（进入结算比牌阶段）。
     * GameStatus 可能整场都是 running、局间不翻回 init/ready，退出房间等功能
     * 需要一个「这一手确实结束了」的确定信号，不能只看自己的服务端状态：
     * 弃牌玩家会一直停在「已经_弃牌_状态」。
     * 由结算流程 StartGameCompare 置 true，新一手开始（StartGame / round_count 递增）置 false。
     */
    public bRoundSettled = false;
    private nLastRoundCount = 0;
    public strLastDelayMsg = "";  //动画过程中延迟的消息
    /** 上一局结束后收起桌面牌的倒计时序号；每次排/取消都自增，旧回调自动作废。 */
    private roundCardsHideSerial = 0;
    /** 是否已经排过清桌倒计时；避免等待开局期间反复收到 PlayerList 把计时一直往后推。 */
    private roundCardsHideArmed = false;
    /** 上一局结束后多久收起桌面牌（秒）。人数不足时下一局不会开，桌面上不该一直留着上局的牌。 */
    private readonly roundCardsHideDelay = 5;
    private  nLastPlayerCount = 0; //上一次playlist人数

    public  arraySited = new Array<string>(); //已经坐下过的用户
    public  arrayHisIn = new Array<string>(); //已经打过并且需要带入且不是0分的人

    public mapID2DismisInfo = new Map<string, string>();
    

    public mapID2PlayerCtl = new Map<number, DrhPlayerLogic>();    //座位号到用户组件的映射关系

    private bIsGamePlaying = false;    //玩家是非已经在游戏中
    private bLeavingRoom = false;      //退出流程开始后停止房间动画和延迟回调
    private bettingSpotlight:cc.Node = null; //下注阶段指向当前操作玩家的聚光灯
    private bettingSpotlightPlayerID = "";
    private bettingSpotlightTargetAngle = 0;
    private bettingSpotlightTargetScaleY = 1;
    private bettingSpotlightMotionSerial = 0;
    private bettingSpotlightActionPlayer:DrhPlayerLogic = null;
    private bettingSpotlightRefreshPending = false;
    private bettingSpotlightDealAnimationRunning = false;
    private bettingSpotlightCardsDealt = false;
    private bettingSpotlightDealSerial = 0;
    private bettingSpotlightBaseHeight = 560;
    private readonly bettingSpotlightFadeLength = 52;
    private readonly bettingSpotlightConfigKey = "下注聚光灯";
    public nTimeLeft = 0;  //时间倒计时

    public bGuanzhanFirst = false;
    public bGuanzhanMode = false;

    public arraySaySave = new Array<string>(); //语音队列缓存
    public bSaying = false; //是否正在播放语音

    /** 服务端下发的池级奖池开关；null 表示尚未下发，按奖池金额兜底判断。 */
    private jackpotSwitch:boolean = null;
    private jackpotConfigRequested = false;
    private jackpotConfigRoomID = "";
    private readonly jackpotConfigContext = "P@房间_获取_俱乐部_奖池_配置";

    private roomCountdown = new RoomCountdown();
    private roomClockLabel:cc.Label = null;
    private roomClockNode:cc.Node = null;
    private roomClockSuspended = false;
    private roomClockConnected = true;
    /** roomSetting 原文缓存，变了才重新判定是不是俱乐部房间。 */
    private roomClockSettingRaw:string = null;
    private roomClockIsClubRoom:boolean = false;

    public game_end_time = 1800; //房间剩余时间

    public self;

    public arrayTalkMsg = new Array<string>(); //聊天缓存

    public mapID2LastSay = new Map<string,string>();  //用户id到最后语音缓存

    public arrayNoAudio = new Array<string>(); //禁用语音列表
    public strAccountUserID = ""; //当前用户ID
    onLoad () {        
        this.playingView = this.getComponent(panelGameView);
        this.strAccountUserID = GameDataManager.getAccount().guuid;

        this.initLogic();
        this.bettingSpotlight = this.node.getChildByName("下注聚光灯");
        if(this.bettingSpotlight != null)
            this.bettingSpotlightBaseHeight = Math.max(1, this.bettingSpotlight.height);
        this.HideBettingSpotlight(true);
        this.UpdateAllUserShowInfo();

        let strSet = GameDataManager.getAccount().roomSetting;
        let json = JSON.parse(strSet);
        this.MAX_PLAYER = json["max_number"];

        this.node.getChildByName("坐下控制").active = true;

        // 俱乐部房先隐藏奖池展示，等 PlayerList / 奖池配置带回实际状态后再决定是否显示。
        if (this.playingView != null && this.IsRoomClockClubRoom())
            this.playingView.SetJackpotVisible(false);
        this.RequestJackpotConfig();

        GameDataManager.getAccount().reqPlayerList();
        GameDataManager.getAccount().reqExec("查询_解散_事件")

        this.txtTime = Tool.GetChild(this.node,"BK/time").getComponent(cc.Label);

        this.self = this;

        // 俱乐部房间不显示桌面「剩余时间」这一行，具体在 RefreshRoomCountdown 里按 roomSetting 判定。
        this.roomClockNode = Tool.GetChild(this.node, "RoomFrame/info/游戏时间");
        this.roomClockLabel = this.roomClockNode ? this.roomClockNode.getComponent(cc.Label) : null;
        KBEngine.Event.register("onDisconnected", this, "OnRoomClockDisconnected");
        KBEngine.Event.register("onReloginBaseappSuccessfully", this, "OnRoomClockReconnected");
        this.schedule(this.RefreshRoomCountdown, 0.2);

        //注册程序切换后台前台消息
        cc.game.on(cc.game.EVENT_HIDE,()=>{
            this.roomClockSuspended = true;
            this.InvalidateRoomCountdown();
            //程序进入后台            
            KBEngine.Event.deregister("状态鸡", this, "OnServerPlayEvent");
        },this);
        cc.game.on(cc.game.EVENT_SHOW,()=>{
            this.roomClockSuspended = false;
            this.InvalidateRoomCountdown();
            //程序进入前台            
            KBEngine.Event.register("状态鸡", this, "OnServerPlayEvent");
            KBEngine.Event.fire("OnPlayNextAudio"); 

            GameDataManager.getAccount().reqGetFullMessage();

            //如果自己在座位上打如果关闭了GPS则提示并留坐
            let strSelfID = GameDataManager.getAccount().guuid;
            if(this.GetPlayerCtlByID(0).info.strUserID == strSelfID && this.GetPlayerCtlByID(0).info.site_countdown =="0")
            {
                //校验下GPS，如果没有打开则提示并留坐
                if (!GpsManager.getInstance().IsGpsOpen())
                {
                    UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"检测到GPS未打开，即将自动留坐!");                    
                    GameDataManager.getAccount().reqRoomCommand("{\"header\":\"留座_事件\"}", "留座_事件");
                }
            }

        },this);


    }
    start () {

    }

    onDestroy(){
        this.PrepareLeaveRoom();
        if(MobileManager.instance != null)
            MobileManager.instance.LeaveVoiceRoom();
        cc.game.targetOff(this);
        KBEngine.Event.deregisterAll(this);
        this.unscheduleAllCallbacks();
        this.node.stopAllActions();
    }

    public IsLeavingRoom():boolean
    {
        return this.bLeavingRoom;
    }

    /**
     * 退房回包失败（服务端拒绝，例如这一手还没结算完）时恢复牌桌。
     * 不恢复的话客户端会停在大厅、服务端却仍认为玩家在房间，
     * 下一次房间状态推送就把玩家拉回牌桌 —— 也就是「退出去又被拉回来」。
     */
    public ResetLeaveRoom()
    {
        if(!this.bLeavingRoom)
            return;
        this.bLeavingRoom = false;
        this.InvalidateRoomCountdown();
        this.RequestBettingSpotlightRefresh();
        const account = GameDataManager.getAccount();
        if (account != null && account.roomID && account.roomID !== "0" && typeof account.reqPlayerList === "function")
            account.reqPlayerList();
    }

    public PrepareLeaveRoom()
    {
        if(this.bLeavingRoom)
            return;
        this.bLeavingRoom = true;
        this.InvalidateRoomCountdown();
        this.bettingSpotlightRefreshPending = false;
        this.bettingSpotlightActionPlayer = null;
        this.bettingSpotlightDealAnimationRunning = false;
        this.bettingSpotlightCardsDealt = false;
        this.HideBettingSpotlight(true);
        this.unscheduleAllCallbacks();
        if(cc.isValid(this.node))
            this.node.stopAllActions();
        for(const player of this.arrayPlayer)
        {
            if(player != null)
                player.PrepareLeaveRoom();
        }
    }

    update (dt) {
        if(this.txtTime != null)
        {
            let time = new Date();
            this.txtTime.string = time.getHours().toString().padStart(2,"0")+":"+time.getMinutes().toString().padStart(2,"0");
        }
    }

    private RoomClockNow():number {
        return typeof performance !== "undefined" && typeof performance.now === "function" ?
            performance.now() : Date.now();
    }

    public GetRoomRemainingSeconds():number {
        const account = GameDataManager.getAccount();
        if (this.bLeavingRoom || this.roomClockSuspended || !this.roomClockConnected || !account ||
            !this.strMsgRoomID || this.strMsgRoomID !== String(account.roomID)) return null;
        return this.roomCountdown.remaining(this.RoomClockNow(), Date.now(),
            typeof performance !== "undefined" && typeof performance.now === "function");
    }

    private InvalidateRoomCountdown():void {
        this.roomCountdown.invalidate();
        if (this.roomClockLabel == null || !cc.isValid(this.roomClockLabel))
            return;
        const clockNode = this.roomClockLabel.node;
        if (clockNode == null || !cc.isValid(clockNode))
        {
            this.roomClockLabel = null;
            return;
        }
        clockNode.active = false;
    }

    public OnRoomClockDisconnected():void {
        this.roomClockConnected = false;
        this.InvalidateRoomCountdown();
    }

    public OnRoomClockReconnected():void {
        this.roomClockConnected = true;
        this.InvalidateRoomCountdown();
        // A one-shot recovery snapshot; normal play is calibrated by pushed messages.
        const account = GameDataManager.getAccount();
        if (!this.bLeavingRoom && !this.roomClockSuspended && account && account.roomID && account.roomID !== "0")
            account.reqPlayerList();
    }

    /**
     * 当前是否俱乐部/联盟房间（roomSetting 里 club_id 或 union_id 非空）。
     * 切房时 roomSetting 会换，这里按原文比对，变了才重新解析。
     */
    private IsRoomClockClubRoom():boolean {
        const account = GameDataManager.getAccount();
        const raw = account == null || account.roomSetting == null ? "" : String(account.roomSetting);
        if (raw !== this.roomClockSettingRaw) {
            this.roomClockSettingRaw = raw;
            this.roomClockIsClubRoom = false;
            this.jackpotSwitch = null;
            this.jackpotConfigRequested = false;
            this.jackpotConfigRoomID = "";
            try {
                const setting = JSON.parse(raw);
                const clubId = setting != null && setting.club_id != null ? String(setting.club_id).trim() : "";
                const unionId = setting != null && setting.union_id != null ? String(setting.union_id).trim() : "";
                this.roomClockIsClubRoom = (clubId !== "" && clubId !== "0") || unionId !== "";
            }
            catch (error) {}
        }
        return this.roomClockIsClubRoom;
    }

    private RefreshRoomCountdown():void {
        if (this.roomClockNode == null || !cc.isValid(this.roomClockNode))
            return;
        // 俱乐部房间整行隐藏，也不刷新文本。
        if (this.IsRoomClockClubRoom()) {
            if (this.roomClockNode.active)
                this.roomClockNode.active = false;
            return;
        }
        const seconds = this.GetRoomRemainingSeconds();
        if (this.roomClockLabel) {
            this.roomClockLabel.node.active = seconds !== null;
            if (seconds !== null) {
                const text = "剩余时间 " + RoomCountdown.format(seconds);
                if (this.roomClockLabel.string !== text) this.roomClockLabel.string = text;
            }
        }
    }

    public SyncRoomCountdownFromPlayMessage(data:any):void {
        const account = GameDataManager.getAccount();
        if (this.bLeavingRoom || this.roomClockSuspended || !this.roomClockConnected || !account ||
            !this.strMsgRoomID || this.strMsgRoomID !== String(account.roomID) || this.strGameState === "end") return;
        if (data["room_id"] != null && String(data["room_id"]) !== this.strMsgRoomID) return;
        // This is the existing held-hand message, routed through the current seat map.
        // It has no guaranteed server timestamp/sequence, so don't pretend to compensate latency.
        const started = this.roomCountdown.started || this.strGameState === "running" ||
            Number(this.round_count) > 0 || data["event"] === "玩家_开局_事件";
        this.roomCountdown.sync(data["game_end_time"], started, this.RoomClockNow(), Date.now());
        this.RefreshRoomCountdown();
    }

    initLogic()
    {
        this.arrayPlayer = this.node.getComponentsInChildren(DrhPlayerLogic);
        this.arrayPlayer.forEach((item,idx,array)=>{
            item.gameLogic = this;
        },this);

        this.arrayPlayer[0].playerPos = PlayerPos.self;

        //初始化用户数据
        for(let i=0;i<this.MAX_PLAYER;i++)
        {
            let item = new DrhPlayerInfo();
            item.ResetAll(true);
            this.arrayInfo.push(item);            
        }
        //注册监听消息
        KBEngine.Event.register("PlayerList", this, "OnUpdatePlayerList");
        KBEngine.Event.register("状态鸡", this, "OnServerPlayEvent");
        KBEngine.Event.register("SayInfo", this, "OnPlayerSay");
        KBEngine.Event.register("ClientDeath", this, "OnClientDeath");
        KBEngine.Event.register("EntitiesEnabled", this, "OnClientActive");
        KBEngine.Event.register("OnPlayNextAudio", this, "OnPlayNextAudio");
        KBEngine.Event.register("DismissInfo", this, "OnDismissInfo");
        KBEngine.Event.register("onHallCommand", this, "OnHallCommand");
    }

    public SetBettingSpotlightEnabled(enabled:boolean)
    {
        if(!enabled)
        {
            this.HideBettingSpotlight();
            return;
        }
        this.RequestBettingSpotlightRefresh();
    }

    public RequestBettingSpotlightRefresh()
    {
        if(this.bLeavingRoom || this.bettingSpotlightRefreshPending)
            return;

        // 同一轮服务端通常会连续下发旧玩家取消和新玩家激活，稍作合并可避免中间闪灭。
        this.bettingSpotlightRefreshPending = true;
        this.scheduleOnce(()=>{
            this.bettingSpotlightRefreshPending = false;
            this.RefreshBettingSpotlight();
        }, 0.03);
    }

    public NotifyBettingSpotlightState(player:DrhPlayerLogic)
    {
        if(player == null)
            return;
        if(this.IsBettingSpotlightPlayer(player))
            this.bettingSpotlightActionPlayer = player;
        else if(this.bettingSpotlightActionPlayer == player)
            this.bettingSpotlightActionPlayer = null;
        this.RequestBettingSpotlightRefresh();
    }

    public BeginBettingSpotlightDealAnimation():number
    {
        this.bettingSpotlightDealAnimationRunning = true;
        this.bettingSpotlightCardsDealt = false;
        let serial = ++this.bettingSpotlightDealSerial;
        this.HideBettingSpotlight(true);
        return serial;
    }

    private CompleteBettingSpotlightDealAnimation(serial:number)
    {
        if(serial != this.bettingSpotlightDealSerial || this.bLeavingRoom)
            return;
        this.bettingSpotlightDealAnimationRunning = false;
        this.bettingSpotlightCardsDealt = true;
        this.RequestBettingSpotlightRefresh();
    }

    public ConfirmBettingSpotlightCardsDealtFromFullState()
    {
        if(this.bLeavingRoom || this.bettingSpotlightDealAnimationRunning)
            return;
        this.bettingSpotlightCardsDealt = true;
        this.RequestBettingSpotlightRefresh();
    }

    private IsBettingSpotlightPlayer(player:DrhPlayerLogic):boolean
    {
        if(player == null || player.info == null || player.info.strUserID == "init" || player.info.is_action != "True")
            return false;
        let state = player.info.strServerState == null ? "" : player.info.strServerState;
        if(state.indexOf("决策") < 0 || (state.indexOf("下注") < 0 && state.indexOf("押牌") < 0))
            return false;

        // 同批消息中旧玩家的is_action可能短暂滞后；现有绿色操作圈已经按最新
        // 状态完成显隐，只有操作圈仍在显示的玩家才是聚光灯的最终目标。
        let playerInfo = player.node == null ? null : player.node.getChildByName("PlayerInfo");
        let actionIndicator = playerInfo == null ? null : playerInfo.getChildByName("lightBK");
        return actionIndicator != null && actionIndicator.activeInHierarchy;
    }

    private RefreshBettingSpotlight()
    {
        if(this.bLeavingRoom || !this.bettingSpotlightCardsDealt || this.bettingSpotlightDealAnimationRunning || Tool.GetConfigNumber(this.bettingSpotlightConfigKey, 1) != 1 || this.strGameState != "running")
        {
            this.HideBettingSpotlight(!this.bettingSpotlightCardsDealt || this.bettingSpotlightDealAnimationRunning);
            return;
        }

        let actionPlayer:DrhPlayerLogic = this.IsBettingSpotlightPlayer(this.bettingSpotlightActionPlayer) ? this.bettingSpotlightActionPlayer : null;
        if(actionPlayer == null)
        {
            this.HideBettingSpotlight();
            return;
        }
        this.ShowBettingSpotlight(actionPlayer);
    }

    private ShowBettingSpotlight(player:DrhPlayerLogic)
    {
        if(this.bettingSpotlight == null || !cc.isValid(this.bettingSpotlight) || player == null || !cc.isValid(player.node))
            return;

        let playerInfo = player.node.getChildByName("PlayerInfo");
        let head = playerInfo == null ? null : playerInfo.getChildByName("Head");
        if(head == null || !cc.isValid(head))
        {
            this.HideBettingSpotlight();
            return;
        }

        let targetWorld = head.convertToWorldSpaceAR(cc.v2(0, 0));
        let targetLocal = this.bettingSpotlight.parent.convertToNodeSpaceAR(targetWorld);
        let delta = targetLocal.sub(this.bettingSpotlight.position);
        let distance = delta.mag();
        if(distance <= 1)
        {
            this.HideBettingSpotlight();
            return;
        }

        // 节点锚点位于素材底边，光轴沿局部+Y从牌桌中心伸向玩家；PNG顶部是朝向玩家的宽端。
        // 用头像中心的真实距离缩放，使宽端中心精确落在当前操作玩家头像中心。
        let targetAngle = this.NormalizeSpotlightAngle(Math.atan2(-delta.x, delta.y) * 180 / Math.PI);
        // 素材朝玩家的一端有渐隐区。让渐隐开始处（而不是完全透明的图片顶边）
        // 落到头像中心，这样不同座位会按各自真实距离拉伸，实体光线能到达头像，
        // 剩余柔光再穿过头像自然消失。
        let visibleBaseHeight = Math.max(1, this.bettingSpotlightBaseHeight - this.bettingSpotlightFadeLength);
        let targetScaleY = distance / visibleBaseHeight;
        let targetPlayerID = player.info.strUserID;
        let wasVisible = this.bettingSpotlight.active && this.bettingSpotlight.opacity > 0;
        let samePlayer = this.bettingSpotlightPlayerID == targetPlayerID;
        let sameTarget = samePlayer
            && this.GetSpotlightAngleDistance(targetAngle, this.bettingSpotlightTargetAngle) < 0.5
            && Math.abs(targetScaleY - this.bettingSpotlightTargetScaleY) < 0.002;

        // 同一操作玩家经常会在一次0.28秒旋转期间收到多条状态或倒计时消息。
        // 这些重复刷新不能 stopAllActions，否则光柱会永久停在旋转的中间角度。
        if(wasVisible && sameTarget)
            return;

        this.bettingSpotlight.stopAllActions();
        this.bettingSpotlight.active = true;
        this.bettingSpotlightPlayerID = targetPlayerID;
        this.bettingSpotlightTargetAngle = targetAngle;
        this.bettingSpotlightTargetScaleY = targetScaleY;
        let motionSerial = ++this.bettingSpotlightMotionSerial;

        if(!wasVisible)
        {
            this.bettingSpotlight.angle = targetAngle;
            this.bettingSpotlight.scaleX = 1;
            this.bettingSpotlight.scaleY = targetScaleY;
            this.bettingSpotlight.opacity = 0;
            this.bettingSpotlight.runAction(cc.fadeTo(0.16, 176));
            return;
        }

        // 同一玩家仍在操作但布局刚发生变化时直接校准，避免为很小的反向位移
        // 绕牌桌旋转一整圈；普通重复消息已经在上面的 sameTarget 分支返回。
        if(samePlayer)
        {
            this.bettingSpotlight.angle = targetAngle;
            this.bettingSpotlight.scaleX = 1;
            this.bettingSpotlight.scaleY = targetScaleY;
            this.bettingSpotlight.opacity = 176;
            return;
        }

        let currentAngle = this.NormalizeSpotlightAngle(this.bettingSpotlight.angle);
        this.bettingSpotlight.angle = currentAngle;
        let counterClockwiseDelta = (targetAngle - currentAngle + 360) % 360;
        if(counterClockwiseDelta < 0.5)
            counterClockwiseDelta = 0;

        let duration = counterClockwiseDelta > 0 ? 0.28 : 0.12;
        // Creator 2.4.13 的 cc.rotateBy 构造函数会把传入角度取反；这里传负值，
        // 才能让 Node.angle 按上面算出的正向增量持续逆时针旋转。
        let rotate = cc.rotateBy(duration, -counterClockwiseDelta).easing(cc.easeSineInOut());
        let resize = cc.scaleTo(duration, 1, targetScaleY).easing(cc.easeSineInOut());
        let keepVisible = cc.fadeTo(duration, 176);
        let settle = cc.callFunc(()=>{
            if(motionSerial != this.bettingSpotlightMotionSerial || this.bettingSpotlightPlayerID != targetPlayerID || this.bettingSpotlight == null || !cc.isValid(this.bettingSpotlight))
                return;
            this.bettingSpotlight.angle = targetAngle;
            this.bettingSpotlight.scaleX = 1;
            this.bettingSpotlight.scaleY = targetScaleY;
            this.bettingSpotlight.opacity = 176;
        });
        this.bettingSpotlight.runAction(cc.sequence(cc.spawn(rotate, resize, keepVisible), settle));
    }

    private HideBettingSpotlight(immediately:boolean = false)
    {
        this.bettingSpotlightPlayerID = "";
        this.bettingSpotlightMotionSerial++;
        if(this.bettingSpotlight == null || !cc.isValid(this.bettingSpotlight))
            return;

        this.bettingSpotlight.stopAllActions();
        if(immediately || !this.bettingSpotlight.active)
        {
            this.bettingSpotlight.opacity = 0;
            this.bettingSpotlight.active = false;
            return;
        }

        this.bettingSpotlight.runAction(cc.sequence(
            cc.fadeTo(0.14, 0),
            cc.callFunc(()=>{
                if(this.bettingSpotlightPlayerID == "" && this.bettingSpotlight != null && cc.isValid(this.bettingSpotlight))
                    this.bettingSpotlight.active = false;
            })
        ));
    }

    private NormalizeSpotlightAngle(angle:number):number
    {
        return (angle % 360 + 360) % 360;
    }

    private GetSpotlightAngleDistance(first:number, second:number):number
    {
        let difference = Math.abs(this.NormalizeSpotlightAngle(first) - this.NormalizeSpotlightAngle(second));
        return Math.min(difference, 360 - difference);
    }

    public OnDismissInfo(strMsg:string)
    {      
        //解析并设置内容
        let data = JSON.parse(strMsg);
        let arrayDisList = data["DismissInfo"];
        for (let i = 0; i < arrayDisList.length; i++)
        {
            let one = arrayDisList[i];
            let nSitNum = Number(one["num"].toString());
            let strID = one["id"].toString();

            if (this.arrayInfo.length <= 0)
                break;
            if(nSitNum>8) //过滤掉999的人
                continue;
            //定位并设置内容
            let player = this.arrayInfo[nSitNum];
            player.game_command = one["status"].toString();
            this.mapID2DismisInfo[strID] = player.game_command;
        }

        //解析请求状态
        let strRootState = data["room_status"].toString();
        let countdown = data["countdown"].toString();
        if (strRootState == "要求_解散_状态") //弹出面板
        {

        }
        else if (strRootState == "游戏_状态" || strRootState == "有人_状态") //关闭面板继续游戏
        {

        }
        else if (strRootState == "关闭_状态")
        {
            //直接返回大厅了，不用等
            this.PrepareLeaveRoom();
            GameDataManager.getAccount().roomID = "";
            GameDataManager.getAccount().reqStopGame();
            GameDataManager.getAccount().reqLeaveRoom();

            UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);
            KBEngine.Event.fire("onGoToMain");
            //GameDataManager.Instance.curScenseCtl.ShowPanel("panelMain", ShowPanelMode.CloseOther);
        }
        else if (strRootState == "结算_状态")
        {
            //等待playlist进入结算
        }

    }

    OnUpdatePlayerList(strMsg:string, replay:boolean = false)
    {
        if(this.bLeavingRoom)
            return;
        let maxWinPlayer:DrhPlayerInfo = null;
        let data = JSON.parse(strMsg)
        if(data === null)
        {
            Debug.Log("PlayList 解析失败！");
            return;
        }

        // Reject another room before any fields (including clock/state) are mutated.
        const currentRoomID = String(GameDataManager.getAccount().roomID || "");
        const incomingRoomID = data["room_id"] == null ? "" : String(data["room_id"]);
        if (currentRoomID !== incomingRoomID && !(currentRoomID === "0" && data["GameStatus"] === "end"))
            return;

        let nMaxNum = -99999;
        //房间游戏状态
        this.strGameState = data["GameStatus"].toString();
        if (data.hasOwnProperty("creater_id"))
        {
            this.strCreatorID = data["creater_id"].toString();
        }
        if (data.hasOwnProperty("club_id"))
        {
            this.strClubID = data["club_id"].toString();
        }

        let strSet = GameDataManager.getAccount().roomSetting;
        let strSelfID = GameDataManager.getAccount().guuid;


        if (data.hasOwnProperty("creator_name"))
        {
            this.strCreatorName = data["creator_name"];
        }
        //消息来源房间号；通过当前房间校验后再写入，避免迟到的旧房PlayerList污染上下文。
        let strPlayerListRoomID = "";
        if (data.hasOwnProperty("room_id"))
        {
            strPlayerListRoomID = data["room_id"].toString();
        }
        let nTimeCountDown = 0;
        if(data.hasOwnProperty("ready_countdown"))
        {
            nTimeCountDown = Number(data["ready_countdown"].toString())
        }

        if(data.hasOwnProperty("start_round_time"))
        {
            this.strStartTime = data["start_round_time"].toString();
        }
        if (data.hasOwnProperty("end_round_time"))
        {
            this.strEndTime = data["end_round_time"].toString();
        }
        if(data.hasOwnProperty("a_h_m_w"))
        {
            Tool.ClearArray(this.arraySited);            
            let jSitedList = data["a_h_m_w"];
            for(let i=0;i<jSitedList.length;i++)
            {
                this.arraySited.push(jSitedList[i].toString());
            }
        }
        if (data.hasOwnProperty("a_p_n_m"))
        {
            Tool.ClearArray(this.arrayHisIn);            
            let jSitedList = data["a_p_n_m"];
            for (let i = 0; i < jSitedList.length; i++)
            {
                this.arrayHisIn.push(jSitedList[i].toString());
            }
        }
        if (data.hasOwnProperty("game_end_time"))
        {
            this.game_end_time = data["game_end_time"];
        }

        if(data.hasOwnProperty("reward_pool"))
        {
            this.lastRewardPool = data["reward_pool"].toString();
        }
        if(data.hasOwnProperty("total_reward_money"))
        {
            let strJiang = data["total_reward_money"].toString();
            this.lastTotalRewardMoney = strJiang;
            this.UpdateCurJiangChi(strJiang, this.ReadRewardOn(data));
            this.RequestJackpotConfig();
        }

        let strRoomID = GameDataManager.getAccount().roomID;
        if (strRoomID != strPlayerListRoomID)
        {
            if(strRoomID == "0" && this.strGameState == "end")
            {
                this.GetPlayerCtlByID(0).ShowCmdPad(false, 0);

               // GameDataManager.getAccount().reqSetProperty("roomType", "");

                UIManager.getInstance().closePanelByName("panelDissolveDrh");
                UIManager.getInstance().closePanelByName("panelDrhOverView");

                let arrayParam = new Array<string>();
                arrayParam.push(strRoomID);
                arrayParam.push(this.strRoomName);
                arrayParam.push(this.strRoomDipi);
                arrayParam.push(this.strRoomTime);
                UIManager.getInstance().showPanel("panelDrhClubEnd",ShowPanelMode.Cover,"",arrayParam);                

                Tool.GetChild(this.node,"RoomFrame/ConfigMain").active = false;                
            }
            Debug.Log("跳出list1");
            return;
        }
        this.strMsgRoomID = strPlayerListRoomID;
        if (!replay && !this.roomClockSuspended && this.roomClockConnected) {
            const started = data["GameStatus"] !== "end" &&
                (data["GameStatus"] === "running" || Number(data["round_count"]) > 0);
            if (!started || data.hasOwnProperty("game_end_time"))
                this.roomCountdown.sync(data["game_end_time"], started, this.RoomClockNow(), Date.now());
            this.RefreshRoomCountdown();
        }
        QueueMatchManager.getInstance().rememberEnteredRoom(strPlayerListRoomID);

        if (this.bShowOverAnimate) //动画过程中不处理内容
        {
            this.strLastDelayMsg = strMsg;
            Debug.Log("跳出list2");
            return;
        }

        let nRealPlayerCount = 0; //真实玩家(排除留坐玩家)
        let mapUpdateList = new Map<number, DrhPlayerInfo>();
        //用户信息处理
        let arrayJsonPlayer = data["Players"];
        if(arrayJsonPlayer.length!= this.nLastPlayerCount)
        {
            //玩家人数发生变化，重新校验下GPS信息
            this.playingView.UpdateGPSInfo();
        }
        this.nLastPlayerCount = arrayJsonPlayer.length;
        for (let i = 0; i < arrayJsonPlayer.length; i++)
        {
            let one = arrayJsonPlayer[i];
            let player = new DrhPlayerInfo();

            let nSitNum = Number(one["num"].toString());
            mapUpdateList.set(nSitNum, player);

            player.nSitNum = nSitNum;
            player.strUserID = one["id"].toString();
            if (player.strUserID == "init") //此位置当前没人
            {
                this.arrayInfo[player.nSitNum] = player;
                //复位当前个人信息(除座位号)
                player.ResetAll(true);
                continue;
            }

            //在线离线信息
            if (one.hasOwnProperty("client_death"))
            {
                player.strDeadState = one["client_death"].toString();
            }

            //用户当前游戏状态
            let strState = one["status"].toString();
            player.emState = this.GetStateFromString(strState);

            //解析基本用户信息
            player.strUserName = one["name"].toString();
            player.strSex = one["sex"].toString();
            if(one.hasOwnProperty("photo"))
            {
                player.strPhoto = ImageManager.getInstance().NormalizeAvatarIndex(one["photo"]);
            }
            player.nGoldNum = Number(one["gold"].toString());
            player.nDiamondNum = Number(one["stone"].toString());
            if (one.hasOwnProperty("ip"))
            {
                player.strIP = one["ip"];
            }

            if(one.hasOwnProperty("auto_ready"))
            {
                player.auto_ready = one["auto_ready"].toString();
            }

            if(one.hasOwnProperty("remark"))
            {
                player.remark = one["remark"];
            }

            if(one.hasOwnProperty("site_countdown"))
            {
                player.site_countdown = one["site_countdown"].toString();
            }
            if(one.hasOwnProperty("is_can_return"))
            {
                player.is_can_return = one["is_can_return"].toString();
            }
            if(one.hasOwnProperty("req_club_id"))
            {
                player.req_club_id = one["req_club_id"].toString();
                if(player.strUserID == GameDataManager.getAccount().guuid)
                    setMyRoomClubId(player.req_club_id);
            }


            //解析总结
            player.total_score = one["total_score"].toString();
            let nTotleScore = Number(player.total_score);
            if (nTotleScore > nMaxNum)
            {
                nMaxNum = nTotleScore;
                maxWinPlayer = player;
            }
            player.begin_score = one["init_money"].toString();
            player.nGoldNum = Number(one["money_score"].toString());

            //如果是本人，则更新自己所在位置
            if (player.strUserID == GameDataManager.getAccount().guuid)
            {
                this.nSelfIndex = nSitNum;
                GameDataManager.getInstance().nSelfPlayerSit = nSitNum;                
            }

            //设置解散信息
            if (this.mapID2DismisInfo.has(player.strUserID))
            {
                player.game_command = this.mapID2DismisInfo.get(player.strUserID);
            }

            //保存数据
            this.arrayInfo[nSitNum] = player;

            if(player.site_countdown == "0")
            {
                nRealPlayerCount++;
            }
        }

        //设置大赢家
        if (maxWinPlayer != null)
        {
            maxWinPlayer.totale_win = "1";
        }
        
        this.bGuanzhanMode = true;

        
        //绑定玩家数据到组件
        //PlayerList是座位关系的全量快照，重建前清理旧房或旧座位映射。
        this.mapID2PlayerCtl.clear();
        let nTemp = this.nSelfIndex;
        for (let i = 0; i < this.arrayPlayer.length; i++)
        {
            //如果已经绑定过数据且是同一个人则只更新基本信息
            if (this.arrayPlayer[i].info != null && this.arrayPlayer[i].info.strUserID == this.arrayInfo[nTemp].strUserID)
            {
                let oldAvatarIndex = this.arrayPlayer[i].info.strPhoto;
                //部分旧版PlayerList不带photo，保留已经查询到的头像序号。
                if(this.arrayInfo[nTemp].strPhoto == "")
                    this.arrayInfo[nTemp].strPhoto = oldAvatarIndex;
                this.arrayPlayer[i].info.BaseClone(this.arrayInfo[nTemp]);
                if(this.arrayPlayer[i].info.strPhoto != "" && this.arrayPlayer[i].info.strPhoto != oldAvatarIndex)
                {
                    ImageManager.getInstance().SetLocalAvatar(
                        this.arrayPlayer[i].GetImgCtl(),
                        this.arrayPlayer[i].info.strPhoto,
                        this.arrayPlayer[i].info.strUserID
                    );
                }
            }
            else
            {
                this.arrayPlayer[i].info = this.arrayInfo[nTemp];
                this.arrayPlayer[i].info.bClone = false;
                let img = this.arrayPlayer[i].GetImgCtl();

                //先显示本地头像1，收到字段序号后再切换到对应本地头像。
                ImageManager.getInstance().SetLocalAvatar(img,"1");
                
                let hasAvatar = ImageManager.getInstance().GetImageByName(
                    this.arrayPlayer[i].info.strUserID,
                    this.arrayPlayer[i].info.strPhoto,
                    img
                );
                if (this.arrayPlayer[i].info.strPhoto == "")
                {
                    // PlayerList没有photo时，即使本地缓存命中也必须刷新一次。
                    // 否则用户ID曾缓存为头像1后，新入座将永远跳过服务端查询。
                    ImageManager.getInstance().AddWaitFreshImage2Catch(this.arrayPlayer[i].info.strUserID, img);
                }
                else if (!hasAvatar)
                {
                    ImageManager.getInstance().AddWaitFreshImage2Catch(this.arrayPlayer[i].info.strUserID, img);
                }

                if (i == 0) //自己坐下了，需要更新全量
                {
                    GameDataManager.getAccount().reqGetFullMessage();
                    let strUserID = GameDataManager.getAccount().guuid;
                    if (this.arrayPlayer[i].info.strUserID == strUserID)
                        this.GetPlayerCtlByID(0).PlayAudio(0, "坐下");
                }
            }

            //检测玩家是否存在更新，如果不存了，需要复位玩家信息
            if (!mapUpdateList.has(nTemp))
            {
                this.arrayPlayer[i].info.strUserID = "init";
            }

            if (++nTemp >= this.MAX_PLAYER)
                nTemp -= this.MAX_PLAYER;

            //设置每个玩家的位置定义
            if (i == 0)
                this.arrayPlayer[i].playerPos = PlayerPos.self;
            else
                this.arrayPlayer[i].playerPos = PlayerPos.other;

            //更新座位映射
            if(this.arrayPlayer[i].info.strUserID != "init")
                this.mapID2PlayerCtl.set(this.arrayPlayer[i].info.nSitNum, this.arrayPlayer[i]);

            if (this.arrayPlayer[i].info.emState == PlayerState.ready/* || arrayPlayer[i].info.emState == PlayerState.init*/)
            {
                this.arrayPlayer[i].info.ResetGameInfo();
            }

            if (strSelfID == this.arrayPlayer[i].info.strUserID && this.arrayPlayer[i].info.emState != PlayerState.init)
                this.bGuanzhanMode = false;
        }


        this.game_round = data["game_round"].toString();
        this.round_count = data["round_count"].toString();
        // 局号变大说明已经开新的一手，上一手的结算标记必须复位，
        // 否则预约退房 / 站起等判定会把这个新开的牌局当成本手已打完。
        const nRoundNow = Number(this.round_count);
        if(isFinite(nRoundNow) && nRoundNow > this.nLastRoundCount)
        {
            this.nLastRoundCount = nRoundNow;
            this.bRoundSettled = false;
        }

        
        this.playingView.setRoomInfo();


        if(arrayJsonPlayer.length <4 && this.round_count == "0")
        {
            this.node.getChildByName("等待开局提示").active = true;
        }
        else
        {
            this.node.getChildByName("等待开局提示").active = false;
        }


        //更新当前玩家基本信息
        this.UpdateAllUserShowInfo();
        this.UpdateSitInfo();
        this.playingView.OnPlayerListUpdatedForPreSit();

        //准备阶段如果房间列表中没有自己则显示坐下
        let bFind = false;
        let nUserCount = 0;

        this.arrayPlayer.forEach((one,idx,array)=>{
            if (one.info.strUserID == strSelfID)
            {
                bFind = true;
            }
            if (one.info.strUserID != "init")
            {
                nUserCount++;
            }
        },this);

        //如果没有坐下则复位自己位置为旁观
        if (strSelfID != this.GetPlayerCtlByID(0).info.strUserID)
        {
            GameDataManager.getInstance().nSelfPlayerSit = 999;            
        }


        //处理房间状态，并做出对应动作
        //牌局进行中：上一局的清桌状态必须解除，否则新一局的牌会被自己藏起来
        if (this.strGameState == "running")
        {
            this.CancelHideRoundCards();
            for (let player of this.arrayPlayer)
            {
                if (player != null)
                    player.ShowRoundCardsHandArea();
            }
        }
        if (this.strGameState == "init") //还有人没有准备
        {
            //复位游戏标记
            this.bIsGamePlaying = false;
            this.ClearCoin();
            
            this.nTimeLeft = nTimeCountDown;

            //回到等待开局说明本局已经结束；人数不足时下一局不会开，
            //兜底排一次清桌（结算动画那条路没走到时靠这里）
            this.ScheduleHideRoundCards();
        }
        else if (this.strGameState == "ready") //当前所有人都准备好了
        {
            this.strLastDelayMsg = "";
            this.StartGame();
        }
        else if (this.strGameState == "running" && this.bIsGamePlaying) //游戏中(自己已经进入)
        {

        }
        else if (this.strGameState == "running" && !this.bIsGamePlaying) //游戏中（自己还没进入）处理掉线恢复或者加入了已经开始游戏的房间
        {
            this.ClearCoin();
            //获取下全量
            if (!this.bIsGamePlaying)
                GameDataManager.getAccount().reqGetFullMessage();
            this.bIsGamePlaying = true;            
        }
        else if (this.strGameState == "end")
        {
            this.GetPlayerCtlByID(0).ShowCmdPad(false, 0);

           // GameDataManager.getAccount().setDefinedProperty("roomType", "");
            UIManager.getInstance().closePanelByName("panelDissolveDrh");
            UIManager.getInstance().closePanelByName("panelDrhOverView");

            let arrayParam = new Array<string>();
            arrayParam.push(strRoomID);
            arrayParam.push(this.strRoomName);
            arrayParam.push(this.strRoomDipi);
            arrayParam.push(this.strRoomTime);
            
            Tool.GetChild(this.node,"ConfigMain").active = false;            
            
            UIManager.getInstance().showPanel("panelRecordInfo",ShowPanelMode.Cover,strRoomID);
        }
        // 切牌入口仅在本局游戏进行中且自己已入座时可见；旁观/等待/结算阶段一律收起。
        const cutCardBtn = Tool.GetChild(this.node, "RoomFrame/切牌");
        if (cutCardBtn != null && (this.strGameState != "running" || strSelfID != this.GetPlayerCtlByID(0).info.strUserID))
        {
            cutCardBtn.active = false;
        }
        this.RequestBettingSpotlightRefresh();
    }

    //更新所有玩家基本信息
    UpdateAllUserShowInfo()
    {
        this.arrayPlayer.forEach((item,idx,array)=>{
            item.UpdateUserInfo();
        },this);
    }

    public GetPlayerCtlByID(nIndex:number):DrhPlayerLogic
    {
        return this.arrayPlayer[nIndex];
    }

    /**
     * 芒果分类行和皮池行是牌桌公共显示。
     * 优先使用本地账号对应的玩家；旁观或本地未入座时，回退到数组中第一个有效座位，
     * 不能简单依赖 PlayerPos.self，因为该位置可能没有玩家数据。
     *
     * 这两行只在收到 当前_玩家_消息 时刷新，所以数据源必须是「本手会产生消息的座位」：
     * 起立围观时自己的座位还留着（本手没结束前仍在 PlayerList 里）、留坐位、
     * 离线位都收不到这条消息，绑在它们身上公共行就永久停在旧值上。
     */
    public IsSharedMangDisplaySource(player:DrhPlayerLogic):boolean
    {
        if(player == null || this.arrayPlayer == null || this.arrayPlayer.length <= 0)
            return false;

        let source = this.GetSharedMangDisplaySource();
        if(source == null)
        {
            //所有座位都不在局中（例如全房留坐）：退回「第一个有人的座位」，
            //至少让公共行还能跟着消息刷新，不要直接放弃。
            for(let one of this.arrayPlayer)
            {
                if(one != null && one.info != null && one.info.strUserID != "" && one.info.strUserID != "init")
                {
                    source = one;
                    break;
                }
            }
        }
        if(source != null)
            return source == player;

        // PlayerList 尚未到达时保留原始首位作为临时显示源，避免公共行完全不刷新。
        return this.arrayPlayer[0] == player;
    }

    /** 公共芒果/皮池行的数据源：本人座位优先，其次第一个在局中的座位；都不在局中返回 null。
     *  先按严格口径挑（连起立保留的座位都排除），挑不到再放宽，避免某个字段口径不符时整行冻死。 */
    private GetSharedMangDisplaySource():DrhPlayerLogic
    {
        let source = this.PickSharedMangSource(true);
        if(source == null)
            source = this.PickSharedMangSource(false);
        return source;
    }

    private PickSharedMangSource(bStrict:boolean):DrhPlayerLogic
    {
        let account = GameDataManager.getAccount();
        let strSelfID = account != null && account.guuid != null ? account.guuid.toString() : "";
        if(strSelfID != "" && strSelfID != "init")
        {
            for(let one of this.arrayPlayer)
            {
                if(one != null && one.info != null && one.info.strUserID == strSelfID)
                {
                    //自己在局中就用自己；起立围观/留坐时不能占住这个数据源。
                    if(this.IsSeatInRound(one, bStrict))
                        return one;
                    break;
                }
            }
        }

        for(let one of this.arrayPlayer)
        {
            if(this.IsSeatInRound(one, bStrict))
                return one;
        }
        return null;
    }

    /** 该座位本手还会不会收到 当前_玩家_消息：已入座、没起立/没留坐/没离线。
     *  统一用「排除法」，未知状态一律当作在局中，避免服务端新增状态值时把所有人排掉。 */
    public IsSeatInRound(player:DrhPlayerLogic, bStrict:boolean = true):boolean
    {
        if(player == null || player.info == null)
            return false;
        let info = player.info;
        if(info.strUserID == "" || info.strUserID == "init")
            return false;
        //起立围观时座位会被保留、is_can_return 置 True，本手不再产生玩家消息。
        //放宽口径时忽略这条，只留状态和留坐倒计时两个判据。
        if(bStrict && info.is_can_return == "True")
            return false;
        //site_countdown 非 0 是留坐倒计时，同样不产生本手消息
        if(info.site_countdown != null && info.site_countdown != "" && info.site_countdown != "0")
            return false;
        if(info.emState == PlayerState.init || info.emState == PlayerState.offline || info.emState == PlayerState.leave)
            return false;
        return true;
    }
   //转换字符串到玩家状态
   public GetStateFromString(strState:string):PlayerState
   {
       let psReturn = PlayerState.init;
       switch (strState)
       {
           case "init":
               psReturn = PlayerState.init;
               break;
           case "ready":
               psReturn = PlayerState.ready;
               break;
           case "running":
               psReturn = PlayerState.running;
               break;
           case "offline":
               psReturn = PlayerState.offline;
               break;
           case "leave":
               psReturn = PlayerState.leave;
               break;
       }
       return psReturn;
   }
   public UpdateSitInfo()
   {
       let transRoot = this.node.getChildByName("坐下控制");

        transRoot.children.forEach((one,nPos,array)=>{
            if (this.arrayPlayer[nPos].info.strUserID == "init")
            {
                one.active = true;
            }
            else
            {
                one.active = false;
            }
        },this);
   }
   public ClearCoin()
   {
       let transGold = this.node.getChildByName("goldshow");
       if (transGold != null)
       {
            transGold.removeAllChildren();
       }
   }
   public StartGame()
   {
       //进入游戏标记打开
       this.bIsGamePlaying = true;
       //新的一手开始，上一手的结算标记复位
       this.bRoundSettled = false;
       this.bettingSpotlightCardsDealt = false;
       this.bettingSpotlightActionPlayer = null;
       this.HideBettingSpotlight(true);
       this.ClearCoin();

       //下一局已经开始，取消上一局的清桌倒计时并恢复手牌区
       this.CancelHideRoundCards();
       for (let player of this.arrayPlayer)
       {
           if (player != null)
           {
               player.SetWinnerFire(false);
               player.ShowRoundCardsHandArea();
           }
       }
   }

   /**
    * 排一次清桌倒计时：上一局结束后 roundCardsHideDelay 秒内没开下一局，就把桌面上的牌收起。
    * 人数不足导致下一局不开时，界面不该一直停在上一局摊牌的状态。
    */
   public ScheduleHideRoundCards()
   {
       if (this.bLeavingRoom || this.roundCardsHideArmed)
           return;
       this.roundCardsHideArmed = true;
       let serial = ++this.roundCardsHideSerial;
       this.scheduleOnce(()=>{
           if (serial != this.roundCardsHideSerial)
               return;
           this.roundCardsHideArmed = false;
           if (this.bLeavingRoom)
               return;
           //已经开始下一局就不动，牌由新一局自己刷新
           if (this.strGameState == "running")
               return;
           this.HideRoundCardsOnTable();
       }, this.roundCardsHideDelay);
   }

   /** 下一局开始时取消清桌，避免新一局的牌被误收。 */
   public CancelHideRoundCards()
   {
       this.roundCardsHideArmed = false;
       this.roundCardsHideSerial++;
   }

   /** 把本局留在桌面上的牌全部收起。 */
   public HideRoundCardsOnTable()
   {
       if (this.bLeavingRoom)
           return;
       for (let player of this.arrayPlayer)
       {
           if (player != null)
           {
               player.SetWinnerFire(false);
               player.HideRoundCards();
           }
       }
   }
    //状态机消息处理
    public OnServerPlayEvent(strMsg:string)
    {
        if(this.bLeavingRoom)
            return;
        let data = JSON.parse(strMsg);        
        //定位这消息给谁的
        let nSitNum = Number(data["player_number"].toString());
        if (nSitNum >= 0 && this.mapID2PlayerCtl.size > 0)
        {
            let one = this.mapID2PlayerCtl.get(nSitNum)
            if(one == null || one == undefined)
                return
            this.mapID2PlayerCtl.get(nSitNum).DeelMsg(data);
            //每条状态消息之后兜一次下注位：带分结束/下注事件都不刷新显示，只能靠这里对齐
            this.RepairBetShowGuards();
        }
    }

    /** 下注位保护性自愈：把 info 里的真实下注额同步到显示上，覆盖三类脏显示——
     *  「芒N」残留、该显示却空着、显示的还是旧数字。
     *  为什么每条消息扫全部座位：下注位原本只在「东家_下注_事件」和投芒动画收尾时刷新，
     *  而「带分_结束_事件」分支是空的、庄家又永远不触发下注事件，某个人一旦错过那次收尾就再没有刷新点。
     *  RepairBetShowAfterDeal 内部有阶段闸门 + 不需要改就不写，全扫不会误伤。 */
    private RepairBetShowGuards()
    {
        if(this.bLeavingRoom || this.bRoundSettled)
            return;
        this.mapID2PlayerCtl.forEach((one:DrhPlayerLogic)=>{
            if(one == null || !cc.isValid(one.node) || one.info == null)
                return;
            one.RepairBetShowAfterDeal();
        });
    }

    //开始游戏结算前比牌
    public StartGameCompare(strOverType:string)
    {
        // 走到比牌就是这一手打完了（所有人都已结算），退出房间等功能据此判断本手结束。
        this.bRoundSettled = true;
        let strUserID = GameDataManager.getAccount().guuid;
        //显示结束看牌相关按钮
        
        if(this.GetPlayerCtlByID(0).info.strUserID == strUserID && !Tool.GetChild(this.GetPlayerCtlByID(0).node,"PlayerInfo/扩展状态").active && this.GetPlayerCtlByID(0).info.site_countdown == "0")
        {
            this.node.getChildByName("cmd6").active = true;
            let arrayBTN = this.node.getChildByName("cmd6").getComponentsInChildren(cc.Button);
            for(let btn of arrayBTN)
            {
                btn.interactable = true;  
                btn.node.opacity = 255;              
            }
        }

        this.bShowOverAnimate = true;
        let arrayEnd = new Array<cc.Vec2>();
        let arrayEndPlayer = new Array<DrhPlayerLogic>();
        let arrayWinnerFire = new Array<DrhPlayerLogic>();
        //先收起上一局的赢家火焰，再按本局结算结果重新播放
        for (let player of this.arrayPlayer)
        {
            if (player != null)
                player.SetWinnerFire(false);
        }
        //收钱到中间
        for (let player of this.arrayPlayer)
        {
            if (player.info.strUserID == "init" || player.info.emState != PlayerState.running)
                continue;
            player.Fly2MainAnimate();          
            player.ShowYiKanPai(false);
            if (player.info.is_win == "True")
            {
                arrayEnd.push(player.node.convertToWorldSpaceAR(player.node.getChildByName("PlayerInfo").position));
                arrayEndPlayer.push(player);
                //只有赢分大于 0 的赢家才播火焰环
                if (player.GetRoundWinScore() > 0)
                    arrayWinnerFire.push(player);
            }
        }
        this.PlayAudio("结算");

        this.scheduleOnce(()=>{
            if (arrayEndPlayer.length == 0)
            {            
                for (let player of this.arrayPlayer)
                {
                    if (player.info.strUserID == "init" || player.info.emState != PlayerState.running)
                        continue; 
                    arrayEnd.push(player.node.convertToWorldSpaceAR(player.node.getChildByName("PlayerInfo").position));
                    arrayEndPlayer.push(player);
                }
            }
            if(strOverType == "正")
            {
                //所有人翻牌
                for (let player of this.arrayPlayer)
                {
                    if (player.info.strUserID == "init" || player.info.emState != PlayerState.running || player.info.player_over_type == "弃" || player.info.player_over_type == "荒" || player.info.player_over_type == "花")
                        continue;
       
                    player.UpdateChePaiHand(1, false);
                    player.UpdateChePaiHand(2, false);   
                    player.ClearCoin();
                }
                //yield return new WaitForSeconds(0.4f);

                for (let player of this.arrayPlayer)
                {
                    if (player.info.strUserID == "init" || player.info.emState != PlayerState.running || player.info.player_over_type == "弃" || player.info.player_over_type == "荒" || player.info.player_over_type == "花")
                        continue;
                    player.ShowCardType(0, Tool.GetArrayRange(player.info.handCardEx,0,2), true, player.GetCardEndWinType(0), false);
                    
                }
                for (let player of this.arrayPlayer)
                {
                    if (player.info.strUserID == "init" || player.info.emState != PlayerState.running || player.info.player_over_type == "弃" || player.info.player_over_type == "荒" || player.info.player_over_type == "花")
                        continue;
                    if (player.info.handCardEx.length <= 2)
                    {
                        //异常情况
                        //如果有延迟消息，则处理下
                        if (this.strLastDelayMsg != "")
                        {
                            let strMsg = this.strLastDelayMsg;
                            this.strLastDelayMsg = "";
                            this.OnUpdatePlayerList(strMsg, true);
                        }
                        break;
                    }
                    player.ShowCardType(1,Tool.GetArrayRange(player.info.handCardEx,2,2), true, player.GetCardEndWinType(1), false);
                   
                }
            }   
    
      
            //飞金币到胜利方
            this.FlayCoin2Win2(arrayEnd);

            this.scheduleOnce(()=>{
                for(let one of arrayEndPlayer)
                {
                    if (one.info.strUserID == "init" || one.info.emState != PlayerState.running)
                        continue;
                    one.UpdateRoundScore(true);
                }
                //当局赢家头像火焰环：只给赢分大于 0 的赢家，贴着头像播放一遍后自动隐藏
                for(let one of arrayWinnerFire)
                {
                    if (one == null || !cc.isValid(one.node) || one.info.strUserID == "init" || one.info.emState != PlayerState.running)
                        continue;
                    one.SetWinnerFire(true);
                }
        
                
                this.GetPlayerCtlByID(0).node.color = cc.color(255,255,255,255);
        
                this.scheduleOnce(()=>{
                    this.bShowOverAnimate = false;
                    //如果有延迟消息，则处理下
                    if (this.strLastDelayMsg != "")
                    {
                        let strMsg = this.strLastDelayMsg;
                        this.strLastDelayMsg = "";
                        this.OnUpdatePlayerList(strMsg, true);
                    }
                    this.node.getChildByName("cmd6").active = false;

                    //本局结束（结算动画播完）开始 5 秒清桌倒计时：人数不足时下一局不会开，
                    //桌面上的牌不能一直留在上一局的状态
                    this.CancelHideRoundCards();
                    this.ScheduleHideRoundCards();

                },2);
        
                

            },0.3);           
    


        },0.6);
        
    }
    public audio:cc.AudioSource = null;
    public audio2:cc.AudioSource = null;
    public PlayAudio(strName:string)
    {
        
        let nEff =  Tool.GetConfigNumber("AudioEff",100);
        if (nEff > 0)
        {
            if (this.audio == null)
            {
                this.audio = this.node.getComponent(cc.AudioSource);
                if(this.audio == null)
                {
                    this.audio = this.node.addComponent(cc.AudioSource);       
                    this.audio.playOnLoad = false;             
                }
            }
            let strAuPath = "Audio/eff/"+strName;
            this.audio.volume = nEff / 100;

            cc.loader.loadRes(strAuPath,cc.AudioClip,(err,obj:cc.AudioClip)=>{
                if(!cc.isValid(this.node))
                    return;
                if(err)
                {
                    Debug.Error(err.message+err);
                    return null;
                }
                
                //this.audio.stop();
                this.audio.clip = obj;
                this.audio.play();
            });
        }
    }
    public PlayAudio2(strName:string)
    {
        
        let nEff =  Tool.GetConfigNumber("AudioEff",100);
        if (nEff > 0)
        {
            if (this.audio2 == null)
            {
                this.audio2 = this.node.getChildByName("BK").getComponent(cc.AudioSource);
                if(this.audio2 == null)
                {
                    this.audio2 = this.node.addComponent(cc.AudioSource);       
                    this.audio2.playOnLoad = false;             
                }
            }
            let strAuPath = "Audio/eff/"+strName;
            this.audio2.volume = nEff / 100;

            cc.loader.loadRes(strAuPath,cc.AudioClip,(err,obj:cc.AudioClip)=>{
                if(!cc.isValid(this.node))
                    return;
                if(err)
                {
                    Debug.Error(err.message+err);
                    return null;
                }
                
                //this.audio.stop();
                this.audio2.clip = obj;
                this.audio2.play();
            });
        }
    }
    //旋友圈模式飞金币
    public FlayCoin2Win2(arrayEnd:Array<cc.Vec2>)
    {
        let transSrc = Tool.GetChild(this.node,"RoomFrame/底分标记");
        transSrc.active = false;
        this.GetPlayerCtlByID(0).PlayAudio(0, "整理");
        for (let one of arrayEnd)
        {
            cc.loader.loadRes("Prefabs/drh/coin",(err,obj)=>{
                if(!cc.isValid(this.node))
                    return;
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                let add:cc.Node = cc.instantiate(obj);
                add.parent = this.node;
                add.position = this.node.convertToNodeSpaceAR(transSrc.convertToWorldSpaceAR(cc.v2(0,0)));
                let move = cc.moveTo(0.3,this.node.convertToNodeSpaceAR(one));
                let end = cc.callFunc(()=>{
                    add.destroy();                    
                },this);
                let action = cc.sequence(move,end);
                add.runAction(action);
            });
            
        }

    }


    public ThrowCard2Player(item:DrhPlayerLogic,arrayGet:Array<number>,bQiao:boolean = false)
    {
        if(this.bLeavingRoom || item == null || !cc.isValid(item.node))
            return;
        let spotlightDealSerial = this.BeginBettingSpotlightDealAnimation();
       
        let nPos = 0;
        let nAniCount = 0;
        //定位
        for (let i = 0; i < this.arrayPlayer.length; i++)
        {
            let one = this.arrayPlayer[i];
            if (one.info.strUserID == "init" || one.info.emState != PlayerState.running)
                continue;
            nAniCount++;
            if (one.info.strUserID == item.info.strUserID)
            {
                nPos = i;
            }
        }

        //每张牌之间的间隔，决定发牌节奏快慢（原 0.08 偏快，客户端反馈看不清落位）
        let fOneTime = 0.15;
        let arrayAction = Array<cc.ActionInstant>();
        //开始循环发牌(发几轮由服务器控制)
        for (let i=0;i<arrayGet.length;i++)
        {
            let nIndex = arrayGet[i];
            //开始发牌
            for (let j = nPos; j < this.arrayPlayer.length; j++)
            {
                let one = this.arrayPlayer[j];
                if (one.info.strUserID == "init" || (one.info.emState != PlayerState.running && one.info.emState != PlayerState.ready) || one.info.bei_shu_type == "-7" || one.info.site_countdown!="0")
                    continue;

                //额外校验是否需要发牌(避免给观战玩家发牌)
                if(item.info.all_start_player_name != "")
                {
                    if(item.info.all_start_player_name.indexOf(one.info.strUserID)<0)
                    {
                        continue;
                    }
                }
 
                arrayAction.push(cc.callFunc(()=>{
                    if(this.bLeavingRoom || one == null || !cc.isValid(one.node))
                        return;
                    const transHand = this.GetTransHand(one);
                    if(!cc.isValid(transHand))
                        return;
                    transHand.opacity = 255;
                    one.AnimateMoveOneCard(nIndex);
                    //发牌落到这个座位时兜一次：下注区空着或还停在「芒N」，用真实下注额顶掉
                    one.RepairBetShowAfterDeal();                    
                    
                }));

                arrayAction.push(cc.delayTime(fOneTime));
            }
            for (let j = 0; j < nPos; j++)
            {
                let one = this.arrayPlayer[j];
                if (one.info.strUserID == "init" || (one.info.emState != PlayerState.running && one.info.emState != PlayerState.ready) || one.info.bei_shu_type == "-7" || one.info.site_countdown != "0")
                    continue;
                
                //额外校验是否需要发牌(避免给观战玩家发牌)
                if(item.info.all_start_player_name != "")
                {
                    if(item.info.all_start_player_name.indexOf(one.info.strUserID)<0)
                    {
                        continue;
                    }
                }

                arrayAction.push(cc.callFunc(()=>{
                    if(this.bLeavingRoom || one == null || !cc.isValid(one.node))
                        return;
                    const transHand = this.GetTransHand(one);
                    if(!cc.isValid(transHand))
                        return;
                    transHand.opacity = 255;
                    one.AnimateMoveOneCard(nIndex);
                    //发牌落到这个座位时兜一次：下注区空着或还停在「芒N」，用真实下注额顶掉
                    one.RepairBetShowAfterDeal();                    
                    
                }));
                arrayAction.push(cc.delayTime(fOneTime));
            }
        }
        
        if(arrayAction.length <= 0)
        {
            this.CompleteBettingSpotlightDealAnimation(spotlightDealSerial);
            return;
        }
        // 每张牌位移动画为0.26秒，序列最后已有0.15秒间隔；补足尾帧后才允许聚光灯出现。
        arrayAction.push(cc.delayTime(0.11));
        arrayAction.push(cc.callFunc(()=>{
            this.CompleteBettingSpotlightDealAnimation(spotlightDealSerial);
        }));
        this.node.runAction(cc.sequence(arrayAction));

    }
    public OnClientDeath(strMsg:string)
    {
        this.ApplyClientConnectionState(strMsg, true);
    }
    public OnClientActive(strMsg:string)
    {
        this.ApplyClientConnectionState(strMsg, false);
    }
    private ApplyClientConnectionState(strMsg:string,bOffline:boolean)
    {
        if(this.bLeavingRoom)
            return;

        let data:any = null;
        try
        {
            data = JSON.parse(strMsg);
        }
        catch(e)
        {
            Debug.Log("忽略无法解析的玩家在线状态消息");
            return;
        }

        //新版增量消息必须带房间、玩家和座位上下文；旧格式直接忽略，等待PlayerList全量刷新。
        if(data == null || data["room_id"] == null || data["id"] == null || data["number"] == null)
            return;

        const account = GameDataManager.getAccount();
        if(account == null)
            return;

        const strEventRoomID = data["room_id"].toString();
        const strCurrentRoomID = account.roomID == null ? "" : account.roomID.toString();
        if(strEventRoomID == "" || strCurrentRoomID == "" || strEventRoomID != strCurrentRoomID)
            return;

        //牌桌必须已经收到过当前房间的PlayerList，避免切房期间用旧座位表处理新房消息。
        if(this.strMsgRoomID == "" || strEventRoomID != this.strMsgRoomID)
            return;

        //roomType为兼容扩展字段；服务端携带时只接受当前普通房类型。
        if(data["roomType"] != null && data["roomType"].toString() != "Custom")
            return;

        const nSitNum = Number(data["number"]);
        if(!isFinite(nSitNum) || Math.floor(nSitNum) != nSitNum || !this.mapID2PlayerCtl.has(nSitNum))
            return;

        const player = this.mapID2PlayerCtl.get(nSitNum);
        if(player == null || !cc.isValid(player.node) || player.info == null)
            return;

        const strPlayerID = data["id"].toString();
        if(strPlayerID == "" || player.info.strUserID != strPlayerID)
            return;

        //当前连接仍能收到消息时，本人不应被旧连接的ClientDeath标为离线。
        const strSelfID = account.guuid == null ? "" : account.guuid.toString();
        if(bOffline && strSelfID != "" && strPlayerID == strSelfID)
            return;

        player.info.strDeadState = bOffline ? "True" : "False";
        player.ShowHideOffline(bOffline);
    }
    public OnPlayerSay(strMsg:string)
    {
        let data = JSON.parse(strMsg);
        let nSitNum = data["number"];
        let strWord:string = data["word"];
        let nPos = strWord.indexOf(":");
        if(nPos>0 && nPos<4)
        {
            let strRealSit = strWord.substr(0,nPos);
            nSitNum = Number(strRealSit);
            strWord = strWord.substr(nPos + 1);
        }

        if (strWord.indexOf("@@语音@@") >= 0) //语音需要排队
        {
            MobileManager.getInstance().PreloadRecord(strWord.substr(6));
            this.Add2SayTemp(strMsg);
            return;
        }


        //文本消息特殊处理
        //处理文字消息        
        if (strWord.indexOf("@SS") == 0)
        {
            strWord = strWord.replace("@SS", "");

            let scroll = Tool.GetChild(this.node,"BK/聊天").getComponent(ScrollViewEx);

            scroll.node.active = true;

            this.unschedule(this.DelayCloseTalk);
            this.scheduleOnce(this.DelayCloseTalk,5);

            this.arrayTalkMsg.push(strWord);

            cc.loader.loadRes("Prefabs/聊天对象",(err,obj)=>{
                if(!cc.isValid(this.node) || !cc.isValid(scroll.node))
                    return;
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                let add:cc.Node = cc.instantiate(obj);
                add.parent = scroll.content;
                add.getComponent(cc.Label).string = strWord;
                
                if(scroll.content.childrenCount>10)
                {
                    scroll.content.children[0].destroy();
                    this.arrayTalkMsg.shift();
                }
                scroll.scrollToBottom(0.3);
            });
            return;
        }      
        if (nSitNum >= 0 && this.mapID2PlayerCtl.has(nSitNum))
        {

            this.mapID2PlayerCtl.get(nSitNum).OnChartMsg(strWord);
                     
        }
    }
    
    public DelayCloseTalk()
    {
        let scroll = Tool.GetChild(this.node,"BK/聊天").getComponent(ScrollViewEx);
        scroll.node.active = false;
    }

    public dtLastSay = new Date().getTime();
    //添加语音大缓存
    public Add2SayTemp(strMsg:string)
    {     
        this.arraySaySave.push(strMsg);
        let dtNow = new Date().getTime();

        //检查当前是否在录音，录音模式下GVOICE不允许下载
        if(this.node.getChildByName("TalkShow").active)
        {
            Debug.Log("正在录音，暂停播放");
            return;
        }

        if(!this.bSaying || (dtNow-this.dtLastSay)>10000)
        {
            this.OnePlaySay(this.arraySaySave.shift());
        }
        else
        {
            Debug.Log("有人在说话等待:"+(dtNow-this.dtLastSay).toString());
        }
    }
    public OnePlaySay(strMsg:string)
    {
        let data = JSON.parse(strMsg);
        let nSitNum = data["number"];
        let strWord:string = data["word"];
        let nPos = strWord.indexOf(":");
        if (nPos > 0 && nPos < 4)
        {
            let strRealSit = strWord.substr(0,nPos);
            nSitNum = Number(strRealSit);
            strWord = strWord.substr(nPos + 1);
        }

        if (nSitNum >= 0 && this.mapID2PlayerCtl.has(nSitNum))
        {
//            nLastSaySit = nSitNum;
            this.bSaying = true;
            this.mapID2PlayerCtl.get(nSitNum).OnChartMsg(strWord);
            let strID:string = this.mapID2PlayerCtl.get(nSitNum).info.strUserID;

            this.mapID2LastSay.set(strID,strMsg);
            
            this.dtLastSay = new Date().getTime();
        }
        else //围观的人不允许说话
        {

        }
    }
    //获取没人最后一条语音
    public GetPlayerLastSay(strID:string)
    {
        let strMsg = "";
        if(this.mapID2LastSay.has(strID))
        {
            strMsg = this.mapID2LastSay.get(strID);
        }
        return strMsg;
    }
    public OnPlayNextAudio(strParam:string)
    {
        this.CloseAllTalkPad();
        this.bSaying = false;
        if(this.arraySaySave.length>0)
        {
            this.OnePlaySay(this.arraySaySave.shift());
        }
    }
    public CloseAllTalkPad()
    {
        for(let one of this.arrayPlayer)
        {
            one.callbackStopTalk();
        }
    }

    //根据用户ID获取头像所在坐标G
    public GetPlayerHeadPosG(strID:string):cc.Vec2
    {
        for(let one of this.arrayPlayer)
        {
            if(one != null)
            {
                if(one.info.strUserID == strID)
                {
                    let find = Tool.GetChild(one.node,"PlayerInfo/Head");
                    if(find != null)
                    {
                        return find.convertToWorldSpaceAR(cc.v2(0,0));
                    }
                }
            }
        }
        return cc.Vec2.ZERO;
    }

    /**
     * 服务端明确下发奖池开关时优先使用；当前 PlayerList 未带该字段，
     * 关闭奖池时只是把 reward_pool / total_reward_money 置 0。
     */
    private ReadRewardOn(data:any):boolean
    {
        if (data == null) return null;
        return typeof data["reward_on"] === "boolean" ? data["reward_on"] : null;
    }

    private GetRoomRewardPoolKey():string
    {
        const account = GameDataManager.getAccount();
        let raw = account == null || account.roomSetting == null ? "" : String(account.roomSetting).trim();
        if (raw.indexOf("{{") === 0 && raw.lastIndexOf("}}") === raw.length - 2)
            raw = raw.slice(1, -1);
        if (raw === "") return "";
        let setting:any = null;
        try { setting = JSON.parse(raw); } catch (error) { return ""; }
        if (setting == null) return "";
        const unionId = setting.union_id == null ? "" : String(setting.union_id).trim();
        if (unionId !== "" && unionId !== "0") return unionId;
        const clubId = setting.club_id == null ? "" : String(setting.club_id).trim();
        if (clubId !== "" && clubId !== "0") return "club-" + clubId;
        return "";
    }

    private GetRoomClubId():string
    {
        const account = GameDataManager.getAccount();
        let raw = account == null || account.roomSetting == null ? "" : String(account.roomSetting).trim();
        if (raw.indexOf("{{") === 0 && raw.lastIndexOf("}}") === raw.length - 2)
            raw = raw.slice(1, -1);
        if (raw === "") return "";
        let setting:any = null;
        try { setting = JSON.parse(raw); } catch (error) { return ""; }
        if (setting == null || setting.club_id == null) return "";
        const clubId = String(setting.club_id).trim();
        return clubId !== "" && clubId !== "0" ? clubId : "";
    }

    /** 池主/运维可读开关；普通成员无权限时静默失败，回落到奖池金额判断。 */
    private RequestJackpotConfig()
    {
        if (!this.IsRoomClockClubRoom()) return;
        const roomID = String(GameDataManager.getAccount().roomID || "");
        if (roomID === "" || roomID === "0") return;
        if (this.jackpotConfigRequested && this.jackpotConfigRoomID === roomID) return;
        this.jackpotConfigRequested = true;
        this.jackpotConfigRoomID = roomID;
        const clubId = this.GetRoomClubId();
        const poolKey = this.GetRoomRewardPoolKey();
        let param = "{\"header\":\"获取_俱乐部_奖池_配置\",\"context\":\"" + this.jackpotConfigContext + "\"";
        if (clubId !== "")
            param += ",\"club_id\":\"" + clubId + "\"";
        if (poolKey !== "")
            param += ",\"pool_key\":\"" + poolKey + "\"";
        param += "}";
        GameDataManager.getAccount().reqHallCommand(param, this.jackpotConfigContext);
    }

    public OnHallCommand(nCode:number, param:string)
    {
        if (!param || param.indexOf(this.jackpotConfigContext) < 0) return;
        if (nCode !== 0x200 || !this.IsRoomClockClubRoom()) return;
        let msg:any = null;
        try { msg = JSON.parse(param); } catch (error) { return; }
        let data:any = msg ? (msg["result"] || msg["ret_result"] || msg) : null;
        if (typeof data === "string")
        {
            try { data = JSON.parse(data); } catch (error) { return; }
        }
        if (!data || typeof data["reward_on"] !== "boolean") return;
        const roomID = String(GameDataManager.getAccount().roomID || "");
        if (roomID === "" || roomID === "0" || roomID !== this.jackpotConfigRoomID) return;
        const expectedClub = this.GetRoomClubId();
        const actualClub = data["club_id"] == null ? "" : String(data["club_id"]);
        const expectedPool = this.GetRoomRewardPoolKey();
        const actualPool = data["pool_key"] == null ? "" : String(data["pool_key"]);
        const poolOk = expectedPool === "" || actualPool === "" || actualPool === expectedPool;
        const clubOk = actualClub !== "" && (expectedClub === "" || actualClub === expectedClub);
        if (actualClub !== "" ? (!poolOk && !clubOk) : !poolOk) return;
        this.jackpotSwitch = data["reward_on"];
        if (this.playingView != null)
            this.playingView.SetJackpotVisible(data["reward_on"]);
    }

    //更新奖池数据
    public UpdateCurJiangChi(strNum:string, rewardOn:boolean = null)
    {
        // 至少七格；仅补前导零，保留服务器原值的所有位数和精度。
        // 格子与数字共用位图字形，长金额整体缩小，不会跨格错位。
        let display = strNum == null ? "0" : String(strNum).trim();
        if (/^\d+$/.test(display))
        {
            while (display.length < 7) display = "0" + display;
        }
        const label = Tool.GetChild(this.node,"奖池条/num").getComponent(cc.Label);
        // 本字体每格 60×88。Creator 2.4 的 SHRINK 只检查字形中心，
        // 恰好多一格时会漏判；先用完整格宽计算字号，避免首尾越框。
        label.fontSize = Math.min(label.lineHeight,
            Math.floor(label.node.width * 88 / (Math.max(1, display.length) * 60) * 100) / 100);
        label.string = display;

        if (!this.IsRoomClockClubRoom())
        {
            this.jackpotSwitch = null;
            if (this.playingView != null)
                this.playingView.SetJackpotVisible(true);
            return;
        }

        if (rewardOn != null)
            this.jackpotSwitch = rewardOn;
        let enabled = this.jackpotSwitch;
        if (enabled == null)
            enabled = Number(display.replace(/,/g, "")) > 0;
        if (this.playingView != null)
            this.playingView.SetJackpotVisible(enabled);
    }

    //增加屏蔽语音
    public AddNoAudio(strID:string)
    {
        let bFind:boolean = false;
        for(let one of this.arrayNoAudio)
        {
            if(one == strID)
            {
                bFind = true;
                break;
            }
        }
        if(!bFind)
        {
            this.arrayNoAudio.push(strID);
        }
    }
    //删除屏蔽语音
    public RemoveNoAudio(strID:string)
    {
        for(let i=0;i<this.arrayNoAudio.length;i++)
        {
            let one = this.arrayNoAudio[i];
            if(one == strID)
            {
                this.arrayNoAudio.splice(i,1);
                break;
            }
        }
    }
    //查看是否屏蔽语音
    public CheckNoAudio(strID:string):boolean
    {
        for(let one of this.arrayNoAudio)
        {
            if(one == strID)
            {
                return true;
            }
        }
        return false;
    }
    public GetTransHand(player:DrhPlayerLogic):cc.Node
    {
        if(this.bLeavingRoom || player == null || !cc.isValid(player.node))
            return null;
        let transFind = null;
        //根据观战或打牌切换手牌
        if(player.playerPos == PlayerPos.self)
        {
            //自己需要知道是在观战还是打牌
            if(player.info.strUserID == this.strAccountUserID) //自己打牌
            {
                transFind = Tool.GetChild(player.node,"handstop/handcardlist");
                const transWatchHand = Tool.GetChild(player.node,"handstop/handcardlist2");
                if(cc.isValid(transFind))
                    transFind.active = true;
                if(cc.isValid(transWatchHand))
                    transWatchHand.active = false;
            }
            else //自己观战
            {

                transFind = Tool.GetChild(player.node,"handstop/handcardlist2");
                const transPlayHand = Tool.GetChild(player.node,"handstop/handcardlist");
                if(cc.isValid(transFind))
                    transFind.active = true;
                if(cc.isValid(transPlayHand))
                    transPlayHand.active = false;
            }
        }
        else
        {
            transFind = Tool.GetChild(player.node,"handstop/handcardlist");
        }
        return transFind;
    }
    //校验是否显示金币
    public CheckCoinShow()
    {

    }
}
