import UIPanelViewBase from "../common/UIPanelViewBase";
import panelGameOptimize from "./panelGameOptimize";
import panelReportPlayers from "./panelReportPlayers";
import GameDataManager from "../GameDataManager";
import UIManager from "../common/UIManager";
import { ClosePanelMode, RoomType, ShowPanelMode, CardInfo, PlayerState, PlayerPos, HHHH } from "../common/GameDef";
import Tool from "../common/Tool";
import Debug from "../common/Debug";
import DrhLogicMgr from "../logic/DrhLogicMgr";
import RoomCountdown from "../logic/RoomCountdown";
import GpsManager from "../logic/GpsManager";
import BuyinDisplay from "../common/BuyinDisplay";
import PKCardInfoScript from "../logic/PKCardInfoScript";
import DrhNameManager from "../logic/DrhNameManager";
import ImageManager from "../logic/ImageManager";
import MobileManager from "../mobile/MobileManager";
import ConfigManager from "../logic/ConfigManager";
import DrhPlayerLogic from "../logic/DrhPlayerLogic";
import ScrollViewEx from "../common/ScrollViewEx";
import QueueMatchManager, { QueueMatchSnapshot } from "../logic/QueueMatchManager";
import WebSceneLoader from "../common/WebSceneLoader";
import WebLoadingManager from "../common/WebLoadingManager";
import RoomInviteManager from "../logic/RoomInviteManager";
import DirectChatManager from "../logic/DirectChatManager";
import { jackpotAmount, jackpotTier, jackpotTime } from "../common/JackpotDisplay";
import { getAccountClubGold, isUnionRoom, normalizeRoomClubId, resolveMyRoomClubId, resolveRoomSettingClubId, resolveRoomSettingUnionId, withRoomClubId } from "../logic/RoomClubContext";

var KBEngine = require("kbengine");

const {ccclass, property} = cc._decorator;

/** 服务端 reward_card_bili 的固定键顺序；0 = 该牌型不派奖/不展示。 */
const JACKPOT_HAND_KEYS: string[] = ["天皇", "地皇", "朵皇", "朵朵", "丁二皇"];

@ccclass
export default class panelGameView extends UIPanelViewBase {

    /**
     * 牌局菜单 5 行版底板。
     * 菜单 2 列，按钮数会随「解散房间」（只有房主可见）在 8/9 之间变，
     * 也就是 4 行或 5 行，底板图和容器高度都要跟着换。
     * 4 行版就是 ConfigMain 上原本挂的那张（首次刷新时缓存）。
     */
    @property(cc.SpriteFrame)
    configMainRows5Frame:cc.SpriteFrame = null;

    private configMainRows4Frame:cc.SpriteFrame = null;

    /** 安全卫士弹窗（仅展示后台「封号管理」里配置的封禁人数与封禁名单）。 */
    private securityGuardRoot:cc.Node = null;
    private securityGuardMask:cc.Node = null;
    private securityGuardMainTab:cc.Node = null;
    private securityGuardListTab:cc.Node = null;
    private securityGuardTab0:cc.Node = null;
    private securityGuardTab1:cc.Node = null;
    private securityGuardScroll:cc.ScrollView = null;
    private securityGuardContent:cc.Node = null;
    private securityGuardRowTemplate:cc.Node = null;
    private securityGuardEmpty:cc.Node = null;
    private securityGuardCount30Label:cc.Label = null;
    private securityGuardCount3Label:cc.Label = null;
    private securityGuardCount30:number = 0;
    private securityGuardCount3:number = 0;
    private securityGuardEntries:any[] = [];
    private securityGuardDataLoaded:boolean = false;
    private securityGuardRequesting:boolean = false;

    private PAGE_PER_COUNT:number = 15;
    private gameLogic:DrhLogicMgr = null;

    private bBeginCuo:boolean = false;
    private bBeginDa:boolean = false;
    private transCmd2Cover:cc.Node = null;
    private vcCuoStartPos:cc.Vec2 = null;
    private bCuoRealShown:boolean = false;


    private transShow:cc.Node; //当前下分选择
    private transShowBegin:cc.Node; //开始位置
    private transShowEnd:cc.Node; //结束位置
    private txtCurDa:cc.Label;
    /** cmd1/大：上滑下注入口，update 里靠它判断拖拽中面板是否已被收起。 */
    private transDaBtn:cc.Node = null;
    private imgBattery:cc.ProgressBar;
    private txtBattery:cc.Label;
    /** 电量连点入口：记连击次数与上次点击时间，800ms 内点满 3 次打开牌局优化。 */
    private batteryTapCount:number = 0;
    private batteryTapAt:number = 0;
    /** BOSS 单点时延迟补发的「关闭检查」，给三连击留出判定窗口。 */
    private batteryTapTimer:any = null;

    private mapID2Gps = new Map<string,string>();

    private scrollGuanZhan:ScrollViewEx = null;
    private scrollHuiGu:ScrollViewEx = null;
    private paipuCounts:number[] = [0, 0, 0]; // 文字牌谱三轮各自条数（摘要统计用）
    private reviewCardBackFrame:cc.SpriteFrame = null; // 牌局回顾 V10 固定黑红金牌背
    private reviewFlipBtnFrame:cc.SpriteFrame = null; // 翻牌按钮常态底图
    private reviewFlipBtnDoneFrame:cc.SpriteFrame = null; // 翻牌按钮已翻牌态底图

    private GetReviewCardBackFrame():cc.SpriteFrame
    {
        if(this.reviewCardBackFrame == null)
        {
            let node = Tool.GetChild(this.node,"牌局回顾/V10资源/牌背");
            if(node != null)
            {
                let sprite = node.getComponent(cc.Sprite);
                if(sprite != null)
                    this.reviewCardBackFrame = sprite.spriteFrame;
            }
        }
        return this.reviewCardBackFrame;
    }

    public displayJC:dragonBones.ArmatureDisplay = null; //奖池动画
    public displayZP:dragonBones.ArmatureDisplay = null; //转盘结束动画
    public displayZPRun:dragonBones.ArmatureDisplay = null; //转盘结束动画

    public displayQP1:dragonBones.ArmatureDisplay = null; //切牌动画\
    public displayQP2:dragonBones.ArmatureDisplay = null; //切牌动画\
    public displayQP3:dragonBones.ArmatureDisplay = null; //切牌动画\
    /** 切牌动画三套牌背图集：0 为原图集，1/2 按当前牌背选择动态覆盖。 */
    private cutBackAtlasBase:dragonBones.DragonBonesAtlasAsset = null;
    private cutBackAtlasMap:any = {};
    private cutBackFrames:any = {};
    private cutBackCurrentKey:string = "";

    private scrollJCList:ScrollViewEx = null;
    private jackpotRecordVersion = 0;
    private jackpotVisible:boolean = true;
    private realtimeRecordVersion = 0;

    // 实时战绩：前半段是在座未结算玩家（接口一），后半段是已结算记录（接口二，分页无限滚动）
    private realtimeSeatedList:any[] = null;
    private realtimeSeatedReady:boolean = false;
    private realtimeSettledList:any[] = null;
    private realtimeSettledTotal:number = 0;
    private realtimeSettledPage:number = 0;
    private realtimeSettledLoading:boolean = false;
    private realtimeSettledDone:boolean = false;
    private realtimeRowsReady:boolean = false;
    private realtimeRowPrefab:cc.Prefab = null;
    private realtimeTailRow:cc.Node = null;
    private realtimeScroll:cc.ScrollView = null;
    private realtimeScrollBound:boolean = false;
    private realtimeCountdowns = new Map<string,{label:cc.Label,endAt:number}>();
    private realtimeRequestRoomID:number = 0;
    private readonly realtimePageSize:number = 20;

    // 新玩家坐下分两步处理：先预坐锁座，收到PlayerList确认后再选择带入。
    private preSitState:string = "idle"; // idle / waiting / selecting / submitting
    private preSitSite:number = -1;
    private preSitQueueId:string = "";
    private roomInviteSeatGuardUntil:number = 0;
    private lastModalPrompt:string = "";
    private lastModalPromptTime:number = 0;
    /** 服务端 PromptInfo 的序号/时间：坐下失败时等专用提示，避免再弹笼统的“金币不足”。 */
    private promptInfoSerial:number = 0;
    private lastPromptInfoTime:number = 0;
    /** 本手牌已用加时次数（每手牌重置，见 SyncDelayRoundCounter）。 */
    private delayUsedCount:number = 0;
    /** 计数归属的局号：局号变一次就说明上一手结束了。 */
    private delayRoundKey:string = "";
    /** 点「延时」后选中的档位（第几次），供「确认延时」弹窗回用。 */
    private pendingDelayTimes:number = 0;

    /** 已扣过搓牌费的局号：同一手牌只扣一次，窗口重开/重复松手都不再重复扣。 */
    private cuoChargedRound:string = "";
    /** 局号拿不到时的兜底去重时间戳（搓牌扣费）。 */
    private cuoChargedAt:number = 0;
    /** 价格不够时程序化把开关复位，避免复位触发的 toggle 事件再走一遍校验。 */
    private cuoToggleReverting:boolean = false;

    private queueEntryLabel:cc.Label = null;
    private queueEntryNode:cc.Node = null;
    private queueEntrySkeleton:sp.Skeleton = null;
    private queuePanel:cc.Node = null;
    private queueStatusLabel:cc.Label = null;
    private queueActionLabel:cc.Label = null;
    private queueActionButton:cc.Button = null;
    private queueMemberRoot:cc.Node = null;
    private queueMemberTitle:cc.Node = null;
    private queueMemberContent:cc.Node = null;
    private queueMemberTemplate:cc.Node = null;
    private queueEmptyLabel:cc.Label = null;
    private queueMemberRows:cc.Node[] = [];
    private readonly queueListRefreshSeconds:number = 5;
    private pendingQueueApplyAfterLeave:boolean = false;
    /** 局中点「退出房间」后先挂起，等本手牌结算完再真正发退房协议。 */
    private pendingExitAfterRound:boolean = false;
    /** 连续确认到「本手已结束」的次数，避免结算/开牌瞬间的瞬时状态被当成牌局结束。 */
    private pendingExitSettledTicks:number = 0;
    /** 本次预约是否已经给玩家弹过「本局打完后自动退出」提示，避免反复刷屏。 */
    private pendingExitNotified:boolean = false;
    /** 发退房协议前的房间号，服务端拒绝退房时用它把房间上下文还原。 */
    private exitRoomIDBeforeLeave:string = "";
    /** 上次退房被服务端拒绝的时间；被拒后要冷却，并且只在真正的局间再重试。 */
    private leaveRejectedAt:number = 0;
    private queueReferenceRoomID:number = 0;
    private queueReturnLobbyAfterLeave:boolean = false;
    private queueRoomLeaveConfirmed:boolean = false;
    private queueOpenedFromRecordInfo:boolean = false;
    private pendingSettlementExitToLobby:boolean = false;
    private roomInviteEntryNode:cc.Node = null;
    private roomInviteEntryLabel:cc.Label = null;
    private roomInviteEntryButton:cc.Button = null;
    private roomInviteGlowNode:cc.Node = null;
    private roomInviteRingNode:cc.Node = null;
    private roomInviteSkeleton:sp.Skeleton = null;
    private roomInviteAnimationRunning:boolean = false;
    private roomReadyArtNode:cc.Node = null;

    onEnable(){
       // Debug.Error("进入enable")
    }

    // ---------------- 牌桌内消息提醒 ----------------

    /** 直聊未读总数：牌桌左上「设置」按钮与「联系上级」入口共用同一个红点状态。 */
    private directChatUnreadHandler:(total:number)=>void = null;
    /** 牌桌内收到新消息时的提示音（沿用俱乐部申请提示音）。 */
    private directChatMessageHandler:(event:any)=>void = null;

    /**
     * 大厅 panelMain 与牌桌 panelGameView 互斥，`showPanel(CloseOther)` 进桌时会把大厅面板
     * 连同它挂在 DirectChatManager 上的监听一起销毁 —— 这就是「局内收不到消息提醒」的原因。
     * 牌桌自己再挂一份未读/新消息监听，并确保长连接在线（离线/断线期间的消息靠进桌补拉摘要补红点）。
     */
    private SetupDirectChatNotice():void
    {
        if(this.directChatUnreadHandler != null)
            return;
        let manager = DirectChatManager.GetInstance();
        this.directChatUnreadHandler = (total:number)=>{ this.RefreshDirectChatEntryDot(total); };
        manager.On("unread",this.directChatUnreadHandler);
        this.directChatMessageHandler = ()=>{ this.PlayAudio("eff/申请提示"); };
        manager.On("realtimeMessage",this.directChatMessageHandler);
        manager.StartRealtime();
        this.RefreshDirectChatEntryDot(manager.UnreadTotal());
        manager.LoadUnread().then((unread)=>{
            if(cc.isValid(this.node))
                this.RefreshDirectChatEntryDot(unread.total);
        }).catch(()=>{});
    }

    /** 红点跟随直聊未读总数：读取消息后 DirectChatManager 会推 unread，这里自动收掉。 */
    private RefreshDirectChatEntryDot(total:number):void
    {
        let show = Number(total || 0) > 0;
        let configDot = Tool.GetChild(this.node,"RoomFrame/ConfigBT/红点");
        if(configDot != null)
            configDot.active = show;
        let entryDot = Tool.GetChild(this.node,"ConfigMain/联系上级/红点");
        if(entryDot != null)
            entryDot.active = show;
    }

    onDestroy()
    {
        if(this.batteryTapTimer != null)
        {
            clearTimeout(this.batteryTapTimer);
            this.batteryTapTimer = null;
        }
        if(this.directChatUnreadHandler != null)
            DirectChatManager.GetInstance().Off("unread",this.directChatUnreadHandler);
        if(this.directChatMessageHandler != null)
            DirectChatManager.GetInstance().Off("realtimeMessage",this.directChatMessageHandler);
        this.directChatUnreadHandler = null;
        this.directChatMessageHandler = null;
        super.onDestroy();
    }

    /**
     * 本手牌加时的档位与价格：每手牌最多 3 次，**第 1 次固定免费** +20 秒；
     * 第 2 次 +15 秒、第 3 次 +10 秒按后台「钻石消费价格」的
     * `延时第2次` / `延时第3次` 扣钻（默认 200 / 400）。第 4 次起客户端直接拦。
     * 次数按**每手牌**算：局号（round_count）变动即重置，不累计整场。
     */
    private GetDelayTier():{cost:number,secs:number,free:boolean,denied:boolean,times:number}
    {
        this.SyncDelayRoundCounter();
        const nTimes = this.delayUsedCount + 1;
        if(nTimes > ConfigManager.DELAY_MAX_TIMES)
            return {cost:0,secs:0,free:false,denied:true,times:nTimes};

        const nSecs = nTimes === 1 ? 20 : (nTimes === 2 ? 15 : 10);
        const nCost = ConfigManager.getInstance().GetDelayStone(nTimes);
        return {cost:nCost,secs:nSecs,free:nCost <= 0,denied:false,times:nTimes};
    }

    /** 换手牌就把加时计数清零；局号拿不到时按 0 处理，不会冒出负数。 */
    private SyncDelayRoundCounter()
    {
        const strRound = this.gameLogic == null ? "" : String(this.gameLogic.round_count);
        if(strRound !== this.delayRoundKey)
        {
            this.delayRoundKey = strRound;
            this.delayUsedCount = 0;
        }
    }

    /** 收到本手牌的「开始_发牌_事件」：加时次数从 0 重新算（服务端每手牌 3 次）。 */
    private OnSelfRoundDealt()
    {
        this.SyncDelayRoundCounter();
        this.delayUsedCount = 0;
    }

    /**
     * 延时统一走这里：先发 `延长时间_命令`（只加时，服务端不再扣钻），
     * 收费档（第 2、3 次）再发一笔统一扣费 `玩家_消费_命令`，`consume_type` 固定写「延时」。
     * 第 1 次固定免费，不发扣费命令。
     */
    private SendDelayCommand(nTimes:number, nCost:number)
    {
        let account = GameDataManager.getAccount();
        if(account == null)
            return;
        account.reqGameCommand("{\"header\":\"延长时间_命令\",\"money_type\":\"stone\"}", "延长时间_命令");
        if(nCost > 0)
            account.reqGameCommand(ConfigManager.getInstance().BuildDelayConsumeParam(nTimes), "玩家_消费_命令");
        this.delayUsedCount++;
    }

    /** 切牌确认弹窗当前待确认的钻石数（-1 表示弹窗未打开）。 */
    private cutConfirmCost:number = -1;

    /**
     * 牌桌三个消费按钮的价签（切牌 / 强制秀牌 / 看剩余牌）。
     * 场景里原来写死的是金币元价：切牌 1、强秀 5、看剩余牌 0.1；
     * 现在价格改成后台「钻石消费价格」下发的钻石数，进桌和配置更新时都要刷。
     */
    public RefreshConsumePriceLabels()
    {
        // 切牌按钮不再显示价签数字，改由点击后的确认弹窗展示动态钻石数。
        let cutPrice = Tool.GetChild(this.node,"RoomFrame/切牌/label");
        if(cutPrice != null)
            cutPrice.active = false;
        this.SetConsumePriceLabel("cmd6/强制秀牌/label", ConfigManager.CONSUME_FORCE_SHOW);
        this.SetConsumePriceLabel("cmd6/看剩余牌/label copy", ConfigManager.CONSUME_LOOK_NEXT);
        this.RefreshCuoSqueezePriceLabel();
        this.RefreshReviewFlipButton();
    }

    /** 打开切牌确认弹窗，按后台「切牌」钻石价动态拼第一行文案。 */
    public ShowCutConfirmPopup(nCost:number):void
    {
        let popup = this.node == null ? null : this.node.getChildByName("切牌确认弹窗");
        if(popup == null)
            return;

        let line1 = Tool.GetChild(popup,"面板/文案第1行");
        let left = line1 == null ? null : line1.getChildByName("文案左");
        let num = line1 == null ? null : line1.getChildByName("文案数量");
        let right = line1 == null ? null : line1.getChildByName("文案右");
        if(left == null || num == null || right == null)
            return;

        let numLabel = num.getComponent(cc.Label);
        if(numLabel != null)
            numLabel.string = String(nCost);

        // 字体 40#：「是否消耗」(4 汉字) + 动态数字 + 「钻石，」(3 汉字) 水平居中。
        const nFontSize = 40;
        const leftW = 4 * nFontSize;
        const rightW = 3 * nFontSize;
        const numW = String(nCost).length * nFontSize * 0.6;
        const startX = -(leftW + numW + rightW) / 2;
        left.x = startX;
        num.x = startX + leftW;
        right.x = startX + leftW + numW;

        let line2 = Tool.GetChild(popup,"面板/文案第2行");
        let line2Label = line2 == null ? null : line2.getComponent(cc.Label);
        if(line2Label != null)
            line2Label.string = "开启本次切牌？";

        this.cutConfirmCost = nCost;
        popup.active = true;
    }

    public CloseCutConfirmPopup():void
    {
        this.cutConfirmCost = -1;
        let popup = this.node == null ? null : this.node.getChildByName("切牌确认弹窗");
        if(popup != null)
            popup.active = false;
    }

    /** 切牌确认弹窗点「切牌」：重新校验后发送切牌与扣费协议。 */
    private ConfirmCutCard():void
    {
        if(this.gameLogic == null || this.cutConfirmCost < 0)
        {
            this.CloseCutConfirmPopup();
            return;
        }

        let strUserID = GameDataManager.getAccount().guuid;
        if(strUserID != this.gameLogic.GetPlayerCtlByID(0).info.strUserID)
        {
            this.CloseCutConfirmPopup();
            UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "未参与牌局不能切牌!");
            return;
        }

        let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CUT_CARD);
        if (Number(GameDataManager.getAccount().stone) < nCost)
        {
            this.CloseCutConfirmPopup();
            UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "钻石不足" + nCost + "，无法切牌!");
            return;
        }

        this.CloseCutConfirmPopup();

        let strParam = "{\"header\":\"玩家_切牌_命令\"}";
        GameDataManager.getAccount().reqGameCommand(strParam, "玩家_切牌_命令");
        strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_CUT_CARD);
        GameDataManager.getAccount().reqGameCommand(strParam, "玩家_消费_命令");
        UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "已发起切牌！");
    }

    /** 搓一次牌扣多少钻（后台「钻石消费价格」的「搓牌」项）；0 = 免费。 */
    public GetCuoSqueezePrice():number
    {
        return ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CUO_CARD);
    }

    /** 搓牌开关下面的价签：`20 轮/次`；后台配成 0 就显示「免费」。 */
    private RefreshCuoSqueezePriceLabel():void
    {
        let node = Tool.GetChild(this.node,"实时战绩/搓牌开关/V8价格");
        let label = node == null ? null : node.getComponent(cc.Label);
        if(label == null)
            return;
        const nCost = this.GetCuoSqueezePrice();
        label.string = nCost > 0 ? (nCost + " 轮/次") : "免费";
    }

    /**
     * 搓一次牌扣一次钻：搓牌窗口松手揭开时调一次，走统一扣费
     * `玩家_消费_命令`（`consume_type=搓牌`、`money_type=stone`）。
     * 同一手牌只扣一次（窗口重开、服务端补推全量都不会重复扣）；
     * 余额不够则不扣——开关打开时已经拦过，这里只是并发掉钻的兜底。
     */
    private ConsumeCuoSqueeze():void
    {
        const nCost = this.GetCuoSqueezePrice();
        if(nCost <= 0)
            return;
        let account = GameDataManager.getAccount();
        if(account == null)
            return;

        const strRound = this.gameLogic == null ? "" : String(this.gameLogic.round_count || "");
        const now = Date.now();
        if(strRound !== "")
        {
            if(strRound === this.cuoChargedRound)
                return;
        }
        else if(now - this.cuoChargedAt < 10000)
        {
            return;
        }

        if(Number(account.stone) < nCost)
        {
            this.ShowMsg("钻石不足" + nCost + "，本次搓牌未扣费！");
            return;
        }

        this.cuoChargedRound = strRound;
        this.cuoChargedAt = now;
        account.reqGameCommand(ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_CUO_CARD), "玩家_消费_命令");
    }

    private SetConsumePriceLabel(strPath:string, strType:string)
    {
        let node = Tool.GetChild(this.node, strPath);
        let label = node == null ? null : node.getComponent(cc.Label);
        if(label != null)
            label.string = String(ConfigManager.getInstance().GetConsumeStone(strType));
    }

    onLoad () {
        super.onLoad();

        // 牌背那三个 Toggle 只挂了 cc.Toggle、没有 cc.Button，
        // 而 UIViewBase.onLoad 是按 cc.Button 注册控件的，点了只有勾动、配置不落盘。
        // 只补这三项，其它开关不动。见 BindPlainToggles。
        this.BindPlainToggles();

        this.BindQueueMatchUI();
        this.BindRoomInviteUI();
        this.BindRoomReadyBreathing();



        if(this.gameLogic === null)
        {
            this.gameLogic = this.node.getComponent(DrhLogicMgr);
        }
       // Debug.Error("进入load");
        this.UpdateTableImg();
        this.UpdateBackImg();

        //注册网络消息
        KBEngine.Event.register("onLeaveRoom", this, "onLeaveRoom");
        KBEngine.Event.register("onEnterRoom", this, "onEnterRoom");
        KBEngine.Event.register("PromptInfo", this, "onPromptInfo");
        KBEngine.Event.register("PromptInfo2", this, "onPromptInfo2");
        KBEngine.Event.register("onRoomCommand", this, "onRoomCommand");
        KBEngine.Event.register("onGetReturnedRoom", this, "onGetReturnedRoom");

        KBEngine.Event.register("GamePlayerListInfo", this, "onGamePlayerListInfo");
        KBEngine.Event.register("GameWatcherListInfo", this, "onGameWatcherListInfo");
        KBEngine.Event.register("SettledPlayerListInfo", this, "onSettledPlayerListInfo");

        KBEngine.Event.register("RoundScore", this, "OnRoundScore");
        KBEngine.Event.register("OtherInfo", this, "OnOtherInfo");
        KBEngine.Event.register("SystemInfo", this, "SystemInfo");

        KBEngine.Event.register("onExChange", this, "onExChange");
        KBEngine.Event.register("onExChange2", this, "onExChange");
        KBEngine.Event.register("set_club_gold", this, "OnClubGoldChanged");

        KBEngine.Event.register("onHallCommand", this, "onHallCommand");

        KBEngine.Event.register("RewardPoolRec", this, "RewardPoolRec");
        KBEngine.Event.register("Paipu", this, "Paipu"); //文字牌谱
        KBEngine.Event.register("VoiceRecordStopped", this, "OnVoiceRecordStopped");
        KBEngine.Event.register("QueueMatchStateChanged", this, "OnQueueMatchStateChanged");
        KBEngine.Event.register("QueueMatchNotice", this, "OnQueueMatchNotice");
        KBEngine.Event.register("QueuePreSitReservation", this, "OnQueuePreSitReservation");
        KBEngine.Event.register("QueuePreSitAccepted", this, "OnQueuePreSitAccepted");
        KBEngine.Event.register("QueuePreSitFailed", this, "OnQueuePreSitFailed");
        KBEngine.Event.register("RoomInviteStateChanged", this, "RefreshRoomInviteEntry");
        KBEngine.Event.register("SelfSeatTimeout", this, "OnSelfSeatTimeout");
        // 后台改了钻石消费价格，牌桌价签跟着刷（面板常驻，只注册一次）
        KBEngine.Event.register("ConsumeStonePriceUpdated", this, "RefreshConsumePriceLabels");
        // 每手牌开始发牌时清零加时计数（延时按手牌算 3 次）
        KBEngine.Event.register("SelfRoundDealt", this, "OnSelfRoundDealt");
        this.RefreshConsumePriceLabels();

        this.scrollGuanZhan = Tool.GetChild(this.node,"实时战绩/围观列表").getComponent(ScrollViewEx);
        this.scrollGuanZhan.callBackFresh = this.GetWatchList.bind(this);
        this.BindRealtimeScroll();

        this.scrollHuiGu = Tool.GetChild(this.node,"牌局回顾/回顾列表").getComponent(ScrollViewEx);
        this.scrollHuiGu.callBackFresh = this.ShowHistoryInfo.bind(this);

        this.setRoomInfo();
        MobileManager.getInstance().PrepareVoice();
        QueueMatchManager.getInstance().rememberEnteredRoom(GameDataManager.getAccount().roomID);
        QueueMatchManager.getInstance().onRoomViewReady();
        this.OnQueueMatchStateChanged(QueueMatchManager.getInstance().getSnapshot());
        this.schedule(this.RefreshRoomInviteEntry, 1, cc.macro.REPEAT_FOREVER, 0.2);
        this.SetupDirectChatNotice();

        this.node.on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);        
            //let end = event.getLocation();
            //let start = event.getStartLocation();
            // if(Math.abs(start.y-end.y)>50)
            // {
            //     let nName = Tool.GetConfigNumber("桌面",4);
            //     nName++;
            //     if(nName>4)
            //     {
            //         nName = 1;
            //     }
            //     cc.sys.localStorage.setItem("桌面",nName.toString());
            //     this.UpdateTableImg();
            // }
        },this);

        //扯牌按钮添加消息
        Tool.GetChild(this.node,"cmd2/目标/扯1/BK0").on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);
        },this);
        Tool.GetChild(this.node,"cmd2/目标/扯2/BK0").on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);
        },this);
        Tool.GetChild(this.node,"cmd2/手牌/手1/BK0").on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);
        },this);
        Tool.GetChild(this.node,"cmd2/手牌/手2/BK0").on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);
        },this);
        Tool.GetChild(this.node,"cmd2/手牌/手3/BK0").on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);
        },this);
        Tool.GetChild(this.node,"cmd2/手牌/手4/BK0").on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.OnPointDown(event);
        },this);

        if(this.transCmd2Cover == null)
            this.transCmd2Cover = Tool.GetChild(this.node,"搓牌窗口/遮罩");
            this.transCmd2Cover.on(cc.Node.EventType.TOUCH_START,(event:cc.Event.EventTouch)=>{
            this.bBeginCuo = true;
            this.bCuoRealShown = false;
            this.vcCuoStartPos = cc.v2(this.transCmd2Cover.x, this.transCmd2Cover.y);
        },this);
        this.transCmd2Cover.on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            if (this.bBeginCuo)
            {
                this.DelayShowCuoInfo();
                this.bBeginCuo = false;
            }
        },this);
        this.transCmd2Cover.on(cc.Node.EventType.TOUCH_MOVE,(event:cc.Event.EventTouch)=>{
            if(this.bBeginCuo)
            {
                var delta=event.getDelta();

                this.transCmd2Cover.x+=delta.x;
                this.transCmd2Cover.y+=delta.y;

                //过半只露出真实牌面，搓牌继续，松手才结束
                if(!this.bCuoRealShown && this.IsCuoCoverPastHalf())
                {
                    this.bCuoRealShown = true;
                    let player = this.gameLogic == null ? null : this.gameLogic.GetPlayerCtlByID(0);
                    if(player != null)
                        player.ShowCuoRealFace();
                }
            }
        },this);

        //大拖拽响应
        let transDa = Tool.GetChild(this.node,"cmd1/大");
        this.transDaBtn = transDa;
        transDa.on(cc.Node.EventType.TOUCH_START,(event:cc.Event.EventTouch)=>{
            this.bBeginDa = true;
            if (this.transShow == null)
                this.transShow = Tool.GetChild(this.node,"大进度/标记");
            if (this.transShowBegin == null)
                this.transShowBegin = Tool.GetChild(this.node,"大进度/0");
            if (this.transShowEnd == null)
                this.transShowEnd = Tool.GetChild(this.node,"大进度/5");
            if (this.txtCurDa == null)
                this.txtCurDa = Tool.GetChild(this.node,"大进度/标记/txt").getComponent(cc.Label);
            this.node.getChildByName("大进度").active = true    ;
            this.transShow.position = this.transShowBegin.position;

            this.txtCurDa.string = this.CheckSmallPlay(this.GetCurDaText());
        },this);
        transDa.on(cc.Node.EventType.TOUCH_MOVE,(event:cc.Event.EventTouch)=>{
            this.onDaMove(event);
        },this);
        Tool.GetChild(this.node,"大进度").on(cc.Node.EventType.TOUCH_MOVE,(event:cc.Event.EventTouch)=>{
            this.onDaMove(event);
        },this);
        transDa.on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            this.onDaEnd(event);
        },this);
        transDa.on(cc.Node.EventType.TOUCH_CANCEL,(event:cc.Event.EventTouch)=>{
            this.onDaEnd(event);
        },this);

        //语音播放响应
        let transSay = Tool.GetChild(this.node,"RoomFrame/SayBT");
        transSay.on(cc.Node.EventType.TOUCH_START,(event:cc.Event.EventTouch)=>{
            //观战玩家不能说话
            if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID !=  GameDataManager.getAccount().guuid)
            {
                return;
            }
            MobileManager.getInstance().StartRecord();
            this.node.getChildByName("TalkShow").active = true;
        },this);
        transSay.on(cc.Node.EventType.TOUCH_END,(event:cc.Event.EventTouch)=>{
            if(this.node.getChildByName("TalkShow").active)
            {
                MobileManager.getInstance().StopRecord();
                this.node.getChildByName("TalkShow").active = false;
            }

            KBEngine.Event.fire("OnPlayNextAudio");
        },this);
        transSay.on(cc.Node.EventType.TOUCH_CANCEL,(event:cc.Event.EventTouch)=>{
            if(this.node.getChildByName("TalkShow").active)
            {
                MobileManager.getInstance().StopRecord();
                this.node.getChildByName("TalkShow").active = false;
            }
            KBEngine.Event.fire("OnPlayNextAudio");
        },this);

        this.imgBattery = Tool.GetChild(this.node,"BK/电量/进度").getComponent(cc.ProgressBar);
        this.txtBattery = Tool.GetChild(this.node,"BK/电量/num").getComponent(cc.Label);
        //定时刷新电量
        this.schedule(()=>{
            let level = cc.sys.getBatteryLevel();
            Debug.Log("获取电量-:"+level);
            this.imgBattery.progress = level;
            this.txtBattery.string = parseInt((level*100).toString())+"%";
            if(level<0.15)
            {
                this.imgBattery.node.color = cc.Color.RED;
                this.imgBattery.node.parent.color = cc.Color.RED;
            }
            else
            {
                this.imgBattery.node.color = cc.Color.WHITE;
                this.imgBattery.node.parent.color = cc.Color.WHITE;
            }
        },60,cc.macro.REPEAT_FOREVER,0.1);

        this.InitBossBatteryEntry();



       
        this.displayJC = this.node.getChildByName("奖池").getComponent(dragonBones.ArmatureDisplay);
        this.displayJC.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
            //Debug.Error("播放完成");
            this.node.getChildByName("奖池").active = false;
        },this);
        // this.displayZP = Tool.GetChild(this.node,"转盘/结果动画").getComponent(dragonBones.ArmatureDisplay);
        // this.displayZP.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
        //     Debug.Error("播放完成");
        //     this.displayZP.node.active = false;
        // },this);
        // this.displayZPRun = Tool.GetChild(this.node,"转盘/转盘动画/转盘动画").getComponent(dragonBones.ArmatureDisplay);
        // this.displayZPRun.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
        //     this.displayZPRun.node.active = false;
        // },this);

        this.displayQP1 = this.node.getChildByName("切牌1").getComponent(dragonBones.ArmatureDisplay);
        this.displayQP1.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
            this.node.getChildByName("切牌1").active = false;
            this.node.getChildByName("切牌2").active = false;
            this.node.getChildByName("切牌3").active = false;
        },this);
        this.displayQP2 = this.node.getChildByName("切牌2").getComponent(dragonBones.ArmatureDisplay);
        this.displayQP2.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
            this.node.getChildByName("切牌1").active = false;
            this.node.getChildByName("切牌2").active = false;
            this.node.getChildByName("切牌3").active = false;
        },this);
        
        this.displayQP3 = this.node.getChildByName("切牌3").getComponent(dragonBones.ArmatureDisplay);
        this.displayQP3.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
            this.node.getChildByName("切牌1").active = false;
            this.node.getChildByName("切牌2").active = false;
            this.node.getChildByName("切牌3").active = false;
        },this);
        this.InitCutCardBack();


        Tool.GetChild(this.node,"实时战绩").on(cc.Node.EventType.TOUCH_START,this.OnRealtimeRecordTouch,this);
        Tool.GetChild(this.node,"牌局回顾").on(cc.Node.EventType.TOUCH_START,this.OnReviewTouch,this);

        Tool.GetChild(this.node,"奖池面板").on(cc.Node.EventType.TOUCH_END,()=>{
            Tool.GetChild(this.node,"奖池面板").active = false;
        },this);

        //牌型提示：全屏吞掉触摸，避免点穿到后面的座位；点击界面内任意位置直接关闭
        Tool.GetChild(this.node,"牌型提示").on(cc.Node.EventType.TOUCH_END,()=>{
            Tool.GetChild(this.node,"牌型提示").active = false;
        },this);

        this.scrollJCList = Tool.GetChild(this.node,"奖池面板/容器/奖池记录/记录列表").getComponent(ScrollViewEx);
        this.scrollJCList.callBackFresh = this.GetAllJiangDetal.bind(this);

        this.InitSecurityGuard();
    }

    private InitSecurityGuard():void
    {
        this.securityGuardRoot = Tool.GetChild(this.node, "安全卫士");
        if (this.securityGuardRoot == null)
            return;
        this.securityGuardMask = Tool.GetChild(this.securityGuardRoot, "遮罩");
        if (this.securityGuardMask != null)
        {
            this.securityGuardMask.on(cc.Node.EventType.TOUCH_END, (event:cc.Event.EventTouch)=>{
                if (event.target === this.securityGuardMask)
                    this.CloseSecurityGuard();
            }, this);
        }
        this.securityGuardMainTab = Tool.GetChild(this.securityGuardRoot, "面板/主Tab");
        this.securityGuardListTab = Tool.GetChild(this.securityGuardRoot, "面板/名单Tab");
        this.securityGuardTab0 = Tool.GetChild(this.securityGuardRoot, "面板/安全卫士Tab0");
        this.securityGuardTab1 = Tool.GetChild(this.securityGuardRoot, "面板/安全卫士Tab1");
        const label30Node = Tool.GetChild(this.securityGuardRoot, "面板/主Tab/近30天数");
        const label3Node = Tool.GetChild(this.securityGuardRoot, "面板/主Tab/近3天数");
        this.securityGuardCount30Label = label30Node != null ? label30Node.getComponent(cc.Label) : null;
        this.securityGuardCount3Label = label3Node != null ? label3Node.getComponent(cc.Label) : null;
        const scrollNode = Tool.GetChild(this.securityGuardRoot, "面板/名单Tab/名单滚动");
        this.securityGuardScroll = scrollNode != null ? scrollNode.getComponent(cc.ScrollView) : null;
        const viewNode = Tool.GetChild(this.securityGuardRoot, "面板/名单Tab/名单滚动/view");
        this.securityGuardContent = viewNode != null ? viewNode.getChildByName("content") : null;
        this.securityGuardRowTemplate = this.securityGuardContent != null ? this.securityGuardContent.getChildByName("行模板") : null;
        this.securityGuardEmpty = Tool.GetChild(this.securityGuardRoot, "面板/名单Tab/空提示");
        this.securityGuardRoot.active = false;
    }

    private OpenSecurityGuard():void
    {
        if (this.securityGuardRoot == null)
            return;
        this.securityGuardRoot.active = true;
        this.SelectSecurityGuardTab(0);
        this.RefreshSecurityGuardView();
        this.RequestSecurityGuardData();
    }

    private CloseSecurityGuard():void
    {
        if (this.securityGuardRoot != null)
            this.securityGuardRoot.active = false;
    }

    private FormatSecurityGuardDate(value:any):string
    {
        if (value == null || value === "")
            return "";
        if (typeof value === "number")
        {
            const date = new Date(value < 100000000000 ? value * 1000 : value);
            if (Number.isNaN(date.getTime()))
                return "";
            const mm = ("0" + (date.getMonth() + 1)).slice(-2);
            const dd = ("0" + date.getDate()).slice(-2);
            return date.getFullYear() + "-" + mm + "-" + dd;
        }
        const text = String(value).trim();
        const matched = text.match(/^\d{4}-\d{2}-\d{2}/);
        if (matched != null)
            return matched[0];
        const parsed = new Date(text);
        if (Number.isNaN(parsed.getTime()))
            return "";
        const mm = ("0" + (parsed.getMonth() + 1)).slice(-2);
        const dd = ("0" + parsed.getDate()).slice(-2);
        return parsed.getFullYear() + "-" + mm + "-" + dd;
    }

    private FormatSecurityGuardReason(value:any):string
    {
        const text = value != null ? String(value).trim() : "";
        if (text === "")
            return "伙牌";
        if (text.indexOf("伙牌") >= 0)
            return "伙牌";
        if (text.indexOf("作弊") >= 0)
            return "作弊";
        return text.length > 4 ? text.slice(0, 4) : text;
    }

    private SelectSecurityGuardTab(index:number):void
    {
        if (this.securityGuardRoot == null)
            return;
        const onMain = index === 0;
        if (this.securityGuardMainTab != null)
            this.securityGuardMainTab.active = onMain;
        if (this.securityGuardListTab != null)
            this.securityGuardListTab.active = !onMain;
        this.SetSecurityGuardTabSelected(this.securityGuardTab0, onMain);
        this.SetSecurityGuardTabSelected(this.securityGuardTab1, !onMain);
        if (!onMain && this.securityGuardScroll != null)
            this.securityGuardScroll.scrollToTop(0);
    }

    private SetSecurityGuardTabSelected(tab:cc.Node, selected:boolean):void
    {
        if (tab == null)
            return;
        const onNode = tab.getChildByName("选中图");
        const offNode = tab.getChildByName("未选图");
        if (onNode != null) onNode.active = selected;
        if (offNode != null) offNode.active = !selected;
    }

    private ParseSecurityGuardCount(value:any):number
    {
        const numberValue = Number(value);
        if (!Number.isFinite(numberValue) || numberValue <= 0)
            return 0;
        return Math.floor(numberValue);
    }

    private RefreshSecurityGuardView():void
    {
        if (this.securityGuardCount30Label != null)
            this.securityGuardCount30Label.string = this.securityGuardCount30.toString();
        if (this.securityGuardCount3Label != null)
            this.securityGuardCount3Label.string = this.securityGuardCount3.toString();
        this.RebuildSecurityGuardList();
    }

    private RebuildSecurityGuardList():void
    {
        if (this.securityGuardContent == null || this.securityGuardRowTemplate == null)
            return;
        const oldRows = this.securityGuardContent.children.slice();
        for (const child of oldRows)
        {
            if (child === this.securityGuardRowTemplate)
                continue;
            child.removeFromParent();
            child.destroy();
        }
        const entries = this.securityGuardEntries || [];
        for (const raw of entries)
        {
            const row = cc.instantiate(this.securityGuardRowTemplate);
            row.parent = this.securityGuardContent;
            row.active = true;
            const nameLabel = Tool.GetChild(row, "昵称").getComponent(cc.Label);
            const dateNode = Tool.GetChild(row, "日期");
            const statusNode = Tool.GetChild(row, "状态");
            const reasonLabel = Tool.GetChild(row, "原因").getComponent(cc.Label);
            const dateLabel = dateNode != null ? dateNode.getComponent(cc.Label) : null;
            const statusLabel = statusNode != null ? statusNode.getComponent(cc.Label) : null;
            if (nameLabel != null) nameLabel.string = raw && raw.name != null ? String(raw.name) : "";
            if (reasonLabel != null) reasonLabel.string = this.FormatSecurityGuardReason(raw ? raw.reason : "");
            if (dateLabel != null)
            {
                const rawDate = raw ? (raw.date != null ? raw.date : (raw.banDate != null ? raw.banDate : (raw.banTime != null ? raw.banTime : (raw.createTime != null ? raw.createTime : raw.createdAt)))) : null;
                dateLabel.string = this.FormatSecurityGuardDate(rawDate);
            }
            if (statusLabel != null) statusLabel.string = "冻结";
        }
        const layout = this.securityGuardContent.getComponent(cc.Layout);
        if (layout != null)
            layout.updateLayout();
        if (this.securityGuardEmpty != null)
        {
            this.securityGuardEmpty.active = entries.length === 0;
            const emptyLabel = this.securityGuardEmpty.getComponent(cc.Label);
            if (emptyLabel != null)
                emptyLabel.string = this.securityGuardDataLoaded ? "暂无封禁记录" : "加载中…";
        }
        if (this.securityGuardScroll != null)
            this.securityGuardScroll.scrollToTop(0);
    }

    private ApplySecurityGuardData(data:any):void
    {
        this.securityGuardCount30 = this.ParseSecurityGuardCount(data.banCount30d);
        this.securityGuardCount3 = this.ParseSecurityGuardCount(data.banCount3d);
        const list = Array.isArray(data.entries) ? data.entries : [];
        this.securityGuardEntries = list.slice(0, 100).map((item:any)=>({
            name: item && item.name != null ? String(item.name) : "",
            playerId: item && item.playerId != null ? String(item.playerId) : "",
            reason: item && item.reason != null ? String(item.reason) : "",
            days: this.ParseSecurityGuardCount(item && item.days)
        }));
        this.RefreshSecurityGuardView();
    }

    private RequestSecurityGuardData():void
    {
        if (this.securityGuardRequesting)
            return;
        this.securityGuardRequesting = true;
        const request = new XMLHttpRequest();
        let finished = false;
        const finish = (success:boolean, payload:any = null)=>{
            if (finished)
                return;
            finished = true;
            this.securityGuardRequesting = false;
            this.securityGuardDataLoaded = true;
            if (success && payload != null)
                this.ApplySecurityGuardData(payload);
            else
                this.RebuildSecurityGuardList();
        };
        request.onreadystatechange = ()=>{
            if (request.readyState !== 4)
                return;
            if (request.status < 200 || request.status >= 300)
            {
                finish(false);
                return;
            }
            try
            {
                const parsed = JSON.parse(request.responseText);
                if (parsed != null && parsed.ok === true && parsed.data != null)
                    finish(true, parsed.data);
                else
                    finish(false);
            }
            catch (error)
            {
                finish(false);
            }
        };
        request.onerror = ()=>{ finish(false); };
        request.ontimeout = ()=>{ finish(false); };
        request.open("GET", "http://" + HHHH + "/xuanmanager/api/game/security-guard", true);
        request.timeout = 8000;
        request.send();
    }

    public OnVoiceRecordStopped()
    {
        let talkShow = this.node.getChildByName("TalkShow");
        if(talkShow != null)
            talkShow.active = false;
        KBEngine.Event.fire("OnPlayNextAudio");
    }

    public CloseAllShow()
    {
        this.CancelPreSitReservation();
        this.unschedule(this.TickRealtimeCountdown);
        Tool.GetChild(this.node,"ConfigMain").active = false;
        Tool.GetChild(this.node,"实时战绩").active = false;
        Tool.GetChild(this.node,"牌局回顾").active = false;
        Tool.GetChild(this.node,"牌局回顾").active = false;
        Tool.GetChild(this.node,"系统设置").active = false;
        Tool.GetChild(this.node,"牌型提示").active = false;
        Tool.GetChild(this.node,"带入窗口").active = false;
        const securityGuard = Tool.GetChild(this.node,"安全卫士");
        if (securityGuard != null)
            securityGuard.active = false;
    }

    /** 奖池未开启时隐藏桌内奖池条、牌局回顾里的奖池信息；实时战绩顶部的奖池已不再展示。 */
    public SetJackpotVisible(visible:boolean)
    {
        this.jackpotVisible = visible;
        this.ApplyJackpotVisibility();
    }

    private ApplyJackpotVisibility()
    {
        const visible = this.jackpotVisible;
        this.SetNodeActive("奖池条", visible);
        // 实时战绩顶部的奖池（「奖池」美术字 + 金额）所有模式一律不显示。
        this.SetNodeActive("实时战绩/奖池", false);
        this.SetNodeActive("实时战绩/V8奖池标题", false);
        this.SetNodeActive("牌局回顾/奖池", visible);
        this.SetNodeActive("牌局回顾/奖池背景", visible);
        if (!visible)
            this.SetNodeActive("奖池面板", false);
    }

    private SetNodeActive(path:string, active:boolean)
    {
        const node = Tool.GetChild(this.node, path);
        if (node != null && node.active !== active)
            node.active = active;
    }

    public onDaMove(event:cc.Event.EventTouch)
    {
        if (this.bBeginDa)
        {
            
            var delta = event.getLocation();
            //this.transCmd2Cover.x+=delta.x;
            let pos = this.transShow.parent.convertToNodeSpaceAR(delta);
            this.transShow.y=pos.y;                

            if (this.transShow.position.y < this.transShowBegin.position.y)
            {
                this.transShow.position = this.transShowBegin.position;
            }
            else if (this.transShow.position.y > this.transShowEnd.position.y)
            {
                this.transShow.position = this.transShowEnd.position;
            }
            else
            {
                
            }

            this.txtCurDa.string = this.CheckSmallPlay(this.GetCurDaText());
            return;
        }
    }
    public onDaEnd(event:cc.Event.EventTouch)
    {
        if (this.bBeginDa)
        {
            let strDa = this.txtCurDa == null ? "" : this.txtCurDa.string;
            this.CancelDaDrag();
            if (strDa == "敲")
            {
                this.gameLogic.GetPlayerCtlByID(0).reqRaise("-3");
            }
            else if (strDa == "0")
            {

            }
            else
            {
                this.gameLogic.GetPlayerCtlByID(0).reqRaise(strDa);
            }
        }
    }

    /**
     * 收起「大」上滑选注的拖拽状态和全屏「大进度」遮罩。
     *
     * 倒计时到点服务端自动下注后，cmd1 会被整块隐藏（ShowCmdPad(false,0)），
     * 触摸目标「cmd1/大」随之失活，TOUCH_END/TOUCH_CANCEL 都不会再派发，
     * 于是 750×1334 的「大进度」一直留在屏幕上吞掉所有触摸，界面彻底没法操作。
     * 所以面板收起时必须主动取消拖拽，这里统一出口。
     */
    public CancelDaDrag():void
    {
        this.bBeginDa = false;
        let progress = this.node.getChildByName("大进度");
        if (progress != null && progress.active)
            progress.active = false;
    }

    update()
    {
        if (!this.bBeginDa)
            return;
        // 兜底：任何路径把下注区藏掉（服务端推送、断线重连、直接改节点）都收不到 TOUCH_END，
        // 只要「大」按钮不在激活层级里就立刻取消拖拽，别让全屏遮罩把界面锁死。
        if (this.transDaBtn == null || !cc.isValid(this.transDaBtn) || !this.transDaBtn.activeInHierarchy)
            this.CancelDaDrag();
    }


    private IsCuoCoverPastHalf():boolean
    {
        if(this.transCmd2Cover == null || this.vcCuoStartPos == null)
            return false;
        let transCard = Tool.GetChild(this.node,"搓牌窗口/牌");
        if(transCard == null)
            return false;
        let size = transCard.getContentSize();
        let dx = Math.abs(this.transCmd2Cover.x - this.vcCuoStartPos.x);
        let dy = Math.abs(this.transCmd2Cover.y - this.vcCuoStartPos.y);
        return dx >= size.width * 0.5 || dy >= size.height * 0.5;
    }

    public DelayShowCuoInfo()
    {
        // 松手＝搓完这一张，搓牌按次收费（后台「钻石消费价格」的「搓牌」项）
        this.ConsumeCuoSqueeze();

        //揭开前先换回有点牌面，遮罩撤走后显示真实牌点
        let player = this.gameLogic == null ? null : this.gameLogic.GetPlayerCtlByID(0);
        if(player != null)
            player.ShowCuoRealFace();

        this.scheduleOnce(()=>{
            Tool.GetChild(this.node,"搓牌窗口/遮罩").active = false;
            Tool.GetChild(this.node,"搓牌窗口/牌/手1").active = false;
            Tool.GetChild(this.node,"搓牌窗口/牌/手2").active = false;
            
            this.scheduleOnce(()=>{
                GameDataManager.getAccount().reqGameCommand("{\"header\":\"玩家_搓牌_事件\"}", "");
                this.node.getChildByName("搓牌窗口").active = false;
                this.gameLogic.GetPlayerCtlByID(0).PlayCoverOneCard(3);
                if(this.gameLogic.GetPlayerCtlByID(0).info.role == "看牌")
                {
                    this.scheduleOnce(()=>{
                        this.gameLogic.GetPlayerCtlByID(0).ShowCmdPad(true, 2);
                    },1);
                }

            },1);
        },0.3);
    }

    /**
     * 电量位置连续点 3 下打开「牌局优化」（800ms 内）。
     * 入口口径 = 当前俱乐部的管理员（`GameDataManager.IsCurrentClubAdmin()`），服务端仍会再鉴权。
     */
    private InitBossBatteryEntry():void {
        const battery = Tool.GetChild(this.node,"BK/电量");
        if(battery == null)
            return;
        battery.on(cc.Node.EventType.TOUCH_END, ()=>{
            if(!GameDataManager.IsCurrentClubAdmin())
                return;
            const now = Date.now();
            if(now - this.batteryTapAt > 800)
                this.batteryTapCount = 0;
            this.batteryTapAt = now;
            this.batteryTapCount++;
            if(this.batteryTapCount < 3)
                return;
            this.batteryTapCount = 0;
            panelGameOptimize.Open();
        }, this);
    }

    /**
     * 「完成」隐形热区的点击：俱乐部管理员三连击开牌局优化；单/双击仍发关闭检查，
     * 但延迟到连击窗口结束再发，避免三连击时先打出去两条关闭命令。
     */
    private OnBossBatteryTap():void {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return;
        if(!GameDataManager.IsCurrentClubAdmin())
        {
            Debug.Log("电量三连击：非管理员 level=" + account.level + " role=" + account.role +
                " club_manage=" + account.club_manage + " union_manage=" + account.union_manage +
                " roomSetting=" + account.roomSetting);
            this.SendCloseCheck();
            return;
        }

        const now = Date.now();
        if(now - this.batteryTapAt > 800)
            this.batteryTapCount = 0;
        this.batteryTapAt = now;
        this.batteryTapCount++;

        if(this.batteryTapTimer != null)
        {
            clearTimeout(this.batteryTapTimer);
            this.batteryTapTimer = null;
        }
        if(this.batteryTapCount >= 3)
        {
            this.batteryTapCount = 0;
            Debug.Log("电量三连击打开牌局优化 level=" + account.level + " role=" + account.role +
                " club_manage=" + account.club_manage + " union_manage=" + account.union_manage);
            panelGameOptimize.Open();
            return;
        }
        this.batteryTapTimer = setTimeout(()=>{
            this.batteryTapTimer = null;
            if(this.batteryTapCount <= 0)
                return;
            this.batteryTapCount = 0;
            if(cc.isValid(this.node))
                this.SendCloseCheck();
        }, 900);
    }

    private SendCloseCheck():void {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return;
        const strParam = "{\"header\":\"关闭检查_命令\"}";
        account.reqGameCommand(strParam, "关闭检查_命令");
    }
    

    start () {

    }


    public OnPointDown(event:cc.Event.EventTouch)
    {
        if(event.getCurrentTarget().name === this.node.name)
        {
            this.CancelPreSitReservation();
            Tool.GetChild(this.node,"ConfigMain").active = false;
            Tool.GetChild(this.node,"实时战绩").active = false;
            Tool.GetChild(this.node,"牌局回顾").active = false;
            Tool.GetChild(this.node,"牌局回顾").active = false;
            Tool.GetChild(this.node,"系统设置").active = false;
            Tool.GetChild(this.node,"牌型提示").active = false;
            Tool.GetChild(this.node,"带入窗口").active = false;
        } 
        else
        {
            let arrayTar = Tool.GetChild(this.node,"cmd2/目标").getComponentsInChildren(PKCardInfoScript);
            let arraySrc = Tool.GetChild(this.node,"cmd2/手牌").getComponentsInChildren(PKCardInfoScript);
            if (event.getCurrentTarget().name == "BK0" && event.getCurrentTarget().parent.name.indexOf("手") >= 0)
            {
                let card = event.getCurrentTarget().parent.getComponent(PKCardInfoScript);
                //找到一个没设置过的
                this.PlayButtonAudio();
    
                let find:PKCardInfoScript = null;
                for (let one of arrayTar)
                {
                    if (!one.node.active)
                    {
                        find = one;
                        break;
                    }
                }
                if (find != null)
                {
                    find.node.active = true;
                    find.SetCardValue(card.nType, card.nNum, 0);
                    card.node.active = false;
                }
    
            }
            if (event.getCurrentTarget().name == "BK0" && event.getCurrentTarget().parent.name.indexOf("扯") >= 0)
            {
                let card = event.getCurrentTarget().parent.getComponent(PKCardInfoScript);
                this.PlayButtonAudio();
    
                for (let one of arraySrc)
                {
                    if (one.node.active)
                        continue;
                    if (one.nType == card.nType && one.nNum == card.nNum)
                    {
                        one.node.active = true;
                        break;
                    }
                }
                card.SetCardValue(0, 0, 0, 1);
                card.node.active = false;
            }
    
    
            //刷新牌型
            let bOK = false;
            let arrayOut = new Array<CardInfo>();
            for (let one of arrayTar)
            {
                if (one.node.active && one.nNum != 0)
                {
                    arrayOut.push(new CardInfo(one.nType, one.nNum));
                }
            }
            if (arrayOut.length == 2)
                bOK = true;
            for (let one of arraySrc)
            {
                if (one.node.active)
                {
                    arrayOut.push(new CardInfo(one.nType, one.nNum));
                }
            }
            if (arrayOut.length == 4 && bOK == true)
            {
                let strNameUp = DrhNameManager.getInstance().GetDrhNameByCard(Tool.GetArrayRange(arrayOut,0,2));
                let strNameDown = DrhNameManager.getInstance().GetDrhNameByCard(Tool.GetArrayRange(arrayOut,2,2));
                Tool.GetChild(this.node,"cmd2/牌型1").active = true;
                Tool.GetChild(this.node,"cmd2/牌型2").active = true;
                Tool.GetChild(this.node,"cmd2/牌型1").getComponent(cc.Label).string = strNameUp;
                Tool.GetChild(this.node,"cmd2/牌型2").getComponent(cc.Label).string = strNameDown;
            }
            else
            {
                Tool.GetChild(this.node,"cmd2/牌型1").active = false;
                Tool.GetChild(this.node,"cmd2/牌型2").active = false;
            }
            
            //如果手牌还打开的需要隐藏
            this.gameLogic.GetPlayerCtlByID(0).GetTransHand().opacity = 0;
        }


        


    }

    public UpdateTableImg()
    {
        let strName = Tool.GetConfigString("桌面","1");
        let img = Tool.GetChild(this.node,"BK").getComponent(cc.Sprite);
        Tool.LoadImg(img,"zuotype/"+strName);
        // 桌面 LOGO：独立透明贴图层，叠在桌面图上，位置由 BK/img 节点 Widget 控制
        let imgLogo = Tool.GetChild(this.node,"BK/img");
        if (imgLogo != null)
        {
            imgLogo.active = true;
            let logoSprite = imgLogo.getComponent(cc.Sprite);
            if (logoSprite != null)
            {
                let logoName = (strName == "2" || strName == "3" || strName == "4" || strName == "5") ? strName : "1";
                Tool.LoadImg(logoSprite,"zuotype/logo/table_logo_" + logoName);
            }
        }

        //修改图标
        // if(strName == "4")
        //     strName = "2"
        // if(strName == "5")
        //     strName = "3"
        // let img1 = Tool.GetChild(this.node,"RoomFrame/ConfigBT").getComponent(cc.Sprite);
        // Tool.LoadImg(img1,"zuotype/tb/"+strName+"-1")

        // let img2 = Tool.GetChild(this.node,"RoomFrame/信息").getComponent(cc.Sprite);
        // Tool.LoadImg(img2,"zuotype/tb/"+strName+"-2")

        // let img3 = Tool.GetChild(this.node,"RoomFrame/表情/聊天").getComponent(cc.Sprite);
        // Tool.LoadImg(img3,"zuotype/tb/"+strName+"-3")

        // let img4 = Tool.GetChild(this.node,"RoomFrame/记录").getComponent(cc.Sprite);
        // Tool.LoadImg(img4,"zuotype/tb/"+strName+"-4")
    }
    public UpdateBackImg()
    {
        let strName = Tool.GetCardBackIndex();
        // 先按节点名直接刷一遍：不依赖组件遍历，展示牌这种平时不激活、
        // 或者不确定挂在哪个节点上的牌也能刷到。
        this.ApplyCardBackToTree(this.node, strName);

        // 再让每个牌组件走自己的入口：它记着牌面占位等状态，缓存也要同步。
        let arrayAll = this.node.getComponentsInChildren(PKCardInfoScript);
        for(let one of arrayAll)
        {
            one.ApplyCardBack();
        }

        //调整搓牌背面
        let cuo = Tool.GetChild(this.node,"搓牌窗口/遮罩").getComponent(cc.Sprite);
        Tool.LoadImg(cuo,"zuotype/搓背"+strName);

        this.RefreshCutCardBack();
    }

    /** 预加载切牌动画用的 牌背1/2 图集，并按当前牌背选择切换 DragonBones 图集纹理。 */
    private InitCutCardBack():void
    {
        if(this.displayQP1 == null)
            return;
        if(this.cutBackAtlasBase == null && this.displayQP1.dragonAtlasAsset != null)
            this.cutBackAtlasBase = this.displayQP1.dragonAtlasAsset;
        this.RefreshCutCardBack();
        for(let i = 1; i <= 2; i++)
        {
            let key = String(i);
            if(this.cutBackFrames[key] != null)
                continue;
            cc.loader.loadRes("zuotype/切牌动画牌背" + key,cc.SpriteFrame,(err:any,obj:cc.SpriteFrame)=>{
                if(err != null || obj == null || !cc.isValid(this.node))
                    return;
                this.cutBackFrames[key] = obj;
                if(Tool.GetCardBackIndex() === key)
                    this.RefreshCutCardBack();
            });
        }
    }

    private RefreshCutCardBack():void
    {
        if(this.displayQP1 == null || this.displayQP2 == null || this.displayQP3 == null)
            return;
        if(this.cutBackAtlasBase == null)
            this.cutBackAtlasBase = this.displayQP1.dragonAtlasAsset;
        if(this.cutBackAtlasBase == null)
            return;
        let key = Tool.GetCardBackIndex();
        let atlas:any = this.cutBackAtlasBase;
        if(key !== "0")
        {
            let frame = this.cutBackFrames[key];
            if(frame == null)
                return;
            if(this.cutBackAtlasMap[key] == null)
            {
                let base:any = this.cutBackAtlasBase as any;
                let variant:any = new (dragonBones as any).DragonBonesAtlasAsset();
                variant._uuid = String(base._uuid || "hand_tex") + "_cutback_" + key;
                variant.atlasJson = base.atlasJson;
                variant.texture = frame.getTexture();
                this.cutBackAtlasMap[key] = variant;
            }
            atlas = this.cutBackAtlasMap[key];
        }
        if(this.cutBackCurrentKey === key)
            return;
        this.cutBackCurrentKey = key;
        let list = [this.displayQP1,this.displayQP2,this.displayQP3];
        for(let one of list)
        {
            if(one != null && one.dragonAtlasAsset !== atlas)
                one.dragonAtlasAsset = atlas;
        }
    }

    /** 递归把树上所有 BK1/ZBK1（牌背节点）换成设置里的牌背。
     *  只认节点名，不依赖 PKCardInfoScript：切牌背时那几张"没被组件遍历覆盖到"的牌
     *  就是靠这条兜住的。 */
    private ApplyCardBackToTree(transRoot:cc.Node, strName:string):void
    {
        if(transRoot == null || !cc.isValid(transRoot))
            return;
        let bk1 = this.FindCardBackNode(transRoot);
        if(bk1 != null)
        {
            let spr = bk1.getComponent(cc.Sprite);
            if(spr != null)
                Tool.LoadImg(spr, "zuotype/牌背" + strName);
        }
        let arrayChild = transRoot.children;
        for(let i = 0; i < arrayChild.length; i++)
            this.ApplyCardBackToTree(arrayChild[i], strName);
    }

    /** 找牌背节点。除了 BK1/ZBK1，也认编辑器复制出来的「BK1 copy」——精确同名匹配会漏。 */
    private FindCardBackNode(transRoot:cc.Node):cc.Node
    {
        let arrayChild = transRoot.children;
        for(let i = 0; i < arrayChild.length; i++)
        {
            let strName = arrayChild[i].name;
            if(strName.indexOf("BK1") == 0 || strName.indexOf("ZBK1") == 0)
                return arrayChild[i];
        }
        return null;
    }

    /** 补「牌背0/1/2」与「桌面1..5」这类只挂 cc.Toggle、没有 cc.Button 的 Toggle。
     *  UIViewBase.onLoad 是按 cc.Button 遍历注册的，没有 Button 的点下去只有勾选框动、
     *  localStorage 不落盘；这里统一补 TOUCH_END 回调，让 onToggleClick 生效。 */
    private BindPlainToggles():void
    {
        let arrayAll = this.node.getComponentsInChildren(cc.Toggle);
        for(let one of arrayAll)
        {
            if(one == null || !cc.isValid(one.node))
                continue;
            if(one.node.name.indexOf("牌背") < 0 && one.node.name.indexOf("桌面") < 0)
                continue;
            if(one.node.getComponent(cc.Button) != null)
                continue;
            let node = one.node as any;
            if(node.__toggleBound === true)
                continue;
            node.__toggleBound = true;
            one.node.on(cc.Node.EventType.TOUCH_END, ()=>{
                this.scheduleOnce(()=>{
                    if(one == null || !cc.isValid(one.node))
                        return;
                    this.onToggleClick(one);
                    this.SyncExclusiveToggle(one);
                    if(one.isChecked)
                        this.PlayAudio("按键");
                },0);
            }, this);
        }
    }

    /** 牌背三选一互斥。这三个节点没配 ToggleGroup，不手动处理会几个勾同时亮。 */
    private SyncExclusiveToggle(toggle:cc.Toggle):void
    {
        if(toggle == null || !cc.isValid(toggle.node) || !toggle.isChecked)
            return;
        if(toggle.node.name.indexOf("牌背") < 0)
            return;
        let parent = toggle.node.parent;
        if(parent == null)
            return;
        for(let child of parent.children)
        {
            if(child === toggle.node)
                continue;
            let other = child.getComponent(cc.Toggle);
            if(other != null && other.isChecked)
                other.isChecked = false;
        }
    }

    /** 同步切换回顾/文字牌谱 Toggle 时禁止重入：工程兼容脚本开启了 isChecked 变更也派发 toggle 事件。 */
    private syncingReviewTab:boolean = false;

    public onToggleClick(toggle:cc.Toggle)
    {
        if(toggle.node.name.indexOf("桌面")>=0)
        {
            let strName = toggle.node.name.replace("桌面","");
            cc.sys.localStorage.setItem("桌面",strName);
            this.UpdateTableImg();
        }
        else if(toggle.node.name.indexOf("牌背")>=0)
        {
            let strName = toggle.node.name.replace("牌背","");
            cc.sys.localStorage.setItem("牌背",strName);
            this.UpdateBackImg();
            // 牌背图是异步 load：万一这一刻还没进缓存，稍后再对一次，
            // 免得出现「其他人换了、某几张没换」。
            this.scheduleOnce(()=>{ this.UpdateBackImg(); }, 0.15);
        }
        else if(toggle.node.name === "搓牌开关")
        {
           // 搓牌按次收费：余额不够就不给开，免得开了之后每次搓牌都扣不到钱
           if(toggle.isChecked && !this.cuoToggleReverting)
           {
               const nCost = this.GetCuoSqueezePrice();
               const account = GameDataManager.getAccount();
               if(nCost > 0 && account != null && Number(account.stone) < nCost)
               {
                   this.ShowMsg("钻石不足" + nCost + "，无法开启搓牌！");
                   this.cuoToggleReverting = true;
                   toggle.isChecked = false;
                   this.cuoToggleReverting = false;
                   return;
               }
           }
           // cc.sys.localStorage.setItem("搓牌开关",toggle.isChecked?"Ture":"False");
           GameDataManager.getAccount().setDefinedProperty("player_setting",toggle.isChecked?"True":"False");
           this.UpdateRealtimeSqueezeState(toggle.isChecked);
        }
        else if(toggle.node.name === "音乐开关")
        {
            cc.sys.localStorage.setItem("背景音乐",toggle.isChecked?1:0);
        }
        else if(toggle.node.name === "语音开关")
        {
            cc.sys.localStorage.setItem("AudioGCloud",toggle.isChecked?1:0);
        }
        else if(toggle.node.name === "音效开关")
        {
            cc.sys.localStorage.setItem("AudioEff",toggle.isChecked?100:0);
        }
        else if(toggle.node.name === "聚光灯开关")
        {
            cc.sys.localStorage.setItem("下注聚光灯",toggle.isChecked?1:0);
            this.gameLogic.SetBettingSpotlightEnabled(toggle.isChecked);
        }
        else if(toggle.node.name == "奖池" || toggle.node.name == "奖池总览" || toggle.node.name == "奖池记录")
        {
            this.OnJCTabSelected(toggle.node.name);
        }
        else if(toggle.node.name === "牌局回顾" || toggle.node.name === "文字牌谱")
        {
            if(this.syncingReviewTab)
                return;
            let ops = Tool.GetChild(this.node,"牌局回顾/操作");
            let arrayAll = ops != null ? ops.getComponentsInChildren(cc.Toggle) : [];
            this.syncingReviewTab = true;
            try
            {
                for(let item of arrayAll)
                    item.isChecked = (item.node.name == toggle.node.name);
            }
            finally
            {
                this.syncingReviewTab = false;
            }
            if(toggle.node.name === "牌局回顾")
            {
                Tool.GetChild(this.node,"牌局回顾/回顾列表").active = true;
                Tool.GetChild(this.node,"牌局回顾/文字牌谱").active = false;
                
                this.ShowHistoryInfo(this.nCurPage);
            }
            else
            {
                Tool.GetChild(this.node,"牌局回顾/回顾列表").active = false;
                Tool.GetChild(this.node,"牌局回顾/文字牌谱").active = true;  
                this.ShowHistoryPaiPuInfo(this.nCurPage);
                this.RefreshPaipuLayout();
            }
            this.UpdateReviewChrome();
        }
    }

    // update 见上（「大进度」遮罩兜底）

    /**
     * 按当前实际显示的按钮数，把牌局菜单的底板图和高度切到 4 行或 5 行。
     * 布局是 2 列的 GRID，`_resize` 是 NONE，容器高度不会自己变，必须手算。
     */
    private RefreshConfigMainSize():void
    {
        let menu = Tool.GetChild(this.node,"ConfigMain");
        if(menu == null)
            return;
        let layout = menu.getComponent(cc.Layout);
        let sprite = menu.getComponent(cc.Sprite);
        if(layout == null || sprite == null)
            return;

        let columns = 2;
        let count = 0;
        for(let i = 0; i < menu.children.length; ++i)
        {
            if(menu.children[i].active)
                ++count;
        }
        let rows = Math.max(1,Math.ceil(count / columns));

        // 每次先按当前父节点尺寸重新对齐 Widget，避免首次在工具栏位置还没校正时缓存旧顶边，
        // 导致第二次点开菜单时用旧 topY 把菜单往下带一截。
        let widget = menu.getComponent(cc.Widget);
        if(widget != null)
            widget.updateAlignment();
        let topY = menu.y + menu.height / 2;

        // 首次进来节点上就是 4 行版：把底板图缓存下来。
        if(this.configMainRows4Frame == null)
            this.configMainRows4Frame = sprite.spriteFrame;

        let cellH = layout.cellSize.height;
        let height = layout.paddingTop + rows * cellH + Math.max(0,rows - 1) * layout.spacingY + layout.paddingBottom;
        menu.height = height;
        menu.y = topY - height / 2;
        // 短屏（如 750×1334）显示 9 个按钮的 5 行底板时整体上移，保证底边不超出屏幕。
        let bottomY = menu.y - height / 2;
        let minBottomY = -this.node.height / 2 + 16;
        if(bottomY < minBottomY)
            menu.y += minBottomY - bottomY;

        let frame = (rows >= 5 && this.configMainRows5Frame != null) ? this.configMainRows5Frame : this.configMainRows4Frame;
        if(frame != null && sprite.spriteFrame !== frame)
            sprite.spriteFrame = frame;

        layout.updateLayout();
    }

    /**
     * 兑换入口只在有当前俱乐部时显示：非俱乐部场景不再走平台金币兑换的旧链路。
     */
    private RefreshClubExchangeVisibility():boolean
    {
        const clubId = this.GetCurrentRoomClubId();
        const node = Tool.GetChild(this.node,"ConfigMain/兑换钻石");
        const visible = clubId !== "";
        if(node != null)
            node.active = visible;
        return visible;
    }

    private GetCurrentRoomClubId():string
    {
        const account:any = GameDataManager.getAccount();
        return resolveMyRoomClubId(account,this.GetSelfReqClubId());
    }

    /** 服务端在 PlayerList 里下发的“本人本房间入口俱乐部”，联盟房即玩家自己的俱乐部。 */
    private GetSelfReqClubId():string
    {
        if(this.gameLogic == null || typeof this.gameLogic.GetPlayerCtlByID !== "function")
            return "";
        const self = this.gameLogic.GetPlayerCtlByID(0);
        return normalizeRoomClubId(self && self.info && self.info.req_club_id);
    }

    private GetCurrentRoomGold():number
    {
        const account:any = GameDataManager.getAccount();
        const clubId = this.GetCurrentRoomClubId();
        if(clubId !== "")
            return getAccountClubGold(account,clubId);
        if(account == null)
            return 0;
        const gold = Number(account.gold || 0);
        const gold2 = Number(account.gold2 || 0);
        return (Number.isFinite(gold) ? gold : 0) + (Number.isFinite(gold2) ? gold2 / 100 : 0);
    }

    /** 俱乐部积分变化时，已打开的带入窗口也要立即按新余额重算。 */
    public OnClubGoldChanged():void
    {
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if(buyin != null && buyin.active)
            this.RefreshBuyinBalance(true);
    }

    /** 本人「当前_玩家_消息」里的补芒/带入字段更新后，已打开的弹窗按最新值重算。 */
    public OnSelfBuyinInfoUpdated():void
    {
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if(buyin != null && buyin.active)
            this.RefreshBuyinBalance(true);
    }

    private RefreshBuyinBalance(preserveSelection:boolean = false):void
    {
        const account:any = GameDataManager.getAccount();
        const buyin = Tool.GetChild(this.node,"带入窗口");
        const display = buyin == null ? null : buyin.getComponent(BuyinDisplay);
        if(account == null || buyin == null || display == null || this.gameLogic == null)
            return;

        const balance = this.GetCurrentRoomGold();
        const params = this.GetSelfBuyinParams(balance);
        const scale = this.GetBuyinDisplayScale();
        const keepAmount = preserveSelection ? Number(display.currentAmount) : 0;
        display.configure(params.min, params.step, params.max, params.defaultValue,
            params.paid, balance, scale, keepAmount);
        // 房间模板带「入座扣钻」时，带入会同步扣玩家钻石；窗口同时展示余额和当前选择的实时扣除量。
        const nStone = Number(account.stone);
        const seatStone = String(account.roomSetting == null ? "" : account.roomSetting).indexOf("入座扣钻") >= 0;
        const stoneRatio = ConfigManager.getInstance().GetClubSeatStoneRatio();
        Debug.Log("[BUYIN] seatStone=" + seatStone + " stone=" + nStone + " ratio=" + stoneRatio
            + " min=" + params.min + " step=" + params.step + " max=" + params.max
            + " default=" + params.defaultValue + " need=" + params.need + " server=" + params.fromServer);
        display.setStoneBalance(Number.isFinite(nStone) ? nStone : 0, seatStone, stoneRatio);

        const shortage = Tool.GetChild(this.node,"带入窗口/余额不足提示");
        if(shortage == null)
            return;
        const clubId = this.GetCurrentRoomClubId();
        const unionRoom = isUnionRoom(account);
        shortage.active = (unionRoom && clubId === "") || balance < params.min;
        const label = Tool.GetChild(this.node,"带入窗口/余额不足提示/txt");
        if(label != null)
            label.getComponent(cc.Label).string = this.GetBuyinShortageText(params.min, scale);
    }

    /**
     * 余额不足时给玩家看的同一句话：面板内红字和点击确定后的弹窗共用一套文案，
     * 避免「弹窗里写金币不足、点击后又弹另一句」。
     */
    private GetBuyinShortageText(min:number, scale:number):string
    {
        const account:any = GameDataManager.getAccount();
        const clubId = this.GetCurrentRoomClubId();
        if(isUnionRoom(account) && clubId === "")
            return "正在确认俱乐部信息，请稍候";
        return clubId !== ""
            ? "俱乐部金币不足，请联系合伙人上分！"
            : "金币余额不足" + this.FormatBuyinAmount(min, scale) + "，请先充值！";
    }

    private static ToBuyinNumber(value:any):number
    {
        const n = Number(value);
        return Number.isFinite(n) ? n : 0;
    }

    /** 0.1/0.3、0.2/0.5 房的分数按 1/10 显示，提交仍用服务端原值。 */
    private GetBuyinDisplayScale():number
    {
        const account:any = GameDataManager.getAccount();
        const roomSetting = account == null || account.roomSetting == null ? "" : String(account.roomSetting);
        return roomSetting.indexOf("0.1/0.3") >= 0 || roomSetting.indexOf("0.2/0.5") >= 0 ? 0.1 : 1;
    }

    private GetBuyinHintKey():string
    {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return "";
        // 房间号在进出房时最稳定；房间配置可能在进房后才补齐，不能作为主键。
        const roomID = account.roomID == null ? "" : String(account.roomID);
        if(roomID !== "" && roomID !== "0")
            return "room:" + roomID;
        return "setting:" + String(account.roomSetting == null ? "" : account.roomSetting);
    }

    /**
     * 本人带入参数：优先 当前_玩家_消息 的新字段；没有时用最近一次 PromptInfo2 的
     * 后三位；老服务端都没有时退回房间配置里的「最小带入 + 余额」。
     */
    private GetSelfBuyinParams(balance:number)
    {
        const account:any = GameDataManager.getAccount();
        const roomSetting = account == null || account.roomSetting == null ? "" : String(account.roomSetting);
        const self = this.gameLogic == null ? null : this.gameLogic.GetPlayerCtlByID(0);
        const info:any = self == null ? null : self.info;

        let min = info == null ? 0 : panelGameView.ToBuyinNumber(info.buy_in_min);
        let step = info == null ? 0 : panelGameView.ToBuyinNumber(info.buy_in_step);
        let max = info == null ? 0 : panelGameView.ToBuyinNumber(info.buy_in_max);
        let defaultValue = info == null ? 0 : panelGameView.ToBuyinNumber(info.buy_in_default);
        let fromServer = min > 0;

        // 补芒查询直接回传的值比普通状态消息更新时优先使用。
        if(this.lastBuyinHint != null && this.lastBuyinHint.min > 0
            && (this.lastBuyinHint.key === this.GetBuyinHintKey() || Date.now() - this.lastBuyinHint.time < 10000)
            && (!fromServer || this.lastBuyinHint.time > (info == null ? 0 : panelGameView.ToBuyinNumber(info.buyin_update_time))))
        {
            min = this.lastBuyinHint.min;
            step = this.lastBuyinHint.step;
            max = this.lastBuyinHint.max;
            fromServer = true;
        }

        let paid = info == null ? 0 : panelGameView.ToBuyinNumber(info.begin_score);
        if(info != null && ((info.mang_required != null && String(info.mang_required) !== "")
            || (info.mang_need != null && String(info.mang_need) !== "")))
        {
            paid = panelGameView.ToBuyinNumber(info.mang_paid);
        }

        if(!fromServer)
        {
            const match = roomSetting.match(/最小带入\s*([0-9]+(?:\.[0-9]+)?)/);
            min = match == null ? 0 : Number(match[1]);
            step = min;
            max = balance;
            defaultValue = min;
        }
        else
        {
            if(step <= 0)
                step = min;
            // 上限同时受服务端与当前余额约束，避免把选不动的金额摆出来。
            if(max <= 0)
                max = balance;
            else if(balance > 0 && max > balance)
                max = balance;
            if(defaultValue <= 0)
                defaultValue = min;
        }

        // 提示的补芒数大于当前最低带入时，最低分必须覆盖补芒数（按一簸向上取整）。
        const infoHasNeed = info != null && info.mang_need != null && String(info.mang_need) !== "";
        let need = infoHasNeed ? panelGameView.ToBuyinNumber(info.mang_need) : 0;
        if(this.lastMangNeed != null && this.lastMangNeed.need > 0
            && (this.lastMangNeed.key === this.GetBuyinHintKey() || Date.now() - this.lastMangNeed.time < 10000)
            && (!infoHasNeed || this.lastMangNeed.time > panelGameView.ToBuyinNumber(info.buyin_update_time)))
        {
            need = this.lastMangNeed.need;
        }
        if(need > 0 && need > min)
        {
            // 最低分必须大于补芒数：取严格大于 need 的下一个一簸倍数。
            const requiredMin = step > 0
                ? (Math.floor(need / step + 1e-8) + 1) * step
                : need + 1;
            min = requiredMin;
            if(defaultValue < min)
                defaultValue = min;
        }

        return {
            min: min,
            step: step,
            max: max,
            defaultValue: defaultValue,
            paid: paid,
            need: need,
            fromServer: fromServer
        };
    }

    private FormatBuyinAmount(value:number, scale:number):string
    {
        const factor = Number.isFinite(scale) && scale > 0 ? scale : 1;
        const scaled = (Number.isFinite(value) ? value : 0) * factor;
        const parts = String(Number(scaled.toPrecision(12))).split('.');
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
        return parts.join('.');
    }

    onButtonClick(button:cc.Button)
    {
        if(button.node.name != "ConfigBT")
        {
            this.node.getChildByName("ConfigMain").active = false;
        }

        if(button.node.name === "安全卫士入口")
        {
            this.OpenSecurityGuard();
            return;
        }
        if(button.node.name === "安全卫士关闭")
        {
            this.CloseSecurityGuard();
            return;
        }
        if(button.node.name === "安全卫士Tab0")
        {
            this.SelectSecurityGuardTab(0);
            return;
        }
        if(button.node.name === "安全卫士Tab1")
        {
            this.SelectSecurityGuardTab(1);
            return;
        }

        // RoomFrame/完成 是一块无贴图的隐形热区，正好压在电量上；点电量实际点到它。
        // BOSS 在这里做三连击判定，非 BOSS 保持原来的「关闭检查」即时发送。
        if(button.node.name === "完成")
        {
            this.OnBossBatteryTap();
            return;
        }

        if(button.node.name === "ConfigBT")
        {
            this.RefreshClubExchangeVisibility();
            Tool.GetChild(this.node,"ConfigMain").active = true;

            //如果自己是创建房间的人，则显示解散
            if(this.gameLogic.strCreatorID === GameDataManager.getAccount().guuid)
            {
                Tool.GetChild(this.node,"ConfigMain/解散房间").active = true;
            }
            else
            {
                Tool.GetChild(this.node,"ConfigMain/解散房间").active = false;
            }

            // 8 个按钮是 4 行、9 个（多一个解散）是 5 行，底板要跟着换。
            this.RefreshConfigMainSize();
        }
        else if(button.node.name === "排队")
        {
            // 入口显隐可能刚好遇到起立回包与PlayerList交错；点击时仍以
            // 当前座位映射复核一次，避免本局仍在座位上的玩家打开排队。
            if(this.IsSelfActuallySeated())
            {
                this.RefreshQueueEntryVisibility(true);
                return;
            }
            this.OpenQueuePanel();
        }
        else if(button.node.name === "一键邀请")
        {
            this.SendRoomInvite();
        }
        else if(button.node.name === "关闭排队")
        {
            this.CloseQueuePanel();
        }
        else if(button.node.name === "申请或取消排队")
        {
            this.RequestQueueMatchFromPopup();
        }
        else if(button.node.name === "联系上级" || button.node.name === "联系客服")
        {
            // 原来是「联系客服」，2026-11-08 改名「联系上级」：入口本身仍是同一个消息页，
            // 里头固定有直属代理/群主。旧名保留兼容，避免热更只更新脚本时按钮点不动。
            // 传「游戏内」让消息页改用半透明底，保持能看见牌桌进程。
            UIManager.getInstance().showPanel("panelMessage",ShowPanelMode.Cover,"",["游戏内"]);
        }
        else if(button.node.name === "兑换钻石")
        {
            if(!this.RefreshClubExchangeVisibility())
                return;
            UIManager.getInstance().showPanel("panelExchangeStone",ShowPanelMode.Cover);
        }
        else if(button.node.name === "退出房间")
        {
            this.RequestExitRoom();
        }
        else if(button.node.name.indexOf("坐下")>=0)
        {
            let strParam = "{\"header\":\"玩家_补芒_查询\",\"context\":\""+button.node.name+"\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "玩家_补芒_查询");           
        }
        else if(button.node.name === "关闭上层")
        {
            if(button.node.parent.name === "带入窗口")
                this.CancelPreSitReservation();
            button.node.parent.active = false;
        }
        else if(button.node.name === "关闭上上层")
        {
            if(button.node.parent.parent.name === "带入窗口")
                this.CancelPreSitReservation();
            button.node.parent.parent.active = false;
        }
        else if(button.node.name === "确认带入")
        {
            // Submit the numeric value, never the display string with thousands separators.
            const buyinDisplay = Tool.GetChild(this.node,"带入窗口").getComponent(BuyinDisplay);
            let strMsg = String(buyinDisplay.currentAmount);

            if (!Number.isFinite(Number(strMsg)) || Number(strMsg) <= 0)
            {
                this.ShowModalPrompt("带入积分必须大于0！");
                return;
            }
            if (!buyinDisplay.isCurrentAmountValid())
            {
                this.ShowModalPrompt("带入金额不符合本次要求，请重新选择！");
                return;
            }
            // 已在座位上补分时「确定」原先是按余额置灰，玩家点下去毫无反馈；
            // 现在统一在这里给出原因（俱乐部积分不足 / 金币不足），不发无效请求。
            if (!buyinDisplay.hasEnoughBalance())
            {
                this.ShowModalPrompt(this.GetBuyinShortageText(buyinDisplay.minimumAmount(), this.GetBuyinDisplayScale()));
                return;
            }

            let strUserID = GameDataManager.getAccount().guuid;
            if (!this.CheckCanSitByGps() && strUserID != this.gameLogic.GetPlayerCtlByID(0).info.strUserID)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Top,"你的距离和其他玩家接近，请更换环境!");                
                return;
            }



            const account = GameDataManager.getAccount();
            const strClubID = this.GetCurrentRoomClubId();
            if(isUnionRoom(account) && strClubID === "")
            {
                this.ShowModalPrompt("正在确认俱乐部信息，请稍候！");
                return;
            }


            //预坐后确认带入，或者已经正式坐下后的普通补分，都不再传site。
            if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID == strUserID)
            {
                let strType = this.preSitState == "selecting" ? "直接" : "申请";
                if(this.preSitState == "selecting")
                    this.preSitState = "submitting";
                GameDataManager.getAccount().reqRoomCommand("{\"header\":\"坐下_事件\",\"money\":" + strMsg + ",\"ready\":1,\"type\":\"" + strType + "\",\"club_id\":\"" + strClubID + "\"}", "坐下_事件1");
            }
            else
            {
                this.ClearPreSitState(true);
                this.ShowModalPrompt("占座已失效，请重新选择座位！");
                return;
            }

            // 服务端校验通过才关窗；失败时保留弹窗并按最新字段刷新。
        }
        else if (button.node.name == "丢")
        {
            button.node.parent.active = false;
            this.gameLogic.GetPlayerCtlByID(0).reqPass();
        }
        else if (button.node.name == "休")
        {
            this.gameLogic.GetPlayerCtlByID(0).reqRaise("-5");
        }
        else if (button.node.name == "敲")
        {
            button.node.parent.active = false;
            this.gameLogic.GetPlayerCtlByID(0).reqRaise("-3");
        }
        else if (button.name == "确定敲牌")
        {
            button.node.parent.active = false;
            this.gameLogic.GetPlayerCtlByID(0).reqRaise("-3");
        }
        else if (button.node.name == "大")
        {            
            this.gameLogic.GetPlayerCtlByID(0).ShowCmdPad(true, 4);
        }
        else if (button.node.name == "跟")
        {
            this.gameLogic.GetPlayerCtlByID(0).reqRaise("-1");
        }
        else if (button.node.name == "留座离桌")
        {
            // 局中本手还没结算：total_score 里含已下注扣分，判不出真实输赢，
            // 服务端也要等这手打完才开始留座，所以统一提示留座限时规则。
            // 局间已结算，只给赢家提示，输家直接留座、不打断。
            if(this.IsSelfInRound() || this.IsSelfWinning())
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "留座限时3分钟，超时未回坐\n将按逃跑结算；牌局结束后开始留坐！");
            }
            GameDataManager.getAccount().reqRoomCommand("{\"header\":\"留座_事件\"}", "留座_事件");
            button.node.parent.active = false;
        }
        else if (button.node.name == "回坐")
        {
            if (!GpsManager.getInstance().IsGpsOpen())
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"检测到GPS未打开，不能回坐！");                
                return;
            }
            let strUserID = GameDataManager.getAccount().guuid;
            if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID != strUserID)
            {
                return;
            }

            if (this.gameLogic.GetPlayerCtlByID(0).info.is_can_return == "True")
            {
                //回坐的时候需要提示补充的芒果
                this.checkBuMang("回坐");
                
            }
            else
            {
                this.onButtonClick(Tool.GetChild(this.node,"ConfigMain/补充钵钵").getComponent(cc.Button));                
            }
        }
        else if(button.node.name === "站起围观")
        {
            let configMain = button.node.parent;
            this.ConfirmLeaveWhileWinning(()=>{
                GameDataManager.getAccount().reqRoomCommand("{\"header\":\"起立_事件\"}", "起立_事件");
                if(cc.isValid(configMain))
                    configMain.active = false;
            });
        }
        else if(button.node.name === "牌型展示")
        {
            this.node.getChildByName("牌型提示").active = true;
            button.node.parent.active = false;
        }
        else if(button.node.name === "牌局设置")
        {
            this.node.getChildByName("系统设置").active = true;
            button.node.parent.active = false;
            //桌面（默认桌布已改为第 1 张：深蓝，与 UpdateTableImg 的默认值保持一致）
            let strName = Tool.GetConfigString("桌面","1");
            let arrayToggle = Tool.GetChild(this.node,"系统设置/设置/桌面").getComponentsInChildren(cc.Toggle);
            for(let one of arrayToggle)
            {
                if(one.node.name == "桌面"+strName)
                {
                    one.isChecked = true;
                    break;
                }
            }
            let nBKAudio = Tool.GetConfigNumber("背景音乐",1);
            let nLiaoAudio = Tool.GetConfigNumber("AudioGCloud",1);
            let nGameAudio = Tool.GetConfigNumber("AudioEff",100);
            //Tool.GetChild(this.node,"系统设置/设置/音乐/音乐开关").getComponent(cc.Toggle).isChecked = nBKAudio==1?true:false;
            Tool.GetChild(this.node,"系统设置/设置/声音/音效/音效开关").getComponent(cc.Toggle).isChecked = nGameAudio>=1?true:false;
            Tool.GetChild(this.node,"系统设置/设置/声音/语音/语音开关").getComponent(cc.Toggle).isChecked = nLiaoAudio==1?true:false;
            Tool.GetChild(this.node,"系统设置/设置/聚光灯/聚光灯开关").getComponent(cc.Toggle).isChecked = Tool.GetConfigNumber("下注聚光灯",1)==1;

            let strBack = Tool.GetCardBackIndex();
            let arrayToggle2 = Tool.GetChild(this.node,"系统设置/设置/牌背").getComponentsInChildren(cc.Toggle);
            for(let one of arrayToggle2)
            {
                if(one.node.name == "牌背"+strBack)
                {
                    one.isChecked = true;
                    break;
                }
            }

        }
        else if (button.node.name == "补充钵钵")
        {

            button.node.parent.active = false;
            let strUserID = GameDataManager.getAccount().guuid;
            //如果没有位置不允许申请
            if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID != strUserID)
            {
                this.ShowMsg("请先找位置坐下！");
                return;
            }

            //如果当前没有留座则直接补分this.info.site_countdown != "0" && this.info.site_countdown != ""
            let countdown = this.gameLogic.GetPlayerCtlByID(0).info.site_countdown;
            if(countdown!="0"&&countdown!=""&&!this.bFromTC)
            {
                this.checkBuMang();
                Tool.GetChild(this.node,"带入窗口").active = false;
            }
            else{
                Tool.GetChild(this.node,"带入窗口").active = true;
            }
            this.bFromTC = false;
            
            Tool.GetChild(this.node,"带入窗口/sit").getComponent(cc.Label).string = this.gameLogic.nSelfIndex.toString();
            

            this.RefreshBuyinBalance();


        }
        else if (button.node.name == "确定扯牌")
        {
            
            let arrayTar = Tool.GetChild(this.node,"cmd2/目标").getComponentsInChildren(PKCardInfoScript);
            let arrayOut = new Array<CardInfo>();
            for (let one of arrayTar)
            {
                if (one.node.active && one.nNum != 0)
                {
                    arrayOut.push(new CardInfo(one.nType, one.nNum));
                }
            }
            if (arrayOut.length < 2)
            {
                this.ShowMsg("请先组合牌型！");
                return;
            }
            let arraySrc = Tool.GetChild(this.node,"cmd2/手牌").getComponentsInChildren(PKCardInfoScript);
            for (let one of arraySrc)
            {
                if (one.node.active)
                {
                    arrayOut.push(new CardInfo(one.nType, one.nNum));
                }
            }
            if (arrayOut.length != 4)
            {
                this.ShowMsg("请先组合牌型！");
                return;
            }

            this.gameLogic.GetPlayerCtlByID(0).reqShow(arrayOut);
        }
        else if (button.node.name == "底池1" || button.node.name == "底池2" || button.node.name == "底池3")
        {
            let strNum = button.node.getChildByName("num").getComponent(cc.Label).string;
            this.gameLogic.GetPlayerCtlByID(0).reqRaise(strNum);
        }
        else if(button.node.name === "看牌")
        {
            this.node.getChildByName("搓牌窗口").active = false;
            this.gameLogic.GetPlayerCtlByID(0).PlayCoverOneCard(3);

            GameDataManager.getAccount().reqGameCommand("{\"header\":\"玩家_搓牌_事件\"}", "");

            if(this.gameLogic.GetPlayerCtlByID(0).info.role == "看牌")
            {
                this.scheduleOnce(()=>{
                    this.gameLogic.GetPlayerCtlByID(0).ShowCmdPad(true, 2);
                },1);
            }

        }
        else if(button.node.name === "记录")
        {
            this.node.getChildByName("实时战绩").active = true;
            this.ApplyJackpotVisibility();
            this.GetReadRecordInfo();
            this.GetWatchList();

            this.callbackRoomTimeCount();
            this.unschedule(this.callbackRoomTimeCount);
            //启动房间刷新倒计时                    
            this.schedule(this.callbackRoomTimeCount,1,cc.macro.REPEAT_FOREVER,0.1);

            let strCuo = GameDataManager.getAccount().player_setting;
            Tool.GetChild(this.node,"实时战绩/搓牌开关").getComponent(cc.Toggle).isChecked = strCuo=="True"?true:false;
            this.UpdateRealtimeSqueezeState(strCuo === "True");
        }
        else if(button.node.name === "信息")
        {
            this.node.getChildByName("牌局回顾").active = true;
            this.ApplyJackpotVisibility();

            // Reopen on the card view even when the previous visit ended on text.
            Tool.GetChild(this.node,"牌局回顾/回顾列表").active = true;
            Tool.GetChild(this.node,"牌局回顾/文字牌谱").active = false;
            let opsNode = Tool.GetChild(this.node,"牌局回顾/操作");
            let hgToggleNode = opsNode != null ? opsNode.getChildByName("牌局回顾") : null;
            let ppToggleNode = opsNode != null ? opsNode.getChildByName("文字牌谱") : null;
            this.syncingReviewTab = true;
            try
            {
                if(hgToggleNode != null && hgToggleNode.getComponent(cc.Toggle) != null)
                    hgToggleNode.getComponent(cc.Toggle).isChecked = true;
                if(ppToggleNode != null && ppToggleNode.getComponent(cc.Toggle) != null)
                    ppToggleNode.getComponent(cc.Toggle).isChecked = false;
            }
            finally
            {
                this.syncingReviewTab = false;
            }

            this.ShowHistoryInfo(Number(this.gameLogic.round_count) - 1);

            let  strSet:string = GameDataManager.getAccount().roomSetting;
            if(strSet.indexOf("地九王")>=0)
            {                
                Tool.GetChild(this.node,"牌局回顾/地方").active = true;
            }
            else
            {
                Tool.GetChild(this.node,"牌局回顾/地方").active = false;
            }
            this.UpdateReviewChrome();
        }
        else if(button.node.name == "返回大厅")
        {
            if(this.gameLogic != null)
                this.gameLogic.PrepareLeaveRoom();
            KBEngine.Event.fire("onGoToMain");
        }
        else if(button.node.name ==="异常刷新")
        {
            //Tool.GetChild(this.node,"cmd1/大").stopAllActions();
            //this.node.getChildByName("cmd1").active = !this.node.getChildByName("cmd1").active;
            //let strRoomID = GameDataManager.getAccount().roomID;
            //this.SystemInfo("{\"system_content\":\""+"0,0," + strRoomID + ",33333,手动阀手动阀手动阀手动阀\"}");
            
            GameDataManager.getAccount().reqGetFullMessage();
            //UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"刷新成功！");
           // this.node.getChildByName("奖池").active = true;
           // this.displayJC.playAnimation("newAnimation",1);
            
        }
        else if(button.node.parent.name === "UserInfo")
        {
            let player = button.node.getComponent(DrhPlayerLogic);

            let arrayParam = new Array<DrhPlayerLogic>();
            
            arrayParam.push(player);

            // 点击自己头像：弹出表情弹窗（原左侧「表情」入口）；点其他人保持原有资料卡逻辑。
            let isSelfAvatar = player != null && player.playerPos == PlayerPos.self && player.info != null
                && player.info.strUserID == GameDataManager.getAccount().guuid;
            if(isSelfAvatar)
            {
                UIManager.getInstance().showPanel("panelTalk",ShowPanelMode.Cover);
            }
            else
            {
                // 配置了管理范围的账号看全屏玩家数据（首个页签是代理链）；其余仍是原来的资料卡。
                if(GameDataManager.HasManageScope())
                    UIManager.getInstance().showPanel("panelBossPlayerInfo",ShowPanelMode.Cover,"",arrayParam)
                else
                    UIManager.getInstance().showPanel("panelUserInfo",ShowPanelMode.Cover,"",arrayParam)
            }

            let strParam = "{\"header\":\"提交_玩家_信息\",\"action\":\"点击头像\",\"content\":\""+player.info.strUserID+"\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@提交_玩家_信息");
        }
        else if(button.node.name === "表情")
        {

            if (GameDataManager.getAccount().guuid == this.gameLogic.GetPlayerCtlByID(0).info.strUserID)
            {
                UIManager.getInstance().showPanel("panelTalk",ShowPanelMode.Cover);
            }
        }
        else if(button.node.name === "解散房间")
        {
            button.node.parent.active = false;
            this.node.getChildByName("解散房间").active = true;
        }
        else if(button.node.name === "确认解散")
        {
            button.node.parent.active = false;
            GameDataManager.getAccount().reqExec("申请_解散_事件");            
        }
        else if(button.node.name == "充值")
        {
            WebLoadingManager.loadBlockingRes("Prefabs/钱包","正在加载钱包",(err,obj)=>{
                if(!cc.isValid(this.node))
                    return;
                if(err)
                {
                    cc.error(err.message || err);
                    Debug.Log("错误！！！！！！！！！");
                    return null;
                }
                let node = cc.instantiate(obj);
                node.active = true;
                node.name = "钱包";
                node.parent =this.node.parent;
            });
        }
        else if(button.node.name === "首页")
        {
            this.ShowHistoryInfo(1);
        }
        else if(button.node.name === "上一页")
        {
            if(this.nCurPage == 1)
                return;
            this.ShowHistoryInfo(this.nCurPage-1);
        }
        else if(button.node.name === "下一页")
        {
            if(this.nCurPage+1 > (Number(this.gameLogic.round_count)-1))
                return;
            this.ShowHistoryInfo(this.nCurPage+1);
        }
        else if(button.node.name === "尾页")
        {
            if(Number(this.gameLogic.round_count)<=1)
                return;
            this.ShowHistoryInfo(Number(this.gameLogic.round_count)-1);
        }
        else if(button.node.name === "聊天")
        {
            //观战玩家不能说话
            if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID != GameDataManager.getAccount().guuid)
            {
                return;
            }
            UIManager.getInstance().showPanel("panelTalkMsg",ShowPanelMode.Cover);
        }
        else if(button.node.name === "延时")
        {
            // 加时：每手牌 3 次，第 1 次免费 +20 秒；第 2/3 次按后台配置扣钻，第 4 次客户端直接拦。
            // 扣费走统一扣费接口 `玩家_消费_命令`（consume_type=延时），服务端 `延长时间_命令` 只负责加时。
            let tier = this.GetDelayTier();
            if(tier.denied)
            {
                this.ShowMsg("本手牌加时次数已用完！");
                return;
            }
            if(!tier.free && Number(GameDataManager.getAccount().stone) < tier.cost)
            {
                this.ShowMsg("钻石不足" + tier.cost + "，无法延时！");
                return;
            }
            if(tier.free)
            {
                this.SendDelayCommand(tier.times, 0);
                return;
            }

            this.pendingDelayTimes = tier.times;
            this.ShowCostConfirm("确认消耗" + tier.cost + "钻石延时" + tier.secs + "秒吗？", "确认延时");
           
        }
        else if(button.node.name === "确认延时")
        {
            button.node.parent.active = false;
            const nTimes = this.pendingDelayTimes > 0 ? this.pendingDelayTimes : this.delayUsedCount + 1;
            this.pendingDelayTimes = 0;
            this.SendDelayCommand(nTimes, ConfigManager.getInstance().GetDelayStone(nTimes));
       
        }
        else if(button.node.name === "翻牌")
        {
            this.ShowFlipReviewConfirm();
        }
        else if(button.node.name === "确认翻牌")
        {
            button.node.parent.active = false;
            this.ConsumeAndFlipReviewCards();
        }
        else if(button.node.name === "翻牌取消")
        {
            this.CloseFlipReviewConfirmPopup();
        }
        else if(button.node.name === "翻牌确认")
        {
            this.CloseFlipReviewConfirmPopup();
            this.ConsumeAndFlipReviewCards();
        }
        else if(button.node.name == "强制秀牌")
        {
            let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_FORCE_SHOW);
            if (Number(GameDataManager.getAccount().stone) < nCost)
            {
                this.ShowMsg("钻石不足" + nCost + "，强制看牌失败！");
                return;
            }
            for(let one of this.gameLogic.arrayPlayer)
            {
                one.FourceLook();
            }

            let strParam = "{\"header\":\"玩家_翻所有人牌_命令\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "玩家_翻所有人牌_命令");
            strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_FORCE_SHOW);
            GameDataManager.getAccount().reqGameCommand(strParam, "玩家_消费_命令");
            button.interactable = false;
            button.node.opacity = 100;
        }
        else if(button.node.name == "看剩余牌")
        {
            let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_LOOK_NEXT);
            if (Number(GameDataManager.getAccount().stone) < nCost)
            {
                this.ShowMsg("钻石不足" + nCost + "，看牌失败！");
                return;
            }

            if (this.gameLogic.GetPlayerCtlByID(0).LookNextCard())
            {
                let strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_LOOK_NEXT);
                GameDataManager.getAccount().reqGameCommand(strParam, "玩家_消费_命令");

                button.interactable = false;
                button.node.opacity = 100;
            }
        }
        else if(button.node.name == "秀牌")
        {
            let nIndex = button.node.parent.getSiblingIndex();
            let strShow = this.gameLogic.GetPlayerCtlByID(0).info.turn_pai;
            if (strShow == "")
            {
                strShow = "00";
            }
            let arrayAll = new Array<string>();
            arrayAll.push(strShow[0].toString());
            arrayAll.push(strShow[1].toString());

            arrayAll[nIndex] = arrayAll[nIndex] == "0" ? "1" : "0";

            let strOut = arrayAll[0] + arrayAll[1];

            let strParam = "{\"header\":\"玩家_翻牌_命令\",\"turn_pai\":\"" + strOut + "\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "玩家_翻牌_命令");
        }
        else if(button.node.name.indexOf("策略")>=0)
        {
            let strType = button.node.name.replace("策略","");
            let strParam = "{\"header\":\"执行安全_命令\",\"style\":\""+ strType + "\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "执行安全_命令");
        }
        else if(button.node.name == "修复")
        {
            let strParam = "{\"header\":\"执行检查_命令\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "执行检查_命令");
        }
        else if (button.node.name == "休或丢")
        {
            let strCur = this.gameLogic.GetPlayerCtlByID(0).info.take;
            let strNew = "关闭";
            if (strCur == "关闭" || strCur == "自动休")
            {
                strNew = button.node.name;
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/休或丢").getComponent(cc.Sprite),"other/休或丢1");
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/自动休").getComponent(cc.Sprite),"other/自动休0");
            }
            else if (strCur == "休或丢")
            {
                strNew = "关闭";
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/休或丢").getComponent(cc.Sprite),"other/休或丢0");
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/自动休").getComponent(cc.Sprite),"other/自动休0");
            }
            this.gameLogic.GetPlayerCtlByID(0).info.take = strNew;

            let strParam = "{\"header\":\"玩家_预定_命令\",\"take\":\"" + strNew + "\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "@P玩家_预定_命令");
        }
        else if (button.node.name == "自动休")
        {
            let strCur = this.gameLogic.GetPlayerCtlByID(0).info.take;
            let strNew = "关闭";
            if (strCur == "关闭" || strCur == "休或丢")
            {
                strNew = button.node.name;
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/休或丢").getComponent(cc.Sprite),"other/休或丢0");
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/自动休").getComponent(cc.Sprite),"other/自动休1");
            }
            else if (strCur == "自动休")
            {
                strNew = "关闭";
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/休或丢").getComponent(cc.Sprite),"other/休或丢0");
                Tool.LoadImg(Tool.GetChild(this.node,"cmd3/自动休").getComponent(cc.Sprite),"other/自动休0");
            }
            this.gameLogic.GetPlayerCtlByID(0).info.take = strNew;
            let strParam = "{\"header\":\"玩家_预定_命令\",\"take\":\"" + strNew + "\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "@P玩家_预定_命令");
        }
        else if(button.node.name == "切牌")
        {
            let strUserID = GameDataManager.getAccount().guuid;
            if(strUserID != this.gameLogic.GetPlayerCtlByID(0).info.strUserID)
            {
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "未参与牌局不能切牌!");
                return;
            }

            let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CUT_CARD);
            if (Number(GameDataManager.getAccount().stone) < nCost)
            {
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "钻石不足" + nCost + "，无法切牌!");
                return;
            }

            this.ShowCutConfirmPopup(nCost);
        }
        else if(button.node.name == "切牌取消")
        {
            this.CloseCutConfirmPopup();
        }
        else if(button.node.name == "切牌确认")
        {
            this.ConfirmCutCard();
        }
        else if(button.node.name == "确认芒果")
        {
            let strName = button.node.parent.getChildByName("name").getComponent(cc.Label).string;
            
            if(strName == "补分")
            {
                //直接显示窗口
                Tool.GetChild(this.node,"带入窗口").active = true;
                this.RefreshBuyinBalance();
            }
            else if(strName == "回坐")
            {
                GameDataManager.getAccount().reqRoomCommand("{\"header\":\"回座_事件\"}", "回座_事件");
            }
            else if(strName == "弹窗")
            {
                this.bFromTC =true;
                let button = Tool.GetChild(this.node,"ConfigMain/补充钵钵").getComponent(cc.Button);
                this.onButtonClick(button);
            }
            else    
            {
                this.onSitButton(strName);
                
            }
            button.node.parent.active = false;
            
        }
        else if(button.node.name === "奖池条")
        {
            Tool.GetChild(this.node,"奖池面板").active = true;
            this.scheduleOnce(()=>{ this.BindJackpotTabClicks(); }, 0);
            this.switchJC("奖池");
        }
        else if(button.node.name === "伙牌举报")
        {
            this.OpenReportWindow();
            return;
        }
        else if(button.node.name === "举报")
        {
            Tool.GetChild(this.node,"举报窗口").active = true;
            //复位
            let arrayAll = Tool.GetChild(this.node,"举报窗口/头像列表/view/举报content").children;
            //刷新当局列表
            let arrayZJ = Tool.GetChild(this.node,"牌局回顾/回顾列表/view/content").children;
            let i=0;
            for(i=0;i<arrayZJ.length;i++)
            {
                let item = arrayZJ[i];
                if(!item.active)
                {
                    arrayAll[i].active = false;
                    arrayAll[i].getChildByName("选择").active = false;
                    continue;
                }
                arrayAll[i].active = true;
                arrayAll[i].name = item.getChildByName("id").getComponent(cc.Label).string.replace("ID:","");
                Tool.GetChild(arrayAll[i],"mask/img").getComponent(cc.Sprite).spriteFrame = Tool.GetChild(item,"head/img").getComponent(cc.Sprite).spriteFrame;
                Tool.GetChild(arrayAll[i],"name").getComponent(cc.Label).string = item.getChildByName("name").getComponent(cc.Label).string;
                arrayAll[i].getChildByName("选择").active = false;
            }
            for(;i<arrayAll.length;i++)
            {
                arrayAll[i].active = false;
            }

            Tool.GetChild(this.node,"举报窗口/公告文本").getComponent(cc.EditBox).string = "";
        }
        else if(button.node.parent.name == "举报content")
        {
            button.node.getChildByName("选择").active = !button.node.getChildByName("选择").active;
        }
        else if(button.node.name === "提交举报")
        {
            this.node.getChildByName("举报扣费提示").active = true;
            let nReportCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_REPORT);
            Tool.GetChild(this.node,"举报扣费提示/msg").getComponent(cc.Label).string = "确认消耗" + nReportCost + "钻石举报玩家吗？";
           
        }
        else if(button.node.name === "确认举报")
        {
            this.node.getChildByName("举报扣费提示").active = false;

            let nReportCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_REPORT);
            if (Number(GameDataManager.getAccount().stone) < nReportCost)
            {
                this.ShowMsg("钻石不足" + nReportCost + "，不能举报！");
                return;
            }



            let arrayAll = Tool.GetChild(this.node,"举报窗口/头像列表/view/举报content").children;

            let strUsers = "";
            for(let one of arrayAll)
            {
                if(one.active == false)
                    continue;
                if(one.getChildByName("选择").active)
                {
                    strUsers += one.name+",";
                }
            } 
            let strMsg = Tool.GetChild(this.node,"举报窗口/公告文本").getComponent(cc.EditBox).string;

            if(strUsers =="")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请选择要举报的用户")
                return;
            }

            if(strMsg =="")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入举报原因！")
                return;
            }
            if(strMsg.length>500)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"文本内容过长！");
                return;
            }
            Tool.GetChild(this.node,"举报窗口").active = false;
            let strParam = "{\"header\":\"举报_玩家_信息\",\"room_id\":\""+GameDataManager.getAccount().roomID+"\",\"player_list\":\""+strUsers+"\",\"grame_round\":\""+this.nCurPage+"\",\"report_info\":\""+Tool.Base64Encode(strMsg)+"\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@举报_玩家_信息");

            strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_REPORT);
            GameDataManager.getAccount().reqHallCommand(strParam, "玩家_消费_命令");
        }
        else if(button.node.name.indexOf("tt")>=0)
        {
            let strName = button.node.name.replace("tt","");
            if(strName == "1")
            {
                this.gameLogic.playingView.displayQP1.node.active = true;
                this.gameLogic.playingView.displayQP2.node.active = false;
                this.gameLogic.playingView.displayQP3.node.active = false;
                this.gameLogic.playingView.displayQP1.playAnimation("animation",1);
            }
            else if(strName == "2")
            {
                this.gameLogic.playingView.displayQP1.node.active = false;
                this.gameLogic.playingView.displayQP2.node.active = true;
                this.gameLogic.playingView.displayQP3.node.active = false;
                this.gameLogic.playingView.displayQP2.playAnimation("animation",1);
            }
            else if(strName == "3")
            {
                this.gameLogic.playingView.displayQP1.node.active = false;
                this.gameLogic.playingView.displayQP2.node.active = false;
                this.gameLogic.playingView.displayQP3.node.active = true;
                this.gameLogic.playingView.displayQP3.playAnimation("animation",1);
            }
        }
        else if(button.node.name === "转盘")
        {
            this.node.getChildByName("转盘").active = true;
            this.GetZhuanPanInfo();
            this.GetZhuanPanList();
        }
        else if(button.node.name === "转盘1") //开始抽奖
        {
            let strParam = "{\"header\":\"玩家_抽奖_命令\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@玩家_抽奖_命令");
        }
    }

    public GetZhuanPanInfo()
    {
        let strParam = "{\"header\":\"获取_玩家_抽奖_信息\"}";
        GameDataManager.getAccount().reqHallCommand(strParam, "P@获取_玩家_抽奖_信息");
    }

    private jcTabHandledName:string = "";
    private jcTabHandledAt:number = 0;

    private OnJCTabSelected(strName:string):void
    {
        if(strName != "奖池" && strName != "奖池总览" && strName != "奖池记录")
            return;
        const now = Date.now();
        if(this.jcTabHandledName === strName && now - this.jcTabHandledAt < 300)
            return;
        this.jcTabHandledName = strName;
        this.jcTabHandledAt = now;
        this.switchJC(strName);
    }

    /** 奖池三页签补齐直接 TOUCH_END 兜底，避免仅依赖 cc.Toggle 的 click 事件导致点不动。 */
    private BindJackpotTabClicks():void
    {
        const cond = Tool.GetChild(this.node,"奖池面板/条件");
        if(cond == null)
            return;
        for(const tn of cond.children)
        {
            if(tn.name !== "奖池总览" && tn.name !== "奖池" && tn.name !== "奖池记录")
                continue;
            const tag:any = tn;
            if(tag.__jcTabTouchBound === true)
                continue;
            tag.__jcTabTouchBound = true;
            const tabName = tn.name;
            tn.on(cc.Node.EventType.TOUCH_END, ()=>{
                if(!cc.isValid(tn) || !tn.activeInHierarchy)
                    return;
                this.OnJCTabSelected(tabName);
            }, this);
        }
    }

    public switchJC(strName:string)
    {
        let arrayAll = Tool.GetChild(this.node,"奖池面板/条件").getComponentsInChildren(cc.Toggle);
        for(let item of arrayAll)
        {
            if(item.node.name == strName)
            {
                item.isChecked = true;
            }
            else
            {
                item.isChecked = false;
            }
        }
        let arrayView = Tool.GetChild(this.node,"奖池面板/容器").children;
        for(let view of arrayView)
        {
            if(view.name == strName)
            {
                view.active = true;
            }
            else
            {
                view.active = false;
            }
        }
        //数据
        if(strName == "奖池记录")
        {
            this.GetAllJiangDetal();
        }
        else
        {
            this.GetAllJiangChiInfo();
        }
    }
    //查询奖池信息
    public GetAllJiangChiInfo()
    {
        const account = GameDataManager.getAccount();
        const clubId = resolveRoomSettingClubId(account);
        const unionId = resolveRoomSettingUnionId(account);
        if (clubId !== "" || unionId !== "")
        {
            // 俱乐部/联盟房走池主查询；普通成员无权限时用 PlayerList 的当前档/合计兜底。
            const context = "P@房间_奖池面板_获取_俱乐部_奖池_配置";
            const params:any = { header: "获取_俱乐部_奖池_配置", context: context };
            if (clubId !== "") params.club_id = clubId;
            if (unionId !== "") params.pool_key = unionId;
            else if (clubId !== "") params.pool_key = "club-" + clubId;
            GameDataManager.getAccount().reqHallCommand(JSON.stringify(params), context);
            return;
        }
        let strParam = "{\"header\":\"查询_奖池_信息\"}";
        GameDataManager.getAccount().reqHallCommand(strParam, "P@查询_奖池_信息");
    }
    //查询奖池记录
    public GetAllJiangDetal()
    {
        const account = GameDataManager.getAccount();
        const strDi = jackpotTier(account.roomSetting);
        const clubId = resolveRoomSettingClubId(account);

        // 俱乐部实时房按俱乐部维度查：传 club_id 时服务端推导该俱乐部所在池
        // （已入盟=联盟池，未入盟=俱乐部池）；大厅房/无俱乐部房不传，保持全服数据。
        const params:any = { header: "查询_奖池_记录", score_type: strDi };
        if (clubId !== "") params.club_id = clubId;
        GameDataManager.getAccount().reqHallCommand(JSON.stringify(params), "P@查询_奖池_记录");
    }

    public bFromTC = false; //从弹窗过来的补分不需要再次确认

    onLeaveRoom(nCode:number)
    {
        if(this.pendingQueueApplyAfterLeave)
        {
            let referenceRoomID = this.queueReferenceRoomID;
            let shouldReturnLobby = this.queueReturnLobbyAfterLeave;
            this.queueReturnLobbyAfterLeave = false;
            if(nCode != 0x200)
            {
                this.FinishQueueLeavePreparation("退出当前房间失败，暂时无法申请排队");
                if(shouldReturnLobby)
                    KBEngine.Event.fire("onGoToMain");
                return;
            }

            this.FinishQueueLeavePreparation("");
            if(MobileManager.instance != null)
                MobileManager.instance.LeaveVoiceRoom();
            GameDataManager.getAccount().roomID = "";
            this.queueRoomLeaveConfirmed = true;
            if(!QueueMatchManager.getInstance().requestApply(referenceRoomID))
                KBEngine.Event.fire("QueueMatchLeaveState", false, "房间已退出，但排队申请失败，请重新申请");
            if(shouldReturnLobby)
                KBEngine.Event.fire("onGoToMain");
            return;
        }
        if(this.pendingSettlementExitToLobby)
        {
            this.pendingSettlementExitToLobby = false;
            this.unschedule(this.OnSettlementExitTimeout);
            if(MobileManager.instance != null)
                MobileManager.instance.LeaveVoiceRoom();
            // 匹配通知可能与主动返回同时到达。QueueMatchManager先处理同一个
            // 退房回包并进入切房阶段时，不能再并发跳大厅。
            if(QueueMatchManager.getInstance().isHandlingRoomNavigation())
                return;
            GameDataManager.getAccount().roomID = "";
            KBEngine.Event.fire("onGoToMain");
            return;
        }
        if(RoomInviteManager.getInstance().isHandlingRoomNavigation())
        {
            if(this.gameLogic != null)
                this.gameLogic.PrepareLeaveRoom();
            return;
        }
        if(QueueMatchManager.getInstance().isHandlingRoomNavigation())
            return;
        if(this.gameLogic != null)
            this.gameLogic.PrepareLeaveRoom();
        if(nCode === 0x200)
        {
            WebSceneLoader.loadScene("login");
        }
        else
        {
            this.HandleLeaveRoomRejected();
        }
    }

    /**
     * 退房被服务端拒绝（最常见是这一手还没结算完）。
     * 不能切场景：切到大厅后服务端仍认为玩家在房间，下一次房间推送就把玩家拉回
     * 牌桌，玩家看到的就是「退出去又被拉回来」。这里留在牌桌、恢复状态，并重新挂
     * 预约，等本手真正结束再退。
     */
    private HandleLeaveRoomRejected():void
    {
        // 没有经过 DoExitRoom 的退房路径（排队/邀请）没有房间号快照，保持原行为。
        if(this.exitRoomIDBeforeLeave === "")
        {
            WebSceneLoader.loadScene("login");
            return;
        }
        UIManager.getInstance().closePanelByName("panelLoading");
        let account = GameDataManager.getAccount();
        if(account != null && (account.roomID === "" || account.roomID === "0"))
            account.roomID = this.exitRoomIDBeforeLeave;
        this.exitRoomIDBeforeLeave = "";
        this.leaveRejectedAt = Date.now();
        if(this.gameLogic != null)
            this.gameLogic.ResetLeaveRoom();
        this.ScheduleExitAfterRound(true);
    }
    onEnterRoom(nCode:number,nRoomID:number)
    {
        if(nCode === 0x200)
        {
            QueueMatchManager.getInstance().rememberEnteredRoom(nRoomID);
            this.queueReferenceRoomID = Number(nRoomID);
            this.queueRoomLeaveConfirmed = false;
        }
        if(RoomInviteManager.getInstance().isHandlingRoomNavigation())
            return;
        if(QueueMatchManager.getInstance().isHandlingRoomNavigation())
            return;
        //准备进入游戏
        if(nCode === 0x200 && GameDataManager.getAccount().bReSendFull) //进入房间成功！
        {
            //游戏内重连，需要获取全量
            this.scheduleOnce(()=>{
                GameDataManager.getAccount().reqGetFullMessage();
                GameDataManager.getAccount().bReSendFull = false;
            },0.5); 
        }
    }

    //恢复房间
    onGetReturnedRoom(nCode:number,nRoomID:number)
    {
        UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
        if(nCode === 0x200) //需要恢复房间
        {
            if(nRoomID != 0) //需要进入房间
            {
                GameDataManager.getAccount().bReSendFull = true;
                const account = GameDataManager.getAccount();
                const clubId = resolveMyRoomClubId(account,this.GetSelfReqClubId());
                account.reqEnterRoom(RoomType.Custom,nRoomID,withRoomClubId("",clubId));
            }
            else
            {
                KBEngine.Event.fire("onGoToMain");
            }
        }
        else
        {
            KBEngine.Event.fire("onGoToMain");
        }
    }

    setRoomInfo()
    {
        //更新房间号
        Tool.GetChild(this.node,"RoomFrame/roomnum").getComponent(cc.Label).string = GameDataManager.getAccount().roomID;
        //更新房间信息
        let test = GameDataManager.getAccount();
        let strSet = GameDataManager.getAccount().roomSetting;
        Debug.Log(strSet);
        let json = JSON.parse(strSet);
        let roles:string = json["special_rule"];
        let arrayRoles = roles.split(" ");

        let strRoomInfo = "";
        let strDiFen = "";
        arrayRoles.forEach((role,idx,array)=>{
            if (role.indexOf("圈芒") >= 0)
            {
                strRoomInfo += role;
                strRoomInfo += "@";
            }
            if (role.indexOf("休揍芒") >= 0)
            {
                strRoomInfo += "休芒/揍芒";
                strRoomInfo += " ";
            }
            if (role.indexOf("底皮") >= 0)
            {
                this.gameLogic.strRoomDipi = role;
                strDiFen = role;
            }
            if (role.indexOf("吃喜") >= 0 && role.indexOf("/") >= 0)
            {
                strRoomInfo += role;
                strRoomInfo += " ";
            }
            if (role.indexOf("九王") >= 0)
            {
                strRoomInfo += role;
                strRoomInfo += "@";

            }
            if (role.indexOf("分少优势") >= 0)
            {
                strRoomInfo += role;
                strRoomInfo += "@";

            }
            if (role.indexOf("手") >= 0)
            {
                strRoomInfo += role;
                strRoomInfo += "@";
            }
            if(role.indexOf("房间名称:")>=0)
            {
                this.gameLogic.strRoomName = role.replace("房间名称:", "");                
            }
            if(role.indexOf("分钟")>=0)
            {
                this.gameLogic.strRoomTime = role;
            }
            if(role.indexOf("人自动开")>=0)
            {                
                this.node.getChildByName("等待开局提示").getComponent(cc.Label).string = "满"+role[0]+"人准备后自动开局";
            }
        },this);
        strRoomInfo = strDiFen + " " + strRoomInfo;
        strRoomInfo = strRoomInfo.replace(RegExp(" ",'g'), "\r\n");
        strRoomInfo = strRoomInfo.replace(RegExp("@",'g'), " ");
        strRoomInfo = strRoomInfo.replace("圈芒", "手手芒");
        strRoomInfo = strRoomInfo.replace("分少优势", "赔小家");
        strRoomInfo = strRoomInfo.replace("手手芒 ", "手手芒/");
        let strTxt = strRoomInfo + (strRoomInfo.indexOf("地九王") >= 0 && strSet.indexOf("特牌") < 0 ? " 无特牌" : "");

        Tool.GetChild(this.node,"RoomFrame/info/类型/地九王").active = strTxt.indexOf("地九王") >= 0 ? true : false;
        Tool.GetChild(this.node,"RoomFrame/info/类型/私密房").active = roles.indexOf("私密房") >= 0 ? true : false;
        Tool.GetChild(this.node,"RoomFrame/info").getComponent(cc.Label).string = strTxt.replace("地九王","");



        //修改等待信息
        // 房间模板可能晚于带入窗口到达；已打开时补刷一次，保证「入座扣钻」的钻石余额行能出现。
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if (buyin != null && buyin.active)
            this.RefreshBuyinBalance();
    }

    showMsg(strMsg:string)
    {
        Tool.GetChild(this.node,"提示/txt").getComponent(cc.Label).string = strMsg;
        this.PlayTipShowAnimate();
        this.unschedule(this.delayCloseMsg);
        this.scheduleOnce(this.delayCloseMsg,2);
    }
    delayCloseMsg()
    {
        this.PlayTipHideAnimate();
    }
    //提示弹入：从小快速蹦出（带一点过冲回弹）
    private PlayTipShowAnimate()
    {
        let transTip = this.node.getChildByName("提示");
        if (transTip == null || !cc.isValid(transTip))
            return;

        transTip.stopAllActions();
        transTip.active = true;
        transTip.opacity = 255;
        transTip.scale = 0.2;
        transTip.runAction(cc.scaleTo(0.18, 1).easing(cc.easeBackOut()));
    }
    //提示收起：缩小并淡出
    private PlayTipHideAnimate()
    {
        let transTip = this.node.getChildByName("提示");
        if (transTip == null || !cc.isValid(transTip))
            return;

        transTip.stopAllActions();
        transTip.runAction(cc.sequence(
            cc.spawn(cc.scaleTo(0.15, 0.2).easing(cc.easeBackIn()), cc.fadeTo(0.15, 0)),
            cc.callFunc(()=>{
                if (cc.isValid(transTip))
                {
                    transTip.active = false;
                    transTip.scale = 1;
                    transTip.opacity = 255;
                }
            })
        ));
    }

    showGameInfo(strMsg:string)
    {
        Tool.GetChild(this.node,"开局提示/txt").getComponent(cc.Label).string = strMsg;
        this.unschedule(this.delayCloseMsg2);
        this.scheduleOnce(this.delayCloseMsg2,2);
    }
    delayCloseMsg2()
    {
        this.node.getChildByName("开局提示").active = false;
    }

    private ParsePromptInfo(strMsg:string):any
    {
        try
        {
            // 兼容服务端历史消息中对象或数组末尾多余的逗号及空白。
            return JSON.parse(strMsg.replace(/,\s*([}\]])/g, "$1"));
        }
        catch(error)
        {
            Debug.Error("PromptInfo Json 格式异常！");
            return null;
        }
    }

    /**
     * PromptInfo2 文档里是数组 ["文本","context","buy_in_min","buy_in_step","buy_in_max"]，
     * 旧代码按 {word, context} 对象解析；两种形态都兼容。
     */
    private ParsePromptInfo2(strMsg:any):any
    {
        let json:any = typeof strMsg === "string" ? this.ParsePromptInfo(strMsg) : strMsg;
        if(json === null || json == null)
            return null;
        if(Array.isArray(json))
        {
            return {
                word: json[0],
                context: json[1],
                buy_in_min: json[2],
                buy_in_step: json[3],
                buy_in_max: json[4]
            };
        }
        if(json["buy_in_min"] == null && json["2"] != null)
        {
            json["buy_in_min"] = json["2"];
            if(json["buy_in_step"] == null)
                json["buy_in_step"] = json["3"];
            if(json["buy_in_max"] == null)
                json["buy_in_max"] = json["4"];
        }
        return json;
    }

    private CacheBuyinHint(json:any):void
    {
        if(json == null)
            return;
        const min = panelGameView.ToBuyinNumber(json["buy_in_min"]);
        // 0 表示「不补芒」，不能覆盖已经拿到的有效最低值。
        if(min <= 0)
            return;
        const step = panelGameView.ToBuyinNumber(json["buy_in_step"]);
        const max = panelGameView.ToBuyinNumber(json["buy_in_max"]);
        this.lastBuyinHint = {
            key: this.GetBuyinHintKey(),
            min: min,
            step: step > 0 ? step : min,
            max: max,
            time: Date.now()
        };
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if(buyin != null && buyin.active)
            this.RefreshBuyinBalance();
    }

    /** 提示文本里的「需要补芒 X 分」是本次带入最低分的下限。 */
    private CacheMangNeed(word:any):void
    {
        const text = word == null ? "" : String(word);
        const match = text.match(/需要补芒\s*([0-9][0-9,]*(?:\.[0-9]+)?)/);
        if(match == null)
            return;
        const need = panelGameView.ToBuyinNumber(match[1].replace(/,/g,""));
        if(need <= 0)
            return;
        this.lastMangNeed = {
            key: this.GetBuyinHintKey(),
            need: need,
            time: Date.now()
        };
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if(buyin != null && buyin.active)
            this.RefreshBuyinBalance();
    }

    private ShowModalPrompt(strMsg:string)
    {
        let nNow = Date.now();
        // 同一错误可能同时从onRoomCommand和PromptInfo返回，短时间内只弹一次。
        if(this.lastModalPrompt == strMsg && nNow - this.lastModalPromptTime < 1500)
            return;

        this.lastModalPrompt = strMsg;
        this.lastModalPromptTime = nNow;
        UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, strMsg);
    }

    /**
     * 坐下失败时服务端会另发 PromptInfo 区分“俱乐部金币不足”和“该俱乐部额度不足”。
     * 先给专用提示留出到达时间；没有专用提示再弹中性的兜底文案。
     * onFallback 只在兜底真正弹出时执行（有专用文案时让服务端那条路径自己收尾）。
     */
    private ShowSitFailureFallback(strMsg:string, onFallback:()=>void = null)
    {
        const serial = this.promptInfoSerial;
        this.scheduleOnce(() => {
            if (this.promptInfoSerial !== serial) return;
            if (Date.now() - this.lastPromptInfoTime < 1500) return;
            if (onFallback != null) onFallback();
            this.ShowModalPrompt(strMsg);
        }, 0.6);
    }

    onPromptInfo(strMsg:string)
    {
        let json = this.ParsePromptInfo(strMsg);
        if(json === null)
        {
            Debug.Log("Json 格式异常！");
            return;
        }
        // §8.4 积分变动推送由常驻的 GameDataManager 统一弹窗（大厅/游戏内都要弹），
        // 这里不再走牌桌内嵌 Label，也避免它更新坐下失败兜底用的时间戳。
        if(GameDataManager.IsClubGoldChangePush(json))
            return;
        let strWord = json["word"];
        if(strWord!=null && strWord != "")
        {
            this.promptInfoSerial++;
            this.lastPromptInfoTime = Date.now();
            // 服务端因钻石池不足解散房间：这是全房通知，必须用置顶提示框让所有玩家看到，
            // 不能再走牌桌内嵌小字（房间关闭后会跟着牌桌一起消失）。
            if(strWord.indexOf("钻石池余额不足") >= 0 && strWord.indexOf("房间解散") >= 0)
            {
                const manager = UIManager.getInstance();
                // showPanel 复用同名节点时不会重跑 start()，先清掉旧提示框，保证文案更新。
                manager.closePanelByName("panelMsgView", ClosePanelMode.Normal);
                manager.closePanelByName("panelMsgView", ClosePanelMode.Top);
                manager.showPanel("panelMsgView", ShowPanelMode.Cover, strWord);
                return;
            }
            if(strWord.indexOf("带入金币不足") >= 0 || strWord.indexOf("俱乐部金币不足") >= 0 ||
                strWord.indexOf("俱乐部额度不足") >= 0 || strWord.indexOf("该俱乐部额度不足") >= 0 ||
                strWord.indexOf("未加入联盟") >= 0)
            {
                // 预坐失败由服务端释放座位，只清理客户端状态，不再额外发送起立。
                this.ClearPreSitState(true);
                let message = strWord;
                if (strWord.indexOf("未加入联盟") >= 0)
                    message = "该俱乐部未加入联盟，请联系大盟主加入联盟";
                else if (strWord.indexOf("额度不足") >= 0)
                    message = "该俱乐部额度不足，请联系大盟主（或确认俱乐部已加入联盟）";
                else if (strWord.indexOf("俱乐部金币不足") >= 0)
                    message = "俱乐部金币不足，请联系合伙人上分";
                this.ShowModalPrompt(message);
                return;
            }
            else if (strWord == "房主同意坐下")
            {
                //this.gameLogic.GetPlayerCtlByID(0).PlayAudio(0, "坐下");
            }
            else if (strWord.indexOf("揍芒") >= 0 || strWord.indexOf("休芒") >= 0 || strWord.indexOf("没搭动") >= 0)
            {
                this.showGameInfo(strWord);
                return;
            }
            else if(strWord.indexOf("弹窗,留座")>=0)
            {
                
                    // let button = Tool.GetChild(this.node,"ConfigMain/补充钵钵").getComponent(cc.Button);
                    // this.onButtonClick(button);
                //弹窗的都需要查询
                this.checkBuMang("弹窗");
                
                return;
            }
            else if(strWord.indexOf("不补芒")>=0)
            {

            }
            else if(strWord.indexOf("至少需要")>=0 || strWord.indexOf("一簸")>=0 ||
                strWord.indexOf("带入必须")>=0 || strWord.indexOf("可带入额度不足")>=0)
            {
                // 服务端已按新公式重算并拒绝；人还在座位上就按最新字段重开弹窗，
                // 金额不在本地猜，文案原样展示服务端结果。
                const account = GameDataManager.getAccount();
                const self = this.gameLogic == null ? null : this.gameLogic.GetPlayerCtlByID(0);
                if(account != null && self != null && self.info.strUserID == account.guuid)
                {
                    this.OpenBuyinWindowFromPrompt();
                    // 服务端刚按最新簸箕余额重算过，重新查一次拿到权威最低值。
                    this.checkBuMang("补分");
                }
                this.ShowModalPrompt(strWord);
            }
            else
                this.showMsg(strWord);
        }
    }
    onPromptInfo2(strMsg:string)
    {
        let json = this.ParsePromptInfo2(strMsg);
        if(json === null)
        {
            Debug.Log("Json 格式异常！");
            return;
        }
        let strWord = json["word"];
        let strContext = json["context"];
        this.CacheBuyinHint(json);
        this.CacheMangNeed(strWord);
        if(strWord!=null && strWord != "")
        {
            if(strWord.indexOf("不补芒")>=0 || strWord.indexOf("已结算")>=0)
            {
                if(strContext == "回坐")
                {
                    GameDataManager.getAccount().reqRoomCommand("{\"header\":\"回座_事件\"}", "回座_事件");
                }
                else if(strContext == "弹窗" || strContext == "补分")
                {
                    // 响应服务端「该带入」的提示时只做界面动作，绝不在这里点「补充钵钵」：
                    // 该按钮在留座倒计时中会再发一次「玩家_补芒_查询」，服务端把 context
                    // 原样回传 → 又进这里，形成每秒一轮的请求死循环（2026-11-07 线上刷屏）。
                    this.OpenBuyinWindowFromPrompt();
                    if(strWord.indexOf("已结算")>=0){
                        this.showMsg(strWord)
                    }
                }
                else
                    this.onSitButton(strContext);
            }
            else
            {
                //提示补芒
                Tool.GetChild(this.node,"芒果提示/msg").getComponent(cc.Label).string = strWord;
                Tool.GetChild(this.node,"芒果提示/name").getComponent(cc.Label).string = strContext;
                this.node.getChildByName("芒果提示").active = true;
            }
        }
    }
    public UpdateGPSInfo()
    {
        let strParam = "{\"header\":\"获取_房间内玩家_地理_命令\"}";
        GameDataManager.getAccount().reqAccountCommand(strParam, "获取_房间内玩家_地理_命令");
    }
    public ShowMsg(strMsg:string)
    {
        Tool.GetChild(this.node,"提示/txt").getComponent(cc.Label).string = strMsg;
        
        this.PlayTipShowAnimate();
        this.unschedule(this.delayCloseMsg);
        this.scheduleOnce(this.delayCloseMsg,2);

    }
    public DelayCloseMsg()
    {
        this.PlayTipHideAnimate();
    }
    //检测GPS是否有相近得玩家
    public CheckCanSitByGps():boolean
    {
        let strEnableGps = ConfigManager.getInstance().enalbe_gps;
        if (strEnableGps == null || strEnableGps != "True" || cc.sys.os == cc.sys.OS_WINDOWS || cc.sys.isBrowser)
            return true;

        //校验和其他玩家距离
        let strCurGps = GpsManager.getInstance().GetCurGps();
        if (strCurGps == "" || strCurGps == "0,0" || strCurGps == "0.0,0.0")
        {
            return false;
        }

        for(let player of this.gameLogic.arrayPlayer)
        {
            if (player.info.strUserID == "init" || player.info.strGps == "" || player.info.strGps == "0,0" || player.info.strGps == "0.0,0.0")   //修复有没开GPS玩家坐下后影响其他玩家
                continue;
            let strDes = GpsManager.getInstance().GetLengthGPS(strCurGps, player.info.strGps);

            if (strDes == "" || Number(strDes) < 300)
            {
                return false;
            }
        }
        return true;
    }
    //检测是否小皮玩法,
    public CheckSmallPlay(strNum:string):string
    {
        let strSet:string = GameDataManager.getAccount().roomSetting;
        if ((strSet.indexOf("0.1/0.3") >= 0 || strSet.indexOf("0.2/0.5") >= 0) && strNum !="敲" && strNum != "")
        {
            
            let fOut = Number(strNum) / 10;
            return fOut.toString();
        }
        else
        {
            return strNum;
        }
    }
    public onRoomCommand(nCode:number, param:string)
    {
        if(param == null)
            return;
        if(param.indexOf("queue_pre_site") >= 0 || param.indexOf("queue_id") >= 0)
            return;
        if(param.indexOf("预坐_事件") >= 0)
        {
            if(nCode != 0x200)
            {
                let bWasPreSitting = this.preSitState != "idle";
                this.ClearPreSitState(true);
                if(bWasPreSitting)
                {
                    const account = GameDataManager.getAccount();
                    const clubRoom = this.GetCurrentRoomClubId() !== "" || isUnionRoom(account);
                    this.ShowSitFailureFallback(clubRoom
                        ? "带入失败，请检查俱乐部额度或积分"
                        : "占座失败，请重新选择座位！");
                }
            }
            return;
        }

        if (param.indexOf("坐下") >= 0)
        {
            if (nCode == 0x200)
            {
                this.RefreshQueueEntryVisibility(true);
                if(param == "坐下_事件1")
                {
                    this.ClearPreSitState(false);
                    Tool.GetChild(this.node,"带入窗口").active = false;
                    this.RefreshRoomInviteEntry();
                    this.ShowMsg("带入成功!");
                }
                else
                {
                    this.ShowMsg("坐下成功！");
                }
                
            }
            else
            {
                this.roomInviteSeatGuardUntil = 0;
                if(param == "坐下_事件1" && this.preSitState == "submitting")
                {
                    this.CancelPreSitReservation(true);
                    const account = GameDataManager.getAccount();
                    const clubRoom = this.GetCurrentRoomClubId() !== "" || isUnionRoom(account);
                    // 具体是“俱乐部金币不足”还是“该俱乐部额度不足”以服务端 PromptInfo 为准；
                    // 这里只在中性兜底，避免把额度不足误报成金币不足。
                    this.ShowSitFailureFallback(clubRoom
                        ? "带入失败，请检查俱乐部额度或积分"
                        : "带入失败，请重新选择座位！");
                }
                else if(param == "坐下_事件1")
                {
                    // 已在座补分被拒：刷新可选金额后弹提示。
                    // 以前这里只刷新不提示，玩家点「确定」像没反应、弹窗一直挂着。
                    // 服务端若另发 PromptInfo（额度不足等）会先弹专用文案，
                    // 这里只做 0.6s 后的中性兜底，并把带入窗口一起收掉——
                    // 提示已经说明带不进，窗口留着只会挡牌桌。
                    this.RefreshBuyinBalance();
                    const account = GameDataManager.getAccount();
                    const clubRoom = this.GetCurrentRoomClubId() !== "" || isUnionRoom(account);
                    this.ShowSitFailureFallback(clubRoom
                        ? "带入失败，请检查俱乐部额度或积分"
                        : "带入失败，请重新选择带入金额！", () => {
                            this.CloseBuyinWindowWithoutSeat();
                        });
                }
            }
        }
        else if(param.indexOf("起立_事件") >= 0 && nCode == 0x200)
        {
            // 起立成功只代表服务器接受请求；牌局进行中本人仍可能保留在本局
            // 座位，不能在PlayerList确认前直接按“已经不在座位”显示排队入口。
            this.RefreshQueueEntryVisibility(this.IsSelfActuallySeated());
            this.RefreshRoomInviteEntry();
        }
    }
    public PlayButtonAudio()
    {

    }
    //计算当前需要显示的选择
    public GetCurDaText():string
    {
        let strSet:string = GameDataManager.getAccount().roomSetting;
        //找到底分，下注分必须为底分的整倍数
        let nPos = strSet.indexOf("底皮");
        let nPosE = strSet.indexOf(" ", nPos);
        let strDi = strSet.substr(nPos, nPosE - nPos);
        strDi = strDi.replace("底皮", "");
        nPos = strDi.indexOf("/");
        strDi = strDi.substr(nPos + 1);

        let  nDi = (strDi.indexOf("0.")>=0)?Number((Number(strDi)*10)):Number(strDi);

        //计算总共需要分的份数
        let nAll = this.gameLogic.GetPlayerCtlByID(0).info.nGoldNum + Number(this.gameLogic.GetPlayerCtlByID(0).info.beicount); //总共的钱，上限
        let nTotleFen = (nAll - Number(this.gameLogic.GetPlayerCtlByID(0).info.min_score)) / nDi;
        //不足一份按照一份算
        if (nTotleFen < 1)
            nTotleFen = 1;
        //计算每一份的高度
        let fOneFenHight = (this.transShowEnd.position.y - this.transShowBegin.position.y) /nTotleFen;

        //得到当前拖拽高度
        let fCurHigth = this.transShow.position.y - this.transShowBegin.position.y;
        if (fCurHigth <= 0)
            fCurHigth = 0;

        //得到当前高度对应的刻度数
        let fCurFen = fCurHigth / fOneFenHight;
        fCurFen = Math.ceil(fCurFen);  //向上取整

        //计算当前的金额
        if (fCurFen >= nTotleFen)
            return "敲";
        else
        {
            let nAdd = fCurFen * nDi;
            if (nAdd>0)
            {
                if(nAdd>500)
                {
                    Debug.Log("111");
                }
                return (Number(this.gameLogic.GetPlayerCtlByID(0).info.min_score)+ nAdd).toString();
            }
            else
            {
                return "0";
            }

        }

    }
    public GetReadRecordInfo()
    {
        const version = ++this.realtimeRecordVersion;
        const account = GameDataManager.getAccount();
        this.realtimeRequestRoomID = account.roomID;
        this.realtimeSeatedList = null;
        this.realtimeSeatedReady = false;
        this.realtimeSettledList = null;
        this.realtimeSettledTotal = 0;
        this.realtimeSettledPage = 0;
        this.realtimeSettledLoading = false;
        this.realtimeSettledDone = false;
        this.realtimeRowsReady = false;
        this.realtimeTailRow = null;
        this.realtimeCountdowns.clear();

        Tool.GetChild(this.node,"实时战绩/战绩列表/view/content").removeAllChildren();
        Tool.GetChild(this.node,"实时战绩/战绩列表").getComponent(cc.ScrollView).scrollToTop();
        const state = Tool.GetChild(this.node,"实时战绩/V8列表状态");
        state.active = true;
        state.getComponent(cc.Label).string = "正在加载…";

        account.reqAccountCommand("{\"header\":\"获取_游戏内玩家_信息_命令\"}", "P@获取_游戏内玩家_信息_命令");
        // 已结算记录走分页接口，第一页和未结算列表并行拉取，谁先到都不会卡住渲染。
        account.reqAccountCommand(JSON.stringify({header:"获取_房间_已结算_玩家_命令", page:0, count:this.realtimePageSize}),
            "P@获取_房间_已结算_玩家_命令");
        this.scheduleOnce(()=>{
            if (version !== this.realtimeRecordVersion) return;
            if (this.realtimeSettledList !== null) return;
            // 该房间没有已结算数据（fixed 模式 / 老服务端不认这条命令）时不能让列表一直转圈。
            this.realtimeSettledList = [];
            this.realtimeSettledDone = true;
            this.TryRenderRealtimeList(version);
        }, 1.5);

        this.StartRealtimeCountdownTick();
    }

    public GetWatchList()
    {
        let strParam = "{\"header\":\"获取_游戏内旁观_信息_命令\"}";
        GameDataManager.getAccount().reqAccountCommand(strParam, "P@获取_游戏内旁观_信息_命令");
        Tool.GetChild(this.node,"实时战绩/围观列表/view/content").removeAllChildren(); 
        this.scrollGuanZhan.scrollToTop();
    }
    private OnRealtimeRecordTouch(event:cc.Event.EventTouch)
    {
        const drawer = Tool.GetChild(this.node,"实时战绩/bg");
        const point = drawer.convertToNodeSpaceAR(event.getLocation());
        // Labels and list children can bubble here. Only the outside veil closes.
        if (Math.abs(point.x) > drawer.width / 2 || Math.abs(point.y) > drawer.height / 2)
            this.CloseAllShow();
    }

    private UpdateRealtimeSqueezeState(checked:boolean)
    {
        Tool.GetChild(this.node,"实时战绩/搓牌开关/V8状态").getComponent(cc.Label).string = checked ? "已开启" : "已关闭";
        // 新美术的开关是「轨道 + 滑块」：滑块按状态左右滑动，轨道本身不动。
        const knob = Tool.GetChild(this.node,"实时战绩/搓牌开关/滑块");
        if (knob !== null)
            knob.x = checked ? 31 : -31;
        // 轨道统一为 V10 酒红金边槽，状态由滑块位置和文字体现。
        const track = Tool.GetChild(this.node,"实时战绩/搓牌开关/Background");
        if (track !== null)
            track.color = cc.Color.WHITE;
        this.RefreshCuoSqueezePriceLabel();
    }

    private FormatRealtimeValue(value:string):string
    {
        const parts = value.split(".");
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        return parts.join(".");
    }

    /** 秒 → 倒计时文本，统一「分:秒」两位数，如 00:23 / 02:00。 */
    private FormatRealtimeCountdown(seconds:number):string
    {
        const value = Math.max(0, Math.floor(seconds));
        const minute = Math.floor(value / 60);
        const second = value % 60;
        return (minute < 10 ? "0" : "") + minute + ":" + (second < 10 ? "0" : "") + second;
    }

    /** 响应只认发起请求时的那个房间，切房/换号后迟到的回包直接丢弃。 */
    private IsRealtimeListCurrent():boolean
    {
        const account = GameDataManager.getAccount();
        return account !== undefined && account !== null && account.roomID === this.realtimeRequestRoomID;
    }

    private RefreshRealtimeSummary(data:any)
    {
        const jList = data.GamePlayerListInfo || [];
        let totalIn = 0;
        let totalScore = 0;
        for (const one of jList)
        {
            totalIn += Number(one.init_money);
            if (Number(one.total_score) > 0) totalScore += Number(one.total_score);
        }
        // Keep the existing server units and positive-score-only total semantics.
        Tool.GetChild(this.node,"实时战绩/总带入").getComponent(cc.Label).string = this.FormatRealtimeValue(String(totalIn));
        Tool.GetChild(this.node,"实时战绩/总得分").getComponent(cc.Label).string = this.FormatRealtimeValue(String(totalScore));
        Tool.GetChild(this.node,"实时战绩/奖池").getComponent(cc.Label).string = this.FormatRealtimeValue(String(data.reward_pool));
    }

    public onGamePlayerListInfo(strParam:string)
    {
        const panel = Tool.GetChild(this.node,"实时战绩");
        if (!panel.active) return;
        if (!this.IsRealtimeListCurrent()) return;
        let data:any;
        try { data = JSON.parse(strParam); }
        catch (error) { Debug.Error("查询实时战绩消息 json格式异常！"); return; }
        if (!data || !Array.isArray(data.GamePlayerListInfo)) return;

        this.realtimeSeatedList = data.GamePlayerListInfo;
        this.realtimeSeatedReady = true;
        this.RefreshRealtimeSummary(data);
        this.TryRenderRealtimeList(this.realtimeRecordVersion);
    }

    public onSettledPlayerListInfo(strParam:string)
    {
        const panel = Tool.GetChild(this.node,"实时战绩");
        if (!panel.active) return;
        if (!this.IsRealtimeListCurrent()) return;
        let data:any;
        try { data = JSON.parse(strParam); }
        catch (error) { Debug.Error("查询已结算记录消息 json格式异常！"); return; }
        if (!data || !Array.isArray(data.result)) return;

        const page = Number(data.number);
        const rows = data.result;
        this.realtimeSettledTotal = Number(data.count);
        this.realtimeSettledLoading = false;
        // 返回空页或已经取满总数，都说明没有下一页了。
        this.realtimeSettledDone = rows.length < this.realtimePageSize ||
            !isFinite(this.realtimeSettledTotal) ||
            (page + 1) * this.realtimePageSize >= this.realtimeSettledTotal;

        if (page === 0 || this.realtimeSettledList === null)
        {
            this.realtimeSettledPage = 0;
            this.realtimeSettledList = rows.slice();
            this.TryRenderRealtimeList(this.realtimeRecordVersion);
            return;
        }

        this.realtimeSettledPage = page;
        for (const one of rows) this.realtimeSettledList.push(one);
        if (this.realtimeRowsReady) this.AppendRealtimeSettledRows(rows, this.realtimeSettledList.length - rows.length);
        this.UpdateRealtimeTail();
    }

    /** 在座列表和已结算第一页都到齐才渲染，避免两边谁先到就把列表画两遍。 */
    private TryRenderRealtimeList(version:number)
    {
        if (!this.realtimeSeatedReady || this.realtimeSettledList === null) return;
        const panel = Tool.GetChild(this.node,"实时战绩");
        if (!panel.active) return;
        const transParent = Tool.GetChild(this.node,"实时战绩/战绩列表/view/content");
        const account = GameDataManager.getAccount();
        const roomID = account.roomID;
        WebLoadingManager.loadBlockingRes("Prefabs/带入记录","正在加载带入记录",(err,obj)=>{
            if (!cc.isValid(this.node) || !cc.isValid(transParent) || !panel.active ||
                version !== this.realtimeRecordVersion ||
                GameDataManager.getAccount() !== account || account.roomID !== roomID) return;
            if (err)
            {
                cc.error(err.message || err);
                const state = Tool.GetChild(this.node,"实时战绩/V8列表状态");
                state.active = true;
                state.getComponent(cc.Label).string = "加载失败，请重新打开";
                return;
            }
            this.realtimeRowPrefab = obj;
            transParent.removeAllChildren();
            this.realtimeCountdowns.clear();
            this.realtimeTailRow = null;

            const seated = this.realtimeSeatedList || [];
            const settled = this.realtimeSettledList || [];
            seated.forEach((one:any,index:number)=>{
                this.FillRealtimeSeatedRow(this.MakeRealtimeRow(transParent), one, index, String(account.guuid));
            });
            if (settled.length > 0)
            {
                this.MakeRealtimeHintRow(transParent, "以下为已结算记录", cc.color(232,204,130), 22);
                settled.forEach((one:any,index:number)=>{
                    this.FillRealtimeSettledRow(this.MakeRealtimeRow(transParent), one, index);
                });
                this.realtimeTailRow = this.MakeRealtimeHintRow(transParent, "", cc.color(232,204,130), 22);
            }
            this.realtimeRowsReady = true;
            this.UpdateRealtimeTail();

            const state = Tool.GetChild(this.node,"实时战绩/V8列表状态");
            state.active = seated.length === 0 && settled.length === 0 && this.realtimeSettledDone;
            state.getComponent(cc.Label).string = "暂无战绩";

            transParent.getComponent(cc.Layout).updateLayout();
            Tool.GetChild(this.node,"实时战绩/战绩列表").getComponent(cc.ScrollView).scrollToTop();
            this.TickRealtimeCountdown();
            // 首屏不足一屏时直接补下一页。
            this.scheduleOnce(()=>this.OnRealtimeScroll(), 0);
        });
    }

    private MakeRealtimeRow(parent:cc.Node):cc.Node
    {
        const node:cc.Node = cc.instantiate(this.realtimeRowPrefab);
        node.parent = parent;
        return node;
    }

    /** 分隔行/加载提示行：只留昵称列的文字并居中，其余列隐藏。 */
    private MakeRealtimeHintRow(parent:cc.Node, text:string, color:cc.Color, fontSize:number = 22):cc.Node
    {
        const node = this.MakeRealtimeRow(parent);
        node.height = 54;
        for (const name of ["in", "score", "countdown", "底", "V8结算底", "head", "ring"])
        {
            const child = node.getChildByName(name);
            if (child !== null) child.active = false;
        }
        // V10 分隔行两侧带金色渐隐线与菱形，居中文字由下方写入。
        const sep = node.getChildByName("V8分隔");
        if (sep !== null) sep.active = true;
        node.getChildByName("V8隔行").active = false;
        node.getChildByName("V8本人底").active = false;
        node.getChildByName("V8本人").active = false;
        node.getChildByName("V8离桌").active = false;
        const labelNode = node.getChildByName("name");
        labelNode.x = 0;
        labelNode.width = 510;
        const label = labelNode.getComponent(cc.Label);
        label.horizontalAlign = cc.Label.HorizontalAlign.CENTER;
        label.fontSize = fontSize;
        label.string = text;
        labelNode.color = color;
        return node;
    }

    /** 战绩行头像：和围观列表一样按玩家 id 取本地头像，没拿到时先显示默认头像并等服务端回包。 */
    private FillRealtimeAvatar(node:cc.Node, one:any)
    {
        const head = node.getChildByName("head");
        if (head === null) return;
        const hasId = one !== null && one !== undefined && one.id !== undefined && one.id !== null && String(one.id) !== "";
        // 没拿到 id 也保留默认头像，避免行内出现空洞。
        head.active = true;
        if (!hasId) return;
        const imgNode = head.getChildByName("img");
        if (imgNode === null) return;
        const img = imgNode.getComponent(cc.Sprite);
        if (img === null) return;
        const avatarIndex = one.photo !== undefined && one.photo !== null ? one.photo.toString() : "";
        const strID = String(one.id);
        if (!ImageManager.getInstance().GetImageByName(strID, avatarIndex, img))
            ImageManager.getInstance().AddWaitFreshImage2Catch(strID, img);
    }

    private FillRealtimeSeatedRow(node:cc.Node, one:any, index:number, strUserID:string)
    {
        const id = String(one.id);
        const isSelf = id === strUserID;
        const seated = this.gameLogic.arrayPlayer.some(player=>id === player.info.strUserID);
        const score = Number(one.total_score);
        node.getChildByName("name").getComponent(cc.Label).string = String(one.name);
        node.getChildByName("in").getComponent(cc.Label).string = this.FormatRealtimeValue(this.CheckSmallPlay(String(one.init_money)));
        node.getChildByName("score").getComponent(cc.Label).string = (score > 0 ? "+" : "") + this.FormatRealtimeValue(this.CheckSmallPlay(String(one.total_score)));
        const countdown = node.getChildByName("countdown");
        const remain = Number(one.play_countdown);
        countdown.getComponent(cc.Label).string = this.FormatRealtimeCountdown(remain);
        // 服务端只在状态变化时下发，客户端本地逐秒递减，收到新消息时以新值为准。
        this.realtimeCountdowns.set(id, {label:countdown.getComponent(cc.Label), endAt: Date.now() / 1000 + Math.max(0, remain)});
        const base = node.getChildByName("底");
        if (base !== null) base.active = true;
        node.getChildByName("V8隔行").active = index % 2 === 1;
        node.getChildByName("V8本人底").active = isSelf && seated;
        node.getChildByName("V8结算底").active = false;
        this.FillRealtimeAvatar(node, one);
        // 只用整行底色高亮自己，「我」字图标不再显示。
        node.getChildByName("V8本人").active = false;
        node.getChildByName("V8离桌").active = !seated;
        // Only data-dependent sign/presence state changes at runtime.
        node.getChildByName("score").color = score > 0 ? cc.color(250,42,42) : score < 0 ? cc.color(150,230,40) : cc.color(240,236,228);
        if (!seated)
            for (const text of node.getComponentsInChildren(cc.Label)) text.node.color = cc.color(178,152,126);
    }

    private FillRealtimeSettledRow(node:cc.Node, one:any, index:number):cc.Node
    {
        const score = Number(one.score);
        node.getChildByName("name").getComponent(cc.Label).string = String(one.name);
        // init_money 是结算那一刻的快照，口径与在座行一致（0.1/0.3 房照样 ÷10）。
        const initMoney = one.init_money === undefined || one.init_money === null ? null : Number(one.init_money);
        node.getChildByName("in").getComponent(cc.Label).string =
            initMoney === null ? "—" : this.FormatRealtimeValue(this.CheckSmallPlay(String(initMoney)));
        node.getChildByName("score").getComponent(cc.Label).string = (score > 0 ? "+" : "") + this.FormatRealtimeValue(this.CheckSmallPlay(String(score)));
        // 已结算记录没有剩余倒计时，这一列直接留横杠。
        node.getChildByName("countdown").getComponent(cc.Label).string = "—";
        // 已结算行只用半透明暗玻璃底，必须撤掉进行中行的酒红底（含左侧金条和红点）。
        const base = node.getChildByName("底");
        if (base !== null) base.active = false;
        node.getChildByName("V8隔行").active = index % 2 === 1;
        node.getChildByName("V8本人底").active = false;
        node.getChildByName("V8结算底").active = true;
        this.FillRealtimeAvatar(node, one);
        node.getChildByName("V8本人").active = false;
        node.getChildByName("V8离桌").active = false;
        // 昵称/带入/倒计时灰化表示已结算，输赢仍保留红绿，方便一眼看出这轮赢亏。
        node.getChildByName("name").color = cc.color(244,240,234);
        node.getChildByName("in").color = cc.color(244,240,234);
        node.getChildByName("countdown").color = cc.color(244,240,234);
        node.getChildByName("score").color = score > 0 ? cc.color(250,42,42) : score < 0 ? cc.color(150,230,40) : cc.color(240,236,228);
        return node;
    }

    private AppendRealtimeSettledRows(rows:any[], startIndex:number)
    {
        const transParent = Tool.GetChild(this.node,"实时战绩/战绩列表/view/content");
        if (!cc.isValid(transParent) || this.realtimeRowPrefab === null) return;
        const tail = this.realtimeTailRow;
        rows.forEach((one:any,index:number)=>{
            const node = this.FillRealtimeSettledRow(this.MakeRealtimeRow(transParent), one, startIndex + index);
            if (cc.isValid(tail)) node.setSiblingIndex(tail.getSiblingIndex());
        });
        transParent.getComponent(cc.Layout).updateLayout();
        this.scheduleOnce(()=>this.OnRealtimeScroll(), 0);
    }

    private UpdateRealtimeTail()
    {
        if (!cc.isValid(this.realtimeTailRow)) return;
        const label = this.realtimeTailRow.getChildByName("name").getComponent(cc.Label);
        if (this.realtimeSettledList === null) return;
        if (this.realtimeSettledLoading) label.string = "正在加载…";
        else if (this.realtimeSettledDone) label.string = this.realtimeSettledList.length > 0 ? "没有更多记录" : "";
        else label.string = "上滑加载更多";
    }

    private BindRealtimeScroll()
    {
        if (this.realtimeScrollBound) return;
        const scrollNode = Tool.GetChild(this.node,"实时战绩/战绩列表");
        if (scrollNode === null) return;
        this.realtimeScroll = scrollNode.getComponent(cc.ScrollView);
        if (this.realtimeScroll === null) return;
        scrollNode.on("scrolling", this.OnRealtimeScroll, this);
        this.realtimeScrollBound = true;
    }

    private OnRealtimeScroll()
    {
        if (this.realtimeScroll === null || this.realtimeSettledList === null) return;
        if (this.realtimeSettledLoading || this.realtimeSettledDone) return;
        if (!Tool.GetChild(this.node,"实时战绩").activeInHierarchy) return;
        // 离底部还有一段就预加载下一页，滑到底不会出现空档。
        const remaining = this.realtimeScroll.getMaxScrollOffset().y - this.realtimeScroll.getScrollOffset().y;
        if (remaining > Math.max(360, this.realtimeScroll.content.parent.height * 0.75)) return;
        this.RequestRealtimeSettledPage();
    }

    private RequestRealtimeSettledPage()
    {
        if (this.realtimeSettledLoading || this.realtimeSettledDone || this.realtimeSettledList === null) return;
        this.realtimeSettledLoading = true;
        this.UpdateRealtimeTail();
        const next = this.realtimeSettledPage + 1;
        GameDataManager.getAccount().reqAccountCommand(
            JSON.stringify({header:"获取_房间_已结算_玩家_命令", page:next, count:this.realtimePageSize}),
            "P@获取_房间_已结算_玩家_命令");
        // 服务端没回包时解锁，下一次滑动还能再试。
        this.scheduleOnce(()=>{
            if (!this.realtimeSettledLoading || this.realtimeSettledPage === next) return;
            this.realtimeSettledLoading = false;
            this.UpdateRealtimeTail();
        }, 3);
    }

    private StartRealtimeCountdownTick()
    {
        this.unschedule(this.TickRealtimeCountdown);
        this.schedule(this.TickRealtimeCountdown, 1, cc.macro.REPEAT_FOREVER, 0.1);
    }

    private TickRealtimeCountdown()
    {
        if (!Tool.GetChild(this.node,"实时战绩").active)
        {
            this.unschedule(this.TickRealtimeCountdown);
            return;
        }
        const now = Date.now() / 1000;
        this.realtimeCountdowns.forEach((item)=>{
            if (!cc.isValid(item.label) || !cc.isValid(item.label.node)) return;
            item.label.string = this.FormatRealtimeCountdown(Math.ceil(item.endAt - now));
        });
    }

    public onGameWatcherListInfo(strParam:string)
    {
        this.scrollGuanZhan.UpdateList(strParam,"GameWatcherListInfo","观战对象",this.PAGE_PER_COUNT,this.setGuanZhanItem.bind(this));
        const cntNode = Tool.GetChild(this.node,"实时战绩/围观底板/V8观战人数");
        if (cntNode !== null)
        {
            const cnt = this.scrollGuanZhan.nCount;
            cntNode.getComponent(cc.Label).string = cnt > 0 ? cnt + " 人观战中" : "";
        }
    }
    public setGuanZhanItem(node:cc.Node,jItem:any)
    {
        node.active = true;
        node.getChildByName("name").getComponent(cc.Label).string = jItem["name"];
        let img = Tool.GetChild(node,"head/img").getComponent(cc.Sprite);
        let avatarIndex = jItem.hasOwnProperty("photo") ? jItem["photo"].toString() : "";
        if (!ImageManager.getInstance().GetImageByName(jItem["id"], avatarIndex, img))
        {
            ImageManager.getInstance().AddWaitFreshImage2Catch(jItem["id"], img);
        }
    }

    
    private nCurPage = 1;
    /** 伙牌举报：最近一次收到的本局玩家原始数据与所属局号。 */
    private latestReviewPlayers:any[] = [];
    private reviewPlayersRound:number = 0;
    private pendingReportRound:number = 0;
    private OnReviewTouch(event:cc.Event.EventTouch)
    {
        const drawer = Tool.GetChild(this.node,"牌局回顾/BG2");
        const point = drawer.convertToNodeSpaceAR(event.getLocation());
        if (Math.abs(point.x) > drawer.width / 2 || Math.abs(point.y) > drawer.height / 2)
            this.CloseAllShow();
    }

    /** 牌局回顾弹窗右上角显示当前房间号；优先当前账号，其次牌桌消息/界面保存的房间号。 */
    private UpdateReviewRoomNum(root:cc.Node)
    {
        if(root == null)
            return;
        const node = root.getChildByName("房间号");
        if(node == null)
            return;
        let roomID = "";
        const account = GameDataManager.getAccount();
        if(account != null && account.roomID != null)
            roomID = String(account.roomID).trim();
        if((roomID === "" || roomID === "0") && this.gameLogic != null && this.gameLogic.strMsgRoomID)
            roomID = String(this.gameLogic.strMsgRoomID).trim();
        if(roomID === "" || roomID === "0")
        {
            const roomNumNode = Tool.GetChild(this.node,"RoomFrame/roomnum");
            if(roomNumNode != null && roomNumNode.getComponent(cc.Label) != null)
                roomID = String(roomNumNode.getComponent(cc.Label).string || "").trim();
        }
        const valid = roomID !== "" && roomID !== "0";
        node.active = valid;
        if(!valid)
            return;
        const label = node.getComponent(cc.Label);
        if(label != null)
            label.string = "房间号：" + roomID;
    }

    private UpdateReviewChrome()
    {
        const root = Tool.GetChild(this.node,"牌局回顾");
        this.UpdateReviewRoomNum(root);
        const total = Math.max(0, Number(this.gameLogic.round_count) - 1);
        const showText = root.getChildByName("文字牌谱").active;
        // 新版参考图无 举报 / 图例 / 顶部局数 节点
        root.getChildByName("举报").active = false;
        root.getChildByName("图例1").active = false;
        root.getChildByName("图例2").active = false;
        const oldRound = root.getChildByName("V8局数");
        if (oldRound != null)
            oldRound.active = false;
        root.getChildByName("V8空记录").active = total <= 0;
        // 信息条：牌局回顾态 与 文字牌谱态 互斥
        const infoBar = root.getChildByName("信息条");
        if (infoBar != null)
            infoBar.active = total > 0 && !showText;
        const textInfo = root.getChildByName("文字信息条");
        if (textInfo != null)
        {
            textInfo.active = total > 0 && showText;
            if (total > 0)
            {
                const jushu = textInfo.getChildByName("文字局数");
                if (jushu != null)
                    jushu.getComponent(cc.Label).string = "第 " + this.nCurPage + " 局";
            }
        }
        const poolTitle = root.getChildByName("奖池 copy");
        if (poolTitle != null)
            poolTitle.active = total > 0 && !showText;
        const poolVal = root.getChildByName("奖池");
        if (poolVal != null)
        {
            const strPool = poolVal.getComponent(cc.Label) != null ? poolVal.getComponent(cc.Label).string : "";
            poolVal.active = total > 0 && !showText && strPool.length > 0 && strPool !== "0";
        }
        if (showText || total <= 0)
        {
            this.SetNodeActive("牌局回顾/芒池", false);
            const mangTitle = root.getChildByName("芒果标题");
            if (mangTitle != null)
                mangTitle.active = false;
        }
        const flipEntry = root.getChildByName("翻牌");
        if (flipEntry != null)
            flipEntry.active = total > 0 && !showText;
        // 翻牌提示文字图片已去掉，保留节点但不再显示。
        const tipEntry = root.getChildByName("翻牌提示");
        if (tipEntry != null)
            tipEntry.active = false;
        const reportEntry = root.getChildByName("伙牌举报");
        if (reportEntry != null)
            reportEntry.active = total > 0 && !showText;
        const tipDeco = root.getChildByName("翻牌提示装饰");
        if (tipDeco != null)
            tipDeco.active = false;
        this.RefreshReviewFlipButton();
        if (total <= 0)
        {
            this.nCurPage = 0;
            Tool.GetChild(root,"分页/页码").getComponent(cc.Label).string = "0 / 0";
            const poolNode = root.getChildByName("奖池");
            if (poolNode != null)
            {
                poolNode.getComponent(cc.Label).string = "";
                poolNode.active = false;
            }
            this.scrollHuiGu.content.removeAllChildren();
            for (const round of ["1", "2", "3"])
                Tool.GetChild(root,"文字牌谱/view/content/" + round + "/list").removeAllChildren();
            this.paipuCounts = [0, 0, 0];
            this.RefreshPaipuLayout();
        }
    }

    /**
     * 已付费翻开的局（key = 房间号#局号）。牌桌里的牌局回顾和结算里的牌局回顾共用一份，
     * 同一局不会重复扣费；重新渲染该局时直接保持全开。
     */
    private static reviewFlipRounds:{[key:string]:boolean} = {};

    public static IsReviewRoundFlipped(strRoomID:string, nRound:number):boolean
    {
        return panelGameView.reviewFlipRounds[(strRoomID == null ? "" : strRoomID) + "#" + nRound] === true;
    }

    public static MarkReviewRoundFlipped(strRoomID:string, nRound:number):void
    {
        panelGameView.reviewFlipRounds[(strRoomID == null ? "" : strRoomID) + "#" + nRound] = true;
    }

    /** 牌局回顾列表里还有没有背面朝上的已发牌（没发的牌节点是关的，不算）。rows 传列表行节点。 */
    public static HasFaceDownCards(rows:cc.Node[]):boolean
    {
        for (let row of rows)
        {
            if (row == null || !cc.isValid(row) || !row.active)
                continue;
            const hand = row.getChildByName("手牌");
            if (hand == null)
                continue;
            for (let card of hand.getComponentsInChildren(PKCardInfoScript))
            {
                if (!card.node.active || (card.nType == 0 && card.nNum == 0))
                    continue;
                const bk1 = card.node.getChildByName("BK1");
                if (bk1 != null && bk1.opacity > 0)
                    return true;
            }
        }
        return false;
    }

    /** 把列表里已发的牌翻成正面；没发的牌（节点未激活）保持不显示。 */
    public static RevealFaceDownCards(rows:cc.Node[]):void
    {
        for (let row of rows)
        {
            if (row == null || !cc.isValid(row) || !row.active)
                continue;
            const hand = row.getChildByName("手牌");
            if (hand == null)
                continue;
            for (let card of hand.getComponentsInChildren(PKCardInfoScript))
            {
                if (!card.node.active || (card.nType == 0 && card.nNum == 0))
                    continue;
                card.ShowFace(0);
            }
        }
    }

    /** 牌局回顾 V10：按 庄/开牌/弃牌(休牌/关牌) 切换行背景、头像环、状态徽标与庄印。 */
    public static ApplyReviewRowVisual(row:cc.Node, strState:string, strBank:string):void
    {
        if (row == null || !cc.isValid(row))
            return;
        const isDealer = strBank === "庄家";
        const isDiscard = strState === "弃牌" || strState === "关牌" || strState === "休牌";

        const bgDealer = row.getChildByName("底_庄");
        const bgOpen = row.getChildByName("底_开牌");
        const bgDiscard = row.getChildByName("底_弃牌");
        if (bgDealer != null)
            bgDealer.active = isDealer;
        if (bgOpen != null)
            bgOpen.active = !isDealer && !isDiscard;
        if (bgDiscard != null)
            bgDiscard.active = !isDealer && isDiscard;

        const ringDealer = row.getChildByName("V7头像框");
        const ringOpen = row.getChildByName("环_开牌");
        const ringDiscard = row.getChildByName("环_弃牌");
        if (ringDealer != null)
            ringDealer.active = isDealer;
        if (ringOpen != null)
            ringOpen.active = !isDealer && !isDiscard;
        if (ringDiscard != null)
            ringDiscard.active = !isDealer && isDiscard;

        const zhuang = row.getChildByName("庄");
        if (zhuang != null)
            zhuang.active = isDealer;

        // 旧版蓝色「本人底」不再显示，本人身份由庄印/高亮体现
        const selfHighlight = row.getChildByName("V8本人底");
        if (selfHighlight != null)
            selfHighlight.active = false;

        const stateNode = row.getChildByName("state");
        if (stateNode != null && stateNode.active)
        {
            let key = "state_open";
            if (strState === "休牌")
                key = "state_rest";
            else if (strState === "弃牌" || strState === "关牌")
                key = "state_discard";
            for (let child of stateNode.children)
            {
                if (child.name.indexOf("state_") === 0)
                    child.active = child.name === key;
                else if (child.name === "state_txt")
                {
                    const lb = child.getComponent(cc.Label);
                    if (lb != null)
                        lb.string = (strState == null || strState.length === 0) ? "开牌" : strState;
                }
            }
        }
    }

    /** 牌局回顾：窄行(594宽)手牌 80×106，两组中心 -77 / +95、y=-3.5，四张牌中心距 86（80宽+6间距）等距排列，且不压右侧分数区。 */
    public static ApplyReviewHandLayout(row:cc.Node):void
    {
        if (row == null || !cc.isValid(row))
            return;
        const hand = row.getChildByName("手牌");
        if (hand == null)
            return;
        const g1 = hand.getChildByName("牌组1");
        const g2 = hand.getChildByName("牌组2");
        if (g1 == null || g2 == null)
            return;

        g1.active = true;
        g2.active = true;
        let has1 = false;
        let has2 = false;
        for (let card of g1.getComponentsInChildren(PKCardInfoScript))
        {
            if (card.node.active)
                has1 = true;
        }
        for (let card of g2.getComponentsInChildren(PKCardInfoScript))
        {
            if (card.node.active)
                has2 = true;
        }
        if (!has1 && !has2)
        {
            g1.active = false;
            g2.active = false;
            return;
        }
        // 结算页 V19 宽行（706）：手牌 80×106、组内间距 6、牌组 ±86（中心距 86 等距），有牌型胶囊时整体上移让位
        if (row._contentSize.width >= 650)
        {
            const px1 = hand.getChildByName("牌型1");
            const px2 = hand.getChildByName("牌型2");
            const hasPaixing = (px1 != null && px1.active) || (px2 != null && px2.active);
            const handY = hasPaixing ? -9.5 : 8.5;
            if (has2)
            {
                g1.setPosition(-86, handY);
                g2.setPosition(86, handY);
            }
            else
            {
                g1.setPosition(-86, handY);
                g2.active = false;
            }
            return;
        }
        if (has2)
        {
            g1.setPosition(-77, -3.5);
            g2.setPosition(95, -3.5);
        }
        else
        {
            // 只有一组（弃牌/未发满）时左对齐于第一组位置
            g1.setPosition(-77, -3.5);
            g2.active = false;
        }
    }

    /** 结算页 V19 文字牌谱：手风琴展开/收起 + 704 宽轮次盒排版。 */
    public static LayoutSettlePaipu(root:cc.Node, expanded:boolean[]):void
    {
        if (root == null || !cc.isValid(root))
            return;
        const content = Tool.GetChild(root, "文字牌谱/view/content");
        if (content == null)
            return;
        const res = root.getChildByName("V19资源");
        const getFrame = (nm:string):cc.SpriteFrame => {
            if (res == null)
                return null;
            const n = res.getChildByName(nm);
            if (n == null)
                return null;
            const sp = n.getComponent(cc.Sprite);
            return sp == null ? null : sp.spriteFrame;
        };
        const frameDown = getFrame("箭头_展开");
        const frameRight = getFrame("箭头_收起");
        const roundNames = ["第一轮", "第二轮", "第三轮"];
        for (let i = 0; i < 3; i++)
        {
            const group = content.getChildByName((i + 1).toString());
            if (group == null)
                continue;
            const list = group.getChildByName("list");
            if (list == null)
                continue;
            const count = list.childrenCount;
            group.active = count > 0;
            if (!group.active)
                continue;
            // 结算页文字牌谱：三轮固定全部展开，不支持收起
            const exp = true;
            const headH = exp ? 62 : 64;
            const listH = exp ? count * 57.7 : 0;
            const padB = exp ? 20 : 0;
            const groupH = headH + listH + padB;
            group.setContentSize(704, groupH);
            const head = group.getChildByName("标题");
            if (head != null)
            {
                head.setContentSize(704, headH);
                head.setPosition(0, -headH / 2);
                const titleLabel = head.getChildByName("标题文字");
                if (titleLabel != null && titleLabel.getComponent(cc.Label) != null)
                    titleLabel.getComponent(cc.Label).string = roundNames[i];
                const arrow = head.getChildByName("箭头");
                if (arrow != null)
                {
                    const sp = arrow.getComponent(cc.Sprite);
                    const want = exp ? frameDown : frameRight;
                    if (sp != null && want != null && sp.spriteFrame !== want)
                        sp.spriteFrame = want;
                }
                const sep = head.getChildByName("分隔线");
                if (sep != null)
                    sep.active = exp;
                const rem = head.getChildByName("剩余标题");
                if (rem != null)
                    rem.active = exp;
            }
            list.active = exp;
            list.setContentSize(704, listH);
            list.setPosition(0, -headH);
            if (exp)
            {
                const listLayout = list.getComponent(cc.Layout);
                if (listLayout != null)
                    listLayout.updateLayout();
            }
        }
        const layout = content.getComponent(cc.Layout);
        if (layout != null)
            layout.updateLayout();
    }

    /** 文字牌谱动态行/分组的高度与摘要统计刷新（行节点可能异步加入，下一帧再排一次）。 */
    private RefreshPaipuLayout():void
    {
        this.UpdatePaipuLayoutNow();
        this.scheduleOnce(() => {
            if (cc.isValid(this.node))
                this.UpdatePaipuLayoutNow();
        }, 0);
    }

    private UpdatePaipuLayoutNow():void
    {
        const root = Tool.GetChild(this.node,"牌局回顾");
        if (root == null)
            return;
        const content = Tool.GetChild(root,"文字牌谱/view/content");
        if (content != null)
        {
            const roundNames = ["第一轮", "第二轮", "第三轮"];
            for (let i = 0; i < 3; i++)
            {
                const group = content.getChildByName((i + 1).toString());
                if (group == null)
                    continue;
                const list = group.getChildByName("list");
                if (list == null)
                    continue;
                const count = list.childrenCount;
                // 本轮没有数据时不显示该轮标题，避免出现空的第二轮/第三轮
                group.active = count > 0;
                const expanded = count > 0;
                list.active = expanded;
                const listH = expanded ? count * 60 : 0;
                const groupH = 56 + listH;
                group.setContentSize(599, groupH);
                const head = group.getChildByName("标题");
                if (head != null)
                {
                    // 组节点 anchor=(0.5,1)：子节点坐标原点在组顶，向下为负；表头贴组顶
                    const headH = Math.min(56, groupH);
                    head.setContentSize(599, headH);
                    head.setPosition(0, -headH / 2);
                    const titleLabel = head.getChildByName("New Label");
                    if (titleLabel != null && titleLabel.getComponent(cc.Label) != null)
                        titleLabel.getComponent(cc.Label).string = (expanded ? "◆ " : "▶ ") + roundNames[i];
                }
                list.setContentSize(576, listH);
                // list anchor=(0.5,1)：顶部放在表头下方 56px
                list.setPosition(0, -56);
                if (expanded)
                {
                    const listLayout = list.getComponent(cc.Layout);
                    if (listLayout != null)
                        listLayout.updateLayout();
                }
            }
            const layout = content.getComponent(cc.Layout);
            if (layout != null)
                layout.updateLayout();
        }
        this.RefreshPaipuSummary();
    }

    private RefreshPaipuSummary():void
    {
        const root = Tool.GetChild(this.node,"牌局回顾");
        if (root == null)
            return;
        const textInfo = root.getChildByName("文字信息条");
        if (textInfo == null)
            return;
        const stat = textInfo.getChildByName("文字统计");
        if (stat == null)
            return;
        let total = 0, rounds = 0;
        for (const n of this.paipuCounts)
        {
            if (n > 0)
            {
                total += n;
                rounds++;
            }
        }
        stat.getComponent(cc.Label).string = rounds + " 轮 · " + total + " 条";
    }

    /** 翻牌按钮的价签与可用状态：后台改了钻石价要跟着变，已翻开的局显示成已翻开。 */
    private RefreshReviewFlipButton()
    {
        const root = Tool.GetChild(this.node,"牌局回顾");
        if (root == null)
            return;
        const button = root.getChildByName("翻牌");
        if (button == null)
            return;
        const label = Tool.GetChild(button,"价格");
        const nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_FLIP);
        const content = Tool.GetChild(this.node,"牌局回顾/回顾列表/view/content");
        // 这一局的牌本来就全开着（比如根本没人盖牌）就不用再点翻牌了。
        const bAllOpen = content != null && content.children.length > 0
            && !panelGameView.HasFaceDownCards(content.children);
        const opened = bAllOpen || panelGameView.IsReviewRoundFlipped(GameDataManager.getAccount().roomID, this.nCurPage);
        const showGem = !opened && nCost > 0;
        // 已翻牌态：切深红底图（烘焙「翻牌」+ 分隔线），隐藏标题/钻标，副文案改「已翻牌」并整体降色调。
        const spr = button.getComponent(cc.Sprite);
        if (spr != null)
        {
            if (this.reviewFlipBtnFrame == null)
                this.reviewFlipBtnFrame = spr.spriteFrame;
            if (this.reviewFlipBtnDoneFrame == null)
            {
                const res = Tool.GetChild(this.node,"牌局回顾/V10资源/翻牌已翻");
                if (res != null)
                {
                    const rs = res.getComponent(cc.Sprite);
                    if (rs != null)
                        this.reviewFlipBtnDoneFrame = rs.spriteFrame;
                }
            }
            const wantFrame = opened ? this.reviewFlipBtnDoneFrame : this.reviewFlipBtnFrame;
            if (wantFrame != null && spr.spriteFrame !== wantFrame)
                spr.spriteFrame = wantFrame;
        }
        const title = button.getChildByName("标题");
        if (title != null)
            title.active = !opened;
        if (label != null)
        {
            const lb = label.getComponent(cc.Label);
            lb.string = opened ? "已翻牌" : (nCost > 0 ? nCost + "钻" : "免费");
            if (opened)
            {
                lb.fontSize = 17;
                lb.lineHeight = 22;
                label.color = cc.color(249, 231, 200, 255);
                label.x = 3.5;
                label.y = -15.3;
            }
            else
            {
                lb.fontSize = 22;
                lb.lineHeight = 26;
                label.color = cc.color(245, 202, 76, 255);
                label.x = showGem ? 12.7 : 0;
                label.y = -11.7;
            }
        }
        const gem = button.getChildByName("钻标");
        if (gem != null)
            gem.active = showGem;
        const comp = button.getComponent(cc.Button);
        if (comp != null)
            comp.interactable = !opened;
        button.opacity = opened ? 200 : 255;
    }

    private HasFaceDownReviewCards():boolean
    {
        const content = Tool.GetChild(this.node,"牌局回顾/回顾列表/view/content");
        return content != null && panelGameView.HasFaceDownCards(content.children);
    }

    /** 把当前这一局所有已发的牌翻成正面；没发的牌（节点未激活）不显示。 */
    private RevealReviewCards()
    {
        const content = Tool.GetChild(this.node,"牌局回顾/回顾列表/view/content");
        if (content != null)
            panelGameView.RevealFaceDownCards(content.children);
    }

    private ShowFlipReviewConfirm()
    {
        if (!this.HasFaceDownReviewCards())
        {
            this.ShowMsg("本局没有未翻开的牌！");
            return;
        }
        const nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_FLIP);
        if (nCost > 0 && Number(GameDataManager.getAccount().stone) < nCost)
        {
            this.ShowMsg("钻石不足" + nCost + "，翻牌失败！");
            return;
        }
        this.ShowFlipReviewConfirmPopup(nCost > 0
            ? "确认消耗" + nCost + "钻石翻开本局所有牌吗？"
            : "确认翻开本局所有牌吗？");
    }

    /** 牌局回顾翻牌确认弹窗：独立 V24 美术，取消关闭、确定后翻牌。 */
    private ShowFlipReviewConfirmPopup(strMsg:string)
    {
        const dialog = this.node == null ? null : this.node.getChildByName("翻牌确认弹窗");
        if (dialog == null)
            return;
        const msg = dialog.getChildByName("msg");
        if (msg != null)
        {
            const lb = msg.getComponent(cc.Label);
            if (lb != null)
                lb.string = strMsg;
        }
        dialog.active = true;
    }

    private CloseFlipReviewConfirmPopup()
    {
        const dialog = this.node == null ? null : this.node.getChildByName("翻牌确认弹窗");
        if (dialog != null)
            dialog.active = false;
    }

    private ConsumeAndFlipReviewCards()
    {
        const strRoomID = GameDataManager.getAccount().roomID;
        if (panelGameView.IsReviewRoundFlipped(strRoomID, this.nCurPage))
        {
            this.RevealReviewCards();
            return;
        }
        const nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_FLIP);
        if (nCost > 0 && Number(GameDataManager.getAccount().stone) < nCost)
        {
            this.ShowMsg("钻石不足" + nCost + "，翻牌失败！");
            return;
        }
        panelGameView.MarkReviewRoundFlipped(strRoomID, this.nCurPage);
        this.RevealReviewCards();
        this.RefreshReviewFlipButton();
        if (nCost > 0)
        {
            const strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_FLIP);
            GameDataManager.getAccount().reqGameCommand(strParam, "玩家_消费_命令");
            this.ShowMsg("已消耗" + nCost + "钻石，本局牌已全部翻开");
        }
    }

    /** 共用扣费提示弹窗：切到对应的确认按钮，避免「延时」和「翻牌」互相串。 */
    private ShowCostConfirm(strMsg:string, strConfirmButton:string)
    {
        const dialog = this.node.getChildByName("扣费提示");
        const delay = dialog.getChildByName("确认延时");
        const flip = dialog.getChildByName("确认翻牌");
        if (delay != null)
            delay.active = strConfirmButton === "确认延时";
        if (flip != null)
            flip.active = strConfirmButton === "确认翻牌";
        Tool.GetChild(dialog,"msg").getComponent(cc.Label).string = strMsg;
        dialog.active = true;
    }

    /** 牌局回顾底部「伙牌举报」：取当前回顾局的所有玩家打开举报弹窗。 */
    private OpenReportWindow(nRound?:number)
    {
        const round = nRound != null && nRound > 0 ? nRound : this.nCurPage;
        const account = GameDataManager.getAccount();
        const roomId = account == null ? "" : String(account.roomID || "");
        if (this.reviewPlayersRound === round && this.latestReviewPlayers.length > 0)
        {
            panelReportPlayers.Open({ roomId: roomId, round: round, players: this.latestReviewPlayers.slice() });
            return;
        }
        // 当前停留在文字牌谱翻页时，先用同一协议拉取本局玩家数据，回包后再弹举报窗口。
        this.pendingReportRound = round;
        const strParam = "{\"header\":\"查询_房间_玩家_战绩_信息\",\"room_id\":\"" + roomId + "\",\"round_id\":\"" + round.toString() + "\"}";
        account.reqAccountCommand(strParam, "@查询_房间_玩家_战绩_信息");
    }

    public ShowHistoryInfo(nRound:number)
    {
        //如果当前是查看牌谱则掉查询牌谱
        if(!Tool.GetChild(this.node,"牌局回顾/回顾列表").active)
        {
            this.ShowHistoryPaiPuInfo(nRound);
            return;
        }


        if (nRound > 0)
        {
            this.nCurPage = nRound;
            Tool.GetChild(this.node,"牌局回顾/分页/页码").getComponent(cc.Label).string = nRound.toString()+" / "+(Number(this.gameLogic.round_count)-1);
            this.UpdateReviewChrome();
            this.SetNodeActive("牌局回顾/芒池", false);
            let strParam = "{\"header\":\"查询_房间_玩家_战绩_信息\",\"room_id\":\"" + GameDataManager.getAccount().roomID + "\",\"round_id\":\"" + nRound.toString() + "\"}";
            GameDataManager.getAccount().reqAccountCommand(strParam, "@查询_房间_玩家_战绩_信息");
        }
    }

    public ShowHistoryPaiPuInfo(nRound:number)
    {
        if (nRound > 0)
        {
            this.nCurPage = nRound;
            Tool.GetChild(this.node,"牌局回顾/分页/页码").getComponent(cc.Label).string = nRound.toString()+" / "+(Number(this.gameLogic.round_count)-1);
            this.UpdateReviewChrome();
            let strParam = "{\"header\":\"查询_房间_玩家_牌谱_信息\",\"room_id\":\"" + GameDataManager.getAccount().roomID + "\",\"round_id\":\"" + nRound.toString() + "\"}";
            GameDataManager.getAccount().reqAccountCommand(strParam, "@查询_房间_玩家_牌谱_信息");
        }
    }

    private strShowPai:string = "";
    public OnRoundScore(strMsg:string)
    {
        // Tool.GetChild(this.node,"牌局回顾/平台").getComponent(cc.Label).string = "";
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let jList = data["RoundScore"];
        let jPlayers:any[] = null;
        if (jList.length > 0)
        {
            let  jRound = jList[0];                      
            if (jRound.hasOwnProperty("remark2"))
            {
                this.strShowPai = jRound["remark2"].toString();
            }

            jPlayers = jRound["players"];            
            for (let i = 0; i < jPlayers.length; i++)
            {
                let jItem = jPlayers[i];
                if(i>=this.scrollHuiGu.content.childrenCount)
                {
                    WebLoadingManager.loadBlockingRes("Prefabs/回顾对象","正在加载牌局回顾",(err,obj)=>{
                        if(!cc.isValid(this.node) || !cc.isValid(this.scrollHuiGu.node))
                            return;
                        if(err)
                        {
                            cc.error(err.message || err);
                            return null;
                        }
                        let node = cc.instantiate(obj);
                        node.parent = this.scrollHuiGu.content;
                        this.setItemInfo(node,jItem);
                        this.RefreshReviewFlipButton();
                    });
                }
                else
                {
                    this.setItemInfo(this.scrollHuiGu.content.children[i],jItem);
                }
            }
            //多余的对象全部删除
            let arrayDel = new Array<cc.Node>();
            for(let i=jPlayers.length;i<this.scrollHuiGu.content.childrenCount;i++)
            {
                arrayDel.push(this.scrollHuiGu.content.children[i]);
            }
            for(let item of arrayDel)
            {
                item.destroy();
            }
        }

        this.latestReviewPlayers = jPlayers != null ? jPlayers.slice() : [];
        this.reviewPlayersRound = this.nCurPage;

        this.UpdateReviewMangChi(jPlayers);
        this.UpdateReviewChrome();

        if (this.pendingReportRound > 0 && this.pendingReportRound === this.nCurPage)
        {
            const targetRound = this.pendingReportRound;
            this.pendingReportRound = 0;
            const account = GameDataManager.getAccount();
            panelReportPlayers.Open({
                roomId: account == null ? "" : String(account.roomID || ""),
                round: targetRound,
                players: this.latestReviewPlayers.slice()
            });
        }
    }

    /** 本局芒池在 remark 第 12 段（index 11）；V10 拆成静态「芒果」+ 动态数值，老记录没有这段就隐藏。 */
    private UpdateReviewMangChi(jPlayers:any[]):void
    {
        const labelNode = Tool.GetChild(this.node,"牌局回顾/芒池");
        const titleNode = Tool.GetChild(this.node,"牌局回顾/芒果标题");
        if (labelNode == null)
            return;

        let strShow = "";
        if (jPlayers != null)
        {
            for (let item of jPlayers)
            {
                if (item == null || item["remark"] == null)
                    continue;
                const arrayAll = item["remark"].toString().split('@');
                if (arrayAll.length <= 11)
                    continue;
                const strSeg = arrayAll[11].trim();
                if (strSeg.length > 0)
                {
                    strShow = strSeg;
                    break;
                }
            }
        }

        if (strShow.length == 0)
        {
            labelNode.active = false;
            if (titleNode != null)
                titleNode.active = false;
            return;
        }
        // 服务端可能下发「芒果:12」「芒果 12」或纯数值，拆掉前缀只保留数值部分
        let strVal = strShow;
        const nColon = Math.max(strVal.indexOf(":"), strVal.indexOf("："));
        if (nColon >= 0)
            strVal = strVal.substr(nColon + 1).trim();
        if (strVal.indexOf("芒果") === 0)
            strVal = strVal.substr(2).trim();
        if (strVal.length <= 0)
            strVal = strShow;
        labelNode.getComponent(cc.Label).string = strVal;
        labelNode.active = true;
        if (titleNode != null)
            titleNode.active = true;
    }

    public setItemInfo(objNew:cc.Node,jOne:any)
    {
        objNew.active = true;
        let strName:string = jOne["user_name"].toString();
        let strID:string = jOne["user_guuid"].toString();
        let strScore:string = jOne["score"].toString();
        let strMark:string = jOne["remark"].toString();

        //处理mark
        let arrayAll = strMark.split('@');
        let strState = arrayAll[0];
        let strCards:string = "{\"hand\":" + arrayAll[1] + "}";
        let strOther1:string = arrayAll[2];
        let strOther2:string = arrayAll[3];
        let strOther3:string = arrayAll[4];
        //strOther5 = arrayAll[5];
        let strBank:string = arrayAll[6];
        let strInitCard:string = "{\"hand\":" + arrayAll[7] + "}";
        let strTurn:string = arrayAll[8]; //眼睛
        let strJC = arrayAll[9]; //奖池
        
        if(Number(strJC)>0)
        {
            Tool.GetChild(this.node,"牌局回顾/奖池").getComponent(cc.Label).string = "+"+strJC;
            Tool.GetChild(this.node,"牌局回顾/奖池").color = cc.color(255, 216, 128, 255);
        }
        else if(Number(strJC) == 0)
        {
            // 新版参考图：奖池为 0 时不显示数值，只保留「奖池」标题
            Tool.GetChild(this.node,"牌局回顾/奖池").getComponent(cc.Label).string = "";
            Tool.GetChild(this.node,"牌局回顾/奖池").active = false;
        }
        else
        {
            Tool.GetChild(this.node,"牌局回顾/奖池").getComponent(cc.Label).string = strJC;
            Tool.GetChild(this.node,"牌局回顾/奖池").color = cc.color(100, 235, 168, 255);
        }




        let strPeiXiaoJia = arrayAll.length<=10?"": arrayAll[10];


        let arrayCardsInit = new Array<CardInfo>();
        let cardLast:CardInfo = null; //尾牌
        //解析初始手牌
        let dHandInit = JSON.parse(strInitCard);
        let jHandAllInit = dHandInit["hand"];
        for (let j = 0; j < 2; j++) //前2张
        {
            let  jOneCard = jHandAllInit[j];
            arrayCardsInit.push(new CardInfo(Number(jOneCard[0]), Number(jOneCard[1])));
        }
        //有最后一张
        if(jHandAllInit.length == 4)
        {
            let jOneCard = jHandAllInit[3];
            cardLast = new CardInfo(Number(jOneCard[0]), Number(jOneCard[1]));
        }



        let arrayCards = new Array<CardInfo>();
        //解析手牌
        let dHand = JSON.parse(strCards);
        let jHandAll = dHand["hand"];
        for (let j = 0; j < jHandAll.length; j++)
        {
            let jOneCard = jHandAll[j];
            arrayCards.push(new CardInfo(Number(jOneCard[0]), Number(jOneCard[1])));
        }

           //刷新显示数据                    
           objNew.getChildByName("name").getComponent(cc.Label).string = strName;
           objNew.getChildByName("id").getComponent(cc.Label).string = "ID:" + strID;
           const selfHighlight = objNew.getChildByName("V8本人底");
           if (selfHighlight) selfHighlight.active = strID === GameDataManager.getAccount().guuid;

           //objNew.getChildByName("小家").active = (strPeiXiaoJia == "赔小家" ? true : false);

           objNew.getChildByName("庄").active = (strBank == "庄家");
           objNew.getChildByName("state").active = (strState != "花牌" && strState != "关牌");

           let strShowScore = strScore.indexOf("-") >= 0 ? strScore : (strScore == "0" ? strScore : "+" + strScore);
           let scoreNode = objNew.getChildByName("score");
           scoreNode.active = true;
           scoreNode.getComponent(cc.Label).string = strShowScore;
           if (strShowScore.indexOf("-") >= 0)
               scoreNode.color = cc.color(100, 235, 168, 255);
           else if (strShowScore.indexOf("+") >= 0)
               scoreNode.color = cc.color(255, 74, 84, 255);
           else
               scoreNode.color = cc.color(255, 242, 216, 255);

           let arrayTxt = objNew.getChildByName("list").getComponentsInChildren(cc.Label);
           let nCur = 4;
           for (let one of arrayTxt)
           {
               let rawTxt = arrayAll[nCur];
               let strTxt = rawTxt == null ? "" : String(rawTxt).trim();
               nCur--;
               if (one.node.name === "2")
               {
                   // 主分已由 score 单独展示，list/2 保留节点但不再重复显示
                   one.node.active = false;
                   continue;
               }
               one.node.color = one.node.name === "1" ? cc.color(255, 214, 150, 255) : cc.color(242, 224, 214, 255);
               if (strTxt == "")
               {
                   one.string = "";
                   one.node.active = (one.node.name === "3");
                   continue;
               }
               let nP = strTxt.indexOf(":");
               if(nP>0)
               {
                   let strSub1 = strTxt.substr(0, nP+1);
                   let strSub2 = strTxt.substr(nP + 1);
                   strSub2 = this.CheckSmallPlay(strSub2);
                   one.string = strSub1 + strSub2;
               }
               else
               {
                   one.string = this.CheckSmallPlay(strTxt);
               }
               one.node.active = (one.node.name === "3") || one.string.trim().length > 0;
           }

        //    if (strShowScore.indexOf("-") >= 0)
        //    {
        //         transScore.color = cc.color(21, 255, 139, 255);
        //    }
        //    else if (strShowScore.indexOf("+") >= 0)
        //    {
        //         transScore.color = cc.Color.RED;
        //    }

           //刷新手牌
           let handCard:Array<PKCardInfoScript> = objNew.getChildByName("手牌").getComponentsInChildren(PKCardInfoScript);

           // 牌局回顾牌背跟随玩家「设置 → 牌背」里的真实选择（0蓝/1红/2绿）
           for(let one of handCard)
           {
               one.SetFixedBackFrame(null);
               one.ApplyCardBack();
           }


           let nPos = 0;
           for (; nPos < arrayCards.length; nPos++)
           {
               let card = arrayCards[nPos];
               handCard[nPos].node.active = true;
               handCard[nPos].SetCardValue(card.nType, card.nNum, 0);

               //复位横线
               handCard[nPos].node.getChildByName("line").active = false;
               if (strState == "弃牌" || strState == "关牌" || strState == "休牌" ||arrayCards.length<4)
               {

               }
               else
               {
                    //检测是否时初始牌
                    for (let one of arrayCardsInit)
                    {
                        if (card.nType == one.nType && card.nNum == one.nNum)
                        {
                            let imgLine = handCard[nPos].node.getChildByName("line");
                            imgLine.active = true;
                            imgLine.color = cc.color(248, 214, 72, 255);
                            break;
                        }
                    }
                    if(cardLast != null && card.nType == cardLast.nType && card.nNum == cardLast.nNum)
                    {
                        let imgLine = handCard[nPos].node.getChildByName("line");
                        imgLine.active = true;
                        imgLine.color = cc.color(255, 78, 86, 255);
                    }
               }


           }
           for (; nPos < 4; nPos++)
           {
               handCard[nPos].node.active = false;
           }

           if (strState == "花牌")
           {
               objNew.getChildByName("三花").active = true;
               objNew.getChildByName("三花").getComponent(cc.Label).string = "三花";
           }
           else
           {
               objNew.getChildByName("三花").active = false;
           }

           let strUserID = GameDataManager.getAccount().guuid;
           if ((strState == "弃牌" || strState == "休牌" || strState == "关牌") && strID != strUserID && this.strShowPai!="秀")
           {
               handCard[0].ShowFace(1);
               handCard[1].ShowFace(1);
           }

           //是否秀过牌
           if(strState == "弃牌" && strTurn.length>=2)
           {
               if(strTurn[0].toString() == "1")
               {
                   handCard[0].ShowFace(0);
               }
               if(strTurn[1].toString() == "1")
               {
                   handCard[1].ShowFace(0);
               }
           }



           //刷牌型
           if (arrayCards.length < 4 || strState == "花牌")
           {
               Tool.GetChild(objNew,"手牌/牌型1").active = false;
               Tool.GetChild(objNew,"手牌/牌型2").active = false;
           }
           else
           {
               if (strState == "弃牌" || strState == "休牌")
               {
                   Tool.GetChild(objNew,"手牌/牌型1").active = false;
                   Tool.GetChild(objNew,"手牌/牌型2").active = false;
               }
               else
               {
                   let strCardName = DrhNameManager.getInstance().GetDrhNameByCard(Tool.GetArrayRange(arrayCards,0,2));
                   Tool.GetChild(objNew,"手牌/牌型1").active = true;
                   Tool.GetChild(objNew,"手牌/牌型1").getComponent(cc.Label).string = strCardName;

                   strCardName = DrhNameManager.getInstance().GetDrhNameByCard(Tool.GetArrayRange(arrayCards,2,2));
                   Tool.GetChild(objNew,"手牌/牌型2").active = true;
                   Tool.GetChild(objNew,"手牌/牌型2").getComponent(cc.Label).string = strCardName;
               }
           }

           let img = Tool.GetChild(objNew,"head/img").getComponent(cc.Sprite);
           if (!ImageManager.getInstance().GetImageByName(strID, "", img))
           {
               ImageManager.getInstance().AddWaitFreshImage2Catch(strID, img);
           }

           // 这一局已经付过翻牌费用的话，重新渲染后也要保持全开
           if(panelGameView.IsReviewRoundFlipped(GameDataManager.getAccount().roomID, this.nCurPage))
           {
               for(let one of handCard)
               {
                   if(one.node.active && !(one.nType == 0 && one.nNum == 0))
                       one.ShowFace(0);
               }
           }

           panelGameView.ApplyReviewRowVisual(objNew, strState, strBank);
           panelGameView.ApplyReviewHandLayout(objNew);
    }



    public nCurRoomTime:number;
    public txtRoomTime:cc.Label = null;
    //房间倒计时
    public callbackRoomTimeCount()
    {
        if(this.txtRoomTime === null)
            this.txtRoomTime = Tool.GetChild(this.node,"实时战绩/title2/倒计时").getComponent(cc.Label);
        const seconds = this.gameLogic.GetRoomRemainingSeconds();
        this.nCurRoomTime = seconds;
        this.txtRoomTime.string = seconds === null ? "--:--:--" : RoomCountdown.format(seconds, true);
    }

    public OnOtherInfo(strParam:string)
    {
        let data = JSON.parse(strParam);
        if (data == null)
        {
            Debug.Error("查询_房间地理信息 json格式异常！");
            return;
        }
        let jList = data["OtherInfo"];

        this.mapID2Gps.clear();
       
        for (let i = 0; i < jList.length; i++)
        {
            let jOne = jList[i];
            let strID = jOne["id"].toString();            
            let gps = jOne["gps"].toString();
            
            this.mapID2Gps.set(strID,gps);
        }

        //刷新到每个人头上
        for(let player of this.gameLogic.arrayPlayer)
        {
            if(this.mapID2Gps.has(player.info.strUserID))
            {
                player.info.strGps = this.mapID2Gps.get(player.info.strUserID);
            }
        }

        //如果时第一次进入房间，需要判断是否存在距离相近的玩家
        if (strParam.indexOf("校验能否观战") >= 0)
        {
            if (!this.CheckCanSitByGps())
            {
                //退出房间，并取消所有房间内消息监听
                if(this.gameLogic != null)
                    this.gameLogic.PrepareLeaveRoom();
                KBEngine.Event.deregisterOut(this);
                GameDataManager.getAccount().setDefinedProperty("roomID", "");
                GameDataManager.getAccount().reqStopGame();
                GameDataManager.getAccount().reqLeaveRoom();
                this.node.getChildByName("GPS警告").active = true;                
            }
        }
    }
    public SystemInfo(strMsg:string)
    {
        if(RoomInviteManager.isRoomInviteSystemMessage(strMsg))
            return;
        let data = JSON.parse(strMsg);
        if (data == null)
        {
            return;
        }
        let strContent:string = data["system_content"];


        let arrayAll = strContent.split(',');

        // 全服通知的房间字段恒为空（后台固定发送 ",,,," + 内容）。旧写法 roomID == arrayAll[2]
        // 在结算等 account.roomID 已被清空/归零的阶段会与空串弱相等命中，误播喜金音效。
        // 现只认「非 0 的有效房间号」，并统一按数值比较。
        let account = GameDataManager.getAccount();
        let nMsgRoomID = Number(arrayAll[2]);
        if(account != null && isFinite(nMsgRoomID) && nMsgRoomID > 0 && nMsgRoomID === Number(account.roomID))
        {
            let strUserID = GameDataManager.getAccount().guuid;

            this.node.getChildByName("奖池").active = true;

            Tool.GetChild(this.node,"奖池/num").getComponent(cc.Label).string = arrayAll[3];
            this.showMsg(arrayAll[4]);

            this.displayJC.playAnimation("newAnimation",1);

            //播放声音
            this.gameLogic.PlayAudio2("喜金");
        }
  
    }
    public onExChange(nCode:number)
    {
        let strMsg = "";
        if (nCode == 0x200) //成功
        {
            strMsg = "交易成功！";
        }
        else if (nCode == 0x302)
        {
            strMsg = this.GetCurrentRoomClubId() !== "" ? "俱乐部金币不足，转账失败！" : "余额不足，转账失败！";
        }
        else if (nCode == 0x303)
        {
            strMsg = "用户不存在，转账失败！";
        }
        else if (nCode == 0x304)
        {
            strMsg = "不能给自己转账！";
        }
        else if (nCode == 0x305)
        {
            strMsg = "不能给非关联账户转账！";
        }
        else if (nCode == 0x306)
        {
            strMsg = "房卡不能回转！";

        }
        else if(nCode == 0x307)
        {
            strMsg = "未设置初始密码，请设置后再操作！";
        }
        else if(nCode == 0x308)
        {
            strMsg = "密码错误，请重新输入";
        }
        else
        {
            strMsg = "交易失败！";
        }

        UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
        UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, strMsg);
    }
    
    public onSitButton(param:string)
    {
            if(this.preSitState != "idle")
            {
                this.ShowMsg("正在占座，请稍候！");
                return;
            }

            //检测当前是否已经坐下
            let strUserID = GameDataManager.getAccount().guuid;
            if (strUserID == this.gameLogic.GetPlayerCtlByID(0).info.strUserID)
            {
                this.ShowMsg("已经坐下了！");
                return;
            }

            //检测是否人满
            let nCountAll = 0;
            this.gameLogic.arrayPlayer.forEach((player,idx,array)=>{
                if (player.info.strUserID != "init")
                {
                    nCountAll++;
                }
            },this);


            if (!GpsManager.getInstance().IsGpsOpen()) //判断GPS是否打开
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"当前手机定位功能未开启，建议您到手机系统中打开定位服务");                
                return;
            }

            if(!this.CheckCanSitByGps())
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"你的距离和其他玩家过近，请更换网络环境!");   
                return;
            }


            //是否坐过，如果坐过直接带入
            for(let one of this.gameLogic.arraySited)
            {
                if (one == strUserID) //已经坐过了， 直接发起坐下
                {
                    let strName = param.replace("坐下", "");
                    //计算出真实坐下位置
                    let nSitPos = this.gameLogic.nSelfIndex + Number(strName);
                    if (nSitPos > this.gameLogic.MAX_PLAYER - 1)
                    {
                        nSitPos = nSitPos - this.gameLogic.MAX_PLAYER;
                    }
                    // 旧玩家直接坐下没有预坐状态，用短保护覆盖坐下请求到PlayerList回推的窗口。
                    this.roomInviteSeatGuardUntil = Date.now() + 10000;
                    RoomInviteManager.getInstance().onRoomAudienceStateChanged();
                    GameDataManager.getAccount().reqRoomCommand("{\"header\":\"坐下_事件\",\"site\":" + nSitPos.toString() + "}", "坐下_事件");
                    return;
                }
            }


            //首次坐下先锁座；PlayerList确认占座成功后再自动打开带入窗口。
            let strName = param.replace("坐下", "");
            let nSitPos = this.gameLogic.nSelfIndex + Number(strName);
            if (nSitPos > this.gameLogic.MAX_PLAYER - 1)
                nSitPos = nSitPos - this.gameLogic.MAX_PLAYER;

            this.preSitState = "waiting";
            this.preSitSite = nSitPos;
            RoomInviteManager.getInstance().onRoomAudienceStateChanged();
            GameDataManager.getAccount().reqRoomCommand("{\"header\":\"预坐_事件\",\"site\":" + nSitPos.toString() + "}", "预坐_事件");
    }

    // DrhLogicMgr完成PlayerList渲染后调用，保证先显示占座状态，再弹出带入选择。
    public OnPlayerListUpdatedForPreSit()
    {
        let strUserID = GameDataManager.getAccount().guuid;
        let isSelfSeated = this.gameLogic.GetPlayerCtlByID(0).info.strUserID == strUserID;
        this.RefreshQueueEntryVisibility(isSelfSeated);
        // 预约退房的玩家在局中点过「退出房间」，本手牌一结束就真正退房。
        this.CheckPendingExitAfterRound();
        this.RefreshRoomInviteEntry();
        RoomInviteManager.getInstance().onRoomAudienceStateChanged();
        // 留座到期、主动站起或被服务端清座后自己已经不在座位上，带入窗口留着也提交不了。
        if(!isSelfSeated)
            this.CloseBuyinWindowWithoutSeat();
        if(this.preSitState == "idle")
            return;

        if(this.preSitState == "waiting")
        {
            if(!isSelfSeated)
                return;

            if(this.gameLogic.nSelfIndex != this.preSitSite)
            {
                this.CancelPreSitReservation();
                this.ShowMsg("占座位置异常，请重新选择座位！");
                return;
            }

            this.preSitState = "selecting";
            if(this.preSitQueueId != "")
                QueueMatchManager.getInstance().consumeReservation(GameDataManager.getAccount().roomID, this.preSitSite);
            this.bFromTC = true;
            let button = Tool.GetChild(this.node,"ConfigMain/补充钵钵").getComponent(cc.Button);
            this.onButtonClick(button);
            return;
        }

        // 选择期间服务端因超时释放座位时，PlayerList会移除当前玩家。
        if(!isSelfSeated)
        {
            this.ClearPreSitState(true);
            this.ShowMsg("占座已超时，请重新选择座位！");
        }
    }

    /**
     * 自己已经不在座位上时关掉带入窗口。
     * 预坐/选座流程里的窗口是「坐上座位后才弹」的，所以这里只处理失去座位这一种情况。
     */
    private CloseBuyinWindowWithoutSeat()
    {
        if(!cc.isValid(this.node))
            return;
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if(buyin != null && buyin.active)
            buyin.active = false;
    }

    /** 留座倒计时走完（DrhPlayerLogic.showLiuZuoCount），座位即将被服务端收回。 */
    private OnSelfSeatTimeout()
    {
        this.CloseBuyinWindowWithoutSeat();
    }

    private CancelPreSitReservation(includeSubmitting:boolean = false)
    {
        if(this.preSitState == "idle" || (this.preSitState == "submitting" && !includeSubmitting))
            return;

        this.ClearPreSitState(true);
        GameDataManager.getAccount().reqRoomCommand("{\"header\":\"起立_事件\"}", "起立_事件");
    }

    private ClearPreSitState(closeBuyIn:boolean)
    {
        this.preSitState = "idle";
        this.preSitSite = -1;
        this.preSitQueueId = "";
        if(closeBuyIn)
            Tool.GetChild(this.node,"带入窗口").active = false;
    }

    /**
     * 邀请入口直接预制在 drh8.fire 的本人头像区域，脚本只负责显隐、动画、冷却和发送。
     */
    private BindRoomInviteUI()
    {
        this.roomInviteEntryNode = Tool.GetChild(this.node, "UserInfo/player0/一键邀请");
        if(this.roomInviteEntryNode == null)
        {
            cc.error("drh8 场景缺少一键邀请节点");
            return;
        }
        this.roomInviteEntryLabel = Tool.GetChild(this.roomInviteEntryNode, "文字").getComponent(cc.Label);
        this.roomInviteEntryButton = this.roomInviteEntryNode.getComponent(cc.Button);
        this.roomInviteGlowNode = Tool.GetChild(this.roomInviteEntryNode, "呼吸光");
        this.roomInviteRingNode = Tool.GetChild(this.roomInviteEntryNode, "旋转光环");
        let inviteAnimationNode = Tool.GetChild(this.roomInviteEntryNode, "邀请动画");
        this.roomInviteSkeleton = inviteAnimationNode == null ? null : inviteAnimationNode.getComponent(sp.Skeleton);
        if(this.roomInviteSkeleton == null)
        {
            cc.error("drh8 场景缺少一键邀请 Spine 动画");
            let legacySprite = this.roomInviteEntryNode.getComponent(cc.Sprite);
            if(legacySprite != null)
                legacySprite.enabled = true;
            // V25 一键邀请整图已包含文字和光环，缺 Spine 时不再叠加旧文字/蓝光环，避免重影。
            this.roomInviteEntryLabel.node.active = false;
            this.roomInviteGlowNode.active = false;
            this.roomInviteRingNode.active = false;
        }
        // 节点在场景里默认隐藏，部分Creator版本不会让基类遍历到隐藏按钮，
        // 因此这里显式绑定一次，并先移除可能由基类添加的同目标监听，避免重复发送。
        this.roomInviteEntryButton.node.targetOff(this);
        this.roomInviteEntryButton.node.on("click", ()=>{
            this.onButtonClick(this.roomInviteEntryButton);
            this.PlayAudio("按键");
        }, this);
        // 等待首个PlayerList确认本人已经正式坐下，避免观战进入时入口闪现。
        this.roomInviteEntryNode.active = false;
    }

    private SetRoomInviteAnimation(active:boolean)
    {
        if(active && this.roomInviteAnimationRunning)
            return;
        this.roomInviteAnimationRunning = active;

        // 新视觉直接使用场景内预制的 Spine 动画。父节点仍承担按钮点击、显隐和冷却逻辑，
        // 不在代码中重新绘制光环，确保 Creator 内可以直接预览最终效果。
        if(this.roomInviteSkeleton != null && cc.isValid(this.roomInviteSkeleton))
        {
            this.roomInviteSkeleton.node.active = active;
            this.roomInviteSkeleton.paused = !active;
            if(active)
            {
                let current = this.roomInviteSkeleton.getCurrent(0);
                if(current == null || current.animation == null || current.animation.name != "animation")
                    this.roomInviteSkeleton.setAnimation(0, "animation", true);
            }
            return;
        }

        // Spine 资源缺失时才回退旧节点，避免线上因资源异常出现一个完全不可见的按钮。
        if(this.roomInviteGlowNode != null && cc.isValid(this.roomInviteGlowNode))
        {
            this.roomInviteGlowNode.stopAllActions();
            this.roomInviteGlowNode.scale = 1;
            this.roomInviteGlowNode.opacity = active ? 38 : 0;
            if(active)
            {
                this.roomInviteGlowNode.runAction(cc.repeatForever(cc.sequence(
                    cc.spawn(cc.fadeTo(0.95, 88), cc.scaleTo(0.95, 1.04)),
                    cc.spawn(cc.fadeTo(0.95, 24), cc.scaleTo(0.95, 0.98))
                )));
            }
        }

        if(this.roomInviteRingNode != null && cc.isValid(this.roomInviteRingNode))
        {
            this.roomInviteRingNode.stopAllActions();
            this.roomInviteRingNode.angle = 0;
            this.roomInviteRingNode.opacity = active ? 45 : 0;
            if(active)
                this.roomInviteRingNode.runAction(cc.repeatForever(cc.rotateBy(4.6, -360)));
        }
    }

    private CountSeatedPlayers():number
    {
        if(this.gameLogic == null || this.gameLogic.arrayPlayer == null)
            return 0;
        let count = 0;
        this.gameLogic.arrayPlayer.forEach((player:DrhPlayerLogic)=>{
            if(player != null && player.info != null && player.info.strUserID != "" && player.info.strUserID != "init")
                count++;
        });
        return count;
    }

    private GetRoomInviteMinBuyIn():number
    {
        let account = GameDataManager.getAccount();
        let roomSetting = account == null || account.roomSetting == null ? "" : account.roomSetting.toString();
        let match = roomSetting.match(/最小带入\s*([0-9]+(?:\.[0-9]+)?)/);
        if(match == null)
            return 0;
        let minBuyIn = Number(match[1]);
        return isFinite(minBuyIn) && minBuyIn > 0 ? minBuyIn : 0;
    }

    /** 房间邀请在牌桌内只允许没有正式座位的观战玩家接收。 */
    public GetRoomInviteAudienceState():string
    {
        if(this.gameLogic == null)
            return "unknown";
        // 从玩家点空位开始就按已占座处理，覆盖预坐请求发出到PlayerList回推之间的窗口。
        if(this.preSitState != "idle")
            return "seated";
        if(Date.now() < this.roomInviteSeatGuardUntil)
            return "seated";
        let account = GameDataManager.getAccount();
        if(account == null || account.guuid == null || account.guuid.toString() == "")
            return "unknown";
        let self = this.gameLogic.GetPlayerCtlByID(0);
        if(self == null || self.info == null || self.info.strUserID == null)
            return "unknown";
        return self.info.strUserID == account.guuid.toString() ? "seated" : "spectator";
    }

    private CanShowRoomInviteEntry():boolean
    {
        if(this.gameLogic == null || this.preSitState != "idle")
            return false;
        let account = GameDataManager.getAccount();
        if(account == null || account.roomID == null || Number(account.roomID) <= 0)
            return false;
        let self = this.gameLogic.GetPlayerCtlByID(0);
        if(self == null || self.info == null || self.info.strUserID != account.guuid || self.info.emState == PlayerState.init)
            return false;
        if(this.gameLogic.round_count != "0" || this.gameLogic.strGameState != "init")
            return false;
        return this.CountSeatedPlayers() < Number(this.gameLogic.MAX_PLAYER);
    }

    public RefreshRoomInviteEntry()
    {
        if(this.roomInviteEntryNode == null || !cc.isValid(this.roomInviteEntryNode))
            return;
        let visible = this.CanShowRoomInviteEntry();
        if(visible)
        {
            let remaining = RoomInviteManager.getInstance().getRemainingSeconds(RoomType.Custom, GameDataManager.getAccount().roomID);
            // 竞品行为：邀请发送后入口立即消失，冷却结束且仍满足首局等待条件时再出现。
            visible = remaining <= 0;
        }
        this.roomInviteEntryNode.active = visible;
        if(!visible)
        {
            this.SetRoomInviteAnimation(false);
            return;
        }
        if(this.roomInviteEntryLabel == null || this.roomInviteEntryButton == null)
            return;

        this.roomInviteEntryButton.interactable = true;
        this.roomInviteEntryLabel.string = "一键\n邀请";
        this.roomInviteEntryLabel.node.color = cc.color(226,241,248,255);
        this.SetRoomInviteAnimation(true);
    }

    private SendRoomInvite()
    {
        if(!this.CanShowRoomInviteEntry())
        {
            this.RefreshRoomInviteEntry();
            return;
        }
        let manager = RoomInviteManager.getInstance();
        const account = GameDataManager.getAccount();
        let roomID = account.roomID;
        let remaining = manager.getRemainingSeconds(RoomType.Custom, roomID);
        if(remaining > 0)
        {
            this.RefreshRoomInviteEntry();
            return;
        }

        let playerCount = this.CountSeatedPlayers();
        let minBuyIn = this.GetRoomInviteMinBuyIn();
        const clubId = this.GetCurrentRoomClubId();
        let sent = manager.sendInvite(RoomType.Custom, roomID, this.gameLogic.strRoomDipi, minBuyIn, playerCount, this.gameLogic.MAX_PLAYER, clubId);
        this.RefreshRoomInviteEntry();
        if(sent)
            this.ShowMsg("邀请已发送，3分钟后可再次邀请");
        else if(manager.getRemainingSeconds(RoomType.Custom, roomID) > 0)
            this.ShowMsg("邀请请求已提交，3分钟后可再次邀请");
        else
            this.ShowMsg("当前无法发送邀请，请稍后再试");
    }

    /**
     * 排队界面全部预制在 drh8.fire 中，脚本只绑定和刷新，便于在 Creator 内直接调试。
     */
    private BindQueueMatchUI()
    {
        let entry = Tool.GetChild(this.node, "RoomFrame/排队");
        this.queuePanel = Tool.GetChild(this.node, "排队弹窗");
        if(entry == null || this.queuePanel == null)
        {
            cc.error("drh8 场景缺少排队界面节点");
            return;
        }
        // 进入牌桌时先隐藏，等待首个PlayerList明确本人未坐下后再显示，
        // 避免断线重回已坐座位时入口短暂闪现。
        entry.active = false;
        this.queueEntryNode = entry;
        this.queueEntryLabel = Tool.GetChild(entry, "文字").getComponent(cc.Label);
        let queueAnimationNode = Tool.GetChild(entry, "排队动画");
        this.queueEntrySkeleton = queueAnimationNode == null ? null : queueAnimationNode.getComponent(sp.Skeleton);
        if(this.queueEntrySkeleton != null)
            this.queueEntrySkeleton.paused = false;
        else
        {
            cc.error("drh8 场景缺少排队 Spine 动画");
            let legacySprite = entry.getComponent(cc.Sprite);
            if(legacySprite != null)
                legacySprite.enabled = true;
        }
        this.queueStatusLabel = Tool.GetChild(this.queuePanel, "排队面板/排队状态").getComponent(cc.Label);
        this.queueMemberTitle = Tool.GetChild(this.queuePanel, "排队面板/人员标题");
        this.queueMemberRoot = Tool.GetChild(this.queuePanel, "排队面板/排队人员列表");
        this.queueMemberContent = Tool.GetChild(this.queueMemberRoot, "列表视口/列表内容");
        this.queueMemberTemplate = Tool.GetChild(this.queueMemberContent, "玩家行模板");
        let emptyNode = Tool.GetChild(this.queueMemberContent, "空状态");
        this.queueEmptyLabel = emptyNode == null ? null : emptyNode.getComponent(cc.Label);
        if(this.queueMemberTemplate != null)
            this.queueMemberTemplate.active = false;
        this.queueActionButton = Tool.GetChild(this.queuePanel, "排队面板/申请或取消排队").getComponent(cc.Button);
        this.queueActionLabel = Tool.GetChild(this.queueActionButton.node, "文字").getComponent(cc.Label);
        this.ResizeQueueOverlay();
    }

    /** “8L 游戏已就绪”只做克制的缩放与明暗呼吸，不改变位置和显隐逻辑。 */
    private BindRoomReadyBreathing()
    {
        this.roomReadyArtNode = Tool.GetChild(this.node, "等待开局提示/房间已就绪美术字");
        if(this.roomReadyArtNode == null || !cc.isValid(this.roomReadyArtNode))
            return;

        this.roomReadyArtNode.stopAllActions();
        this.roomReadyArtNode.setScale(1);
        this.roomReadyArtNode.opacity = 238;
        let breatheIn = cc.spawn(
            cc.scaleTo(1.2, 1.025).easing(cc.easeSineInOut()),
            cc.fadeTo(1.2, 255).easing(cc.easeSineInOut())
        );
        let breatheOut = cc.spawn(
            cc.scaleTo(1.2, 1).easing(cc.easeSineInOut()),
            cc.fadeTo(1.2, 238).easing(cc.easeSineInOut())
        );
        this.roomReadyArtNode.runAction(cc.repeatForever(cc.sequence(breatheIn, breatheOut)));
    }

    /**
     * 俱乐部分支的产品决定：不向玩家提供排队功能，游戏内排队入口和结算战绩页
     * 的排队按钮都以此为准保持隐藏。恢复排队入口只需让这里返回 true。
     */
    private IsQueueEntryEnabled():boolean
    {
        return false;
    }

    private RefreshQueueEntryVisibility(isSelfSeated:boolean)
    {
        if(this.queueEntryNode == null || !cc.isValid(this.queueEntryNode))
            return;
        // false只能作为“可能未坐下”，真正显示前还要以当前PlayerList映射
        // 复核；true仍可供坐下/预坐回包提前隐藏入口，保持原有安全行为。
        if(!isSelfSeated && this.IsSelfActuallySeated())
            isSelfSeated = true;
        let shouldShow = this.IsQueueEntryEnabled() && this.IsQueueSupportedRoom() && !isSelfSeated;
        this.queueEntryNode.active = shouldShow;
        if(shouldShow && this.queueEntrySkeleton != null && cc.isValid(this.queueEntrySkeleton))
        {
            this.queueEntrySkeleton.paused = false;
            let current = this.queueEntrySkeleton.getCurrent(0);
            if(current == null || current.animation == null || current.animation.name != "animation")
                this.queueEntrySkeleton.setAnimation(0, "animation", true);
        }
        // 房间切换期间排队结束事件可能早于新牌桌 UI 绑定。入口重新显示时
        // 必须以常驻管理器快照重绘文字，不能复用场景中残留的“排队中”。
        if(shouldShow && this.queueEntryLabel != null && cc.isValid(this.queueEntryLabel))
        {
            let snapshot = QueueMatchManager.getInstance().getSnapshot();
            this.queueEntryLabel.string = snapshot.queueActive ? "排队中" : "排队";
        }
        if(!shouldShow && (this.gameLogic == null || this.gameLogic.strGameState != "end"))
            this.CloseQueuePanel();
    }

    private DoExitRoom():void
    {
        // 兜底：任何路径都不允许在局中发退房协议。局中退房会被服务端拒绝，
        // 玩家被重新拉回牌桌，看起来就是「退出去又被拉回来」。
        if(this.IsSelfInRound())
        {
            this.ScheduleExitAfterRound(true);
            return;
        }
        // 已经真正退房，预约标记与等待中的延迟调用都不能再生效。
        this.pendingExitAfterRound = false;
        this.pendingExitSettledTicks = 0;
        this.pendingExitNotified = false;
        this.leaveRejectedAt = 0;
        this.unschedule(this.PollPendingExit);
        this.unschedule(this.DoPendingExit);
        this.gameLogic.PrepareLeaveRoom();
        let account = GameDataManager.getAccount();
        // 服务端拒绝退房时要用它把房间上下文还原，否则客户端 roomID 已空，
        // 后续房间推送会被当成别的房间丢弃，玩家就卡在半退出状态。
        this.exitRoomIDBeforeLeave = account.roomID;
        account.roomID = "";
        account.reqStopGame();
        account.reqLeaveRoom();

        UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);
        MobileManager.getInstance().OnTalkingEvent("退出房间","退出房间");
    }

    /**
     * 「退出房间」入口：
     * - 本手牌进行中（含自己已弃牌、正等别人结算）：赢家先确认扣 30% 盈利，输家不确认；
     *   确认后只挂预约标记，提示「本局打完后自动退出」，等这一手结算完再发退房协议。
     *   局中直接退房会被服务端拒绝并把玩家拉回牌桌，所以这里绝不允许立即退。
     * - 当前不在本手牌里（刚结算完 / 还没发牌）：赢家仍先确认扣 30%，确认后立即退房。
     *   这条路径必须马上出 loading，不能走预约流程的轮询+延时，否则点了会像没反应；
     *   DoExitRoom 内部还会再复查一次是否局中，撞上下一手开牌会自动改走预约。
     */
    private RequestExitRoom():void
    {
        if(this.pendingExitAfterRound)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                "已预约在本手牌结束后退出房间。");
            return;
        }

        if(this.IsSelfInRound())
        {
            if(this.IsSelfWinning())
            {
                // panelMsgView 传入函数即切双按钮版，确定回调 true、取消回调 false。
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "本局赢取金额将扣除约30%的费用，\n确认后本局打完后自动退出房间。",
                    [(confirmed:boolean)=>{
                        if(confirmed)
                            this.ScheduleExitAfterRound(true);
                    }]);
                return;
            }
            this.ScheduleExitAfterRound(true);
            return;
        }

        this.ConfirmLeaveWhileWinning(()=>this.DoExitRoom());
    }

    private ScheduleExitAfterRound(notify:boolean = true):void
    {
        this.pendingExitAfterRound = true;
        this.pendingExitSettledTicks = 0;
        // PlayerList 不保证在「局间」推过来（自动准备时下一手可能已经开了），
        // 单靠消息触发的检查会一直等不到时机，这里加一路定时复查兜底。
        this.unschedule(this.PollPendingExit);
        this.unschedule(this.DoPendingExit);
        this.schedule(this.PollPendingExit,0.25);
        if(notify && !this.pendingExitNotified)
        {
            this.pendingExitNotified = true;
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                "本局打完后将自动退出房间。");
        }
        // 已经不在本手牌里时不用等一个轮询周期，立刻算一遍。
        this.TryRunPendingExit();
    }

    /** 本手牌是否还在进行中；局间准备、结算完成、房间结束都算不在局中。 */
    private IsSelfInRound():boolean
    {
        if(this.gameLogic == null || this.gameLogic.strGameState != "running")
            return false;
        if(!this.IsSelfActuallySeated())
            return false;
        // GameStatus=running 在整房进行期间可能跨多手持续存在，局间不一定翻回
        // init/ready；只能靠自己的服务端状态判断这一手有没有打完。
        return !this.IsSelfRoundSettled();
    }

    /**
     * 本人这一手是否已经结束、可以安全退房。任一层成立即算结束：
     * ① 整手已进入结算比牌（gameLogic.bRoundSettled）—— 弃牌玩家状态会一直停在
     *    「已经_弃牌_状态」，只靠状态字串判断永远等不到结束，必须靠这个信号；
     * ② 自己已进入结算状态 —— 但「等待_结算_状态」「旁家_等待_结算_状态」也含
     *    「结算」二字，人还在本手牌里（先弃牌、等别人打完），不能算结束。
     * 之前只按 indexOf("结算") 判断，把等待结算当成了已结算，玩家局中退房
     * 被服务端拒绝后又拉回牌桌，就是这个判错造成的。
     */
    private IsSelfRoundSettled():boolean
    {
        if(this.gameLogic == null)
            return false;
        let selfPlayer = this.gameLogic.GetPlayerCtlByID(0);
        let strState = "";
        if(selfPlayer != null && selfPlayer.info != null)
            strState = String(selfPlayer.info.strServerState || "");
        // 还在等结算：本手没结束。
        if(strState.indexOf("等待") >= 0)
            return false;
        if(this.gameLogic.bRoundSettled)
            return true;
        return strState.indexOf("结算") >= 0;
    }

    /** 每次 PlayerList 刷新后调用：本手牌一结束就执行预约好的退房。 */
    private CheckPendingExitAfterRound():void
    {
        this.TryRunPendingExit();
    }

    /** 预约期间定时复查，避免错过短暂的局间窗口。 */
    private PollPendingExit():void
    {
        this.TryRunPendingExit();
    }

    private TryRunPendingExit():void
    {
        if(!this.pendingExitAfterRound)
        {
            this.pendingExitSettledTicks = 0;
            this.unschedule(this.PollPendingExit);
            return;
        }
        if(this.IsSelfInRound())
        {
            this.pendingExitSettledTicks = 0;
            return;
        }
        // 上一次退房被服务端拒绝：先冷却，并且只在房间真正进入局间（GameStatus 不是
        // running）时才重试。否则会在「结算后、下一手开牌前」反复请求反复失败。
        if(this.leaveRejectedAt > 0)
        {
            if(Date.now() - this.leaveRejectedAt < 3000)
                return;
            if(this.gameLogic != null && this.gameLogic.strGameState === "running")
                return;
        }
        // 本人已经进入结算，是最硬的结束信号，当场就退；靠 GameStatus 翻成
        // init/ready 判断局间时会有瞬时抖动，必须连续两次确认。
        this.pendingExitSettledTicks = this.IsSelfRoundSettled() ? 2 : (this.pendingExitSettledTicks + 1);
        if(this.pendingExitSettledTicks < 2)
            return;

        this.pendingExitAfterRound = false;
        this.pendingExitSettledTicks = 0;
        this.unschedule(this.PollPendingExit);
        this.unschedule(this.DoPendingExit);
        // 留一点时间让玩家看到这一手的结算结果，再走正常退房流程。
        this.scheduleOnce(this.DoPendingExit,0.6);
    }

    private DoPendingExit():void
    {
        if(!cc.isValid(this.node) || this.gameLogic == null || this.gameLogic.IsLeavingRoom())
            return;
        // 等待期间下一手已经开始，继续挂起，等这手牌打完再退（提示只弹一次）。
        if(this.IsSelfInRound())
        {
            this.ScheduleExitAfterRound(true);
            return;
        }
        this.DoExitRoom();
    }

    /**
     * 本人赢分时站起或退出房间会先确认：离开会扣除 30% 盈利。
     * 输分或没有盈亏数据时保持原来的直接执行。
     */
    private ConfirmLeaveWhileWinning(action:()=>void):void
    {
        if(!this.IsSelfWinning())
        {
            action();
            return;
        }
        // panelMsgView 传入函数即切双按钮版，确定回调 true、取消回调 false。
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            "赢家离开或站起将扣除本局赢取金额的约30%，\n是否继续？",
            [(confirmed:boolean)=>{
                if(confirmed)
                    action();
            }]);
    }

    /** PlayerList 的 total_score 是服务端算好的当前盈亏（money + boji - 带入）。 */
    private IsSelfWinning():boolean
    {
        if(this.gameLogic == null)
            return false;
        let selfPlayer = this.gameLogic.GetPlayerCtlByID(0);
        if(selfPlayer == null || selfPlayer.info == null)
            return false;
        let account = GameDataManager.getAccount();
        if(account == null || selfPlayer.info.strUserID != account.guuid)
            return false;

        let strTotal = selfPlayer.info.total_score;
        let nTotal = Number(strTotal);
        // total_score 为 0 常见于刚开局或字段未下发，这时再用带入分和当前分兜底。
        if(strTotal !== undefined && strTotal !== null && strTotal !== "" && isFinite(nTotal) && nTotal !== 0)
            return nTotal > 0;

        let nBegin = Number(selfPlayer.info.begin_score);
        return isFinite(nBegin) && nBegin > 0 && selfPlayer.info.nGoldNum - nBegin > 0;
    }

    private IsSelfActuallySeated():boolean
    {
        if(this.gameLogic == null || !cc.isValid(this.gameLogic.node))
            return true;
        let account = GameDataManager.getAccount();
        if(account == null || account.guuid == null)
            return true;
        let selfPlayer = this.gameLogic.GetPlayerCtlByID(0);
        if(selfPlayer == null || selfPlayer.info == null)
            return true;
        return selfPlayer.info.strUserID == account.guuid.toString();
    }

    private IsQueueSupportedRoom():boolean
    {
        try
        {
            let setting = JSON.parse(GameDataManager.getAccount().roomSetting || "{}");
            return setting.room_mode == "积分房卡房" && setting.play_mode == "传销扯旋";
        }
        catch(error)
        {
            return false;
        }
    }

    private ResizeQueueOverlay()
    {
        if(this.queuePanel == null)
            return;
        let visibleSize = cc.view.getVisibleSize();
        let width = Math.max(750, visibleSize.width + 20);
        let height = Math.max(1334, visibleSize.height + 20);
        let rootWidget = this.queuePanel.getComponent(cc.Widget);
        if(rootWidget != null)
            rootWidget.enabled = false;
        this.queuePanel.setContentSize(width, height);

        let mask = Tool.GetChild(this.queuePanel, "遮罩");
        if(mask != null)
        {
            let maskWidget = mask.getComponent(cc.Widget);
            if(maskWidget != null)
                maskWidget.enabled = false;
            mask.setContentSize(width, height);
            mask.setPosition(0, 0);
        }
    }

    private OpenQueuePanel(requireRoomLeaveBeforeApply:boolean = false)
    {
        this.queueOpenedFromRecordInfo = requireRoomLeaveBeforeApply;
        UIManager.getInstance().showPanel("panelQueueMatch", ShowPanelMode.Top);
    }

    /**
     * 战局详情只负责提供入口，顶层Prefab负责显示，排队状态和跨房协议仍由
     * 常驻QueueMatchManager统一管理，避免出现两套排队状态。
     */
    public CanOpenQueuePanelFromRecordInfo():boolean
    {
        // 俱乐部分支隐藏结算战绩页的排队按钮，入口资格一律返回不可用。
        if(!this.IsQueueEntryEnabled())
            return false;
        if(this.gameLogic == null || !cc.isValid(this.gameLogic.node) ||
            !this.IsQueueSupportedRoom())
            return false;

        let account = GameDataManager.getAccount();
        if(account == null)
            return false;
        if(this.ResolveQueueReferenceRoomID() <= 0)
            return false;
        let queueManager = QueueMatchManager.getInstance();
        if(queueManager.isHandlingRoomNavigation())
            return false;

        // 已经处于排队等待/取消中的玩家再次点击战绩页入口，是查看状态，
        // 不再套用“是否允许发起一次新排队”的座位和结算条件。
        if(queueManager.getSnapshot().queueActive)
            return true;

        // 观战玩家沿用原排队入口条件；已经坐下的玩家只允许在本局结束后
        // 从战局详情进入排队，防止牌局进行中借此绕过座位保护。
        let isSelfSeated = this.IsSelfActuallySeated();
        return !isSelfSeated || this.gameLogic.strGameState == "end";
    }

    public OpenQueuePanelFromRecordInfo():boolean
    {
        if(!this.CanOpenQueuePanelFromRecordInfo())
            return false;
        // 查看既有排队时保留已经完成的退房确认；只有准备发起新申请才根据
        // Account当前房间重新初始化，避免取消后无法再次按原房间排队。
        if(!QueueMatchManager.getInstance().getSnapshot().queueActive)
        {
            let currentRoomID = Number(GameDataManager.getAccount().roomID);
            if(isFinite(currentRoomID) && currentRoomID > 0)
                this.queueRoomLeaveConfirmed = false;
        }
        this.OpenQueuePanel(true);
        return true;
    }

    /**
     * 从结算页申请时，无论本人结算后显示为坐下还是观战，都必须先完整退出
     * 原房间；只有正常退房回包确认后才申请排队。普通未开局观战入口不变。
     */
    public RequestQueueMatchFromPopup():boolean
    {
        let manager = QueueMatchManager.getInstance();
        let snapshot = manager.getSnapshot();
        if(snapshot.queueActive)
            return manager.requestCancel();
        if(snapshot.busy || this.pendingQueueApplyAfterLeave || manager.isHandlingRoomNavigation())
            return false;

        let account = GameDataManager.getAccount();
        if(account == null)
            return false;
        let referenceRoomID = this.ResolveQueueReferenceRoomID();
        if(referenceRoomID <= 0)
        {
            // 正常流程在进房成功回包和牌桌创建时已经双重保存，走到这里说明
            // 进房上下文本身异常，保留明确日志以便发现协议问题。
            KBEngine.Event.fire("QueueMatchLeaveState", false, "房间信息同步异常，请稍后重试");
            cc.error("[QueueMatch] 进房成功后仍未保存有效roomID");
            return false;
        }
        this.queueReferenceRoomID = referenceRoomID;
        // 只有本次正常退房成功回包已经确认，才可以直接用原房间号重新申请；
        // account.roomID被结算流程提前清空不能视为已经退房。
        if(this.queueRoomLeaveConfirmed)
            return manager.requestApply(referenceRoomID);
        // 结算状态下不再依赖PlayerList中的座位显示。服务端可能已经把结算玩家
        // 从可见座位状态移除，但Account仍属于原房间；此时必须先完整退房。
        if(this.queueOpenedFromRecordInfo || (this.gameLogic != null && this.gameLogic.strGameState == "end"))
            return this.BeginQueueApplyAfterRoomLeave(account);
        if(this.gameLogic == null || !cc.isValid(this.gameLogic.node))
        {
            KBEngine.Event.fire("QueueMatchLeaveState", false, "房间状态同步中，请稍后重试");
            return false;
        }
        let isSelfSeated = this.IsSelfActuallySeated();
        if(!isSelfSeated)
            return manager.requestApply(referenceRoomID);
        if(this.gameLogic.strGameState != "end")
        {
            KBEngine.Event.fire("QueueMatchLeaveState", false, "牌局进行中，暂时不能申请排队");
            return false;
        }

        return this.BeginQueueApplyAfterRoomLeave(account);
    }

    private BeginQueueApplyAfterRoomLeave(account:any):boolean
    {
        this.pendingQueueApplyAfterLeave = true;
        KBEngine.Event.fire("QueueMatchLeaveState", true, "正在退出当前房间，稍后自动申请排队…");
        if(this.gameLogic != null)
            this.gameLogic.PrepareLeaveRoom();
        try { account.reqStopGame(); } catch(error) {}
        account.reqLeaveRoom();
        this.scheduleOnce(this.OnQueueLeavePreparationTimeout, 10);
        return true;
    }

    public IsPreparingQueueMatchAfterLeave():boolean
    {
        return this.pendingQueueApplyAfterLeave;
    }

    public GetQueueReferenceRoomID():number
    {
        return this.ResolveQueueReferenceRoomID();
    }

    /**
     * 当前Account值优先；结算阶段被旧逻辑清空时，恢复常驻管理器在成功
     * 进房时按账号保存的值。这样排队列表、退房和申请始终引用同一原房间。
     */
    private ResolveQueueReferenceRoomID():number
    {
        let account = GameDataManager.getAccount();
        let currentRoomID = account == null ? 0 : Number(account.roomID);
        let manager = QueueMatchManager.getInstance();
        if(isFinite(currentRoomID) && currentRoomID > 0)
        {
            this.queueReferenceRoomID = manager.rememberEnteredRoom(currentRoomID);
            return this.queueReferenceRoomID;
        }
        let rememberedRoomID = manager.getLastEnteredRoomID();
        if(isFinite(rememberedRoomID) && rememberedRoomID > 0)
        {
            this.queueReferenceRoomID = rememberedRoomID;
            return this.queueReferenceRoomID;
        }
        // PlayerList在牌桌逻辑中保存的是服务端全量消息携带的权威房间号，
        // 用作旧Account属性和进房回包都异常时的最后恢复来源。
        let playerListRoomID = this.gameLogic == null ? 0 : Number(this.gameLogic.strMsgRoomID);
        if(isFinite(playerListRoomID) && playerListRoomID > 0)
            this.queueReferenceRoomID = manager.rememberEnteredRoom(playerListRoomID);
        return this.queueReferenceRoomID;
    }

    /** 结算主页面及牌局回顾子页返回时统一处理退房和场景导航。 */
    public HandleRecordInfoClose():boolean
    {
        let account = GameDataManager.getAccount();
        if(account == null)
            return false;
        // 匹配已经进入离房/进房阶段时，以常驻排队管理器的导航为准；不能再
        // 同时启动回大厅场景，否则两个异步场景加载会互相抢占。
        if(QueueMatchManager.getInstance().isHandlingRoomNavigation())
            return true;
        if(this.pendingQueueApplyAfterLeave)
        {
            this.queueReturnLobbyAfterLeave = true;
            UIManager.getInstance().closePanelByName("panelQueueMatch", ClosePanelMode.Top);
            UIManager.getInstance().showPanel("panelLoading", ShowPanelMode.Top);
            return true;
        }

        let referenceRoomID = this.ResolveQueueReferenceRoomID();
        if(this.queueRoomLeaveConfirmed)
        {
            UIManager.getInstance().closePanelByName("panelQueueMatch", ClosePanelMode.Top);
            KBEngine.Event.fire("onGoToMain");
            return true;
        }
        if(referenceRoomID <= 0)
            cc.error("[RecordInfo] 进房成功后仍未保存有效roomID，继续发送正常退房请求");

        // 仍属于原房间时必须先走与牌桌“退出房间”相同的正常协议；战绩面板
        // 保留到场景真正切走，避免出现面板关闭后仍停在drh8空桌的状态。
        this.pendingSettlementExitToLobby = true;
        UIManager.getInstance().closePanelByName("panelQueueMatch", ClosePanelMode.Top);
        UIManager.getInstance().showPanel("panelLoading", ShowPanelMode.Top);
        if(this.gameLogic != null)
            this.gameLogic.PrepareLeaveRoom();
        try { account.reqStopGame(); } catch(error) {}
        account.reqLeaveRoom();
        this.scheduleOnce(this.OnSettlementExitTimeout, 10);
        return true;
    }

    private OnSettlementExitTimeout()
    {
        if(!this.pendingSettlementExitToLobby)
            return;
        this.pendingSettlementExitToLobby = false;
        // 保持项目原有退出策略：服务端回包异常时也不能把玩家留在结算牌桌。
        if(!QueueMatchManager.getInstance().isHandlingRoomNavigation())
        {
            GameDataManager.getAccount().roomID = "";
            KBEngine.Event.fire("onGoToMain");
        }
    }

    private OnQueueLeavePreparationTimeout()
    {
        if(this.pendingQueueApplyAfterLeave)
        {
            let shouldReturnLobby = this.queueReturnLobbyAfterLeave;
            this.queueReturnLobbyAfterLeave = false;
            this.FinishQueueLeavePreparation("退出当前房间超时，请重新申请排队");
            if(shouldReturnLobby)
                KBEngine.Event.fire("onGoToMain");
        }
    }

    private FinishQueueLeavePreparation(message:string)
    {
        this.pendingQueueApplyAfterLeave = false;
        this.unschedule(this.OnQueueLeavePreparationTimeout);
        KBEngine.Event.fire("QueueMatchLeaveState", false, message);
    }

    private CloseQueuePanel()
    {
        this.StopQueueListAutoRefresh();
        if(this.queuePanel != null && cc.isValid(this.queuePanel))
            this.queuePanel.active = false;
        UIManager.getInstance().closePanelByName("panelQueueMatch", ClosePanelMode.Top);
    }

    /** 弹窗打开期间每5秒向服务器对账一次名单，每秒只在本地推进时长显示。 */
    private StartQueueListAutoRefresh()
    {
        this.StopQueueListAutoRefresh();
        this.schedule(this.OnQueueListSecondTick, 1);
        this.schedule(this.OnQueueListServerRefresh, this.queueListRefreshSeconds);
    }

    private StopQueueListAutoRefresh()
    {
        this.unschedule(this.OnQueueListSecondTick);
        this.unschedule(this.OnQueueListServerRefresh);
    }

    private OnQueueListSecondTick()
    {
        if(this.queuePanel == null || !cc.isValid(this.queuePanel) || !this.queuePanel.active)
            return;
        this.RefreshQueueMemberTimes(QueueMatchManager.getInstance().getSnapshot());
    }

    private OnQueueListServerRefresh()
    {
        if(this.queuePanel == null || !cc.isValid(this.queuePanel) || !this.queuePanel.active)
            return;
        let account = GameDataManager.getAccount();
        if(account != null)
            QueueMatchManager.getInstance().requestList(account.roomID, true);
    }

    private GetQueueListElapsedSeconds(snapshot:QueueMatchSnapshot):number
    {
        if(snapshot == null || snapshot.listUpdatedAt <= 0)
            return 0;
        return Math.max(0, Math.floor((Date.now() - snapshot.listUpdatedAt) / 1000));
    }

    private FormatQueueDuration(seconds:number):string
    {
        let total = Math.max(0, Math.floor(seconds));
        let minutes = Math.floor(total / 60);
        let remain = total % 60;
        return minutes.toString() + ":" + (remain < 10 ? "0" : "") + remain.toString();
    }

    private FormatQueueMemberStatus(status:string):string
    {
        let value = status == null ? "" : status.toString().trim();
        let lower = value.toLowerCase();
        if(lower == "queued" || lower == "waiting")
            return "排队中";
        if(lower == "assigning" || lower == "matched" || lower == "seating")
            return "入座中";
        return value == "" ? "排队中" : value;
    }

    private RefreshQueueMemberTimes(snapshot:QueueMatchSnapshot)
    {
        if(snapshot == null)
            return;
        let members = snapshot.members || [];
        let elapsedSeconds = this.GetQueueListElapsedSeconds(snapshot);
        let count = Math.min(members.length, this.queueMemberRows.length);
        for(let index = 0; index < count; index++)
        {
            let row = this.queueMemberRows[index];
            if(row == null || !cc.isValid(row) || !row.active)
                continue;
            let timeNode = Tool.GetChild(row, "排队时长");
            if(timeNode != null)
                timeNode.getComponent(cc.Label).string =
                    this.FormatQueueDuration(members[index].queueSeconds + elapsedSeconds);
        }
    }

    public OnQueueMatchStateChanged(snapshot:QueueMatchSnapshot)
    {
        if(snapshot == null)
            return;
        // 服务器已经分配房间/座位后立刻让出操作界面；后续离房、换场景和预坐
        // 都不能继续被排队弹窗遮挡。预坐成功事件还会再兜底关闭一次。
        if(snapshot.status == "assigning" || snapshot.status == "switching" || snapshot.status == "pre_sitting")
            this.CloseQueuePanel();
        if(this.queueEntryLabel != null && cc.isValid(this.queueEntryLabel))
            this.queueEntryLabel.string = snapshot.queueActive ? "排队中" : "排队";
        if(this.queueStatusLabel == null || !cc.isValid(this.queueStatusLabel))
            return;

        let statusText = "当前未申请排队";
        if(snapshot.status == "applying")
            statusText = "正在申请排队…";
        else if(snapshot.status == "cancelling")
            statusText = "正在取消排队…";
        else if(snapshot.status == "queued")
        {
            statusText = "排队中";
            if(snapshot.queueCount > 0)
                statusText += "　当前人数：" + snapshot.queueCount.toString();
            if(snapshot.rank > 0)
                statusText += "　我的顺位：" + snapshot.rank.toString();
            if(snapshot.assignFailCount > 0)
                statusText += "　已重新匹配 " + snapshot.assignFailCount.toString() + " 次";
        }
        else if(snapshot.status == "assigning" || snapshot.status == "switching" || snapshot.status == "pre_sitting")
            statusText = snapshot.message == "" ? "已匹配座位，正在快速进入房间" : snapshot.message;
        else if(snapshot.status == "failed")
            statusText = snapshot.message == "" ? "排队失败，请重新申请" : snapshot.message;
        else if(snapshot.message != "")
            statusText = snapshot.message;
        this.queueStatusLabel.string = statusText;

        if(this.queueActionLabel != null && cc.isValid(this.queueActionLabel))
            this.queueActionLabel.string = snapshot.queueActive ? "取消排队" : "申请排队";
        if(this.queueActionButton != null && cc.isValid(this.queueActionButton))
            this.queueActionButton.interactable = !snapshot.busy && this.preSitState == "idle";
        this.RefreshQueueMemberList(snapshot);
    }

    private RefreshQueueMemberList(snapshot:QueueMatchSnapshot)
    {
        if(this.queueMemberRoot == null || this.queueMemberTitle == null ||
            this.queueMemberContent == null || this.queueMemberTemplate == null || this.queueEmptyLabel == null)
            return;
        let members = snapshot.members || [];
        let elapsedSeconds = this.GetQueueListElapsedSeconds(snapshot);
        this.queueMemberRoot.active = true;
        this.queueMemberTitle.active = true;
        let count = Math.max(snapshot.listCount || 0, members.length);
        let playerHeader = Tool.GetChild(this.queueMemberTitle, "玩家信息");
        if(playerHeader != null)
            playerHeader.getComponent(cc.Label).string = "玩家信息（" + count.toString() + "）";

        let emptyText = "";
        if(snapshot.listLoading)
            emptyText = "正在加载排队名单…";
        else if(snapshot.listMessage != "")
            emptyText = snapshot.listMessage;
        else if(members.length == 0)
            emptyText = "当前暂无排队玩家";
        this.queueEmptyLabel.string = emptyText;
        this.queueEmptyLabel.node.active = emptyText != "";

        while(this.queueMemberRows.length < members.length)
        {
            let row = cc.instantiate(this.queueMemberTemplate);
            row.name = "玩家行" + (this.queueMemberRows.length + 1).toString();
            row.parent = this.queueMemberContent;
            row.active = true;
            this.queueMemberRows.push(row);
        }

        const rowHeight = 106;
        for(let index = 0; index < this.queueMemberRows.length; index++)
        {
            let row = this.queueMemberRows[index];
            if(index >= members.length)
            {
                row.active = false;
                continue;
            }
            let member = members[index];
            row.active = true;
            row.setPosition(0, -index * rowHeight);

            let background = Tool.GetChild(row, "卡片背景");
            if(background != null)
            {
                background.color = member.isSelf ? cc.color(47, 126, 139) : cc.color(52, 84, 103);
                background.opacity = member.isSelf ? 255 : 235;
            }

            let rankLabel = Tool.GetChild(row, "序号").getComponent(cc.Label);
            rankLabel.string = (member.rank > 0 ? member.rank : index + 1).toString();

            let avatar = Tool.GetChild(row, "玩家信息/头像/头像图片").getComponent(cc.Sprite);
            ImageManager.getInstance().SetLocalAvatar(avatar, member.photo, member.id);

            let nicknameLabel = Tool.GetChild(row, "玩家信息/昵称").getComponent(cc.Label);
            nicknameLabel.string = member.name + (member.isSelf ? "（我）" : "");
            nicknameLabel.node.color = member.isSelf ? cc.color(244, 216, 142) : cc.color(234, 230, 215);

            let idLabel = Tool.GetChild(row, "玩家信息/玩家ID").getComponent(cc.Label);
            idLabel.string = member.id == "" ? "ID:--" : "ID:" + member.id;
            Tool.GetChild(row, "排队时长").getComponent(cc.Label).string =
                this.FormatQueueDuration(member.queueSeconds + elapsedSeconds);
            Tool.GetChild(row, "底皮").getComponent(cc.Label).string =
                member.bottom == "" ? "--" : member.bottom;

            let statusLabel = Tool.GetChild(row, "状态").getComponent(cc.Label);
            statusLabel.string = this.FormatQueueMemberStatus(member.status);
            statusLabel.node.color = statusLabel.string.indexOf("排队") >= 0 ?
                cc.color(93, 219, 169) : cc.color(232, 205, 139);

            let onlineNode = Tool.GetChild(row, "在线状态");
            if(onlineNode != null)
            {
                let onlineLabel = onlineNode.getComponent(cc.Label);
                onlineLabel.string = member.online == 1 ? "在线" : (member.online == 0 ? "离线" : "未知");
                onlineNode.color = member.online == 1 ? cc.color(93, 219, 169) :
                    (member.online == 0 ? cc.color(154, 183, 191) : cc.color(232, 205, 139));
            }
        }

        let viewHeight = this.queueMemberRoot.height;
        let contentHeight = Math.max(viewHeight, members.length * rowHeight);
        this.queueMemberContent.setContentSize(this.queueMemberRoot.width, contentHeight);
        let scrollView = this.queueMemberRoot.getComponent(cc.ScrollView);
        if(scrollView != null)
        {
            scrollView.stopAutoScroll();
            scrollView.scrollToTop(0);
        }
    }

    public OnQueueMatchNotice(message:string)
    {
        if(message == null || message == "" || !cc.isValid(this.node))
            return;
        UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, message);
    }

    public OnQueuePreSitReservation(reservation:any)
    {
        if(reservation == null || reservation.queueId == null)
            return;
        if(Number(reservation.roomID) != Number(GameDataManager.getAccount().roomID))
            return;
        let queueId = reservation.queueId.toString();
        let site = Number(reservation.site);
        if(queueId == "" || !isFinite(site) || site < 0)
            return;
        if(this.preSitState != "idle")
        {
            if(this.preSitQueueId != queueId)
                return;
            // PlayerList 已经把流程推进到选分或提交时，迟到的预坐成功事件只能
            // 确认服务端结果，不能把客户端状态倒退回 waiting。
            if(this.preSitState == "selecting" || this.preSitState == "submitting")
                return;
        }
        // 玩家在 PlayerList 先到后已经主动取消带入时，同样不能被迟到回包重新武装。
        if(this.preSitState == "idle" && reservation.playerListConfirmed === true)
            return;
        this.preSitState = "waiting";
        this.preSitSite = site;
        this.preSitQueueId = queueId;
        RoomInviteManager.getInstance().onRoomAudienceStateChanged();
    }

    public OnQueuePreSitAccepted(reservation:any)
    {
        // PlayerList 先到时玩家可能已经取消带入并起立，迟到的预坐成功回包
        // 只能确认排队结束，不能再次强制隐藏已恢复的排队入口。
        let strUserID = GameDataManager.getAccount().guuid;
        let isSelfSeated = this.gameLogic.GetPlayerCtlByID(0).info.strUserID == strUserID;
        let playerListAlreadyConfirmed = reservation != null && reservation.playerListConfirmed === true;
        this.RefreshQueueEntryVisibility(playerListAlreadyConfirmed ? isSelfSeated : true);
        this.CloseQueuePanel();
        this.OnQueuePreSitReservation(reservation);
    }

    public OnQueuePreSitFailed(message:string)
    {
        if(this.preSitQueueId == "")
            return;
        this.ClearPreSitState(true);
        this.ShowModalPrompt(message == null || message == "" ? "占座失败，继续等待重新匹配" : message);
    }

    //在位置上检查是否补芒
    private lastBuMangQueryType = "";
    private lastBuMangQueryTime = 0;
    private lastBuyinHint:{key:string;min:number;step:number;max:number;time:number} = null;
    private lastMangNeed:{key:string;need:number;time:number} = null;
    public checkBuMang(strType:string = "补分"){
        // 同一类补芒查询 1.5 秒内只发一次。服务端会把 context 原样回传，客户端按 context
        // 分发；只要有一处响应分支又发起同类查询，就会自激成每秒一轮的死循环（见 11-07）。
        // 这层节流是兜底，防止以后再有人往响应分支里塞查询。
        const now = Date.now();
        if(strType == this.lastBuMangQueryType && now - this.lastBuMangQueryTime < 1500)
            return;
        this.lastBuMangQueryType = strType;
        this.lastBuMangQueryTime = now;
        let strParam = "{\"header\":\"玩家_补芒_查询\",\"context\":\""+strType+"\"}";
            GameDataManager.getAccount().reqGameCommand(strParam, "玩家_补芒_查询");  
    }

    /**
     * 服务端提示「该带入」时打开带入窗口。
     * 这里只改界面状态，不发任何请求——响应分支一旦发起查询就会和回包打成死循环。
     */
    private OpenBuyinWindowFromPrompt():void
    {
        const account:any = GameDataManager.getAccount();
        if(account == null || this.gameLogic == null)
            return;
        // 没坐在座位上时弹带入窗口没有意义，与「补充钵钵」按钮保持同样的提示。
        if(this.gameLogic.GetPlayerCtlByID(0).info.strUserID != account.guuid)
        {
            this.ShowMsg("请先找位置坐下！");
            return;
        }
        const cfgMain = Tool.GetChild(this.node,"ConfigMain");
        if(cfgMain != null)
            cfgMain.active = false;
        const buyin = Tool.GetChild(this.node,"带入窗口");
        if(buyin == null)
            return;
        buyin.active = true;
        const sit = Tool.GetChild(this.node,"带入窗口/sit");
        if(sit != null)
            sit.getComponent(cc.Label).string = this.gameLogic.nSelfIndex.toString();
        this.RefreshBuyinBalance();
        this.bFromTC = false;
    }
    private pospos = 0
    /** 弹窗使用同一份奖池数据：优先俱乐部池 reward_balance（分），旧服务端回退 rewards/all_rewards。 */
    private ApplyJackpotInfo(data:any)
    {
        const rewards = data["rewards"] || {};
        const balance = data["reward_balance"];
        const hasBalance = balance != null && typeof balance === "object" && Object.keys(balance).length > 0;
        const overview = "奖池面板/容器/奖池总览/";
        let total:any = data["all_rewards"];
        if (hasBalance) {
            let totalFen = 0;
            for (const key in balance) {
                const value = Number(balance[key]);
                if (isFinite(value)) totalFen += value;
            }
            total = this.FormatJackpotFen(totalFen);
        }
        this.SetJackpotLabel(overview + "总金额/num", jackpotAmount(total));
        ["1/3", "2/5", "5/10", "10/20", "20/40", "50/100"].forEach(tier => {
            const value = hasBalance
                ? this.FormatJackpotFen(Number(balance["底皮" + tier]))
                : rewards["底皮" + tier];
            this.SetJackpotLabel(overview + "各级奖池奖励设定/底皮" + tier.replace("/", "-"),
                jackpotAmount(value));
        });
        const tier = jackpotTier(GameDataManager.getAccount().roomSetting);
        const current = hasBalance
            ? this.FormatJackpotFen(Number(balance[tier]))
            : rewards[tier];
        this.SetJackpotLabel("奖池面板/容器/奖池/金额/num", jackpotAmount(current));
        this.SetJackpotLabel("奖池面板/容器/奖池/当前级别", tier ? tier.replace("底皮", "底皮 ") : "底皮 —");
        this.ApplyJackpotRatios(data["reward_card_bili"]);
    }

    /** 只显示配置里比例 > 0 的牌型；无配置（普通成员/旧接口）时整块隐藏。 */
    private ApplyJackpotRatios(bili:any)
    {
        const root = "奖池面板/容器/奖池/";
        const container = Tool.GetChild(this.node, root + "牌型列表");
        const has = bili != null && typeof bili === "object";
        let any = false;
        for (let i = 0; i < JACKPOT_HAND_KEYS.length; i++) {
            const row = Tool.GetChild(container, "牌型_" + i);
            if (!row) continue;
            const ratio = has
                ? Math.max(0, Math.min(100, Number(bili[JACKPOT_HAND_KEYS[i]]) || 0))
                : 0;
            row.active = ratio > 0;
            if (ratio > 0) {
                any = true;
                const label = Tool.GetChild(row, "比例");
                const comp = label ? label.getComponent(cc.Label) : null;
                if (comp) comp.string = this.FormatJackpotBili(ratio) + "%";
            }
        }
        const header = Tool.GetChild(this.node, root + "V8牌型表头");
        const rule = Tool.GetChild(this.node, root + "V8规则");
        const title = Tool.GetChild(this.node, root + "V8分节标题");
        if (header) header.active = any;
        if (rule) rule.active = any;
        if (title) title.active = any;
        if (container) {
            container.active = any;
            if (any) {
                const layout = container.getComponent(cc.Layout);
                if (layout) layout.updateLayout();
            }
        }
    }

    private SetJackpotLabel(path:string, text:string)
    {
        const node = Tool.GetChild(this.node, path);
        const label = node ? node.getComponent(cc.Label) : null;
        if (label) label.string = text;
    }

    private FormatJackpotFen(fen:number):string
    {
        const value = Math.max(0, Math.floor(Number(fen) || 0));
        return value % 100 === 0 ? String(value / 100) : (value / 100).toFixed(2);
    }

    /** 比例支持两位小数：0.50 → 0.5，10.00 → 10。 */
    private FormatJackpotBili(value:number):string
    {
        const clamped = Math.max(0, Math.min(100, Number(value) || 0));
        return (Math.round(clamped * 100) / 100).toFixed(2)
            .replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
    }

    /** 普通成员读不到池主配置时：当前档/合计用 PlayerList 的推送值，各级明细显示不可见。 */
    private ShowJackpotFallback()
    {
        const current = this.gameLogic ? this.gameLogic.lastRewardPool : "";
        const total = this.gameLogic ? this.gameLogic.lastTotalRewardMoney : "";
        const overview = "奖池面板/容器/奖池总览/";
        this.SetJackpotLabel(overview + "总金额/num", jackpotAmount(total));
        ["1/3", "2/5", "5/10", "10/20", "20/40", "50/100"].forEach(tier => {
            this.SetJackpotLabel(overview + "各级奖池奖励设定/底皮" + tier.replace("/", "-"), "—");
        });
        const tier = jackpotTier(GameDataManager.getAccount().roomSetting);
        this.SetJackpotLabel("奖池面板/容器/奖池/金额/num", jackpotAmount(current));
        this.SetJackpotLabel("奖池面板/容器/奖池/当前级别", tier ? tier.replace("底皮", "底皮 ") : "底皮 —");
        this.ApplyJackpotRatios(null);
    }

    public onHallCommand(nCode:number,param:string)
    {
        if(param.indexOf("查询_奖池_信息") >= 0)
        {
            if(nCode == 0x200)
            {
                let json = JSON.parse(param);
                let data = json["result"] || {};
                this.ApplyJackpotInfo(data);
            }
        }
        else if(param.indexOf("房间_奖池面板_获取_俱乐部_奖池_配置") >= 0)
        {
            let data:any = null;
            if(nCode == 0x200) {
                try {
                    const json = JSON.parse(param);
                    data = json["result"] || json["ret_result"] || json;
                    if (typeof data === "string") data = JSON.parse(data);
                }
                catch (error) { data = null; }
            }
            if(data && (data["reward_balance"] || data["rewards"] || data["all_rewards"])) this.ApplyJackpotInfo(data);
            else this.ShowJackpotFallback();
        }
        else if(param.indexOf("举报_玩家_信息")>=0 && Tool.GetChild(this.node,"举报窗口") != null && Tool.GetChild(this.node,"举报窗口").active)
        {
            if (nCode == 0x200)
            {
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "举报成功！");                
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
        else if(param.indexOf("获取_玩家_抽奖_信息")>=0)
        {
            if (nCode == 0x200)
            {
                let msg = JSON.parse(param);
                let data = msg["result"];          
                let GetPlayerChoujiangInfo = data["GetPlayerChoujiangInfo"]  
                let choujiang_count = GetPlayerChoujiangInfo["choujiang_count"]
                let last_progress = GetPlayerChoujiangInfo["last_progress"]
                let all_choujiangs = GetPlayerChoujiangInfo["all_choujiangs"]

                Tool.GetChild(this.node,"转盘/信息/抽奖次数/num").getComponent(cc.Label).string = choujiang_count;
                Tool.GetChild(this.node,"转盘/信息/距离下次抽奖/num").getComponent(cc.Label).string = last_progress+"%";

                Tool.GetChild(this.node,"转盘/信息/扩展").getComponent(cc.Label).string = all_choujiangs

                //刷新进度
                Tool.GetChild(this.node,"转盘/转盘0/进度").getComponent(cc.ProgressBar).progress = Number(last_progress)/100;

                if(Number(choujiang_count)>0) //可以抽奖
                {
                    Tool.GetChild(this.node,"转盘/转盘1").active = true;
                }
                else
                {
                    Tool.GetChild(this.node,"转盘/转盘1").active = false;   
                }
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
        else if(param.indexOf("玩家_抽奖_命令")>=0)
        {
            if (nCode == 0x200)
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                let PlayerChoujiangCommand = data["PlayerChoujiangCommand"]
                let prompt = PlayerChoujiangCommand["prompt"]
                let zhongjiang_gold = PlayerChoujiangCommand["zhongjiang_gold"].toString()

               // let array = ['5888','18888','25000','28888','38888','58888'];
                
                Tool.GetChild(this.node,"转盘/转盘动画").active = true;
                this.displayZPRun.removeEventListener(dragonBones.EventObject.COMPLETE)
                this.displayZPRun.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
                    Tool.GetChild(this.node,"转盘/转盘动画").active = false;
                    // Tool.GetChild(this.node,"转盘/结果动画").active = true;
                    // Tool.GetChild(this.node,"转盘/结果动画/num").getComponent(cc.Label).string = prompt;
        
                    // this.displayZP.playAnimation("animation",1);
                    // //播放声音
                    // this.gameLogic.PlayAudio2("喜金");
                    this.GetZhuanPanInfo();
                    this.GetZhuanPanList();
                },this)
                if(zhongjiang_gold == '38')
                {
                    let random = Math.floor(Math.random()*4)+1;
                    Debug.Log("随机:"+random)
                    if(random == 2)
                    {
                        random = 3
                    }
                    zhongjiang_gold = 'dhq_'+random
                }
                if(zhongjiang_gold == '888')
                {
                    let random = Math.floor(Math.random()*3)+1;
                    Debug.Log("随机888:"+random)
                    zhongjiang_gold = zhongjiang_gold+'_'+random
                }
                this.displayZPRun.playAnimation(zhongjiang_gold,1)




                // Tool.GetChild(this.node,"转盘/转盘动画").active = true;
                // this.scheduleOnce(()=>{
                //     Tool.GetChild(this.node,"转盘/转盘动画").active = false;
                //     Tool.GetChild(this.node,"转盘/结果动画").active = true;
                //     Tool.GetChild(this.node,"转盘/结果动画/num").getComponent(cc.Label).string = prompt;
        
                //     this.displayZP.playAnimation("animation",1);
                //     //播放声音
                //     this.gameLogic.PlayAudio2("喜金");
                // },3);


            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
        else if(param.indexOf("查询_抽奖_记录")>=0)
        {
            if (nCode == 0x200)
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                let GetChoujiangRec = data["GetChoujiangRec"]
                let max_winner = GetChoujiangRec["max_winner"]
                if(max_winner.length>0)
                {
                    Tool.GetChild(this.node,"转盘/信息/幸运大使/name").getComponent(cc.Label).string = max_winner[0]+'\r\n'+max_winner[3]
                    Tool.GetChild(this.node,"转盘/信息/幸运大使/gold").getComponent(cc.Label).string = max_winner[1]
                    Tool.GetChild(this.node,"转盘/信息/幸运大使/time").getComponent(cc.Label).string = max_winner[2]
                }

                let transRoot = Tool.GetChild(this.node,"转盘/信息/转盘记录列表/view/content");
                transRoot.removeAllChildren();
        
                for(let one of GetChoujiangRec["history_list"])
                {
                    WebLoadingManager.loadBlockingRes("Prefabs/转盘记录对象","正在加载转盘记录",(err,obj)=>{
                        if(!cc.isValid(this.node) || !cc.isValid(transRoot))
                            return;
                        if(err)
                        {
                            cc.error(err.message || err);
                            return null;
                        }
                        let node = cc.instantiate(obj);
                        node.parent = transRoot;
                        node.getChildByName("name").getComponent(cc.Label).string = one[0].toString()+'\r\n'+one[3].toString();                        
                        node.getChildByName("gold").getComponent(cc.Label).string = one[1].toString();
                        node.getChildByName("time").getComponent(cc.Label).string = one[2].toString();
                    });
                }
            }
        }
    }
    public RewardPoolRec(strMsg:string)
    {
        const msg = JSON.parse(strMsg)["RewardPoolRec"] || {};
        const winner = msg["max_winner"] || [];
        const root = Tool.GetChild(this.node, "奖池面板/容器/奖池记录");
        const winnerRoot = root.getChildByName("最大赢家");
        const nameNode = winnerRoot.getChildByName("name");
        const nameComp = nameNode.getComponent(cc.Label);
        nameComp.string = winner.length ? String(winner[0]) : "";
        nameNode.active = winner.length > 0;
        const noWinnerNode = winnerRoot.getChildByName("V8暂无赢家");
        if (noWinnerNode) noWinnerNode.active = winner.length === 0;
        winnerRoot.getChildByName("type").getComponent(cc.Label).string = winner.length ? String(winner[1]) : "—";
        winnerRoot.getChildByName("gold").getComponent(cc.Label).string = winner.length ? jackpotAmount(winner[2]) : "";
        winnerRoot.getChildByName("time").getComponent(cc.Label).string = winner.length ? jackpotTime(winner[3]) : "";

        const transRoot = Tool.GetChild(root, "记录列表/view/content");
        transRoot.children.slice().forEach(child => { child.removeFromParent(); child.destroy(); });
        const rows = Array.isArray(msg["history_list"]) ? msg["history_list"] : [];
        const version = ++this.jackpotRecordVersion;
        const status = root.getChildByName("V8记录状态");
        const hint = root.getChildByName("V8滚动提示");
        const empty = root.getChildByName("V8空状态");
        status.active = false;
        status.getComponent(cc.Label).string = "暂无获奖记录";
        if (empty) empty.active = rows.length === 0;
        hint.active = false;
        if (!rows.length) {
            transRoot.getComponent(cc.Layout).updateLayout();
            if (this.scrollJCList) this.scrollJCList.scrollToTop();
            return;
        }
        // Load once and instantiate in server order. Ignore an older load callback
        // if a newer response arrived while the prefab was importing/loading.
        WebLoadingManager.loadBlockingRes("Prefabs/奖池记录对象", "正在加载奖池记录", (err, obj) => {
            if (!cc.isValid(this.node) || !cc.isValid(transRoot) || version !== this.jackpotRecordVersion) return;
            if (err) {
                cc.error(err.message || err);
                if (empty) empty.active = false;
                status.active = true;
                status.getComponent(cc.Label).string = "记录加载失败，请重新打开";
                return;
            }
            rows.forEach(one => {
                const node = cc.instantiate(obj);
                node.parent = transRoot;
                node.getChildByName("name").getComponent(cc.Label).string = String(one[0]);
                node.getChildByName("type").getComponent(cc.Label).string = String(one[1]);
                node.getChildByName("gold").getComponent(cc.Label).string = jackpotAmount(one[2]);
                node.getChildByName("time").getComponent(cc.Label).string = jackpotTime(one[3]);
            });
            transRoot.getComponent(cc.Layout).updateLayout();
            if (empty) empty.active = false;
            hint.active = false;
            if (this.scrollJCList) this.scrollJCList.scrollToTop();
        });
    }
    public GetZhuanPanList()
    {
        let strParam = "{\"header\":\"查询_抽奖_记录\"}";
        GameDataManager.getAccount().reqHallCommand(strParam, "P@查询_抽奖_记录");
    }

    public Paipu(strMsg:string)
    {
        // Tool.GetChild(this.node,"牌局回顾/平台").getComponent(cc.Label).string = "";
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let jList = data["Paipu"];
        if (jList == null)
            jList = [];
        let jCurCount = [0,0,0,0]
        this.paipuCounts = [0, 0, 0];

        let completShow = [];
        completShow.push(null);
        completShow.push(Tool.GetChild(this.node,"牌局回顾/文字牌谱/view/content/1/list"));
        completShow.push(Tool.GetChild(this.node,"牌局回顾/文字牌谱/view/content/2/list"));
        completShow.push(Tool.GetChild(this.node,"牌局回顾/文字牌谱/view/content/3/list"));





        for(let item of jList)
        {
            let nLun = Number(item[4]) //轮数
            let curComplet = completShow[nLun];
            if(jCurCount[nLun]>=curComplet.childrenCount)
            {
                WebLoadingManager.loadBlockingRes("Prefabs/文字牌谱对象","正在加载文字牌谱",(err,obj)=>{
                    if(!cc.isValid(this.node) || !cc.isValid(curComplet))
                        return;
                    if(err)
                    {
                        cc.error(err.message || err);
                        return null;
                    }
                    let node = cc.instantiate(obj);
                    node.parent = curComplet;
                    this.setPaiPuItem(node,item);
                    this.RefreshPaipuLayout();
                });
            }
            else
            {
                this.setPaiPuItem(curComplet.children[jCurCount[nLun]],item);
            }
            jCurCount[nLun]++
        }

        //多余的对象全部删除
        let arrayDel = new Array<cc.Node>();
        for(let i=jCurCount[1];i<completShow[1].childrenCount;i++)
        {
            arrayDel.push(completShow[1].children[i]);
        }
        for(let item of arrayDel)
        {
            item.destroy();
        }
        arrayDel = [];
        for(let i=jCurCount[2];i<completShow[2].childrenCount;i++)
        {
            arrayDel.push(completShow[2].children[i]);
        }
        for(let item of arrayDel)
        {
            item.destroy();
        }
        arrayDel = [];
        for(let i=jCurCount[3];i<completShow[3].childrenCount;i++)
        {
            arrayDel.push(completShow[3].children[i]);
        }
        for(let item of arrayDel)
        {
            item.destroy();
        }
        this.paipuCounts = [Number(jCurCount[1]) || 0, Number(jCurCount[2]) || 0, Number(jCurCount[3]) || 0];
        // 所有有数据的轮次始终展开显示，避免第二轮/第三轮数据不可见
        this.RefreshPaipuLayout();
    }
    public setPaiPuItem(objNew:cc.Node,one:any)
    {
        if(objNew == undefined)
        {
            console.log('null')
            return;
        }
        objNew.active = true;
        const strName = one[1] != null ? one[1].toString() : "";
        const strUID = one[2] != null ? one[2].toString() : "";
        let strDec = one[5] != null ? one[5].toString() : "";
        if (strDec === "弃牌") strDec = "弃";
        else if (strDec === "跟注") strDec = "跟";
        else if (strDec === "敲牌") strDec = "敲";
        const strAction = one[6] != null ? one[6].toString() : "";
        const strRemain = one[7] != null ? one[7].toString() : "";

        const nameNode = objNew.getChildByName("name");
        if (nameNode != null)
            nameNode.getComponent(cc.Label).string = strName;
        const idNode = objNew.getChildByName("V8玩家ID");
        if (idNode != null)
            idNode.getComponent(cc.Label).string = strUID.length > 0 ? "ID " + strUID : "";
        const decNode = objNew.getChildByName("决策");
        if (decNode != null)
        {
            const img = decNode.getComponent(cc.Sprite);
            if (img != null)
            {
                Tool.LoadImg(img,"other/牌谱/" + strDec);
                img.sizeMode = cc.Sprite.SizeMode.CUSTOM;
                decNode.setContentSize(56, 44);
            }
        }
        const actNode = objNew.getChildByName("操作");
        if (actNode != null)
            actNode.getComponent(cc.Label).string = strAction;
        const remNode = objNew.getChildByName("剩余");
        if (remNode != null)
            remNode.getComponent(cc.Label).string = strRemain;

        // 新版文字牌谱：左侧色条与头像环同色（参考图：跟=紫，弃=暖金/橙，其余按操作色）
        const decColors = {
            "跟": [182, 76, 242],
            "敲": [196, 82, 238],
            "大": [74, 132, 232],
            "丢": [236, 178, 96],
            "弃": [236, 178, 96],
            "休": [120, 136, 190],
            "挨": [234, 146, 66],
            "挨-": [170, 130, 110]
        };
        const rgb = decColors[strDec] != null ? decColors[strDec] : [170, 140, 130];
        const bar = objNew.getChildByName("V8色条");
        if (bar != null)
        {
            bar.color = cc.color(rgb[0], rgb[1], rgb[2], 255);
            bar.active = true;
        }
        const ring = objNew.getChildByName("ring");
        if (ring != null)
        {
            ring.color = cc.color(rgb[0], rgb[1], rgb[2], 255);
            const rsp = ring.getComponent(cc.Sprite);
            if (rsp != null)
            {
                rsp.sizeMode = cc.Sprite.SizeMode.CUSTOM;
                ring.setContentSize(64, 64);
            }
        }
        for (const key of ["name", "操作", "剩余"])
        {
            const n = objNew.getChildByName(key);
            if (n != null)
                n.opacity = 255;
        }
        // 小头像（按玩家 UID 读取，未命中时保留默认头像）
        const headNode = objNew.getChildByName("head");
        const avatarNode = headNode != null ? headNode.getChildByName("img") : null;
        if (avatarNode != null && strUID.length > 0)
        {
            const sp = avatarNode.getComponent(cc.Sprite);
            if (sp != null && !ImageManager.getInstance().GetImageByName(strUID, "", sp))
                ImageManager.getInstance().AddWaitFreshImage2Catch(strUID, sp);
        }
    }
}
