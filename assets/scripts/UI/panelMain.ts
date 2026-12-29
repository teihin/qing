import HallClubManagementApi from "./ClubManagementApi";
import ClubManagementView from "./ClubManagementView";
import UIPanelViewBase from "../common/UIPanelViewBase";
import Debug from "../common/Debug";
import Tool from "../common/Tool";
import GameDataManager from "../GameDataManager";
import ScrollViewEx from "../common/ScrollViewEx";
import { ScrollEvent, ShowPanelMode, RoomType, ClosePanelMode, WEB_TX_IP, isBrowserRuntime } from "../common/GameDef";
import UIManager from "../common/UIManager";
import ImageManager from "../logic/ImageManager";
import MobileManager from "../mobile/MobileManager";
import ConfigManager from "../logic/ConfigManager";
import GpsManager from "../logic/GpsManager";
import UpdateManager from "../logic/UpdateManager";
import ScrollViewNoEnd from "../common/ScrollViewNoEnd";
import ObjPoolManager from "../logic/ObjPoolManager";
import scrollview2 from "../common/scrollview2";
import DeviceIdentityManager from "../logic/DeviceIdentityManager";
import QueueMatchManager from "../logic/QueueMatchManager";
import WebSceneLoader from "../common/WebSceneLoader";
import WebLoadingManager from "../common/WebLoadingManager";
import RoomInviteManager from "../logic/RoomInviteManager";
import panelExchangeStone from "./panelExchangeStone";
import panelBossPlayerInfo from "./panelBossPlayerInfo";
import panelInitTradePwd from "./panelInitTradePwd";
import { resolveRoomClubId, withRoomClubId } from "../logic/RoomClubContext";
import DirectChatManager from "../logic/DirectChatManager";
import PasswordSecureClient from "../logic/PasswordSecureClient";

var KBEngine = require("kbengine");

const {ccclass, property} = cc._decorator;

/** ClubRoomInfo 推送行：13 位压缩数组直接作列表行，index 是服务端给的新增下标（-1 非新增）。 */
interface RoomPushEntry {
    row:any[];
    index:number;
}

/**
 * 大厅「发现」页排行榜入口：后台按俱乐部/联盟放行，存 usr_hash_info
 * 「排行榜_俱乐部_<clubId>」/「排行榜_联盟_<unionId>」，值为 1 才显示。
 * 口径与暗抽开关一致：独立俱乐部自己设置，入盟后由联盟统一设置。
 */
const LEADERBOARD_ENTRY_CLUB_PREFIX = "排行榜_俱乐部_";
const LEADERBOARD_ENTRY_UNION_PREFIX = "排行榜_联盟_";
const LEADERBOARD_ENTRY_CONTEXT_PREFIX = "排行榜入口_";
/** 哈希查询超过 5 秒没回包就按关闭处理，避免入口一直停留在上一家俱乐部的状态。 */
const LEADERBOARD_ENTRY_TIMEOUT = 5;
/** 同一 key 的重复查询节流；后台开关变化不需要秒级感知，切页/切俱乐部会强制刷新。 */
const LEADERBOARD_ENTRY_ASK_INTERVAL = 10000;

@ccclass
export default class panelMain extends UIPanelViewBase {

    private PAGE_PER_COUNT:number = 15;
    @property(ScrollViewNoEnd)
    scrollRoom:ScrollViewNoEnd = null; //房间列表控件
    @property(cc.RawAsset)
    mainifestUrl: cc.RawAsset= null;

    strPreRoomParam:string = ""; 
    strCurRoomParam:string = ""; //最后一次请求参数

    private scrollExchangeInfo:ScrollViewEx = null;
    private scrollLiushui:ScrollViewEx = null;

    private txtInputRoomid:cc.Label = null; //房号

    private scrollRoom2:scrollview2 = null;
    private arrayRoomData:any[] = []; //房间滚动列表数据缓存
    private readonly ROOM_PAGE_COUNT:number = 200;
    private selectedRoomClubId:string = "";
    private roomClubAccountKey:string = "";
    private roomListLoading:boolean = false;
    private roomListHasMore:boolean = true;
    private roomListRequestPage:number = -1;
    private roomListRequestFilterKey:string = "";
    private roomListAppliedFilterKey:string = "";
    /** 最近一次全量回包对应的俱乐部；与当前选中不同时说明订阅正在切换。 */
    private roomListAppliedClubId:string = "";
    private roomListDesiredFilterKey:string = "";
    private roomListPendingRefresh:boolean = false;
    /** ClubRoomInfo 单房间推送在列表请求期间先缓存，全量回包后再合并，避免被覆盖。 */
    private roomListPendingPushes:RoomPushEntry[] = [];
    private roomListPushRefreshScheduled:boolean = false;
    /** 筛选态下新房间合并成一次约 1 秒防抖全量查询，回包时按 room_id 保留滚动位置。 */
    private roomListFilteredRefreshScheduled:boolean = false;
    private roomListKeepScrollOnFullRefresh:boolean = false;
    private readonly roomListFilteredRefreshHandler = ()=>{
        this.roomListFilteredRefreshScheduled = false;
        this.roomListKeepScrollOnFullRefresh = true;
        this.getAllRooms(0,true);
    };
    /** [2] 备注不随推送下发，按房间首次全量查询到的值本地倒计时。 */
    private roomRemarkBase:{[roomId:string]:{minutes:number;at:number}} = {};
    private readonly roomRemarkTickHandler = ()=>{ this.TickRoomRemarks(); };
    private readonly roomListRequestTimeoutHandler = ()=>{
        if(!this.roomListLoading)
            return;
        this.roomListLoading = false;
        this.roomListRequestPage = -1;
        this.roomListRequestFilterKey = "";
        // 列表请求失败时无法判断推送该落到哪份快照上，直接丢弃等下次全量查询。
        this.roomListPendingPushes = [];
        this.roomListKeepScrollOnFullRefresh = false;
        // 超时后不自动连发同一请求；用户切换了筛选时只补发最新筛选。
        if(this.roomListPendingRefresh)
        {
            this.roomListPendingRefresh = false;
            this.scheduleOnce(()=>this.getAllRooms(0,true));
        }
    };
    /** 游戏规则创建/删除后延迟刷新房间列表；多次触发合并成最后一次。 */
    private roomListRuleRefreshScheduled:boolean = false;
    private readonly roomListRuleRefreshHandler = ()=>{
        this.roomListRuleRefreshScheduled = false;
        this.getAllRooms(0,true);
    };
    /** 管理员解散房间：同一时间只允许一个请求，回包按 room:dissolve: 上下文匹配。 */
    private roomDissolveBusy:boolean = false;
    private roomDissolveRequestRoomId:string = "";
    private roomDissolveRequestContext:string = "";
    /** 点中卡片顶部解散热区后短时拦下整张卡片的进房点击，避免事件穿透直接进房。 */
    private roomDissolveEntryGuardRoomId:string = "";
    private roomDissolveEntryGuardUntil:number = 0;
    private readonly roomDissolveTimeoutHandler = ()=>{
        if(!this.roomDissolveBusy)
            return;
        const timedOutRoomId = this.roomDissolveRequestRoomId;
        this.roomDissolveBusy = false;
        this.roomDissolveRequestRoomId = "";
        this.roomDissolveRequestContext = "";
        // 超时可能实际已关房，刷新房间列表让管理员确认最新状态。
        this.getAllRooms(0,true);
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            timedOutRoomId === "" ? "解散房间请求超时，请稍后重试！"
                : "解散房间请求超时，已刷新房间列表，请确认房间「" + timedOutRoomId + "」是否已关闭。");
    };

    private listSet = ['战绩','代理','资金明细','赠送','设置'];
    private walletReturnToCashWater:boolean = false;
    private walletOpening:boolean = false;
    private walletOpenRequest:number = 0;
    private updatingMainTabSelection:boolean = false;
    private promotionReturnPanel:cc.Node = null;
    private clubManagementApi:HallClubManagementApi = null;
    public clubManagement:ClubManagementView = null;
    private clubInputId:string = "";
    /** 加入弹窗当前模式：普通俱乐部邀请码或 V2 联盟号。 */
    private clubJoinDialogMode:"club"|"union" = "club";
    /** 创建弹窗当前模式：普通俱乐部或 V2 联盟。 */
    private clubCreateDialogMode:"club"|"union" = "club";
    private clubCommandBusy:boolean = false;
    /** 当前俱乐部的 V2 联盟状态；查询未完成前不显示创建/加入入口。 */
    private clubUnionStatus:{[clubId:string]:{known:boolean;hasUnion:boolean;unionId?:string;unionName?:string;isOwner?:boolean;ownerConfirmed?:boolean;quotaFen?:number;unionPercent?:number}} = {};
    private clubUnionAsked:{[clubId:string]:number} = {};
    /** ClubUnionQuota 推送不带 club_id，记录最近一次联盟状态查询对应的俱乐部。 */
    private clubUnionPendingClubId:string = "";
    /** 联盟号到联盟名称的缓存；俱乐部回包缺 union_name 时由 ClubMyUnion 补齐。 */
    private clubUnionNames:{[unionId:string]:string} = {};
    private clubUnionNameAsked:{[clubId:string]:number} = {};
    private clubUnionNamePendingClubId:string = "";
    private unionCreateCostPending:number = 0;
    private unionCreateClubId:string = "";
    /** 本次「申请_加入_联盟」的俱乐部与联盟码；成功后立即把 union_apply 落到俱乐部信息。 */
    private unionJoinPendingClubId:string = "";
    private unionJoinPendingUnionId:string = "";
    private unionCreateName:string = "";
    private unionCreatePushReceived:boolean = false;
    private unionChargeBusy:boolean = false;
    /** 旧全局权限缓存 `unionOwned` 只清一次；见 OwnedUnionIds()。 */
    private ownedUnionLegacyCleared:boolean = false;
    /** 本次登录内服务端确认过「我是总群主」的联盟号；纯内存，换账号/重登自动重来。 */
    private ownedUnionIds:string[] = [];
    private readonly unionChargeTimeoutHandler = ()=>{
        if(!this.unionChargeBusy)
            return;
        this.unionChargeBusy = false;
        this.unionCreateCostPending = 0;
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            "联盟创建已受理，但钻石扣除处理超时，请稍后在「钻石流向」核对！");
    };
    /** 「我的 → 赠送」当前是否有一笔俱乐部积分请求等待回包。 */
    private clubGoldGiftPending:boolean = false;
    /** 最近一次俱乐部赠送记录查询，异步推送没有统一带回 club_id 时用它配对。 */
    private clubGiftRecordClubId:string = "";
    private clubGiftRecordPage:number = 0;
    /** 俱乐部成员名字 → ID：积分流水只下发 opter_name，赠送对象的 ID 靠成员表补。 */
    private clubGiftMemberIds:{[name:string]:string} = {};
    private clubGiftMemberClubId:string = "";
    private clubGiftMemberAccount:string = "";
    /** 成员表请求在途标记（存 context，空串=空闲）。 */
    private clubGiftMemberContext:string = "";
    /** 成员表到达前先记住当前赠送流水，补到 ID 后重放一次。 */
    private clubGiftPendingPayload:string = "";
    /** 最近一次俱乐部金币流水查询的俱乐部和上下文；推送路由本身不带 club_id。 */
    private clubGoldWaterClubId:string = "";
    private clubGoldWaterRequestContext:string = "";
    private clubDetails:{[clubId:string]:any} = {};
    private clubAgentInfo:{[clubId:string]:any} = {};
    /** 群主钻石池数量（个），按俱乐部缓存；由查询/推送的最新 remark 后值更新。 */
    private clubStonePools:{[clubId:string]:number} = {};
    /** 钻石池查询节流，避免每次卡片刷新都重复发请求。 */
    private clubStonePoolAsked:{[clubId:string]:number} = {};
    /** 专用余额查询按俱乐部记录在途 context，只接受最新请求的同步回包，失败不清零旧值。 */
    private clubStonePoolBalanceContexts:{[clubId:string]:string} = {};
    /** 「我的」页停留时每 30 秒补查一次，服务端不推送也能保持数字更新。 */
    private clubStonePoolPoll = ():void=>{
        if(this.currentMainTab !== "我的")
            return;
        const id = this.ResolveRoomClub();
        if(id === "" || !this.IsClubOwner(id))
            return;
        this.RequestClubStonePool(id,true);
    };
    /** 当前玩家在各俱乐部的额度查询结果；额度只在有权限时渲染。 */
    /** 额度查询节流，避免每次列表重绘都重复发请求。 */
    /** 发现页/登录后补拉俱乐部信息（含 union_id/union_quota）的节流。 */
    private clubInfoAsked:{[clubId:string]:number} = {};
    /** 收到代理信息推送后补查一次的节流时间，防止回包再触发补查形成循环。 */
    private clubAgentRecheck:{[clubId:string]:number} = {};
    /** 推广页缺邀请码时补查代理信息的时间戳，同样按俱乐部节流。 */
    private clubInviteCodeAsked:{[clubId:string]:number} = {};

    /** 排行榜入口：已读到的哈希值，key = 排行榜_俱乐部_/排行榜_联盟_ + ID。 */
    private leaderboardEntryValues:{[key:string]:boolean} = {};
    /** 排行榜入口哈希查询节流与在途标记。 */
    private leaderboardEntryAsked:{[key:string]:number} = {};
    private leaderboardEntryPendingKey:string = "";
    /** 正在生效（按钮当前按它显示）的配置 key，用于丢弃切俱乐部后迟到的回包。 */
    private leaderboardEntryActiveKey:string = "";
    private leaderboardEntryTimeoutHandler = ()=>{
        if(this.leaderboardEntryPendingKey === "")
            return;
        this.leaderboardEntryPendingKey = "";
        const key = this.leaderboardEntryActiveKey;
        if(key === "" || this.leaderboardEntryValues[key] === undefined)
            this.ApplyLeaderboardEntry(false);
    };

    private ClearGiftInputs():void
    {
        const paths = ["赠送/操作/用户id","赠送/操作/金额","赠送/操作/V7交易密码"];
        for(const path of paths)
        {
            const node = Tool.GetChild(this.node,path);
            if(node && node.getComponent(cc.EditBox))
                node.getComponent(cc.EditBox).string = "";
        }
    }
    // 登录进大厅的默认分页只决定一次，之后用户手动切换或俱乐部关系变化都不再自动跳转。
    private lobbyEntryResolved:boolean = false;
    /** 登录/重连时关系属性会逐条到达，静默窗口内合并成一次俱乐部刷新。 */
    private clubMembershipRefreshPending:boolean = false;
    private readonly clubMembershipRefreshHandler = ()=>{
        this.clubMembershipRefreshPending = false;
        this.ApplyClubMembershipChanged();
    };
    /**
     * 刚创建 / 刚申请加入俱乐部时记下当时的俱乐部 ID 列表。等服务端把新俱乐部写进
     * club_make / club_join 并推送 set_club_* 后，把「多出来的那一家」设为默认俱乐部
     * （「我的」当前俱乐部卡片、房间列表、进房 club_id 都取这个值），否则会停在上一次选中的家。
     */
    private pendingDefaultClub:boolean = false;
    private defaultClubBaseIds:string[] = [];
    private defaultClubTimer:any = null;
    /** 创建/申请加入后等推送的最长时间；超过就放弃自动切换，避免以后误切。 */
    private readonly DEFAULT_CLUB_WAIT_MS:number = 30 * 60 * 1000;
    /**
     * 创建俱乐部要扣的钻石数（后台「钻石消费价格」下发，默认 10000）。
     * 只在「创建请求被受理 → 扣费」这段窗口里有值，回包后清 0。
     */
    private clubCreateCostPending:number = 0;
    private clubChargeBusy:boolean = false;
    private readonly clubChargeTimeoutHandler = ()=>{
        if(!this.clubChargeBusy)
            return;
        this.clubChargeBusy = false;
        this.clubCreateCostPending = 0;
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            "钻石扣除处理超时，请稍后在「钻石流向」核对，若有异常请联系客服！");
    };
    private readonly clubCommandTimeoutHandler = ()=>{
        if(!this.clubCommandBusy)
            return;
        this.clubCommandBusy = false;
        this.CancelPendingDefaultClub();
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            "俱乐部操作超时，请稍后重试！");
    };

    private animateSet:dragonBones.ArmatureDisplay = null;

    private bNeedInitJYPwd:boolean = false;  //是否需要初始化交易密码
    // 修改交易密码改为用登录密码核验：走后台 HTTP 接口，不再用游戏服旧密码协议。
    private payPasswordSubmitting:boolean = false;
    private scrollCFNotify:ScrollViewEx = null; //惩罚公告列表

    private pendingAvatarIndex:string = ""; //等待服务端回写的首次/兼容头像序号
    private editAvatarBatch:{[panelName:string]:Array<string>} = {};
    private editAvatarBySlot:{[panelName:string]:{[slotName:string]:string}} = {};
    private pendingPaidAvatarIndex:string = "";
    private pendingPaidProfileName:string = "";
    private pendingPaidAvatarCost:number = 0; //本次实际发出的钻石数，回包提示用真实值
    // 换头像扣多少钻石由后台「钻石消费价格」下发，见 ConfigManager.GetConsumeStone
    private avatarChargeBusy:boolean = false;
    private readonly avatarChargeTimeoutHandler = ()=>{
        if(!this.avatarChargeBusy)
            return;
        this.FinishAvatarChargeRequest();
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"支付处理超时，请稍后确认余额后再试！");
    };
    private antiTheftToggle:cc.Toggle = null;
    private antiTheftStatus:cc.Label = null;
    private antiTheftBusy:boolean = false;
    private antiTheftSyncing:boolean = false;
    private antiTheftRequestId:string = "";
    private antiTheftDesired:boolean = false;
    // 登录后自动绑定的状态：autoBindTried 保证一次登录只尝试一次，
    // autoBinding 标记当前这次绑定是系统自动发起的，失败/超时都不弹窗打扰玩家。
    private antiTheftAutoBindTried:boolean = false;
    private antiTheftAutoBinding:boolean = false;
    private antiTheftAutoBindAttempts:number = 0;
    private antiTheftAutoBindPollHandler = ()=>{
        this.TryAutoBindAntiTheft();
    };
    private antiTheftTimeoutHandler = ()=>{
        if(!this.antiTheftBusy)
            return;
        this.antiTheftBusy = false;
        this.antiTheftRequestId = "";
        if(this.antiTheftAutoBinding)
        {
            this.antiTheftAutoBinding = false;
            this.RefreshAntiTheftSetting();
            return;
        }
        this.RefreshAntiTheftSetting("操作超时，请刷新设置后重试",true);
    };
    onLoad () {
        super.onLoad();
        // 大厅入口分页：没有俱乐部的玩家等价于点底栏「俱乐部」，直接进俱乐部页；其余进「发现」。
        if(!this.ResolveLobbyEntryTab())
            this.switchTabSel("发现");
        this.HidePromotionPanelOnLobbyOpen();
        
        KBEngine.Event.register("set_gold", this, "set_gold");
        KBEngine.Event.register("set_gold2", this, "set_gold");
        KBEngine.Event.register("set_stone", this, "set_stone");
        KBEngine.Event.register("set_name", this, "set_name");
        KBEngine.Event.register("set_guuid", this, "set_guuid");
        // 靓号（custom_id）在后台绑定后随账号属性下发，到货即刷新「我的」资料卡 ID。
        KBEngine.Event.register("set_custom_id", this, "set_custom_id");
        KBEngine.Event.register("set_level", this, "set_level");
        KBEngine.Event.register("set_role", this, "set_role");
        KBEngine.Event.register("set_photo", this, "set_photo");
        KBEngine.Event.register("set_anti_theft_on", this, "set_anti_theft_on");
        KBEngine.Event.register("set_playcount_count", this, "set_playcount_count");
        KBEngine.Event.register("onAccountCommand", this, "onAccountCommand");
        KBEngine.Event.register("onLoginSuccessfully", this, "OnMainLoginSuccessfully");

        this.antiTheftToggle = Tool.GetChild(this.node,"设置/列表/item/防盗号/防盗号开关").getComponent(cc.Toggle);
        this.antiTheftStatus = Tool.GetChild(this.node,"设置/列表/item/防盗号状态").getComponent(cc.Label);
        DeviceIdentityManager.getInstance().prepare();
        // 登录后自动绑定当前设备。延迟一点，避开进大厅那一刻的批量请求；
        // 账号/设备标识可能比大厅面板晚就绪，未就绪时短间隔重试，避免一次早退后整次登录都不绑定。
        this.ScheduleAntiTheftAutoBind(1.5);

        
        
        

        KBEngine.Event.register("AllRoomInfo", this, "OnClubRoomInfo");
        KBEngine.Event.register("ClubRoomInfo", this, "OnClubRoomPush");
        KBEngine.Event.register("RefreshClubRoomList", this, "OnRefreshClubRoomList");

        KBEngine.Event.register("onEnterRoom", this, "onEnterRoom");
        KBEngine.Event.register("onGetReturnedRoom", this, "onGetReturnedRoom");

        KBEngine.Event.register("onExChange", this, "onExChange");
        KBEngine.Event.register("onExChange2", this, "onExChange");

        KBEngine.Event.register("ExchangeInfo", this, "OnGetExchangeList");
        // 兼容服务端按英文路由或按命令名回推俱乐部赠送流水。
        KBEngine.Event.register("ClubGoldAddRecord", this, "OnClubGiftRecordList");
        KBEngine.Event.register("AddMemberGoldList", this, "OnClubGiftRecordList");
        KBEngine.Event.register("查询_俱乐部_成员_积分_添加_记录", this, "OnClubGiftRecordList");
        KBEngine.Event.register("ListPlayerCashWater", this, "ListPlayerCashWater");
        KBEngine.Event.register("ClubGoldWater", this, "OnClubGoldWaterList");
        // 积分流水只给 opter_name，赠送对象的 ID 靠成员表按名字补。
        KBEngine.Event.register("NumberList", this, "OnClubGiftMemberList");
        KBEngine.Event.register("ClubStoneWater", this, "OnClubStoneWater");
        KBEngine.Event.register("onHallCommand", this, "onHallCommand");
        KBEngine.Event.register("ClubGoldGiftChanged", this, "OnClubGoldGiftChanged");
        KBEngine.Event.register("OpenInitTransactionPassword", this, "OpenInitTransactionPassword");
        KBEngine.Event.register("set_club_join", this, "OnClubMembershipChanged");
        KBEngine.Event.register("set_club_make", this, "OnClubMembershipChanged");
        KBEngine.Event.register("set_club_manage", this, "OnClubMembershipChanged");
        KBEngine.Event.register("set_union_manage", this, "OnClubMembershipChanged");
        KBEngine.Event.register("set_club_gold", this, "OnClubGoldChanged");
        KBEngine.Event.register("ClubAgentInfo", this, "OnClubAgentInfo");
        // 线上服务端把「查询_俱乐部_代理_信息」的推送发在 ClubAgentReqInfo 路由上（文档 §4.4 规定 ClubAgentInfo）。
        // 只监听 ClubAgentInfo 会整条丢包：代理缓存永远空 → 邀请码/身份/比例全空，还会不停补查刷屏。
        KBEngine.Event.register("ClubAgentReqInfo", this, "OnClubAgentReqInfo");
        KBEngine.Event.register("ClubUnionQuota", this, "OnClubUnionQuota");
        KBEngine.Event.register("ClubUnionCreate", this, "OnClubUnionCreate");
        KBEngine.Event.register("ClubMyUnion", this, "OnClubMyUnion");

        KBEngine.Event.register("UserHashInfo",this, "OnUserHashInfo");
        KBEngine.Event.register("ClubQuotaEnabledUpdated",this, "OnClubQuotaEnabledUpdated");
        KBEngine.Event.register("UserHash2Info",this, "UserHash2Info");
        KBEngine.Event.register("set_client_status", this, "set_client_status");

        KBEngine.Event.register("AccountProp", this, "AccountProp"); //查询玩家属性
        KBEngine.Event.register("openGG8", this, "openGG8");
        this.initUserInfo();

        if(this.scrollRoom === null)
        {
            this.scrollRoom = Tool.GetChild(this.node,"Main/发现/房间列表").getComponent(ScrollViewNoEnd);
        }
        this.scrollRoom2 = this.scrollRoom.getComponent(scrollview2);
        this.scrollRoom2.main = this;
        this.scrollRoom.node.on(cc.Node.EventType.TOUCH_END,()=>{
            if(this.arrayRoomData.length === 0 && !this.roomListLoading)
                this.getAllRooms(0);
        },this);
        this.scrollRoom.node.on("bounce-top",()=>{
            this.getAllRooms(0);
        },this);
        this.scrollRoom.node.on("scrolling",this.TryLoadMoreRooms,this);

        this.clubManagement = new ClubManagementView(this.node,()=>{
            const account = GameDataManager.getAccount();
            const id = this.ResolveRoomClub();
            const info = this.clubDetails[id];
            const agent = this.clubAgentInfo[id];
            // 老板的邀请码有时只在俱乐部信息里返回；代理信息未到时回退，避免卡片出现空的「邀请码:」。
            const agentCode = agent && agent.invite_code != null ? String(agent.invite_code).trim() : "";
            const infoCode = info && info.invite_code != null ? String(info.invite_code).trim() : "";
            const inviteCode = agentCode || infoCode;
            // 未登录/重连期间 getAccount() 为空，这里不能抛错中断大厅初始化。
            const guuid = account ? String(account.guuid || "") : "";
            const owns = account && String(account.club_make || "").split(",").map(x=>x.trim()).indexOf(id) >= 0;
            const manages = account && String(account.club_manage || "").split(",").map(x=>x.trim()).indexOf(id) >= 0;
            // 这里直接用代理信息判角色：owns/manages 已经在前面判过了，
            // 再走 IsClubAgentIn 会多一次 make/manage 排除，反而把代理判成成员。
            const role = owns ? "owner" : manages ? "manager" : this.IsClubAgent(agent) ? "agent" : "member";
            // is_leader 只表示创建者的直属代理；V2 下所有代理统一显示「合伙人」，不再作为盟主标签。
            const isLeader = role === "agent" && !!agent && Number(agent.is_leader) === 1;
            const union = this.clubUnionStatus[id];
            // 2026-11-03 v2.1：查询_俱乐部_信息 直接返回 union_id / union_apply / union_quota，
            // union_id 一旦有值不会再回到空。以俱乐部信息为准，查询_联盟_额度的失败不能把已入盟改回未入盟。
            const infoUnionId = String(info && info.union_id || "").trim();
            const infoApplyId = String(info && info.union_apply || "").trim();
            const statusUnionId = union && union.known && union.hasUnion ? String(union.unionId || "").trim() : "";
            const unionId = infoUnionId || statusUnionId;
            const unionName = String((union && union.unionName) ||
                (info && (info.union_name || info.unionName)) || this.CachedUnionName(unionId) || "").trim();
            const infoClubQuotaRaw = info && info.union_quota;
            const infoClubQuota = Number(infoClubQuotaRaw);
            const infoClubQuotaKnown = infoClubQuotaRaw !== undefined && infoClubQuotaRaw !== null &&
                String(infoClubQuotaRaw).trim() !== "" && Number.isFinite(infoClubQuota);
            // 卡片「额度」以 查询_俱乐部_信息 的 union_quota 为准（该接口在点「我的」时强制重拉，
            // 且 查询_联盟_额度 回包也会同步写回这里）；缺字段时才回退联盟额度结论。
            const clubQuotaFen = infoClubQuotaKnown ? infoClubQuota :
                (union && union.isOwner !== true && union.quotaFen !== undefined ? union.quotaFen : undefined);
            return {accountId:guuid,ownerId:owns ? guuid : info && String(info.club_owner || ""),
                id,name:info && info.club_name || "俱乐部 " + id,inviteCode,role,isLeader,
                // role 会先判 owner/manager，代理兼管理员时就看不到「是不是代理」了；
                // 单独的 isAgent 只按服务端 is_agent 判，用于「我的红利」这类只跟代理关系有关的入口。
                isAgent:!owns && this.IsClubAgent(agent),
                unionKnown:!!info || (!!union && union.known),hasUnion:unionId !== "",
                unionId:unionId || undefined,unionName:unionName || undefined,
                unionApplyId:infoApplyId || undefined,
                unionQuotaFen:union ? union.quotaFen : undefined,
                unionQuotaIsPool:union ? union.isOwner === true : undefined,
                clubQuotaFen,
                stonePool:this.clubStonePools[id],
                // 卡片「比例」：代理取 ClubAgentInfo.percent；盟主取 ClubUnionQuota.union_percent。
                agentPercent:role === "agent" && agent && Number.isFinite(Number(agent.percent)) ?
                    Number(agent.percent) : undefined,
                unionPercent:union && union.isOwner === false ? union.unionPercent : undefined,
                // 必须保留 undefined：false 才表示「已明确不是总群主」，不能用未知当 false。
                unionIsOwner:union ? union.isOwner : undefined};
        },text=>UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,text),(player,mode)=>{
            if(player && player.id)
            {
                if(mode === "updown")
                {
                    // 上下分直接复用私聊里的上下分弹窗（上分/下分、快捷金额、交易密码），
                    // entry=settings 让它在成功后弹提示框，而不是往聊天会话里插系统通报。
                    UIManager.getInstance().showPanel("panelClubGoldPad",ShowPanelMode.Top,JSON.stringify({
                        clubId:this.ResolveRoomClub(),userId:String(player.id),
                        userName:String(player.name || player.id),mode:"updown",entry:"settings"
                    }));
                    return;
                }
                // 成员设置里的赠送必须绑定当前俱乐部，避免误走大厅通用金币转账。
                // give = 赠送_俱乐部_积分（扣自己积分）；updown = 添加_俱乐部_成员_积分（代理按额度上下分）。
                // panelGivePad 仍兼容旧的「玩家资料 → 赠送」入口。
                UIManager.getInstance().showPanel("panelGivePad",ShowPanelMode.Cover,JSON.stringify({
                    userId:String(player.id),clubId:this.ResolveRoomClub()
                }));
            }
        },()=>this.PlayAudio("eff/申请提示"),action=>this.HandleClubUnionAction(action));
        this.RefreshDiscoveryClubFunds(true);
        this.clubManagement.Refresh();
        this.clubManagementApi = new HallClubManagementApi((id,count)=>this.clubManagement.SetPendingCount(id,count),
            (id)=>this.IsClubAgentIn(id),()=>this.GetClubAgentIds(),
            // 文档：有客户端就推送。申请/授信成功后服务端随时可能推全量列表，
            // 已打开的入盟申请/盟友管理直接吃推送刷新，不再依赖用户手动刷新。
            page=>this.clubManagement.OnUnionApplicationsPushed(page),
            page=>this.clubManagement.OnUnionMembersPushed(page));
        this.clubManagement.SetApi(this.clubManagementApi);
        this.clubManagementApi.RefreshBadges();
        this.schedule(()=>this.clubManagementApi.RefreshBadges(),30);
        // 服务端不随推送下发备注，客户端按房间基准每 30 秒推进一次倒计时。
        this.schedule(this.roomRemarkTickHandler,30);
        this.getAllRooms();


        //检测是否有需要返回的房间
        GameDataManager.getAccount().reqGetReturnedRoom();

        //更新HASH数据
        ConfigManager.getInstance().UpdateDefConfig();

        GpsManager.getInstance().StartAutoNotifyGps();

        this.set_role(null);
        this.set_level(null);

        this.node.getChildByName("加入房间").on(cc.Node.EventType.TOUCH_START,()=>{
            this.node.getChildByName("加入房间").active = false;
        },this);

        if(cc.sys.isBrowser)
        {
            Tool.GetChild(this.node,"Main/我的/信息/测试").active = true;
        }
        else
        {
            Tool.GetChild(this.node,"Main/我的/信息/测试").active = false;
        }

        // 「我的」右上角的数据统计入口：只看是否配置了管理范围（union_manage / club_manage），
        // 不再看等级/角色；prefab 里默认隐藏。
        this.RefreshBossEntryVisibility();

        if(GameDataManager.instance.nShowNotify)
        {
            ConfigManager.getInstance().GetOneHashKey("系统公告","大厅查询公告");
            // ConfigManager.getInstance().GetOneHashKey("充值公告","充值公告");
            // ConfigManager.getInstance().GetOneHashKey("活动公告","活动公告");
            GameDataManager.instance.nShowNotify = false;
        }
        //ConfigManager.getInstance().SetOneHashKey("世界杯2","暂未开放")
        

        this.set_client_status()
       // this.set_paper()

        //检查下更新
        //UpdateManager.getInstance().checkUpdate(this.mainifestUrl);

        //修复下声音默认
        let audioeff = Tool.GetConfigNumber("AudioEff",100);
        if(audioeff>0)
        {
            cc.sys.localStorage.setItem("AudioEff",100);
        }

        this.scrollCFNotify = Tool.GetChild(this.node,"惩罚列表/list").getComponent(ScrollViewEx);
        this.scrollCFNotify.callBackFresh = this.GetCFNotifyInfo.bind(this);
        RoomInviteManager.getInstance().onLobbyReady();
        // 排行榜入口默认隐藏，进大厅先按当前俱乐部/联盟查一次（俱乐部信息未到时延后一秒再核）。
        this.RefreshLeaderboardEntry(true);
        this.scheduleOnce(()=>this.RefreshLeaderboardEntry(),1);
    }


    /** 大厅「客服（私聊）」入口的总未读红点。所有俱乐部未读在此汇总（设计文档 11）。 */
    private directChatUnreadHandler:(total:number)=>void = null;
    /** 直聊新消息沿用新俱乐部申请提示音。 */
    private directChatRealtimeMessageHandler:(event:any)=>void = null;

    private SetupDirectChatEntry():void
    {
        if(this.directChatUnreadHandler != null)
            return;
        let manager = DirectChatManager.GetInstance();
        this.directChatUnreadHandler = (total:number)=>{ this.RefreshDirectChatBadge(total); };
        manager.On("unread",this.directChatUnreadHandler);
        this.directChatRealtimeMessageHandler = ()=>{ this.PlayAudio("eff/申请提示"); };
        manager.On("realtimeMessage",this.directChatRealtimeMessageHandler);
        // 消息入口属于大厅常驻状态：只要已登录，就保持一条直聊长连接。
        // 新消息事件到达后由 DirectChatManager 更新红点和消息列表。
        manager.StartRealtime();
        this.RefreshDirectChatBadge(manager.UnreadTotal());
        // 打开大厅补一次俱乐部与未读摘要；失败不影响大厅其他功能。
        manager.LoadClubs().then(()=>{
            return manager.LoadUnread();
        }).then((unread)=>{
            this.RefreshDirectChatBadge(unread.total);
        }).catch(()=>{});
        // 预先拉一次消息首页并加载页面资源，避免首次点「消息」时再等连接和 Prefab。
        manager.LoadAllConversations(1).catch(()=>{});
        cc.loader.loadRes("UI/panelMessage",()=>{});
    }

    private RefreshDirectChatBadge(total:number):void
    {
        let badge = Tool.GetChild(this.node,"Down/客服/红点");
        if(badge == null)
            return;
        badge.active = total > 0;
        let labelNode = Tool.GetChild(badge,"数量");
        if(labelNode == null)
            return;
        let label = labelNode.getComponent(cc.Label);
        if(label != null)
            label.string = total > 99 ? "99+" : total.toString();
    }

    onDestroy(){
        if(this.directChatUnreadHandler != null)
            DirectChatManager.GetInstance().Off("unread", this.directChatUnreadHandler);
        if(this.directChatRealtimeMessageHandler != null)
            DirectChatManager.GetInstance().Off("realtimeMessage", this.directChatRealtimeMessageHandler);
        if(this.clubManagementApi) this.clubManagementApi.Dispose();
        if(this.defaultClubTimer != null) { clearTimeout(this.defaultClubTimer);this.defaultClubTimer = null; }
        this.unschedule(this.roomRemarkTickHandler);
        this.unschedule(this.roomListFilteredRefreshHandler);
        this.unschedule(this.clubMembershipRefreshHandler);
        super.onDestroy();
    }

    onEnable(){
        this.SetupDirectChatEntry();
        this.HidePromotionPanelOnLobbyOpen();
        this.RefreshClubFinanceMenuVisibility();
        // 从牌局/其它面板回到大厅：后台可能刚改过开关，按当前俱乐部再核一次（同 key 有 10 秒节流）。
        this.RefreshLeaderboardEntry();
        GameDataManager.getInstance().dtLastSend = new Date().getTime();
        GameDataManager.getInstance().dtLastSuccess = new Date().getTime();
    }

    /** 底部「推广」进入前所在的分页，关闭推广页后回到这里。 */
    private promotionTabReturn:string = "";
    /** 推广页是否顺带收起了底栏，关闭时按需恢复。 */
    private promotionHidDown:boolean = false;
    /** 当前 Main 分页名；推广页关闭后据此恢复底栏选中态。 */
    private currentMainTab:string = "发现";

    /** 大厅初次打开或重新启用时，推广分享页必须保持关闭。 */
    private HidePromotionPanelOnLobbyOpen()
    {
        this.promotionTabReturn = "";
        this.ClosePromotionPanel();
    }

    /** “我的”和代理入口共用这一个正式推广页，关闭后恢复打开它的页面。 */
    public OpenPromotionPanel(returnPanel:cc.Node = null):boolean
    {
        const promotionPanel = this.node.getChildByName("推广二维码");
        if(!cc.isValid(promotionPanel) || !this.node.activeInHierarchy)
            return false;

        // 推广链接与二维码只指向哈希配置里的下载地址，不再拼接 /zc?guuid= 推广参数。
        const qrUrl = ConfigManager.getInstance().downloadurl;
        this.RefreshPromotionInviteCode();
        const linkLabel = Tool.GetChild(promotionPanel,"V7推广链接");
        if(linkLabel && linkLabel.getComponent(cc.Label))
            linkLabel.getComponent(cc.Label).string = qrUrl;
        this.createQR(Tool.GetChild(promotionPanel,"二维码/img").getComponent(cc.Graphics),qrUrl);

        this.promotionReturnPanel = cc.isValid(returnPanel) && returnPanel !== this.node &&
            returnPanel.parent === this.node.parent ? returnPanel : null;
        promotionPanel.active = true;
        if(this.promotionReturnPanel)
            this.promotionReturnPanel.active = false;
        // 推广页背景不吞触摸，底栏留着会被点穿；它本来也被整页盖住，直接收起。
        const down = this.node.getChildByName("Down");
        if(down && down.active)
        {
            this.promotionHidDown = true;
            down.active = false;
        }
        return true;
    }

    private ClosePromotionPanel()
    {
        const promotionPanel = this.node.getChildByName("推广二维码");
        if(cc.isValid(promotionPanel))
            promotionPanel.active = false;
        const returnPanel = this.promotionReturnPanel;
        this.promotionReturnPanel = null;
        if(cc.isValid(returnPanel) && returnPanel.parent === this.node.parent)
            returnPanel.active = true;
        if(this.promotionHidDown)
        {
            this.promotionHidDown = false;
            this.node.getChildByName("Down").active = true;
        }
    }

    /** 推广页那一行显示的是「当前俱乐部邀请码」，没有俱乐部时整行（文字 + 复制按钮）都不显示。 */
    private RefreshPromotionInviteCode():void
    {
        const promotionPanel = this.node.getChildByName("推广二维码");
        if(!cc.isValid(promotionPanel))
            return;
        const clubId = this.ResolveRoomClub();
        const code = this.GetCurrentClubInviteCode(clubId);
        const rowVisible = !!clubId;
        const idLabel = Tool.GetChild(promotionPanel,"V7推广ID");
        if(idLabel)
        {
            idLabel.active = rowVisible;
            const label = idLabel.getComponent(cc.Label);
            if(label)
                // V10 版式：卡片自带「俱乐部邀请码」小标签，这里只填号码本身
                label.string = rowVisible ? code : "";
        }
        const copyButton = Tool.GetChild(promotionPanel,"复制推广ID");
        if(copyButton)
            copyButton.active = rowVisible;
        // 刚登录 / 刚入会时代理信息还没回包，有俱乐部却没码就先补查一次（10 秒内不重复发）。
        // 只在「完全没有缓存」时补查：有缓存但 invite_code 为空是服务端口径
        // （管理员/普通成员没有可用码，§4.4 invite_code 取值规则），不是没拿到，
        // 否则会永远查不到、永远在发，控制台被刷满。
        if(rowVisible && !code && !this.clubAgentInfo[clubId])
            this.RequestCurrentClubAgent(clubId);
    }

    /** 只取指定俱乐部的邀请码；缓存未到时返回空串。 */
    private GetCurrentClubInviteCode(clubId:string):string
    {
        if(!clubId)
            return "";
        const agent = this.clubAgentInfo[clubId];
        return agent && agent.invite_code != null ? String(agent.invite_code).trim() : "";
    }

    private RequestCurrentClubAgent(clubId:string,force:boolean = false):void
    {
        const account = GameDataManager.getAccount();
        if(!account || !clubId)
            return;
        const now = Date.now();
        if(!force && now - (this.clubInviteCodeAsked[clubId] || 0) < 10000)
            return;
        this.clubInviteCodeAsked[clubId] = now;
        account.reqHallCommand(JSON.stringify({header:"查询_俱乐部_代理_信息",club_id:clubId}),"p@club:agent:" + clubId);
    }

    start () {

        this.schedule(()=>this.RefreshGameSettingsEntry(),1);

        this.scrollExchangeInfo = Tool.GetChild(this.node,"赠送/赠送记录列表").getComponent(ScrollViewEx);
        this.scrollExchangeInfo.callBackFresh = this.GetAllExchangeInfo.bind(this);

        this.scrollLiushui = Tool.GetChild(this.node,"资金明细/资金明细列表").getComponent(ScrollViewEx);
        this.scrollLiushui.callBackFresh = this.GetLiuShuiInfo.bind(this);


        //
    }

    initUserInfo()
    {
        this.EnsureAccountAvatar();

        this.set_gold(0);
        this.set_stone(0);
        this.set_name("");
        this.set_guuid("");

        this.set_photo(null);
        this.set_playcount_count();
    }

    /**
     * 新账号头像字段为空时随机写入1～100；旧网址、文件名或越界值统一迁移为1。
     * pendingAvatarIndex用于服务端属性事件返回前的即时显示，避免重复随机。
     */
    private EnsureAccountAvatar():string
    {
        let account = GameDataManager.getAccount();
        let imageManager = ImageManager.getInstance();
        let rawValue = account.photo;
        let loginName = Tool.GetConfigString("unionid","").trim();
        let registrationAvatarKey = loginName == "" ? "" : "registrationAvatar_" + loginName;
        let registeredAvatar = registrationAvatarKey == "" ? "" : cc.sys.localStorage.getItem(registrationAvatarKey);
        if(imageManager.IsAvatarIndex(rawValue))
        {
            let serverAvatar = imageManager.NormalizeAvatarIndex(rawValue);
            if(imageManager.IsAvatarIndex(registeredAvatar) && serverAvatar != imageManager.NormalizeAvatarIndex(registeredAvatar))
            {
                this.pendingAvatarIndex = imageManager.NormalizeAvatarIndex(registeredAvatar);
                account.reqSetProperty("photo", this.pendingAvatarIndex);
                return this.pendingAvatarIndex;
            }
            this.pendingAvatarIndex = "";
            if(registrationAvatarKey != "")
                cc.sys.localStorage.removeItem(registrationAvatarKey);
            return serverAvatar;
        }

        if(this.pendingAvatarIndex != "")
            return this.pendingAvatarIndex;

        let rawText = rawValue === null || rawValue === undefined ? "" : rawValue.toString().trim();
        if(rawText == "" && imageManager.IsAvatarIndex(registeredAvatar))
            this.pendingAvatarIndex = imageManager.NormalizeAvatarIndex(registeredAvatar);
        else
            this.pendingAvatarIndex = rawText == "" ? imageManager.RandomAvatarIndex() : "1";
        account.reqSetProperty("photo", this.pendingAvatarIndex);
        return this.pendingAvatarIndex;
    }

    private GetActiveEditInfoNode():cc.Node
    {
        if(Tool.GetChild(this.node,"修改个人信息").active)
            return Tool.GetChild(this.node,"修改个人信息");
        if(Tool.GetChild(this.node,"修改个人信息2").active)
            return Tool.GetChild(this.node,"修改个人信息2");
        return null;
    }

    private PreviewEditAvatar(avatarValue:any)
    {
        let editNode = this.GetActiveEditInfoNode();
        if(editNode == null)
            return;
        this.SetEditAvatar(editNode, avatarValue);
    }

    private SetEditAvatar(editNode:cc.Node, avatarValue:any)
    {
        this.EnsureLocalAvatarSelector(editNode);
        let avatarIndex = ImageManager.getInstance().NormalizeAvatarIndex(avatarValue);
        Tool.GetChild(editNode,"头像/name").getComponent(cc.Label).string = avatarIndex;
        let img = Tool.GetChild(editNode,"头像/mask/img").getComponent(cc.Sprite);
        ImageManager.getInstance().SetLocalAvatar(img, avatarIndex);

        let listNode = editNode.getChildByName("本地头像列表");
        if(listNode == null)
            return;
        for(let item of listNode.children)
        {
            let selected = item.getChildByName("选中");
            if(selected != null)
                selected.active = this.editAvatarBySlot[editNode.name] != null &&
                    this.editAvatarBySlot[editNode.name][item.name] == avatarIndex;
        }
    }

    /**
     * 修改资料页保留20个固定头像槽位；图片内容每次打开或点“换一批”时随机刷新。
     * 节点由代码创建，避免把20份重复Sprite结构写进panelMain.prefab。
     */
    private EnsureLocalAvatarSelector(editNode:cc.Node)
    {
        let chooseTitle = Tool.GetChild(editNode,"选择头像");

        // 静态节点的尺寸和位置由正式 Prefab 维护，避免运行时再次覆盖
        // 换皮布局；这里只保留动态头像列表的创建与刷新。

        // “选择头像”图片现在作为列表标题，不再按一下切换一张。
        let chooseButton = chooseTitle.getComponent(cc.Button);
        if(chooseButton != null)
            chooseButton.interactable = false;

        let listNode = editNode.getChildByName("本地头像列表");
        if(listNode != null)
        {
            this.PositionLocalAvatarSelector(editNode,listNode);
            return;
        }

        listNode = new cc.Node("本地头像列表");
        listNode.setContentSize(640,430);
        this.PositionLocalAvatarSelector(editNode,listNode);
        editNode.addChild(listNode);

        // Widget alignment can finish after this page is activated. Reapply
        // the same top offset once on the next frame so the first opening and
        // later avatar refreshes use exactly the same position.
        this.scheduleOnce(()=>{
            if(cc.isValid(editNode) && cc.isValid(listNode))
                this.PositionLocalAvatarSelector(editNode,listNode);
        },0);

        for(let index = 1; index <= 20; index++)
        {
            let slotName = "头像槽位" + index.toString().padStart(2,"0");
            let item = new cc.Node(slotName);
            item.setContentSize(104,104);
            let col = (index - 1) % 5;
            let row = Math.floor((index - 1) / 5);
            // V12 黑红风格：5列×4行，列距121.5、行距112.7，整体位于头像选择面板上半部
            item.setPosition((col - 2) * 121.5,169 - row * 112.7);
            listNode.addChild(item);

            let imageNode = new cc.Node("头像");
            imageNode.setContentSize(90,90);
            item.addChild(imageNode);
            let sprite = imageNode.addComponent(cc.Sprite);
            sprite.sizeMode = cc.Sprite.SizeMode.CUSTOM;

            // 普通金边+暗红光晕（资源位于 resources/UI/avatar_edit）
            let ringNode = new cc.Node("边框");
            ringNode.setContentSize(104,104);
            let ringSprite = ringNode.addComponent(cc.Sprite);
            ringSprite.sizeMode = cc.Sprite.SizeMode.CUSTOM;
            Tool.LoadImg(ringSprite,"UI/avatar_edit/ae_slot_ring");
            item.addChild(ringNode);

            // 选中：红色霓虹发光光环
            let selectedNode = new cc.Node("选中");
            selectedNode.setContentSize(114,114);
            selectedNode.active = false;
            let selectedSprite = selectedNode.addComponent(cc.Sprite);
            selectedSprite.sizeMode = cc.Sprite.SizeMode.CUSTOM;
            Tool.LoadImg(selectedSprite,"UI/avatar_edit/ae_slot_ring_sel");
            item.addChild(selectedNode);

            let button = item.addComponent(cc.Button);
            button.transition = cc.Button.Transition.SCALE;
            button.zoomScale = 0.92;
            item.on("click",()=>{
                if(cc.isValid(editNode))
                {
                    let slotMap = this.editAvatarBySlot[editNode.name];
                    if(slotMap != null && ImageManager.getInstance().IsAvatarIndex(slotMap[slotName]))
                        this.SetEditAvatar(editNode, slotMap[slotName]);
                }
            },this);
        }
        this.RefreshEditAvatarBatch(editNode);
    }

    private PositionLocalAvatarSelector(editNode:cc.Node,listNode:cc.Node)
    {
        let visibleHeight = cc.view.getVisibleSize().height;
        let layoutHeight = Math.max(editNode.height,visibleHeight);
        // 20 个头像槽位网格中心在 750×1624 标准坐标中距顶部 769px
        listNode.setPosition(0,layoutHeight/2-769);
    }

    private RefreshEditAvatarBatch(editNode:cc.Node)
    {
        let listNode = editNode == null ? null : editNode.getChildByName("本地头像列表");
        if(listNode == null)
            return;

        let imageManager = ImageManager.getInstance();
        let previousBatch = this.editAvatarBatch[editNode.name] || [];
        let batch = imageManager.RandomAvatarBatch(20,previousBatch);
        let slotMap:{[slotName:string]:string} = {};
        this.editAvatarBatch[editNode.name] = batch;
        this.editAvatarBySlot[editNode.name] = slotMap;

        for(let index = 0; index < listNode.children.length && index < batch.length; index++)
        {
            let item = listNode.children[index];
            let avatarIndex = batch[index];
            slotMap[item.name] = avatarIndex;
            let sprite = Tool.GetChild(item,"头像").getComponent(cc.Sprite);
            imageManager.SetLocalAvatar(sprite,avatarIndex);
        }

        let selectedAvatar = Tool.GetChild(editNode,"头像/name").getComponent(cc.Label).string;
        if(imageManager.IsAvatarIndex(selectedAvatar))
            this.SetEditAvatar(editNode,selectedAvatar);
    }

    //兼容旧事件入口：现在刷新当前资料页中的20张随机头像，不改变已选头像。
    public RandHeadList()
    {
        let editNode = this.GetActiveEditInfoNode();
        if(editNode == null)
            return;
        this.EnsureLocalAvatarSelector(editNode);
        this.RefreshEditAvatarBatch(editNode);
    }

    private ApplyProfileChange(strName:string,avatarIndex:string)
    {
        let normalizedAvatar = ImageManager.getInstance().NormalizeAvatarIndex(avatarIndex);
        GameDataManager.getAccount().reqSetProperty("photo",normalizedAvatar);
        GameDataManager.getAccount().reqSetProperty("name",strName);
        Tool.GetChild(this.node,"修改个人信息").active = false;
        Tool.GetChild(this.node,"修改个人信息2").active = false;
        Tool.GetChild(this.node,"确定修改个人信息").active = false;
    }

    private QueuePaidAvatarChange(strName:string,avatarIndex:string)
    {
        this.pendingPaidProfileName = strName;
        this.pendingPaidAvatarIndex = ImageManager.getInstance().NormalizeAvatarIndex(avatarIndex);
        let prompt = Tool.GetChild(this.node,"确定修改个人信息/bk/msg");
        if(prompt != null)
        {
            let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_AVATAR);
            prompt.getComponent(cc.Label).string = "更换头像将消耗" + nCost + "钻石，是否确认？";
        }
        Tool.GetChild(this.node,"确定修改个人信息").active = true;
    }

    private SetAvatarChargeConfirmInteractable(interactable:boolean)
    {
        let confirmNode = Tool.GetChild(this.node,"确定修改个人信息/bk/确认修改个人信息");
        let button = confirmNode == null ? null : confirmNode.getComponent(cc.Button);
        if(button != null)
            button.interactable = interactable;
    }

    private FinishAvatarChargeRequest()
    {
        this.unschedule(this.avatarChargeTimeoutHandler);
        this.avatarChargeBusy = false;
        this.SetAvatarChargeConfirmInteractable(true);
    }

    private GetHallCommandError(param:string,fallback:string):string
    {
        try
        {
            let msg = JSON.parse(param);
            let result = msg == null ? null : msg["result"];
            if(result != null && result["error"] != null && result["error"].toString().trim() != "")
                return result["error"].toString();
        }
        catch(error)
        {
            Debug.Error("解析大厅命令错误信息失败："+error);
        }
        return fallback;
    }

    public OpenInitTransactionPassword():void
    {
        this.bNeedInitJYPwd = true;
        const modifyPanel = this.node.getChildByName("修改交易密码");
        if(modifyPanel != null)
            modifyPanel.active = false;
        // 初始化交易密码是独立 Prefab，挂 Canvas/Top：从上下分、赠送等深层弹窗进来时不会被盖住。
        UIManager.getInstance().showPanel("panelInitTradePwd",ShowPanelMode.Top);
    }

    private GetInitTradePasswordPanel():panelInitTradePwd
    {
        const top = UIManager.getInstance().top;
        if(top == null)
            return null;
        for(const item of top.children)
        {
            if(item.name == "panelInitTradePwd")
                return item.getComponent(panelInitTradePwd);
        }
        return null;
    }

    private ShowTransactionPasswordRequired():void
    {
        const password = Tool.GetChild(this.node,"赠送/操作/V7交易密码");
        if(password != null && password.getComponent(cc.EditBox) != null)
            password.getComponent(cc.EditBox).string = "";
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
            "请先设置交易密码",[(confirmed:boolean)=>{
                if(confirmed)
                    this.OpenInitTransactionPassword();
            }]);
    }

    private ShowClubGoldGiftError(message:string):void
    {
        if(message.indexOf("请先设置交易密码") >= 0)
        {
            this.ShowTransactionPasswordRequired();
            return;
        }
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
    }

    private ConfirmPaidAvatarChange()
    {
        if(this.avatarChargeBusy)
            return;
        if(!ImageManager.getInstance().IsAvatarIndex(this.pendingPaidAvatarIndex))
        {
            Tool.GetChild(this.node,"确定修改个人信息").active = false;
            return;
        }

        let account = GameDataManager.getAccount();
        let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_AVATAR);
        if(Number(account.stone) < nCost)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"钻石不足" + nCost + "，无法更换头像！");
            Tool.GetChild(this.node,"确定修改个人信息").active = false;
            return;
        }

        this.avatarChargeBusy = true;
        this.pendingPaidAvatarCost = nCost;
        this.SetAvatarChargeConfirmInteractable(false);
        this.unschedule(this.avatarChargeTimeoutHandler);
        this.scheduleOnce(this.avatarChargeTimeoutHandler,8);
        let strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_AVATAR);
        GameDataManager.getAccount().reqHallCommand(strParam,"P@玩家_消费_命令_换头像");
    }

    set_gold(num:number)
    {
        const text = this.ResolveDisplayGoldText();
        Tool.GetChild(this.node,"Main/我的/信息/gold").getComponent(cc.Label).string = text;
        const lobbyGold = Tool.GetChild(this.node,"Main/发现/资料卡/gold");
        if(lobbyGold != null)
            lobbyGold.getComponent(cc.Label).string = text;
        const summary = Tool.GetChild(this.node,"资金明细/V8资金概况/当前金币");
        if(summary != null)
            summary.getComponent(cc.Label).string = text;
    }

    /**
     * 「我的」和「资金明细」顶部显示的金币。
     *
     * 俱乐部模式下 Account.gold 不再是玩家资产（接口文档 §10），这两个位置要显示
     * 当前俱乐部的积分；没有俱乐部时显示 0。不能用 Account.gold
     * 冒充俱乐部积分，也不要在俱乐部模式里显示平台金币。
     */
    private ResolveDisplayGoldText():string
    {
        const account:any = GameDataManager.getAccount();
        const clubId = account == null ? "" : this.ResolveRoomClub();
        if(clubId !== "")
        {
            const clubGold = this.GetClubGold(clubId);
            // 服务端没下发该俱乐部积分（含 -99 哨兵）时按 0 显示余额，
            // 但不能退回平台金币——那是另一个币种。
            return clubGold === "" ? "0" : clubGold;
        }
        if(account == null)
            return "0";
        return "0";
    }
    /** 钻石数＝account.stone，和金币框并排显示。 */
    set_stone(num:number)
    {
        const node = Tool.GetChild(this.node,"Main/我的/信息/stone");
        const label = node == null ? null : node.getComponent(cc.Label);
        if(label == null)
            return;
        const account = GameDataManager.getAccount();
        const value = account == null || account.stone == null ? 0 : account.stone;
        label.string = String(value);
        const lobbyStone = Tool.GetChild(this.node,"Main/发现/资料卡/stone");
        if(lobbyStone != null)
            lobbyStone.getComponent(cc.Label).string = String(value);
        // 创建俱乐部弹窗开着时，余额一变就把「花费/余额够不够」跟着刷，别让玩家按旧余额判断。
        const createDialog = this.node.getChildByName("创建俱乐部弹窗");
        if(createDialog != null && createDialog.active)
            this.clubCreateDialogMode === "union" ? this.RefreshUnionCreateCostHint() : this.RefreshClubCreateCostHint();
    }
    set_name(name:string)
    {
        const playerName = KBEngine.app.player().name;
        Tool.GetChild(this.node,"Main/我的/信息/name").getComponent(cc.Label).string = playerName;
        const lobbyName = Tool.GetChild(this.node,"Main/发现/资料卡/name");
        if(lobbyName != null)
            lobbyName.getComponent(cc.Label).string = playerName;
        this.LayoutMyNameRow();
        MobileManager.getInstance().SetAccount();
    }
    /**
     * 「我的」资料卡姓名行按姓名实际宽度排布：姓名 → VIP 牌（有 VIP 时）→ 编辑铅笔，
     * 避免长名字把 VIP 牌/铅笔压住，也避免短名字右侧留出大片空白。
     */
    private LayoutMyNameRow():void
    {
        const info = Tool.GetChild(this.node,"Main/我的/信息");
        if(info == null)
            return;
        const nameNode = Tool.GetChild(info,"name");
        const nameLabel = nameNode == null ? null : nameNode.getComponent(cc.Label);
        if(nameLabel == null)
            return;
        const text = nameLabel.string == null ? "" : nameLabel.string;
        let width = 0;
        for(let i = 0;i < text.length;i++)
            width += text.charCodeAt(i) > 255 ? nameLabel.fontSize : nameLabel.fontSize * 0.56;
        if(width > nameNode.width)
            width = nameNode.width;
        const vip = Tool.GetChild(info,"V10VIP");
        const edit = Tool.GetChild(info,"编辑资料");
        let x = nameNode.x + width + 9;
        if(vip != null && vip.active)
        {
            vip.setPosition(x + vip.width / 2,nameNode.y);
            x += vip.width + 9;
        }
        if(edit != null)
            edit.setPosition(x + edit.width / 2,nameNode.y);
    }
    /**
     * 「我的」资料卡上的玩家 ID 显示 Account.custom_id（后台绑定的靓号），
     * 未绑定靓号时回退真实 guuid，保证老账号和未绑号玩家照常有值可看可复制。
     * 「复制ID」按钮读的就是这个 label，所以不需要另改复制逻辑。
     */
    private RefreshMyPlayerId():void
    {
        const idNode = Tool.GetChild(this.node,"Main/我的/信息/id");
        if(idNode == null)
            return;
        const label = idNode.getComponent(cc.Label);
        if(label == null)
            return;
        // 未登录/断线重连期间 getAccount() 返回 undefined，不能直接取属性。
        const account = GameDataManager.getAccount();
        const customId = account == null || account.custom_id == null ? "" : account.custom_id.toString().trim();
        const guuid = account == null || account.guuid == null ? "" : account.guuid.toString().trim();
        const displayId = customId !== "" ? customId : guuid;
        label.string = displayId;
        // 我的页「复制ID」紧跟 ID 文本，避免固定在右侧造成大片空白。
        const copy = Tool.GetChild(this.node,"Main/我的/信息/复制ID");
        if(copy != null) {
            // ID 字号 26、等宽数字，实测单字宽约 16.6px；按文本实际宽度把复制图标贴在数字右边。
            const textWidth = Math.max(30,displayId.length * 16.6);
            copy.setPosition(idNode.x + textWidth + 10 + copy.width / 2,idNode.y);
        }
        const lobbyId = Tool.GetChild(this.node,"Main/发现/资料卡/id");
        if(lobbyId != null)
            lobbyId.getComponent(cc.Label).string = "ID: " + (displayId === "" ? "--" : displayId);
    }
    set_guuid(id:string)
    {
        this.RefreshMyPlayerId();
        MobileManager.getInstance().SetAccount();
    }
    set_custom_id(id:string)
    {
        this.RefreshMyPlayerId();
    }

    /**
     * “我的”资料卡的五档底皮手数取自 Account.playcount_count。
     * 服务端按底皮档位升序以“#”分隔下发：0.1/0.3、0.2/0.5、1/3、2/5、5/10、10/20、20/40、50/100，
     * 所以 1、2、5、10、20 皮分别对应下标 2~6；字段缺失时保留占位“—”，不回退静态数字。
     */
    public set_playcount_count()
    {
        let account = GameDataManager.getAccount();
        let raw = account == null ? null : account.playcount_count;
        let strRaw = raw == null ? "" : raw.toString().trim();
        let arrayCount = strRaw == "" ? [] : strRaw.split("#");
        // 底皮档位与对应下标必须成对维护，不能只改其中一侧。
        let arrayStake:number[] = [1,2,5,10,20];
        let arrayIndex:number[] = [2,3,4,5,6];
        for(let i = 0;i < arrayStake.length;i++)
        {
            let labelNode = Tool.GetChild(this.node,"Main/我的/数据/V8" + arrayStake[i] + "皮手数");
            if(labelNode == null)
                continue;
            let label = labelNode.getComponent(cc.Label);
            if(label == null)
                continue;
            let value = arrayCount[arrayIndex[i]];
            label.string = (value == null || value === "") ? "—" : value;
        }
    }

    set_level(id:string)
    {
        this.RefreshAgentMenuVisibility();
        // if (Number(strLevel) > 50)
        // {
        //     Tool.GetChild(this.node,"Main/我的/操作/推广二维码").active = true;
        //     Tool.GetChild(this.node,"Main/我的/操作/代理").active = true;
        // }
        // else
        // {
        //     Tool.GetChild(this.node,"Main/我的/操作/推广二维码").active = false;
        //     Tool.GetChild(this.node,"Main/我的/操作/代理").active = false;
        // }

        // if(Number(strLevel)>50)
        // {
        //     Tool.GetChild(this.node,"Main/我的/转盘1").active = true;
        //     Tool.GetChild(this.node,"Main/我的/转盘2").active = false;
        //     Tool.GetChild(this.node,"Main/我的/转盘1").rotation = 0
        //     Tool.GetChild(this.node,"Main/我的/转盘2").rotation = 0
        // }
        // else
        // {
        //     Tool.GetChild(this.node,"Main/我的/转盘1").active = false;
        //     Tool.GetChild(this.node,"Main/我的/转盘2").active = true; 
        //     Tool.GetChild(this.node,"Main/我的/转盘1").rotation = 0
        //     Tool.GetChild(this.node,"Main/我的/转盘2").rotation = 0
        // }

        
        if(GameDataManager.getAccount().role == "老板")
        {
            Tool.GetChild(this.node,"Main/我的/信息/管理").active = true;
        }
        else
        {
            Tool.GetChild(this.node,"Main/我的/信息/管理").active = false;
        }
    }
    public set_role(old)
    {
        this.RefreshAgentMenuVisibility();
        // let nShowJL = Tool.GetConfigNumber("特殊开关",1);
        // if((GameDataManager.getAccount().role == "董事长" || GameDataManager.getAccount().role == "总裁") && nShowJL == 1)
        // {
        //     Tool.GetChild(this.node ,"Main/我的/操作/奖励").active = true;
        // }
        // else
        // {
        //     Tool.GetChild(this.node ,"Main/我的/操作/奖励").active = false;
        // }

        // if(cc.sys.isBrowser)
        // {
        //     Tool.GetChild(this.node ,"Main/我的/操作/奖励").active = true;
        // }

    }

    private IsCurrentUserAgent():boolean
    {
        let account = GameDataManager.getAccount();
        if(account == null)
            return false;

        let level = Number(account.level || 0);
        let role = account.role == null ? "" : account.role.toString();
        return level > 0 || role.indexOf("盟主") >= 0 || role.indexOf("合伙人") >= 0 ||
            role.indexOf("总裁") >= 0 || role.indexOf("老板") >= 0;
    }

    private RefreshAgentMenuVisibility()
    {
        let operation = Tool.GetChild(this.node,"Main/我的/滚动区/view/content/操作");
        if(operation == null)
            return;

        // 俱乐部模式不提供代理入口，包括旧 Prefab 中的同名节点。
        for(const child of operation.children)
            if(child.name === "代理") child.active = false;

        // 原生 Prefab Grid 按已激活入口自动补位，布局不再使用旧稿坐标。
        this.RefreshClubFinanceMenuVisibility();
    }

    /** 后台全局设置「是否启用俱乐部额度」通知到达：即时刷新常用功能入口与已打开的盟友管理。 */
    public OnClubQuotaEnabledUpdated():void
    {
        this.RefreshAgentMenuVisibility();
        if(this.clubManagement)
            this.clubManagement.RefreshClubQuotaVisibility();
    }

    private RefreshClubFinanceMenuVisibility():void
    {
        // 打开/刷新「我的」页时补拉额度全局开关（节流），收到变化由 OnClubQuotaEnabledUpdated 再刷新菜单。
        ConfigManager.getInstance().RefreshClubQuotaEnabled();
        const clubId = this.ResolveRoomClub();
        const hasClub = clubId !== "";
        const paths = [
            "Main/我的/滚动区/view/content/操作/赠送",
            "Main/我的/滚动区/view/content/操作/兑换钻石",
            "Main/我的/滚动区/view/content/操作/上下分记录",
            "Main/我的/滚动区/view/content/操作/钻石池消耗",
            "Main/我的/滚动区/view/content/操作/秩序规则"
        ];
        for(const path of paths)
        {
            const node = Tool.GetChild(this.node,path);
            if(node == null)
                continue;
            // 「上下分记录」「钻石池消耗」是俱乐部账目，权限比赠送/兑换更窄，按身份单独判定。
            if(node.name === "上下分记录")
                node.active = hasClub && this.CanViewUpDownRecord(clubId);
            else if(node.name === "钻石池消耗")
                node.active = hasClub && this.CanViewStonePoolCost(clubId);
            else
                node.active = hasClub;
        }
        // 「额度授权记录」比上面几个更窄：只有大盟主（联盟总群主）和盟主（已入盟的俱乐部创建者）
        // 有授信流水，群主 / 管理员 / 合伙人 / 普通成员一律不显示。
        const grantNode = Tool.GetChild(this.node,"Main/我的/滚动区/view/content/操作/额度授权记录");
        if(grantNode != null)
            grantNode.active = hasClub && this.CanViewQuotaGrantRecord(clubId);
        // 「逃跑惩罚统计」只对大盟主开放，且必须是「当前俱乐部所在联盟」的总群主：
        // 走到别人联盟的俱乐部里不能亮（2026-11-16）。
        const chengfaNode = Tool.GetChild(this.node,"Main/我的/滚动区/view/content/操作/逃跑惩罚统计");
        if(chengfaNode != null)
        {
            chengfaNode.active = hasClub && this.CanViewEscapePenalty(clubId);
        }
        const operation = Tool.GetChild(this.node,"Main/我的/滚动区/view/content/操作");
        const layout = operation == null ? null : operation.getComponent(cc.Layout);
        if(layout != null)
            layout.updateLayout();
        // 入口增减会改变 Grid 行数，同步按钮区/卡片/内容高度，避免底部留空或卡片重叠。
        if(this.clubManagement)
            this.clubManagement.syncProfileScroll(hasClub);
    }
    public set_photo(old)
    {
        let img = Tool.GetChild(this.node,"Main/我的/信息/头像/mask/img").getComponent(cc.Sprite);
        let avatarIndex = this.EnsureAccountAvatar();
        ImageManager.getInstance().SetLocalAvatar(img, avatarIndex, KBEngine.app.player().guuid);
        const lobbyImg = Tool.GetChild(this.node,"Main/发现/资料卡/头像/mask/img");
        if(lobbyImg != null)
            ImageManager.getInstance().SetLocalAvatar(lobbyImg.getComponent(cc.Sprite), avatarIndex, KBEngine.app.player().guuid);
    }

    //代金券
    // public set_paper(old = 0)
    // {
    //     Tool.GetChild(this.node,"Main/兑换/金币券/num").getComponent(cc.Label).string = GameDataManager.getAccount().paper;
    // }

    // update (dt) {}
    onButtonClick(button:cc.Button)
    {
        if(this.clubManagement && this.clubManagement.HandleButton(button))
            return;
        // 「我的」右上角的数据统计：打开 BOSS 数据面板（代理链/玩家信息）。
        // 按钮只对配置了管理范围的账号显示，这里再挡一道防止热更后节点状态残留被误点。
        if(button.node.name === "数据统计")
        {
            if(GameDataManager.HasManageScope())
            {
                // 从大厅进来必须带当前俱乐部：面板的「玩家信息」「代理链路」两条查询都用它当
                // club_id，不带的话服务端会退回账号默认俱乐部，和当前在看的那家对不上。
                panelBossPlayerInfo.Open("", this.ResolveRoomClub());
            }
            return;
        }
        // 「我的」底部的兑换入口：和牌局菜单里那个是同一个弹窗。
        if(button.node.name === "兑换钻石")
        {
            if(this.ResolveRoomClub() === "")
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            UIManager.getInstance().showPanel("panelExchangeStone",ShowPanelMode.Cover,"hall");
            return;
        }
        // Club rows also live under a content node; handle them before the room-row branch.
        if(button.node.name.indexOf("俱乐部条目_") === 0)
        {
            const id = button.node.name.substr("俱乐部条目_".length);
            if(this.GetMyClubIds().indexOf(id) < 0) return;
            this.ResolveRoomClub();
            this.selectedRoomClubId = id;
            if(this.roomClubAccountKey) cc.sys.localStorage.setItem(this.roomClubAccountKey,id);
            this.clubManagement.Refresh();
            this.RequestClubUnionStatus(id,true);
            // 换俱乐部后排行榜入口按新俱乐部重判：独立俱乐部看自己的开关，入盟的看联盟开关。
            this.RequestClubInfo(id);
            this.RefreshLeaderboardEntry(true);
            // 切换俱乐部后顶部金币要跟着换成新俱乐部的积分，不能留着上一家的数字。
            this.set_gold(0);
            this.switchTabSel("发现");
            this.getAllRooms(0,true);
            return;
        }
        Debug.Log("消息:"+button.node.name);
        if(button.node.parent.name === "content")
        {
            // 点中卡片顶部管理员解散热区时，子按钮与根卡片 Button 可能同帧都触发 click；
            // 这里拦下根卡片的这次进房点击，弹窗由 OnRoomDissolveEntryClick 打开。
            if(this.roomDissolveEntryGuardRoomId !== "" && this.roomDissolveEntryGuardRoomId === button.node.name &&
                Date.now() < this.roomDissolveEntryGuardUntil)
            {
                this.roomDissolveEntryGuardRoomId = "";
                this.roomDissolveEntryGuardUntil = 0;
                return;
            }
            //占位房间不能进入
            if(button.node.name == '-999')
            {
                return;
            }

            //私密房并且没有进入过则需要输入房号（兼容 V10 卡片的「私密」与旧模板的「私密房」）
            const privateNode = button.node.getChildByName("私密房") || button.node.getChildByName("私密");
            if(privateNode != null && privateNode.active && GameDataManager.getAccount().role !="老板")
            {
                let strState = "";
                const stateNode = button.node.getChildByName("状态");
                const stateSprite = stateNode == null ? null : stateNode.getComponent(cc.Sprite);
                if(stateSprite != null && stateSprite.spriteFrame != null)
                    strState = stateSprite.spriteFrame.name;
                if(strState != "状态_参与过")
                {
                    Tool.GetChild(this.node,"加入房间/bk/房号").getComponent(cc.Label).string = "";
                    this.node.getChildByName("加入房间").active = true;
                    return;
                }
            }

            if(!GpsManager.getInstance().IsGpsOpen()&&ConfigManager.getInstance().enalbe_gps=="True")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"未打开GPS不能进入房间！")
                return;
            }

            UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);
            // 进房必须带「从哪个俱乐部的房间列表点的这间房」，服务端据此确定抽水归属的代理链；不带则不参与俱乐部分成。
            const enterClubId = this.ResolveRoomClub();
            const strRoomSetting = withRoomClubId("{{\"special_rule\": \"观战\"}}",enterClubId);
            GameDataManager.getAccount().reqEnterRoom(RoomType.Custom,Number(button.node.name),strRoomSetting);

            MobileManager.getInstance().OnTalkingEvent("加入房间","加入房间");
        }
        else if(button.node.name === "战绩")
        {
            UIManager.getInstance().showPanel("panelRecordList",ShowPanelMode.Cover);
        }
        else if(button.node.name === "复制ID")
        {
            let strID = Tool.GetChild(this.node,"Main/我的/信息/id").getComponent(cc.Label).string.trim();
            if(strID === "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"玩家ID为空，暂时无法复制！");
                return;
            }
            let copied = MobileManager.getInstance().CopyToPhone(strID);
            let message = copied ? "玩家ID复制成功！" : "玩家ID复制失败，请稍后重试！";
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
        }
        else if(button.node.name === "复制推广ID")
        {
            let strCode = this.GetCurrentClubInviteCode(this.ResolveRoomClub());
            if(strCode === "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"俱乐部邀请码为空，暂时无法复制！");
                return;
            }
            let copied = MobileManager.getInstance().CopyToPhone(strCode);
            let message = copied ? "俱乐部邀请码复制成功！" : "俱乐部邀请码复制失败，请稍后重试！";
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
        }
        else if(button.node.name === "复制推广地址")
        {
            let strUrl = Tool.GetChild(this.node,"推广二维码/V7推广链接")
                .getComponent(cc.Label).string.trim();
            if(strUrl === "" || strUrl === "https://--")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"游戏下载地址为空，暂时无法复制！");
                return;
            }
            let copied = MobileManager.getInstance().CopyToPhone(strUrl);
            let message = copied ? "游戏下载地址复制成功！" : "游戏下载地址复制失败，请稍后重试！";
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
        }
        else if(button.node.name === "查看数据")
        {
            let nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_LOOK_DATA);
            if(Number(GameDataManager.getAccount().stone) < nCost)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"钻石不足，查看数据失败！");
                return;
            }

            let strParam:string = GameDataManager.getAccount().remark;
            if (strParam == "")
                strParam = "0,0,0,0,0,0,0";
            let arrayParam = strParam.split(',');

            let nWin = Number(arrayParam[0]);
            let nLose = Number(arrayParam[1]);
            let nHe = Number(arrayParam[2]);
            let nRu = Number(arrayParam[6]); //入池次数

            let nTotle = nWin + nLose + nHe;
            let nFanPer = nTotle > 0 ? Number(arrayParam[3]) * 100 / nTotle : 0;
            let nWinPer = nTotle > 0 ? nWin * 100 / nTotle : 0;

            let nFanWin = Number(arrayParam[3])>0?Number(arrayParam[5])*100/Number(arrayParam[3]):0;

            let nRuChi = nTotle > 0 ? nRu * 100 / nTotle : 0;

            Tool.GetChild(this.node,"Main/我的/数据/总局数").getComponent(cc.Label).string = arrayParam[4];
            Tool.GetChild(this.node,"Main/我的/数据/总手数").getComponent(cc.Label).string = (Number(arrayParam[0])+ Number(arrayParam[1])+ Number(arrayParam[2])).toString();
            Tool.GetChild(this.node,"Main/我的/数据/翻牌率").getComponent(cc.Label).string = nFanPer.toFixed(0).toString()+"%";
            Tool.GetChild(this.node,"Main/我的/数据/翻牌胜率").getComponent(cc.Label).string = nFanWin.toFixed(0).toString()+"%";
            Tool.GetChild(this.node,"Main/我的/数据/获胜手数").getComponent(cc.Label).string = nWin.toString();
            Tool.GetChild(this.node,"Main/我的/数据/平局手数").getComponent(cc.Label).string = nHe.toString();
            Tool.GetChild(this.node,"Main/我的/数据/失败手数").getComponent(cc.Label).string = nLose.toString();
            Tool.GetChild(this.node,"Main/我的/数据/总胜率").getComponent(cc.Label).string =  nWinPer.toFixed(0).toString()+"%";
            Tool.GetChild(this.node,"Main/我的/数据/入池率").getComponent(cc.Label).string =  nRuChi.toFixed(0).toString()+"%";

            //扣费
            strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_LOOK_DATA);
            GameDataManager.getAccount().reqHallCommand(strParam, "玩家_消费_命令");
        }
        else if(button.node.name == "推广二维码")
        {
            // 「我的」里的入口不算底栏选中，关闭后保持「我的」即可。
            this.promotionTabReturn = "";
            this.OpenPromotionPanel();
        }
        else if(button.node.name === "保存二维码")
        {
            // 「分享海报」与「保存到相册」原来都是整屏截图保存，功能重复，已只保留「保存到相册」。
            MobileManager.getInstance().CaptureScreen();
        }
        else if(button.node.name === "赠送")
        {
            if(this.ResolveRoomClub() === "")
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            this.node.getChildByName("赠送").active = true;
            this.ClearGiftInputs();
            this.GetAllExchangeInfo(0);
        }
        else if(button.node.name === "提交赠送")
        {
            let strID = Tool.GetChild(button.node.parent,"用户id").getComponent(cc.EditBox).string;
            let strNum = Tool.GetChild(button.node.parent,"金额").getComponent(cc.EditBox).string;
            if(strID.length != 6)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入正确的用户ID！");
                return;
            }
            if(strNum == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入金额!");
                return;
            }
            if(!/^0*[1-9][0-9]*$/.test(strNum))
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"赠送金额只能输入大于0的整数！");
                return;
            }

            const clubId = this.ResolveRoomClub();
            if(clubId !== "")
            {
                const strPass = Tool.GetChild(button.node.parent,"V7交易密码").getComponent(cc.EditBox).string;
                if(strPass == "")
                {
                    UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入密码!");
                    return;
                }
                if(this.clubGoldGiftPending)
                    return;
                this.clubGoldGiftPending = true;
                const context = "club:gold:give-main:" + clubId + ":" + strID;
                // 「赠送金币」是玩家之间转账：必须走「赠送_俱乐部_积分」，扣的是自己账户的积分。
                // 「添加_俱乐部_成员_积分」是代理按额度发筹码（后台侧也是直接加减目标积分、不扣操作者），
                // 拿它做赠送等于白送，自己的积分不会被扣。
                const clubParam = JSON.stringify({
                    header:"赠送_俱乐部_积分",club_id:clubId,user_id:strID,
                    user_add_gold:Number(strNum),user_pwd:strPass,context
                });
                GameDataManager.getAccount().reqHallCommand(
                    clubParam,"P@赠送_俱乐部_积分_" + context);
                return;
            }

            let strPass = Tool.GetChild(button.node.parent,"V7交易密码").getComponent(cc.EditBox).string;
            if(strPass == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入密码!");
                return;
            }

            // 没有当前俱乐部时保留大厅通用金币转账。
            let strParam = JSON.stringify({
                header:"调用_方法_Exchange2",
                target_guuid:strID,
                money_value:strNum,
                money_type:"gold",
                user_pwd:strPass,
                client_version:"2022032201"
            });
            GameDataManager.getAccount().reqAccountCommand(strParam, "P@调用_方法_Exchange2");
        }
        else if(button.node.name === "关闭上层")
        {
            button.node.parent.active = false;
        }
        else if(button.node.name === "关闭上上层")
        {
            if(button.node.parent.parent === this.node.getChildByName("推广二维码"))
            {
                const tab = this.promotionTabReturn;
                this.promotionTabReturn = "";
                this.ClosePromotionPanel();
                // 从底栏「推广」进来的，关掉后把底栏选中态恢复到进入前的分页。
                if(tab)
                    this.switchTabSel(tab);
            }
            else
                button.node.parent.parent.active = false;
        }
        else if(button.node.name === "游戏设置入口")
        {
            UIManager.getInstance().showPanel("panelGameSettings", ShowPanelMode.Cover);
        }
        else if(button.node.name === "设置")
        {
            this.node.getChildByName("设置").active = true;
            let nLiaoAudio = Tool.GetConfigNumber("AudioGCloud",1);
            let nGameAudio = Tool.GetConfigNumber("AudioEff",100);
           // let nSpecial = Tool.GetConfigNumber("特殊开关",1);

            Tool.GetChild(this.node,"设置/列表/item/聊天语音/聊天语音").getComponent(cc.Toggle).isChecked = nLiaoAudio == 1?true:false;
            Tool.GetChild(this.node,"设置/列表/item/游戏音效/游戏音效").getComponent(cc.Toggle).isChecked = nGameAudio >=1?true:false;
            this.RefreshAntiTheftSetting();
           // Tool.GetChild(this.node,"设置/列表/特殊开关/特殊开关").getComponent(cc.Toggle).isChecked = nSpecial == 1?true:false;
        
            // if(GameDataManager.getAccount().role == "董事长" || GameDataManager.getAccount().role == "总裁" || GameDataManager.getAccount().level == "99")
            // {
            //     Tool.GetChild(this.node,"设置/列表/特殊开关").active = true;
            // }
            // else
            // {
            //     Tool.GetChild(this.node,"设置/列表/特殊开关").active = false;
            // }
        }
        else if(button.node.name === "切换账号")
        {
            // 退出登录/切换账号统一走 GameDataManager：只清密码，保留账号。
            GameDataManager.getInstance().logoutToLogin();
            //Tool.RestartGame();
        }
        else if(button.node.name === "修改密码")
        {
            this.node.getChildByName("修改密码").active = true;
            let strAccount = Tool.GetConfigString("unionid","--");
            Tool.GetChild(this.node,"修改密码/列表/账号/账号").getComponent(cc.Label).string = strAccount;
        }
        else if(button.node.name === "获取验证码")
        {
            this.strLastMMSMask = Tool.SendMMS(Tool.GetConfigString("unionid","")); 

            Tool.GetChild(this.node,"修改密码/列表/验证码/time").active = true;
            Tool.GetChild(this.node,"修改密码/列表/验证码/获取验证码").active = false;
            let nCount = 60;
            this.schedule(()=>{
                Tool.GetChild(this.node,"修改密码/列表/验证码/time").getComponent(cc.Label).string = (nCount--).toString();
                if(nCount==0)
                {
                    Tool.GetChild(this.node,"修改密码/列表/验证码/time").active = false;
                    Tool.GetChild(this.node,"修改密码/列表/验证码/获取验证码").active = true; 
                }
            },1,nCount,0.1);
        }
        else if(button.node.name === "确定修改密码")
        {
            let strMask = Tool.GetChild(this.node,"修改密码/列表/验证码/验证码").getComponent(cc.EditBox).string;
            let strPass1 = Tool.GetChild(this.node,"修改密码/列表/新密码1/新密码1").getComponent(cc.EditBox).string;
            let strPass2 = Tool.GetChild(this.node,"修改密码/列表/新密码2/新密码2").getComponent(cc.EditBox).string;

            if(strMask.length != 4)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入验证码");
                return;
            }
            if(strPass1.length<6 || strPass1.length>12)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"密码必须为6到12位！");
                return; 
            }
            if(strPass2.length<6 || strPass2.length>12)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"密码必须为6到12位！");
                return; 
            }
            if(strPass2 !== strPass1)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"2次密码输入不相同！");
                return; 
            }
            if(strMask != this.strLastMMSMask)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"验证码输入不正确！");
                return; 
            }
            Tool.GetChild(this.node,"修改密码/列表/验证码/验证码").getComponent(cc.EditBox).string = "";
            Tool.GetChild(this.node,"修改密码/列表/新密码1/新密码1").getComponent(cc.EditBox).string = "";
            Tool.GetChild(this.node,"修改密码/列表/新密码2/新密码2").getComponent(cc.EditBox).string = "";

            let strParam = "{\"header\":\"修改_玩家_交易密码\",\"old_pwd\":\"000000\",\"new_pwd\":\"" + strPass1 + "\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@修改_玩家_交易密码");

        }
        else if(button.node.name === "资金明细")
        {
            this.node.getChildByName("资金明细").active = true;
            this.set_gold(0);
            this.GetLiuShuiInfo();
        }
        else if(button.node.name === "钻石流向")
        {
            // 钻石流向单独成 prefab（只保留金币流向页的下半部分），避免大厅继续变大。
            UIManager.getInstance().showPanel("panelStoneWater",ShowPanelMode.Cover);
        }
        else if(button.node.name === "上下分记录")
        {
            // 只有大群主 / 盟主能看；热更后节点状态残留时再挡一道。
            const recordClubId = this.ResolveRoomClub();
            if(recordClubId === "" || !this.CanViewUpDownRecord(recordClubId))
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            UIManager.getInstance().showPanel("panelUpDownRecord",ShowPanelMode.Cover);
        }
        else if(button.node.name === "钻石池消耗")
        {
            // 只有大群主能看；其他身份点进来也拦掉。
            const poolClubId = this.ResolveRoomClub();
            if(poolClubId === "" || !this.CanViewStonePoolCost(poolClubId))
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            UIManager.getInstance().showPanel("panelStonePoolCost",ShowPanelMode.Cover);
        }
        else if(button.node.name === "秩序规则")
        {
            // 秩序规则只对已加入俱乐部的账号显示；热更后节点状态残留时再挡一道。
            if(this.ResolveRoomClub() === "")
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            // 游戏内规则说明由 XuanManager 后台「秩序规则」模块配置，走公开只读接口，不依赖游戏服协议。
            UIManager.getInstance().showPanel("panelPersistentRules",ShowPanelMode.Cover);
        }
        else if(button.node.name === "逃跑惩罚统计")
        {
            // 只有当前俱乐部所在联盟的总群主能看；热更后节点状态残留时再挡一道。
            const punishClubId = this.ResolveRoomClub();
            if(punishClubId === "" || !this.CanViewEscapePenalty(punishClubId))
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            UIManager.getInstance().showPanel("panelEscapePenalty",ShowPanelMode.Cover);
        }
        else if(button.node.name === "额度授权记录")
        {
            // 大盟主（联盟总群主）/ 盟主查看自己给盟主的额度授信记录，数据见「我的」页同款入口。
            const grantClubId = this.ResolveRoomClub();
            if(grantClubId === "" || !this.CanViewQuotaGrantRecord(grantClubId))
            {
                this.RefreshClubFinanceMenuVisibility();
                return;
            }
            // 身份不同定位参数也不同（2026-11-25 口径）：
            // 大盟主看全联盟，请求只带 union_id、不带 club_id；盟主只看自己那家，club_id + union_id 都带。
            // 服务端缺参数就只能按账号默认俱乐部猜，多俱乐部账号或刚切过俱乐部会「找不到」。
            const grantUnionId = this.ResolveClubUnionId(grantClubId);
            UIManager.getInstance().showPanel("panelQuotaGrantRecord",ShowPanelMode.Cover,
                JSON.stringify({
                    club_id:grantClubId,
                    union_id:grantUnionId,
                    is_union_owner:this.IsUnionOwnerOfClub(grantClubId)
                }));
        }
        else if(button.node.name === "金币充值")
        {
            this.OpenWallet(true);
        }
        else if(button.node.name === "奖励")
        {
            UIManager.getInstance().showPanel("panelJiangli",ShowPanelMode.Cover);
        }
        else if(button.node.name === "代理")
        {
            if(this.IsCurrentUserAgent())
            {
                UIManager.getInstance().showPanel("panelHongli",ShowPanelMode.Cover);
            }
            else
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"你不是合伙人，没有权限操作！");
            }
            
        }
        else if(button.node.name === "换一批头像")
        {
            this.RandHeadList();
        }
        else if(button.node.name === "确认随机头像")
        {
            let strName = Tool.GetChild(this.node,"修改个人信息/昵称").getComponent(cc.EditBox).string;
            if(strName == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称不能为空！");
                return; 
            }

            //名字只能是中文数字英文
            if(!strName.match(new RegExp('^[A-Za-z0-9\u3400-\u4DBF\u4E00-\u9FFF]+$')))
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称只能使用中文、英文字母或数字！");
                return; 
            }

            this.node.getChildByName("确定随机头像提示面板").active = false;
            this.node.getChildByName("修改个人信息").active = false;
            this.node.getChildByName("修改个人信息2").active = false;

            let random = ImageManager.getInstance().RandomAvatarIndex();
            GameDataManager.getAccount().reqSetProperty("photo",random);
            GameDataManager.getAccount().reqSetProperty("name",strName);
        }
        else if(button.node.name === "修改个人信息")
        {

            let strName = Tool.GetChild(this.node,"修改个人信息/昵称").getComponent(cc.EditBox).string;
            if(strName == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称不能为空！");
                return; 
            }
            if(strName.length>10)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称太长！");
                return; 
            }


            //名字只能是中文数字英文
            if(!strName.match(new RegExp('^[A-Za-z0-9\u3400-\u4DBF\u4E00-\u9FFF]+$')))
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称只能使用中文、英文字母或数字！");
                return; 
            }



            let strParam = "{\"header\":\"查询_用户_属性\",\"prop_name\":\"sm_name\",\"prop_value\":\""+strName+"\",\"result_name\":\"sm_guuid\",\"context\":\"名字查重\"}";
            GameDataManager.getAccount().reqHallCommand(strParam,"名字查重");
            
        }
        else if(button.node.name === "修改个人信息2")
        {
            let strName = Tool.GetChild(this.node,"修改个人信息2/昵称").getComponent(cc.EditBox).string;
            if(strName == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称不能为空！");
                return; 
            }
            if(strName.length>10)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称太长！");
                return; 
            }

            //名字只能是中文数字英文
            if(!strName.match(new RegExp('^[A-Za-z0-9\u3400-\u4DBF\u4E00-\u9FFF]+$')))
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称只能使用中文、英文字母或数字！");
                return; 
            }

            let strParam = "{\"header\":\"查询_用户_属性\",\"prop_name\":\"sm_name\",\"prop_value\":\""+strName+"\",\"result_name\":\"sm_guuid\",\"context\":\"名字查重\"}";
            GameDataManager.getAccount().reqHallCommand(strParam,"名字查重");

            //this.node.getChildByName("确定修改个人信息").active = true;
        
            
        }
        else if(button.node.name === "确认修改个人信息")
        {
            this.ConfirmPaidAvatarChange();
        }
        else if(button.node.name === "创建房间")
        {
            if(Number(GameDataManager.getAccount().level)<50 && !cc.sys.isBrowser)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"只有合伙人才能创建私密房!");
                return; 
            }
            UIManager.getInstance().showPanel("panelCreateRoom",ShowPanelMode.Cover);
        }
        else if(button.node.name === "加入房间")
        {
            this.node.getChildByName("加入房间").active = true;
            Tool.GetChild(this.node,"加入房间/bk/房号").getComponent(cc.Label).string = "";
        }
        else if(button.node.name === "客服")
        {
            // 2026-10-31 用户确认：底栏「客服」就是俱乐部私聊。
            // 消息页和大厅其他分页一样插在 Main 下，首次点击才加载，之后切走再切回直接复用。
            this.OpenDirectChatPage();
        }
        else if(button.node.name === "排行榜")
        {
            //UIManager.getInstance().showPanel("panelPaihangbang",ShowPanelMode.Cover);
            Debug.Log("进入");
            if(!Tool.GetChild(this.node,"排行榜"))
            {
                Debug.Log("没有！！！！！！！！");
                WebLoadingManager.loadBlockingRes("Prefabs/排行榜","正在加载排行榜",(err,obj)=>{
                    if(err)
                    {
                        cc.error(err.message || err);
                        Debug.Log("错误！！！！！！！！！");
                        return null;
                    }
                    if(this.node == null)
                        return;
                    let node = cc.instantiate(obj);
                    node.active = true;
                    node.name = "排行榜";
                    node.parent = this.node;//this.node.getChildByName("Main");
                });
            }
            else
            {
                Debug.Log("有!!!!!!!!!!!!");
                Tool.GetChild(this.node,"排行榜").active = true
            }
        }
        else if(button.node.name === "管理")
        {
            UIManager.getInstance().showPanel("panelManager",ShowPanelMode.Cover);
        }
        else if(button.node.name === "举报反馈")
        {
            //大厅"发现"下的举报反馈入口不做独立举报流程，直接进入客服界面
            UIManager.getInstance().showPanel("panelKefu",ShowPanelMode.Cover);
        }
        else if(button.node.name === "比赛场")
        {
            //比赛场暂未开放，点击只弹提示
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"暂无比赛，敬请期待！");
        }
        else if(button.node.name === "创建俱乐部")
        {
            this.clubJoinDialogMode = "club";
            this.clubCreateDialogMode = "club";
            this.SetCreateDialogText("club");
            Tool.GetChild(this.node,"创建俱乐部弹窗/面板/名称输入").getComponent(cc.EditBox).string = "";
            this.RefreshClubCreateCostHint();
            this.node.getChildByName("创建俱乐部弹窗").active = true;
        }
        else if(button.node.name === "加入俱乐部")
        {
            this.clubJoinDialogMode = "club";
            this.SetJoinDialogText("club");
            this.clubInputId = "";
            this.RefreshClubIdDisplay();
            this.node.getChildByName("加入俱乐部弹窗").active = true;
        }
        else if(button.node.name === "加入联盟")
        {
            this.OpenJoinUnionDialog();
        }
        else if(button.node.name === "关闭俱乐部弹窗")
        {
            const popup = button.node.parent.parent;
            if(popup === this.node.getChildByName("创建俱乐部弹窗"))
            {
                this.clubCreateDialogMode = "club";
                this.SetCreateDialogText("club");
            }
            else
            {
                this.clubJoinDialogMode = "club";
                this.SetJoinDialogText("club");
            }
            popup.active = false;
        }
        else if(button.node.parent.name === "俱乐部键盘")
        {
            if(button.node.name === "重输")
                this.clubInputId = "";
            else if(button.node.name === "删除")
                this.clubInputId = this.clubInputId.slice(0,-1);
            else if(/^\d$/.test(button.node.name) && this.clubInputId.length < 6)
                this.clubInputId += button.node.name;
            this.RefreshClubIdDisplay();
        }
        else if(button.node.name === "确认创建俱乐部")
        {
            this.clubCreateDialogMode === "union" ? this.CreateUnion() : this.CreateClub();
        }
        else if(button.node.name === "申请加入俱乐部")
        {
            this.clubJoinDialogMode === "union" ? this.JoinUnion() : this.JoinClub();
        }






        else if(button.node.parent.name === "键盘")
        {
            if(this.txtInputRoomid === undefined || this.txtInputRoomid === null)
            {
                this.txtInputRoomid = Tool.GetChild(this.node,"加入房间/bk/房号").getComponent(cc.Label);
            }
            if(button.node.name === "重置")
            {
                this.txtInputRoomid.string = "";
            }
            else if(button.node.name === "删除")
            {
                if(this.txtInputRoomid.string.length>0)
                {
                    this.txtInputRoomid.string = this.txtInputRoomid.string.substr(0,this.txtInputRoomid.string.length-1);
                }
            }
            else
            {
                if(this.txtInputRoomid.string.length>=6)
                {
                    return;
                }
                this.txtInputRoomid.string += button.node.name;
                if(this.txtInputRoomid.string.length >=6)
                {
                    this.node.getChildByName("加入房间").active = false;
                    if(!GpsManager.getInstance().IsGpsOpen()&&ConfigManager.getInstance().enalbe_gps=="True")
                    {
                        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"未打开GPS不能进入房间！")
                        return;
                    }

                    UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);
                    const account = GameDataManager.getAccount();
                    const clubId = this.ResolveRoomClub();
                    account.reqEnterRoom(RoomType.Custom,Number(this.txtInputRoomid.string),
                        withRoomClubId("{{\"special_rule\": \"观战\"}}",clubId));
        
                    MobileManager.getInstance().OnTalkingEvent("加入房间","加入房间");
                }
            }
        }
        else if(button.node.parent.name === "content1")
        {
            let headList = null;
            if(Tool.GetChild(this.node,"修改个人信息").active)
            {
                headList = Tool.GetChild(this.node,"修改个人信息/头像列表/view/content1");
            }
            else
            {
                headList = Tool.GetChild(this.node,"修改个人信息2/头像列表/view/content1");
            }
            for(let item of headList.children)
            {
                if(button.node.name === item.name)
                {
                    item.getComponent(cc.Sprite).enabled = true;
                    let avatarIndex = ImageManager.getInstance().NormalizeAvatarIndex(item.name);
                    Tool.GetChild(headList.parent.parent.parent,"头像/name").getComponent(cc.Label).string = avatarIndex;
                    let img = Tool.GetChild(headList.parent.parent.parent,"头像/mask/img").getComponent(cc.Sprite);
                    ImageManager.getInstance().SetLocalAvatar(img, avatarIndex);
                }
                else
                {
                    item.getComponent(cc.Sprite).enabled = false;
                }
            }
        }
        else if(button.node.name === "头像" || button.node.name === "编辑资料")
        {
            // 俱乐部弹窗打开时，头像点击一律交给 ClubManagementView 处理。
            // 不能只查祖先节点名：成员列表第一行头像与大厅「我的」页自己头像位置重叠，
            // 点击可能落到大厅那张头像上，此时祖先里并没有俱乐部弹窗。
            for(const name of ["俱乐部成员弹窗","俱乐部申请弹窗","俱乐部玩家设置弹窗"])
            {
                const popup = this.node.getChildByName(name);
                if(popup && popup.active)
                    return;
            }
            let ancestor:cc.Node = button.node;
            while(ancestor != null)
            {
                if(ancestor.name === "俱乐部成员弹窗" || ancestor.name === "俱乐部玩家设置弹窗")
                    return;
                ancestor = ancestor.parent;
            }
            let editNode = this.node.getChildByName("修改个人信息2");
            editNode.active = true;
            Tool.GetChild(editNode,"昵称").getComponent(cc.EditBox).string = GameDataManager.getAccount().name;
            this.EnsureLocalAvatarSelector(editNode);
            this.RefreshEditAvatarBatch(editNode);
            this.PreviewEditAvatar(this.EnsureAccountAvatar());
        }
        else if(button.node.name.indexOf("公告")>=0)
        {
            this.node.getChildByName(button.node.name).active = true;
            if(button.node.name == "公告6")
            {
                ConfigManager.getInstance().GetOneHashKey("系统公告","公告6");
            }
            if(button.node.name == "公告7")
            {
                ConfigManager.getInstance().GetOneHashKey("惩罚公告","公告7");
            }
            if(button.node.name == "公告8")
            {
                ConfigManager.getInstance().GetOneHashKey("充值提现公告","公告8");
            }
            // else if(button.node.name == "公告6")
            // {
                
            //     let strParam = "{\"header\":\"设置_哈希2_信息\",\"key\":\"处罚记录\",\"content\":\""+Tool.Base64Encode("---")+"\",\"context\":\"设置_处罚记录\"}";
            //     GameDataManager.getAccount().reqAccountCommand(strParam, "P@设置_处罚记录"); 
            // }
        }
        else if(button.node.name == "选择头像")
        {
            // 头像已全部列在当前页面，此节点仅作为列表标题保留。
            return;
        }
        else if(button.node.name == "上一页")
        {
            if(this.scrollCFNotify.nCurPage <= 1)
                return;
            this.GetCFNotifyInfo(this.scrollCFNotify.nCurPage-1);
        }
        else if(button.node.name == "下一页")
        {
            if(this.scrollCFNotify.nCurPage+1>this.scrollCFNotify.nTotlePage)
                return;
            this.GetCFNotifyInfo(this.scrollCFNotify.nCurPage+1);
        }
        else if(button.node.name == "尾页")
        {
            if(this.scrollCFNotify.nTotlePage == 0)
                return;
            this.GetCFNotifyInfo(this.scrollCFNotify.nTotlePage);
        }
        else if(button.node.name == "首页")
        {
            this.GetCFNotifyInfo();
        }

        else if(button.node.name === "测试绑定")
        {
            let strID = button.node.parent.getChildByName("id").getComponent(cc.EditBox).string;

            let strLogin = cc.sys.localStorage.getItem("unionid");

            let strParam = "{\"header\":\"设置_玩家上级_信息\",\"upper_guuid\":\"" + strID + "\",\"player_wxid\":\"" + strLogin + "\",\"player_wxname\":\"" + GameDataManager.getAccount().name + "\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@设置_玩家上级_信息");
        }
        else if(button.node.name === "重新加载")
        {
            let strParam = "{\"header\":\"加载_玩家上级_信息\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@加载_玩家上级_信息");
        }
        else if(button.node.parent.name === "转盘1" || button.node.parent.name === "转盘2")
        {
            this.MoveItemPos(button.node)
        }
        else if(button.node.name === "兑换金币券")
        {
            if(Number(GameDataManager.getAccount().paper)<100)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"金币券不足一百张，不能兑换!")
                return;
            }
            let strParam = "{\"header\":\"提取_玩家_代金券\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@提取_玩家_代金券");
        }
        else if(button.node.name === "清除用户" || button.node.name === "清除密码")
        {
            button.node.parent.getComponent(cc.EditBox).string = ""
        }
        else if(button.node.name === '左箭头')
        {
            //拿到当前在哪
            let root = Tool.GetChild(this.node,"Main/我的/操作台/功能");
            let index = 0;
            for(let item of root.children)
            {
                if(item.active)
                {
                    index = item.getSiblingIndex();
                    break;
                }
            }
            index--;
            if(index<0)
            {
                index = root.children.length-1;
            }
            for(let i=0;i<root.children.length;i++)
            {
                if(i == index)
                {
                    root.children[i].active = true;
                }
                else
                {
                    root.children[i].active = false;
                }
            }
        }
        else if(button.node.name === '右箭头')
        {
           //拿到当前在哪
           let root = Tool.GetChild(this.node,"Main/我的/操作台/功能");
           let index = 0;
           for(let item of root.children)
           {
               if(item.active)
               {
                   index = item.getSiblingIndex();
                   break;
               }
           }
           index++;
           if(index>=root.children.length)
           {
               index = 0;
           }
           for(let i=0;i<root.children.length;i++)
           {
               if(i == index)
               {
                   root.children[i].active = true;
               }
               else
               {
                   root.children[i].active = false;
               }
           }
        }
        else if(button.node.name == "修改预留信息")
        {
            UIManager.getInstance().showPanel("修改预留信息",ShowPanelMode.Cover);
        }
        else if(button.node.name == "上一个")
        {
            this.nCurPosS++
            if(this.nCurPosS>=this.arrayDHS.length) //越界了，需要复位
            {
                this.nCurPosS = 0;
            }
            button.interactable = false;
            let anPos = this.nCurPosS-1
            if(anPos<0)
            {
                anPos = this.arrayDHS.length-1
            }
            Debug.Log("s位置:"+this.nCurPosS+" "+this.arrayDHS[anPos])
            this.animateSet.playAnimation(this.arrayDHS[anPos],1)
            this.animateSet.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
                button.interactable = true;
            },this);
            //修复对象位置
            for(let i = 0;i<this.arrayDHN.length;i++)
            {
                let strNextName = this.arrayDHS[this.nCurPosS]
                if(this.arrayDHN[i].indexOf(strNextName)>=0)
                {
                    //找到
                    this.nCurPosN = i;
                    Debug.Log("n位置:"+this.nCurPosN+" "+this.arrayDHN[this.nCurPosN])
                }
            }
        }
        else if(button.node.name == "下一个")
        {
            this.nCurPosN++
            if(this.nCurPosN>=this.arrayDHN.length) //越界了，需要复位
            {
                this.nCurPosN = 0;
            }
            button.interactable = false;
            let anPos = this.nCurPosN-1
            if(anPos<0)
            {
                anPos = this.arrayDHN.length-1
            }
            Debug.Log("n位置:"+this.nCurPosN+" "+this.arrayDHN[anPos])
            this.animateSet.playAnimation(this.arrayDHN[anPos],1)
            this.animateSet.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
                button.interactable = true;
            },this);
            
            //修复对象位置
            for(let i = 0;i<this.arrayDHS.length;i++)
            {
                let strNextName = this.arrayDHN[this.nCurPosN]
                strNextName = strNextName.replace("_1","")
                if(this.arrayDHS[i].indexOf(strNextName)>=0)
                {
                    //找到
                    this.nCurPosS = i;
                    Debug.Log("s位置:"+this.nCurPosS+" "+this.arrayDHS[this.nCurPosS])
                }
            }
        }
        else if(button.node.name == "动画选择")
        {
            let btn = Tool.GetChild(this.node,"Main/我的/操作动画/按钮/"+this.arrayBTNName[this.nCurPosS]).getComponent(cc.Button);

            this.onButtonClick(btn);
        }
        else if(button.node.name == "世界杯")
        {
            ConfigManager.getInstance().GetOneHashKey("世界杯2","世界杯2");
        }
        else if(button.node.name == "个人数据")
        {
            UIManager.getInstance().showPanel("panelVipInfo",ShowPanelMode.Cover);
        }
        else if(button.node.name == "修改登陆密码")
        {
            this.node.getChildByName("修改登陆密码").active = true;
        }
        else if(button.node.name == "确定修改登陆密码")
        {
            let strOldPwd = Tool.GetChild(this.node,"修改登陆密码/列表/原有密码/txt").getComponent(cc.EditBox).string
            let strNewPwd1 = Tool.GetChild(this.node,"修改登陆密码/列表/新密码1/txt").getComponent(cc.EditBox).string
            let strNewPwd2 = Tool.GetChild(this.node,"修改登陆密码/列表/新密码2/txt").getComponent(cc.EditBox).string
            if(strOldPwd == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入旧密码");
                return
            }
            if(strNewPwd1 == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入新密码");
                return
            }
            if(strNewPwd2 == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请再次输入新密码");
                return
            }
            if(strNewPwd1 != strNewPwd2)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"两次密码输入不一致");
                return
            }

            //开始修改
            let strParam = "{\"header\":\"修改_玩家_登录密码\",\"old_pwd\":\""+strOldPwd+"\",\"new_pwd\":\"" + strNewPwd1 + "\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@修改_玩家_登录密码");
        }
        else if(button.node.name == "修改交易密码")
        {
            if(this.bNeedInitJYPwd)
            {
                this.OpenInitTransactionPassword();
            }
            else
            {
                this.node.getChildByName("修改交易密码").active = true;
            }
            
        }
        else if(button.node.name == "确定修改交易密码")
        {
            if(this.payPasswordSubmitting)
                return
            let strLoginPwd = Tool.GetChild(this.node,"修改交易密码/列表/原有密码/txt").getComponent(cc.EditBox).string
            let strNewPwd1 = Tool.GetChild(this.node,"修改交易密码/列表/新密码1/txt").getComponent(cc.EditBox).string
            let strNewPwd2 = Tool.GetChild(this.node,"修改交易密码/列表/新密码2/txt").getComponent(cc.EditBox).string
            if(strLoginPwd == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入登录密码");
                return
            }
            if(strNewPwd1 == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入新密码");
                return
            }
            if(strNewPwd2 == "")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请再次输入新密码");
                return
            }
            if(strNewPwd1 != strNewPwd2)
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"两次密码输入不一致");
                return
            }

            // 改交易密码用登录密码核验：登录密码校验和交易密码落库都在后台完成。
            this.SubmitPayPasswordChange(strLoginPwd, strNewPwd1);
        }
        else if(button.node.name == "惩罚列表")
        {
            Tool.GetChild(this.node,"惩罚列表").active = true
            this.GetCFNotifyInfo()
        }

    }

    private nCurPosS = 0; //当前动画位置
    private nCurPosN = 0; //当前动画位置
    private arrayDHS:string[] = ["Animation_MoneyFlow","Animation_Set","Animation_Agent","Animation_Record","Animation_Give"] //所有动画 顺时针
    private arrayDHN:string[] = ["Animation_MoneyFlow_1","Animation_Give_1","Animation_Record_1","Animation_Agent_1","Animation_Set_1"] //所有动画 逆时针
    private arrayBTNName:string[] = ["资金明细","设置","代理","战绩","赠送"]
    private strLastMMSMask:string = "";

    // 修改交易密码：后台用登录密码核验身份，再调游戏服写入新交易密码。
    // HTTP 明文接口已关闭，统一走 /api/game/pwd-ws 的加密安全通道。
    private SubmitPayPasswordChange(strLoginPwd:string, strNewPwd:string)
    {
        const account = GameDataManager.getAccount();
        if(account == null || account.guuid == null || account.guuid.toString() == "")
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"登录状态异常，请重新登录");
            return;
        }
        const loginName = GameDataManager.getInstance().strLastUserName ||
            String(cc.sys.localStorage.getItem("unionid") || "");
        if(loginName === "")
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"登录状态异常，请重新登录");
            return;
        }
        this.payPasswordSubmitting = true;
        PasswordSecureClient.changePayPassword({
            account: loginName,
            playerId: account.guuid.toString(),
            loginPassword: strLoginPwd,
            newPayPassword: strNewPwd
        }, (result) => {
            this.payPasswordSubmitting = false;
            if(result.ok)
            {
                this.ClearTransactionPasswordInputs();
                let panel = this.node.getChildByName("修改交易密码");
                if(panel != null)
                    panel.active = false;
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"交易密码修改成功！");
                return;
            }
            let message = result.error != null && result.error.message != null && result.error.message !== ""
                ? result.error.message : "修改失败，请稍后再试";
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
        });
    }

    private ClearTransactionPasswordInputs()
    {
        let inputPaths = [
            "修改交易密码/列表/原有密码/txt",
            "修改交易密码/列表/新密码1/txt",
            "修改交易密码/列表/新密码2/txt"
        ];
        for(let path of inputPaths)
        {
            let node = Tool.GetChild(this.node,path);
            if(node == null)
                continue;
            let editBox = node.getComponent(cc.EditBox);
            if(editBox == null)
                continue;
            editBox.string = "";
            editBox.blur();
        }
    }

    onToggleClick(toggle:cc.Toggle)
    {
        if(this.updatingMainTabSelection)
            return;
        // 用户自己点过任意分页/开关后，不再按俱乐部关系自动改分页。
        this.lobbyEntryResolved = true;
        if(toggle.node.name === "发现")
        {
            this.switchTabSel(toggle.node.name);
            this.getAllRooms();
        }
        else if(toggle.node.name === "推广")
        {
            // 推广是独立全屏分享页，不占用 Main 分页；关闭后回到进入前的分页。
            this.promotionTabReturn = this.currentMainTab;
            if(!this.OpenPromotionPanel())
                this.switchTabSel(this.promotionTabReturn || "发现");
        }
        else if(toggle.node.name === "兑换")
        {
            this.switchTabSel(toggle.node.name);
        }
        else if(toggle.node.name === "约局")
        {
            this.switchTabSel(toggle.node.name);
        }
        else if(toggle.node.name === "排行榜")
        {
            Debug.Log("进入");
            this.switchTabSel(toggle.node.name);

            if(!Tool.GetChild(this.node,"排行榜"))
            {
                Debug.Log("没有！！！！！！！！");
                WebLoadingManager.loadBlockingRes("Prefabs/排行榜","正在加载排行榜",(err,obj)=>{
                    if(err)
                    {
                        cc.error(err.message || err);
                        Debug.Log("错误！！！！！！！！！");
                        return null;
                    }
                    if(this.node == null)
                        return;
                    let node = cc.instantiate(obj);
                    node.active = true;
                    node.name = "排行榜";
                    node.parent =this.node.getChildByName("Main");
                });
            }
            else
            {
                Debug.Log("有!!!!!!!!!!!!");
            }
        }
        else if(toggle.node.name === "钱包")
        {
            this.OpenWallet(false);
        }
        else if(toggle.node.name === "俱乐部")
        {
            this.switchTabSel("俱乐部");
            this.RefreshClubList();
        }
        else if(toggle.node.name === "我的")
        {

            //更新vip信息
            let strParam = "{\"header\":\"玩家_查询_VIP\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@玩家_查询_VIP");

            strParam = "{\"header\":\"校验_玩家_交易密码\",\"old_pwd\":\"\"}";
            GameDataManager.getAccount().reqHallCommand(strParam, "P@校验_玩家_交易密码");


            // let strParam:string = GameDataManager.getAccount().remark;
            // if (strParam == "")
            //     strParam = "0,0,0,0,0,0,0";
            // let arrayParam = strParam.split(',');

            // let nWin = Number(arrayParam[0]);
            // let nLose = Number(arrayParam[1]);
            // let nHe = Number(arrayParam[2]);
            // let nRu = Number(arrayParam[6]); //入池次数

            // let nTotle = nWin + nLose + nHe;
            // let nFanPer = nTotle > 0 ? Number(arrayParam[3]) * 100 / nTotle : 0;
            // let nWinPer = nTotle > 0 ? nWin * 100 / nTotle : 0;

            // let nFanWin = Number(arrayParam[3])>0?Number(arrayParam[5])*100/Number(arrayParam[3]):0;

            // let nRuChi = nTotle > 0 ? nRu * 100 / nTotle : 0;



                    
            // Tool.GetChild(this.node,"Main/我的/数据/总手数").getComponent(cc.Label).string = (Number(arrayParam[0])+ Number(arrayParam[1])+ Number(arrayParam[2])).toString();
            // Tool.GetChild(this.node,"Main/我的/数据/总胜率").getComponent(cc.Label).string =  nWinPer.toFixed(0).toString()+"%";
            // Tool.GetChild(this.node,"Main/我的/数据/获胜手数").getComponent(cc.Label).string = nWin.toString();
            // Tool.GetChild(this.node,"Main/我的/数据/平局手数").getComponent(cc.Label).string = nHe.toString();
            // Tool.GetChild(this.node,"Main/我的/数据/失败手数").getComponent(cc.Label).string = nLose.toString();
            



            this.switchTabSel(toggle.node.name);
        }
        else if(toggle.node.name === "全" || toggle.node.name === "小" || toggle.node.name === "中" || toggle.node.name === "大")
        {
            if(toggle.node.parent.name === "过滤" && toggle.isChecked)
            {
                this.getAllRooms(0,true);
            }
        }
        else if(toggle.node.name === "有空位")
        {
            // 空位是独立复选条件，勾选和取消都要重新请求第一页。
            this.getAllRooms(0,true);
        }
        else if(toggle.node.parent.name === "过滤" && toggle.isChecked)
        {
            this.getAllRooms(0,true);
        }
        else if(toggle.node.name === "聊天语音")
        {
            cc.sys.localStorage.setItem("AudioGCloud",toggle.isChecked?1:0);
        }
        else if(toggle.node.name === "游戏音效")
        {
            cc.sys.localStorage.setItem("AudioEff",toggle.isChecked?100:0);
        }
        else if(toggle.node.name === "防盗号开关")
        {
            this.OnAntiTheftToggleChanged(toggle);
        }
        else if(toggle.node.name === "特殊开关")
        {
            cc.sys.localStorage.setItem("特殊开关",toggle.isChecked?1:0);
            // if(toggle.isChecked)
            // {
            //     if(GameDataManager.getAccount().role == "董事长" || GameDataManager.getAccount().role == "总裁" || GameDataManager.getAccount().level == "99")
            //     {
            //         Tool.GetChild(this.node ,"Main/我的/操作/奖励").active = true;
            //     }
            // }
            // else
            // {
            //     Tool.GetChild(this.node ,"Main/我的/操作/奖励").active = false;
            // }
        }
    }

    private IsAntiTheftEnabled():boolean
    {
        let account = GameDataManager.getAccount();
        return account != null && Number(account.anti_theft_on || 0) === 1;
    }

    private RefreshAntiTheftSetting(message:string = "",isError:boolean = false)
    {
        if(this.antiTheftToggle == null || this.antiTheftStatus == null)
            return;
        let enabled = this.IsAntiTheftEnabled();
        this.antiTheftSyncing = true;
        this.antiTheftToggle.isChecked = enabled;
        this.antiTheftToggle.interactable = !this.antiTheftBusy;
        this.antiTheftSyncing = false;
        this.antiTheftStatus.string = message != "" ? message : (enabled ? "已开启：仅当前绑定设备可登录" : "未开启：可在其他设备使用账号密码登录");
        this.antiTheftStatus.node.color = isError ? new cc.Color(226,181,118,255) : (enabled ? new cc.Color(226,181,118,255) : new cc.Color(158,155,152,255));
    }

    private OnAntiTheftToggleChanged(toggle:cc.Toggle)
    {
        if(this.antiTheftSyncing)
            return;
        let current = this.IsAntiTheftEnabled();
        let desired = toggle.isChecked;
        this.antiTheftSyncing = true;
        toggle.isChecked = current;
        this.antiTheftSyncing = false;
        if(this.antiTheftBusy || desired === current)
            return;

        DeviceIdentityManager.getInstance().prepare().then((identity)=>{
            if(!identity.available || (desired && !identity.persistent))
            {
                let message = identity.message || "当前设备无法稳定保存设备标识，不能开启防盗号";
                this.RefreshAntiTheftSetting(message,true);
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
                return;
            }
            let message = desired ?
                (isBrowserRuntime() ? "开启后账号将绑定当前浏览器。清除网站数据、更换浏览器或更换访问地址后将无法直接登录，需要联系客服解绑。确认开启吗？" : "开启后只有当前设备可以登录。设备丢失或更换手机前，请先关闭防盗号；否则需要联系客服解绑。确认开启吗？") :
                "关闭后，其他设备可直接使用账号密码登录。确认关闭防盗号吗？";
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message,[(confirmed:boolean)=>{
                if(confirmed)
                    this.SendAntiTheftSetting(desired,identity.deviceId,identity.platform,identity.version);
                else
                    this.RefreshAntiTheftSetting("已取消修改",false);
            }]);
        });
    }

    private ScheduleAntiTheftAutoBind(delay:number)
    {
        if(this.antiTheftAutoBindTried || this.antiTheftBusy)
            return;
        this.unschedule(this.antiTheftAutoBindPollHandler);
        this.scheduleOnce(this.antiTheftAutoBindPollHandler,delay);
    }

    private RetryAntiTheftAutoBind()
    {
        // 账号实体、设备标识或面板初始化存在异步时序，最多重试约 15 秒；
        // 超过上限就放弃本次登录，等下次登录再试，不打扰玩家。
        if(this.antiTheftAutoBindAttempts >= 30)
            return;
        this.antiTheftAutoBindAttempts++;
        this.ScheduleAntiTheftAutoBind(0.5);
    }

    public OnMainLoginSuccessfully()
    {
        // panelMain 复用/非首次登录时重置本次登录的自动绑定状态。
        this.unschedule(this.antiTheftTimeoutHandler);
        this.unschedule(this.antiTheftAutoBindPollHandler);
        this.antiTheftAutoBindTried = false;
        this.antiTheftAutoBindAttempts = 0;
        GameDataManager.getInstance().antiTheftAutoBindDoneThisLogin = false;
        this.antiTheftBusy = false;
        this.antiTheftRequestId = "";
        this.antiTheftAutoBinding = false;
        this.ScheduleAntiTheftAutoBind(1.5);
    }

    /**
     * 登录后自动把当前设备绑成该账号的防盗号设备（玩家不需要任何操作）。
     *
     * 规则：
     * - 已绑定（anti_theft_on=1）直接跳过，不会覆盖原绑定；
     * - 一次登录只尝试一次，失败不弹窗、不打断玩家，下次登录会重新尝试；
     * - 账号/设备标识晚就绪时短暂重试；浏览器调试只要求设备标识可用（可用 localStorage/IndexedDB 任一持久化）。
     * 换设备要换绑时，先在旧设备的「设置 → 防盗号」里关闭，再在新设备登录即自动绑定。
     */
    private TryAutoBindAntiTheft()
    {
        if(this.antiTheftAutoBindTried || this.antiTheftBusy)
            return;
        if(GameDataManager.getInstance().antiTheftAutoBindDoneThisLogin)
        {
            this.antiTheftAutoBindTried = true;
            return;
        }
        const account:any = GameDataManager.getAccount();
        if(account == null)
        {
            this.RetryAntiTheftAutoBind();
            return;
        }
        DeviceIdentityManager.getInstance().prepare().then((identity)=>{
            if(!cc.isValid(this.node) || this.antiTheftBusy)
                return;
            // Android/iOS 必须拿到稳定原生设备 ID；网页调试用浏览器随机持久化设备 ID，两个存储任一个可用即可。
            if(!identity.available || (identity.platform !== "web" && !identity.persistent))
            {
                Debug.Log("[防盗号] 自动绑定等待设备标识就绪: platform=" + identity.platform +
                    " available=" + identity.available + " persistent=" + identity.persistent);
                this.RetryAntiTheftAutoBind();
                return;
            }
            const current:any = GameDataManager.getAccount();
            if(current == null || typeof current.reqAccountCommand !== "function")
            {
                this.RetryAntiTheftAutoBind();
                return;
            }
            this.antiTheftAutoBindTried = true;
            this.antiTheftAutoBinding = true;
            GameDataManager.getInstance().antiTheftAutoBindDoneThisLogin = true;
            Debug.Log("[防盗号] 登录后自动绑定当前设备: platform=" + identity.platform +
                " clientAntiTheftOn=" + String(current.anti_theft_on));
            try
            {
                // 每次登录只发送一次（由 antiTheftAutoBindDoneThisLogin 跨面板实例保证）：
                // 已绑定同设备 KBE 幂等成功、不同设备拒绝，不会覆盖已有绑定；进出大厅/牌桌不重复发送。
                this.SendAntiTheftSetting(true,identity.deviceId,identity.platform,identity.version);
            }
            catch(error)
            {
                this.antiTheftAutoBindTried = false;
                this.antiTheftAutoBinding = false;
                GameDataManager.getInstance().antiTheftAutoBindDoneThisLogin = false;
                this.RetryAntiTheftAutoBind();
            }
        }).catch(()=>{
            this.antiTheftAutoBindTried = false;
            this.antiTheftAutoBinding = false;
            GameDataManager.getInstance().antiTheftAutoBindDoneThisLogin = false;
            // 自动绑定失败不做任何提示，设置页保持「未开启」，下次登录再试。
            this.RetryAntiTheftAutoBind();
        });
    }

    private SendAntiTheftSetting(enabled:boolean,deviceId:string,platform:string,version:number)
    {
        if(this.antiTheftBusy)
            return;
        this.antiTheftBusy = true;
        this.antiTheftDesired = enabled;
        this.antiTheftRequestId = DeviceIdentityManager.getInstance().createRequestId();
        this.RefreshAntiTheftSetting(enabled ? "正在绑定当前设备…" : "正在关闭防盗号…",false);
        let param = JSON.stringify({
            header:"设置_防盗号_开关",
            anti_theft_on:enabled ? 1 : 0,
            device_id:deviceId,
            device_platform:platform,
            device_version:version,
            request_id:this.antiTheftRequestId
        });
        GameDataManager.getAccount().reqAccountCommand(param,"P@设置_防盗号_开关");
        this.unschedule(this.antiTheftTimeoutHandler);
        this.scheduleOnce(this.antiTheftTimeoutHandler,12);
    }

    public onAccountCommand(nCode:number,param:string)
    {
        if(this.antiTheftRequestId == "" || param == null || param.indexOf("设置_防盗号_开关") < 0)
            return;
        let payload:any = null;
        try { payload = JSON.parse(param); } catch(error) {}
        let result = payload != null && payload.result != null ? payload.result : payload;
        if(result != null && result.request_id != null && result.request_id !== this.antiTheftRequestId)
            return;
        let success = nCode === 0x200 && (result == null || result.success !== false);
        if(!success)
        {
            let message = result != null && result.message ? result.message : "防盗号设置失败，请稍后重试";
            // 自动绑定失败只回写状态，不弹窗打断玩家。
            let silent = this.antiTheftAutoBinding;
            this.FinishAntiTheftSetting(message,true);
            if(!silent)
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
            return;
        }
        if(this.IsAntiTheftEnabled() === this.antiTheftDesired)
        {
            this.FinishAntiTheftSetting(result != null && result.message ? result.message : (this.antiTheftDesired ? "防盗号已开启" : "防盗号已关闭"),false);
            return;
        }
        this.RefreshAntiTheftSetting("服务器已受理，正在同步最终状态…",false);
    }

    public set_anti_theft_on(value:any = null)
    {
        if(this.antiTheftBusy && this.IsAntiTheftEnabled() === this.antiTheftDesired)
        {
            this.FinishAntiTheftSetting(this.antiTheftDesired ? "防盗号已开启" : "防盗号已关闭",false);
            return;
        }
        this.RefreshAntiTheftSetting();
    }

    private FinishAntiTheftSetting(message:string,isError:boolean)
    {
        this.unschedule(this.antiTheftTimeoutHandler);
        this.antiTheftBusy = false;
        this.antiTheftRequestId = "";
        this.antiTheftAutoBinding = false;
        this.RefreshAntiTheftSetting(message,isError);
    }

    private OpenWallet(returnToCashWater:boolean):void
    {
        if(this.walletOpening)
            return;
        this.walletOpening = true;
        this.walletReturnToCashWater = returnToCashWater;
        const request = ++this.walletOpenRequest;
        this.node.getChildByName("资金明细").active = false;
        this.switchTabSel("钱包");
        const main = this.node.getChildByName("Main");
        if(main.getChildByName("钱包") != null)
        {
            this.walletOpening = false;
            return;
        }
        WebLoadingManager.loadBlockingRes("Prefabs/钱包","正在加载钱包",(err,obj)=>{
            if(!cc.isValid(this.node) || request !== this.walletOpenRequest)
                return;
            this.walletOpening = false;
            if(err)
            {
                cc.error(err.message || err);
                this.CloseWallet();
                return;
            }
            const node = cc.instantiate(obj);
            node.active = false;
            node.name = "钱包";
            node.parent = main;
            node.active = true;
        });
    }

    public CloseWallet():void
    {
        const returnToCashWater = this.walletReturnToCashWater;
        // switchTabSel also invalidates a pending load and consumes its origin.
        this.switchTabSel(returnToCashWater ? "我的" : "发现");
        if(returnToCashWater)
        {
            this.node.getChildByName("资金明细").active = true;
            this.set_gold(0);
            // Retain the existing records, page and scroll offset on return.
        }
        else
            this.getAllRooms();
    }


    /** 消息页（俱乐部私聊）作为 Main 的一个分页，首次点击客服时实例化并缓存。 */
    private directChatPage:cc.Node = null;
    private directChatLoading:boolean = false;

    private OpenDirectChatPage():void
    {
        let main = this.node.getChildByName("Main");
        if(main == null)
            return;
        let page = main.getChildByName("消息");
        if(page == null && this.directChatPage != null && cc.isValid(this.directChatPage))
            page = this.directChatPage;
        if(page != null)
        {
            this.switchTabSel("消息");
            this.RefreshDirectChatPage(page);
            return;
        }
        if(this.directChatLoading)
            return;
        this.directChatLoading = true;
        cc.loader.loadRes("UI/panelMessage",(err:any,prefab:any)=>{
            this.directChatLoading = false;
            if(err != null || prefab == null || !cc.isValid(this.node))
            {
                cc.error(err && err.message ? err.message : err);
                return;
            }
            let existing = this.node.getChildByName("Main").getChildByName("消息");
            if(existing != null)
            {
                this.switchTabSel("消息");
                this.RefreshDirectChatPage(existing);
                return;
            }
            let node = cc.instantiate(prefab);
            node.name = "消息";
            node.parent = this.node.getChildByName("Main");
            node.active = true;
            this.directChatPage = node;
            this.switchTabSel("消息");
            this.RefreshDirectChatPage(node);
        });
    }

    /** 点击底栏「消息」时与下拉刷新同一入口；已在消息页也重新拉第一页。 */
    private RefreshDirectChatPage(page:cc.Node):void
    {
        if(page == null || !cc.isValid(page))
            return;
        let view:any = page.getComponent("panelMessage");
        if(view != null && typeof view.RefreshFromTop === "function")
            view.RefreshFromTop();
    }

    switchTabSel(strName:string)
    {
        // 大厅切页顺带把 iOS 的音频会话还给游戏：录音/播报语音、切后台都可能
        // 让 OpenAL 的 context 断开，回不到前台就整局没音效。原生侧有节流。
        MobileManager.RestoreIOSAudio();
        if(strName === "我的" && this.clubManagement)
        {
            this.clubManagement.Refresh();
            // 切回「我的」先按当前俱乐部重算一次入口，身份/联盟状态随后由回包纠正。
            this.RefreshClubFinanceMenuVisibility();
            const id = this.ResolveRoomClub();
            const account = GameDataManager.getAccount();
            if(id && account)
            {
                // 卡片的「额度」取自 查询_俱乐部_信息 的 union_quota，原来只在没缓存时查一次，
                // 服务端不推送就永远停在首次的旧数；这里每次进「我的」都强制重拉。
                this.clubInfoAsked[id] = 0;
                account.reqHallCommand(JSON.stringify({header:"查询_俱乐部_信息",club_id:id}),"p@club:info:" + id);
                const cachedAgent = this.clubAgentInfo[id];
                const cachedCode = cachedAgent && cachedAgent.invite_code != null ?
                    String(cachedAgent.invite_code).trim() : "";
                // 代理信息在但邀请码为空时也要补查，卡片上的「邀请码:」不能空着。
                if(!cachedAgent || !cachedCode)
                    this.RequestCurrentClubAgent(id,true);
                // 联盟审批不会推送，进「我的」时补查一次，入盟后创建/加入入口自动收起。
                // force = true：每次点底栏「我的」都重新取一次额度，服务端不推送时卡片也不会停在旧值。
                this.RequestClubUnionStatus(id,true);
                this.RequestClubUnionName(id,true);
                // 群主钻石池只在群主卡片显示；同样每次点「我的」都强制重取，
                // 避免靠 15 秒节流 + 服务端推送，池子变了卡片还是旧数字。
                this.RequestClubStonePool(id,true);
            }
        }
        if(strName !== "钱包")
        {
            ++this.walletOpenRequest;
            this.walletOpening = false;
            this.walletReturnToCashWater = false;
        }
        let arrayTemp = this.node.getChildByName("Main").children;
        let switchedToPage = false;
        arrayTemp.forEach((item,idx,array)=>{
            if(item.name == strName)
            {
                item.active = true;
                switchedToPage = true;
            }
            else
            {
                item.active = false;
            }
        });
        if(switchedToPage)
            this.currentMainTab = strName;
        // 只在「我的」页停留时轮询钻石池；切页/离开立即停。
        this.unschedule(this.clubStonePoolPoll);
        if(strName === "我的" && this.IsClubOwner(this.ResolveRoomClub()))
            this.schedule(this.clubStonePoolPoll,30);
        if(strName === "发现")
        {
            this.RefreshDiscoveryClubFunds(true);
            // 排行榜入口按当前俱乐部/联盟放行，进发现页时再核一次（切俱乐部也会强制刷新）。
            this.RefreshLeaderboardEntry();
        }

        //复位Toggle
        let arrayToggle = this.node.getChildByName("Down").getComponentsInChildren(cc.Toggle);
        this.updatingMainTabSelection = true;
        try
        {
            arrayToggle.forEach((item,idx,array)=>{
                if(item.node.name === strName)
                {
                    if(!item.isChecked)
                        item.isChecked = true;
                }
                else if(item.isChecked)
                {
                    item.isChecked = false;
                }
            });
        }
        finally { this.updatingMainTabSelection = false; }

        // 钱包确认稿是独立全屏页，顶部已有返回按钮；打开钱包时隐藏
        // 大厅底栏，避免长屏下遮挡充值、提现与记录的底部操作区。
        this.node.getChildByName("Down").active = strName !== "钱包";
        if(strName === "我的")
            this.SyncMyPageScroll();
    }

    /**
     * 「我的」页下半部分（常用功能标题 + 按钮区）装在 Prefab 的「滚动区」里，
     * 内容高度由当前可见入口数决定（ClubManagementView.syncProfileScroll），
     * 这里负责切页时对齐 Widget 并回到顶部，短屏也能看全。
     */
    private SyncMyPageScroll():void
    {
        // 切页当帧 Widget 还没对齐，延后一帧再读真实可视高度。
        this.scheduleOnce(()=>{
            if(!cc.isValid(this.node))
                return;
            const mine = Tool.GetChild(this.node,"Main/我的");
            const scroll = Tool.GetChild(this.node,"Main/我的/滚动区");
            const view = Tool.GetChild(scroll,"view");
            if(scroll == null || view == null)
                return;
            // 从页面到 view 逐层立即对齐，避免读到 Prefab 里的设计态尺寸。
            for(const target of [mine,scroll,view])
            {
                const widget = target && target.getComponent(cc.Widget);
                if(widget)
                    widget.updateAlignment();
            }
            if(view.height <= 0)
                return;
            // 内容高度按当前可见功能入口数计算，统一由俱乐部视图负责。
            if(this.clubManagement)
                this.clubManagement.syncProfileScroll();
            const scrollView = scroll.getComponent(cc.ScrollView);
            if(scrollView)
                scrollView.scrollToTop(0);
        },0);
    }

    private ResolveRoomClub():string
    {
        const account = GameDataManager.getAccount();
        const key = account && account.guuid ? "lastRoomClub:" + account.guuid : "";
        const ids = this.GetMyClubIds();
        if(key !== this.roomClubAccountKey)
        {
            this.roomClubAccountKey = key;
            this.selectedRoomClubId = key ? cc.sys.localStorage.getItem(key) || "" : "";
        }
        if(ids.indexOf(this.selectedRoomClubId) < 0)
            this.selectedRoomClubId = ids.length > 0 ? ids[0] : "";
        if(key && this.selectedRoomClubId)
            cc.sys.localStorage.setItem(key,this.selectedRoomClubId);
        return this.selectedRoomClubId;
    }

    /**
     * 创建 / 申请加入俱乐部后开始等「新俱乐部」出现：记下当前俱乐部 ID 快照。
     * 等 set_club_make / set_club_join 推送回来再由 ApplyPendingDefaultClub 切默认。
     */
    private MarkPendingDefaultClub():void
    {
        this.pendingDefaultClub = true;
        this.defaultClubBaseIds = this.GetMyClubIds();
        if(this.defaultClubTimer != null)
        {
            clearTimeout(this.defaultClubTimer);
            this.defaultClubTimer = null;
        }
        this.defaultClubTimer = setTimeout(()=>{
            this.defaultClubTimer = null;
            this.pendingDefaultClub = false;
            this.defaultClubBaseIds = [];
        },this.DEFAULT_CLUB_WAIT_MS);
    }

    private CancelPendingDefaultClub():void
    {
        this.pendingDefaultClub = false;
        this.defaultClubBaseIds = [];
        if(this.defaultClubTimer != null)
        {
            clearTimeout(this.defaultClubTimer);
            this.defaultClubTimer = null;
        }
    }

    /**
     * 俱乐部关系推送到达时调用：快照里没有、现在多出来的那家就是刚创建/刚入会的俱乐部，
     * 直接设为默认俱乐部并落本地存储，让「我的」卡片、房间列表、进房 club_id 一起跟过去。
     */
    private ApplyPendingDefaultClub():boolean
    {
        if(!this.pendingDefaultClub)
            return false;
        const ids = this.GetMyClubIds();
        const added = ids.filter(id=>this.defaultClubBaseIds.indexOf(id) < 0);
        if(added.length === 0)
            return false;
        const clubId = added[added.length - 1];
        this.CancelPendingDefaultClub();
        const account = GameDataManager.getAccount();
        this.selectedRoomClubId = clubId;
        if(account && account.guuid)
            cc.sys.localStorage.setItem("lastRoomClub:" + account.guuid,clubId);
        return true;
    }

    private ClearClubRooms()
    {
        this.arrayRoomData = [];
        this.roomListAppliedFilterKey = "";
        this.roomListPendingPushes = [];
        this.roomRemarkBase = {};
        if(this.scrollRoom2)
            this.scrollRoom2.Init([],true);
        if(this.scrollRoom)
        {
            this.scrollRoom.nCurPage = 0;
            this.scrollRoom.nCount = 0;
            this.scrollRoom.nTotlePage = 0;
        }
    }

    private GetRoomListFilter():{clubId:string,roomType:string,haveFreeSit:number,key:string}
    {
        let roomType = "";
        let haveFreeSit = 0;
        const arrayType = Tool.GetChild(this.node,"Main/发现/过滤").getComponentsInChildren(cc.Toggle);
        for(const toggle of arrayType)
        {
            if(!toggle.isChecked || !toggle.node.activeInHierarchy)
                continue;
            if(toggle.node.name === "有空位")
                haveFreeSit = 1;
            else if(roomType === "")
                roomType = toggle.node.name;
        }
        const clubId = this.ResolveRoomClub();
        return {clubId:clubId,roomType:roomType,haveFreeSit:haveFreeSit,key:clubId+"|"+roomType+"|"+haveFreeSit.toString()};
    }

    private TryLoadMoreRooms()
    {
        if(this.roomListLoading || !this.roomListHasMore || this.scrollRoom == null)
            return;

        const maxOffsetY = this.scrollRoom.getMaxScrollOffset().y;
        if(maxOffsetY <= 0)
            return;

        const offsetY = Math.max(0,this.scrollRoom.getScrollOffset().y);
        if(offsetY/maxOffsetY >= 0.75)
            this.getAllRooms(Number(this.scrollRoom.nCurPage)+1);
    }

    private FinishRoomListRequest()
    {
        this.unschedule(this.roomListRequestTimeoutHandler);
        this.roomListLoading = false;
        this.roomListRequestPage = -1;
        this.roomListRequestFilterKey = "";
    }

    private RequestLatestRoomFilterIfNeeded()
    {
        if(!this.roomListPendingRefresh)
            return;
        this.roomListPendingRefresh = false;
        this.scheduleOnce(()=>this.getAllRooms(0,true));
    }

    /** 游戏规则创建/删除后延迟刷新房间列表，避开服务端建房/关房推送。 */
    public OnRefreshClubRoomList(delay:number = 1.5)
    {
        const seconds = Math.max(0, Number(delay) || 0);
        if(this.roomListRuleRefreshScheduled)
            this.unschedule(this.roomListRuleRefreshHandler);
        this.roomListRuleRefreshScheduled = true;
        this.scheduleOnce(this.roomListRuleRefreshHandler, seconds);
    }

    /**
     * 当前房间卡片顶部「!」解散热区是否可点：只给当前俱乐部具备管理权限的账号，
     * 且卡片必须属于当前列表已生效的俱乐部，避免切换俱乐部时旧卡片残留误触。
     */
    public CanDissolveCurrentClubRoom(roomId:string):boolean
    {
        const id = roomId == null ? "" : String(roomId).trim();
        if(id === "" || id === "-999")
            return false;
        const clubId = this.ResolveRoomClub();
        if(clubId === "")
            return false;
        const appliedClubId = this.roomListAppliedFilterKey === "" ? "" : this.roomListAppliedFilterKey.split("|")[0];
        if(appliedClubId !== "" && appliedClubId !== clubId)
            return false;
        return this.IsCurrentClubRoomAdmin(clubId);
    }

    /** 沿用现有管理身份口径：平台 boss / 俱乐部创建者 / 总群主 / club_manage / union_manage。 */
    private IsCurrentClubRoomAdmin(clubId:string):boolean
    {
        const id = clubId == null ? "" : String(clubId).trim();
        if(id === "")
            return false;
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return false;
        if(GameDataManager.IsBossAccount())
            return true;
        const listOf = (value:any)=>String(value || "").split(",").map(item=>item.trim());
        if(listOf(account.club_manage).indexOf(id) >= 0)
            return true;
        if(this.IsClubOwner(id))
            return true;
        const unionId = this.ResolveClubUnionId(id);
        if(unionId !== "" && listOf(account.union_manage).indexOf(unionId) >= 0)
            return true;
        return this.IsUnionOwnerOfClub(id);
    }

    public OnRoomDissolveEntryClick(roomId:string):void
    {
        const id = roomId == null ? "" : String(roomId).trim();
        if(!this.CanDissolveCurrentClubRoom(id))
            return;
        if(this.roomDissolveBusy)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"解散房间请求处理中，请稍候…");
            return;
        }
        // 子热区和整张房间卡片的 Button 可能同时收到这次触摸：短时拦下根卡片的进房点击。
        this.roomDissolveEntryGuardRoomId = id;
        this.roomDissolveEntryGuardUntil = Date.now() + 300;
        this.ShowRoomDissolveDialog(id);
    }

    private ShowRoomDissolveDialog(roomId:string):void
    {
        UIManager.getInstance().showPanel("panelRoomDissolve",ShowPanelMode.Cover,roomId,
            [(mode:string)=>{
                this.OnRoomDissolveModeSelected(roomId,mode);
            }]);
    }

    private OnRoomDissolveModeSelected(roomId:string,mode:string):void
    {
        if(this.roomDissolveBusy)
            return;
        const isForce = mode === "force";
        const tip = isForce
            ? "确认强制解散房间 " + roomId + " 吗？\n将立即结束当前牌局并结算。"
            : "确认友好解散房间 " + roomId + " 吗？\n不打断手牌，本局结束后关闭。";
        // 二次确认时先收起选择弹窗，避免两层弹窗叠在一起露出下层关闭按钮。
        UIManager.getInstance().closePanelByName("panelRoomDissolve",ClosePanelMode.Normal);
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,tip,
            [(confirmed:boolean)=>{
                if(!confirmed)
                {
                    this.ShowRoomDissolveDialog(roomId);
                    return;
                }
                this.SendAdminDissolveRoom(roomId,isForce ? "force" : "friendly");
            }]);
    }

    private SendAdminDissolveRoom(roomId:string,mode:string):void
    {
        if(this.roomDissolveBusy)
            return;
        const account:any = GameDataManager.getAccount();
        if(account == null || typeof account.reqHallCommand !== "function")
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"游戏连接尚未就绪，请稍后再试！");
            return;
        }
        const context = "room:dissolve:" + roomId + ":" + (mode === "force" ? "force" : "friendly");
        const param = {
            header:"管理员_解散_房间",
            room_id:roomId,
            mode:mode === "force" ? "force" : "friendly",
            context:context
        };
        this.roomDissolveBusy = true;
        this.roomDissolveRequestRoomId = roomId;
        this.roomDissolveRequestContext = context;
        this.unschedule(this.roomDissolveTimeoutHandler);
        this.scheduleOnce(this.roomDissolveTimeoutHandler,8);
        account.reqHallCommand(JSON.stringify(param),"P@" + context);
    }

    private HandleRoomDissolveHallCommand(nCode:number,param:string):boolean
    {
        if(!param || param.indexOf("room:dissolve:") < 0)
            return false;
        let response:any = null;
        try
        {
            response = JSON.parse(param);
        }
        catch(error)
        {
            return false;
        }
        const rawContext = response == null || response.context == null ? "" : String(response.context);
        const index = rawContext.indexOf("room:dissolve:");
        if(index < 0)
            return false;
        const match = rawContext.substring(index).match(/^room:dissolve:([^:]+):(force|friendly)/);
        if(match == null)
            return false;
        const roomId = match[1];
        const mode = match[2];
        // 新请求已经发往别的房间时，旧房间延迟回包不能清掉新请求状态。
        if(this.roomDissolveBusy && this.roomDissolveRequestRoomId !== "" && roomId !== this.roomDissolveRequestRoomId)
            return true;
        if(this.roomDissolveBusy)
        {
            this.unschedule(this.roomDissolveTimeoutHandler);
            this.roomDissolveBusy = false;
            this.roomDissolveRequestRoomId = "";
            this.roomDissolveRequestContext = "";
        }
        const result = response != null && response.result != null && typeof response.result === "object" ? response.result : null;
        if(nCode === 0x200)
        {
            const status = result != null && result.status != null ? String(result.status) : "";
            let text = "解散房间请求已受理，房间「" + roomId + "」正在关闭。";
            if(status === "closed_now")
                text = mode === "force"
                    ? "房间「" + roomId + "」已强制解散！"
                    : "房间「" + roomId + "」已友好解散！";
            else if(status === "closing_after_round")
                text = "已提交友好解散申请，房间「" + roomId + "」将在本局结束后关闭。";
            else if(status === "already_closing")
                text = "房间「" + roomId + "」已在关闭流程中，无需重复操作。";
            this.getAllRooms(0,true);
            this.scheduleOnce(()=>{
                if(cc.isValid(this.node))
                    this.getAllRooms(0,true);
            },0.8);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,text);
            return true;
        }
        const error = this.GetHallCommandError(param,"解散房间失败，请稍后重试！");
        if(error.indexOf("房间不存在或已关闭") >= 0)
        {
            this.getAllRooms(0,true);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"房间不存在或已关闭，已刷新房间列表。");
            return true;
        }
        if(error.indexOf("请改用强制解散") >= 0)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                "该房间正在玩家解散流程中，友好解散不适用，请重新点击房间顶部图标选择「强制解散」。");
            return true;
        }
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,error);
        return true;
    }

    // 获取房间列表。请求串行化，避免滚动和快速切换分类产生重复页或串包。
    getAllRooms(nPage:number = 0,_bFouce:boolean = false)
    {
        const filter = this.GetRoomListFilter();
        if(filter.key !== this.roomListDesiredFilterKey)
            this.ClearClubRooms();
        this.roomListDesiredFilterKey = filter.key;
        if(!filter.clubId)
        {
            this.roomListPendingRefresh = false;
            this.roomListHasMore = false;
            return;
        }

        if(this.roomListLoading)
        {
            // 强制刷新（例如创建/删除玩法后的延迟刷新）不能被在途请求吞掉。
            if(_bFouce || filter.key !== this.roomListRequestFilterKey)
                this.roomListPendingRefresh = true;
            else
                this.roomListPendingRefresh = false;
            return;
        }

        if(nPage > 0)
        {
            if(!this.roomListHasMore)
                return;
            if(filter.key !== this.roomListAppliedFilterKey)
            {
                nPage = 0;
            }
            else if(nPage !== Number(this.scrollRoom.nCurPage)+1)
            {
                return;
            }
        }

        this.strPreRoomParam = this.strCurRoomParam;
        this.strCurRoomParam = filter.key;
        this.roomListLoading = true;
        this.roomListRequestPage = nPage;
        this.roomListRequestFilterKey = filter.key;
        if(nPage === 0)
            this.roomListHasMore = true;

        this.unschedule(this.roomListRequestTimeoutHandler);
        this.scheduleOnce(this.roomListRequestTimeoutHandler,8);

        const requestData = {
            header:"查询_俱乐部_房间_信息",
            club_id:filter.clubId,
            is_zip_result:"1",
            page:nPage.toString(),
            count:this.ROOM_PAGE_COUNT.toString(),
            fillter_01:filter.roomType,
            is_have_site:filter.haveFreeSit.toString(),
            fillter_02:"",
            is_no_running:"0"
        };
        GameDataManager.getAccount().reqHallCommand(JSON.stringify(requestData), "P@查询_俱乐部_房间_信息");
    }

    // 解析房间列表信息
    OnClubRoomInfo(strMsg:string)
    {
        if(!this.roomListLoading)
            return;
        let msg:any = null;
        try
        {
            msg = JSON.parse(strMsg);
        }
        catch(error)
        {
            Debug.Error("解析OnClubRoomInfo内容失败："+error);
            this.FinishRoomListRequest();
            this.RequestLatestRoomFilterIfNeeded();
            return;
        }

        if(msg == null || !Array.isArray(msg.result))
        {
            Debug.Log("解析OnClubRoomInfo内容失败！");
            this.FinishRoomListRequest();
            this.RequestLatestRoomFilterIfNeeded();
            return;
        }

        const data:any[] = msg.result;
        const nCount = msg.hasOwnProperty("count") ? Math.max(0,Number(msg.count)||0) : 0;
        const requestPage = this.roomListRequestPage;
        const requestFilterKey = this.roomListRequestFilterKey;

        const nCurPage = msg.hasOwnProperty("number") ? Math.max(0,Number(msg.number)||0) : requestPage;

        if(nCurPage !== requestPage)
        {
            Debug.Error("丢弃页码不匹配的房间列表回包，请求页："+requestPage+"，返回页："+nCurPage);
            return;
        }

        this.FinishRoomListRequest();
        // 筛选态下新房间触发的防抖全量查询，回包要按 room_id 保留滚动位置。
        const keepScrollOnFullRefresh = this.roomListKeepScrollOnFullRefresh;
        this.roomListKeepScrollOnFullRefresh = false;

        // 切换筛选期间返回的旧分类数据不再落到当前列表，随后只请求最新分类。
        if(requestFilterKey !== this.roomListDesiredFilterKey)
        {
            this.RequestLatestRoomFilterIfNeeded();
            return;
        }

        // 校验是否为压缩数组消息，不是则抛弃。
        if(data.length > 0 && strMsg.indexOf("room_id") >= 0)
        {
            Debug.Error("丢弃非压缩房间列表消息");
            this.RequestLatestRoomFilterIfNeeded();
            return;
        }

        const temp:any[] = [];
        for(const room of data)
        {
            if(!Array.isArray(room) || room.length < 9)
            {
                Debug.Error("忽略格式错误的房间列表项");
                continue;
            }
            // 文档 §4.3：zip 全量与 ClubRoomInfo 推送同构 13 位
            // （[10] club_guuid、[11] 恒 -1、[12] 占座玩家数组）。
            temp.push(this.NormalizeRoomRow(room));
        }
        this.scrollRoom2 = this.scrollRoom.getComponent(scrollview2);
        this.scrollRoom.nCurPage = nCurPage;
        this.scrollRoom.nCount = nCount;
        this.scrollRoom.nTotlePage = nCount > 0 ? Math.ceil(nCount/this.ROOM_PAGE_COUNT) : 0;

        if(nCurPage === 0)
        {
            this.arrayRoomData = temp;
            this.CalibrateRoomRemarks(temp,true);
            this.roomListAppliedFilterKey = requestFilterKey;
            this.roomListAppliedClubId = requestFilterKey.split("|")[0];
            if(keepScrollOnFullRefresh && this.scrollRoom2 != null)
            {
                const anchor = this.scrollRoom2.GetTopRoomId();
                this.scrollRoom2.Init(this.arrayRoomData,false,true);
                this.scrollRoom2.RestoreTopRoom(anchor);
            }
            else
                this.scrollRoom2.Init(this.arrayRoomData,true);
        }
        else if(temp.length > 0)
        {
            // 服务端偶发重复页时按房间号覆盖旧数据，不重复追加节点。
            const roomIndex:{[roomID:string]:number} = {};
            for(let index=0;index<this.arrayRoomData.length;index++)
                roomIndex[String(this.arrayRoomData[index][0])] = index;
            for(const room of temp)
            {
                const roomID = String(room[0]);
                if(roomIndex.hasOwnProperty(roomID))
                    this.arrayRoomData[roomIndex[roomID]] = room;
                else
                {
                    roomIndex[roomID] = this.arrayRoomData.length;
                    this.arrayRoomData.push(room);
                }
            }
            this.CalibrateRoomRemarks(temp,false);
            this.scrollRoom2.Init(this.arrayRoomData,false);
        }

        if(temp.length === 0)
            this.roomListHasMore = false;
        else if(msg.hasOwnProperty("count"))
            this.roomListHasMore = this.arrayRoomData.length < nCount;
        else
            this.roomListHasMore = temp.length >= this.ROOM_PAGE_COUNT;

        if(nCurPage === 0)
            this.FlushRoomListPushes();

        this.RequestLatestRoomFilterIfNeeded();

     //   let cashItem = new Array<cc.Node>();
 

        //刷新界面
        /*
        for(let i=0;i<data.length;i++)
        {
            let objRoom:cc.Node = null;
            let jRoom = data[i];
            let room_id = jRoom.room_id;
            let room_status = jRoom.room_status;

            if(nCurPage == 0) 
            {
                
                
                
                
                
                let test = this.scrollRoom.content.childrenCount;
                if(i>=this.scrollRoom.content.childrenCount)
                {
                    // cc.loader.loadRes("Prefabs/房间对象",(err,obj)=>{
                    //     if(err)
                    //     {
                    //         cc.error(err.message || err);
                    //         return null;
                    //     }
                    //     let node = cc.instantiate(obj);
                    //     node.parent = this.scrollRoom.content;
                    //     this.setRoomItemInfo(node,jRoom,i==0&&nCurPage==0?true:false);
                    // });
                    ObjPoolManager.getInstance().getObj('房间对象',(err,node)=>{
                        if(err)
                        {
                            Debug.Log(err.message);
                            return null;
                        }
                        node.parent = this.scrollRoom.content;
                        this.setRoomItemInfo(node,jRoom,i==0&&nCurPage==0?true:false);
                    });
                }
                else
                {
                    this.setRoomItemInfo(this.scrollRoom.content.children[i],jRoom);
                }
            }
            else
            {
                //节点是否已经存在
                let arrayChild = this.scrollRoom.content.children; 
                for(let item of arrayChild)
                {
                    if(item.name == room_id)
                    {
                        objRoom = item;
                        break;
                    }
                }

                //结束状态的房间需要关闭
                if(room_status === "关闭" && objRoom!= null && cc.isValid(objRoom))
                {
                    //objRoom.destroy();
                    ObjPoolManager.getInstance().returnObj('房间对象',objRoom);
                    continue;
                }

                if(objRoom === null || !cc.isValid(objRoom) || !objRoom.active)
                {
                    // cc.loader.loadRes("Prefabs/房间对象",(err,obj)=>{
                    //     if(err)
                    //     {
                    //         cc.error(err.message || err);
                    //         return null;
                    //     }
                    //     let node = cc.instantiate(obj);
                    //     node.parent = this.scrollRoom.content;
                    //     this.setRoomItemInfo(node,jRoom,i==0&&nCurPage==0?true:false);
                    // });
                    ObjPoolManager.getInstance().getObj('房间对象',(err,node)=>{
                        if(err)
                        {
                            Debug.Log(err.message);
                            return null;
                        }
                        node.parent = this.scrollRoom.content;
                        this.setRoomItemInfo(node,jRoom,i==0&&nCurPage==0?true:false);
                    });
                }
                else
                {
                    this.setRoomItemInfo(objRoom,jRoom);
                }
            }
 
            
        }
       //如果是第一页，则清空
       if(nCurPage === 0)
       {      
           //多余的对象全部删除
           let arrayDel = new Array<cc.Node>();
           for(let i=data.length;i<this.scrollRoom.content.childrenCount;i++)
           {
               arrayDel.push(this.scrollRoom.content.children[i]);
           }
           for(let item of arrayDel)
           {
               //item.destroy();
               ObjPoolManager.getInstance().returnObj('房间对象',item);
           }
       }*/


        //let old = this.scrollRoom.getScrollOffset();

        // this.scheduleOnce(()=>{
           
        //     if((this.scrollRoom.content.height-this.scrollRoom.content.getComponent(cc.Layout).paddingBottom)<=this.scrollRoom.node.height)
        //     {
        //         this.scrollRoom.content.getComponent(cc.Layout).paddingBottom = this.scrollRoom.node.height - (this.scrollRoom.content.height-this.scrollRoom.content.getComponent(cc.Layout).paddingBottom) +100;
               
        //     }
        //     else
        //     {
        //         this.scrollRoom.content.getComponent(cc.Layout).paddingBottom = 100;            }

        // },0.1);
    }

    /**
     * ClubRoomInfo 单房间增量推送，固定 13 位压缩数组，服务端 1 秒合并、只推状态/人数/占座变化。
     * [0]room_id [1]状态 [2]备注 [3]人数 [4]上限 [5]底皮 [6]时长 [7]房间名
     * [8]地九王 [9]union_name [10]club_guuid [11]新增下标（非新增为 -1）
     * [12]占座玩家数组 [{seat,photo,name}]。前 12 位与 AllRoomInfo 全量查询同值，可直接当列表行用。
     */
    public OnClubRoomPush(raw:any)
    {
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { Debug.Error("解析ClubRoomInfo内容失败："+error); return; }
        }
        if(data == null)
            return;
        const list:any[] = Array.isArray(data.result) ? data.result
            : (Array.isArray(data) ? data : null);
        if(list == null || list.length === 0)
            return;

        // 服务端只推大厅玩家；这里再兜一层，房内玩家等回大厅后的全量查询。
        const account = GameDataManager.getAccount();
        const currentRoom = account == null ? "" : String(account.roomID == null ? "" : account.roomID).trim();
        if(currentRoom !== "" && currentRoom !== "0")
            return;
        const filter = this.GetRoomListFilter();
        if(!filter.clubId)
            return;

        const entries:RoomPushEntry[] = [];
        for(const item of list)
        {
            if(!Array.isArray(item) || item.length < 12)
            {
                Debug.Error("忽略长度不足 12 位的 ClubRoomInfo 推送行");
                continue;
            }
            const roomId = String(item[0] == null ? "" : item[0]).trim();
            if(roomId === "" || !this.IsPushedRoomInScope(item,roomId,filter.clubId))
                continue;
            // 文档 §4.4-10：推送里的 [2] 也是校准值，收到就跳回服务端剩余时间。
            if(String(item[1]).trim() !== "关闭")
                this.CalibrateRoomRemarks([item],false);
            const row:any[] = this.NormalizeRoomRow(item);
            row[2] = this.LocalRoomRemark(roomId,row[2]);
            entries.push({row:row,index:Number(item[11])});
        }
        if(entries.length === 0)
            return;

        if(this.roomListLoading || this.roomListAppliedFilterKey === "" ||
            this.roomListAppliedFilterKey !== this.roomListDesiredFilterKey)
        {
            // 全量回包马上会落盘，期间的推送先记下来，回包后合并。
            for(const entry of entries)
                this.roomListPendingPushes.push(entry);
            return;
        }
        this.ApplyRoomPushRows(entries,filter);
    }

    private FlushRoomListPushes()
    {
        const pending = this.roomListPendingPushes;
        this.roomListPendingPushes = [];
        if(pending.length === 0)
            return;
        this.ApplyRoomPushRows(pending,this.GetRoomListFilter());
    }

    /** 关闭删除、已有原地替换、新增按 [11] 升序插入；同批新增的插入位置顺延。 */
    private ApplyRoomPushRows(entries:RoomPushEntry[],
        filter:{clubId:string;roomType:string;haveFreeSit:number;key:string})
    {
        const additions:RoomPushEntry[] = [];
        let changed = false;
        for(const entry of entries)
        {
            const row = entry.row;
            const at = this.FindRoomRowIndex(String(row[0]));
            if(String(row[1]).trim() === "关闭")
            {
                if(at >= 0) { this.RemoveRoomRow(at,false); changed = true; }
                continue;
            }
            // 「有空位」筛选下满员房要移出列表。
            if(filter.haveFreeSit === 1 && this.IsPushedRoomFull(row))
            {
                if(at >= 0) { this.RemoveRoomRow(at,false); changed = true; }
                continue;
            }
            if(at >= 0)
            {
                this.arrayRoomData[at] = row;   // 状态/人数变化不移动顺序
                changed = true;
            }
            else if(entry.index >= 0)
                additions.push(entry);
            // 本地没有且非新增的推送忽略，等全量兜底。
        }

        const hasFilter = (filter.roomType !== "" && filter.roomType !== "全") || filter.haveFreeSit === 1;
        if(additions.length > 0)
        {
            if(hasFilter)
            {
                // 服务端下标按无筛选完整列表算，筛选态下本地无法定位；合并成一次全量查询。
                this.ScheduleFilteredRoomRefresh();
                return;
            }
            additions.sort((a,b)=>a.index-b.index);
            let inserted = 0;
            for(const entry of additions)
            {
                const pos = Math.max(0,Math.min(this.arrayRoomData.length,entry.index + inserted));
                this.arrayRoomData.splice(pos,0,entry.row);
                inserted++;
            }
            if(this.scrollRoom)
                this.scrollRoom.nCount = Math.max(0,Number(this.scrollRoom.nCount) || 0) + inserted;
            changed = true;
        }
        if(changed)
            this.ScheduleRoomListRefresh();
    }

    private RemoveRoomRow(index:number,refresh:boolean = true)
    {
        if(index < 0 || index >= this.arrayRoomData.length)
            return;
        this.arrayRoomData.splice(index,1);
        if(this.scrollRoom && Number(this.scrollRoom.nCount) > 0)
            this.scrollRoom.nCount = Number(this.scrollRoom.nCount) - 1;
        if(refresh)
            this.ScheduleRoomListRefresh();
    }

    private FindRoomRowIndex(roomId:string):number
    {
        for(let index=0;index<this.arrayRoomData.length;index++)
        {
            const row = this.arrayRoomData[index];
            if(Array.isArray(row) && String(row[0]) === roomId)
                return index;
        }
        return -1;
    }

    /**
     * 文档 §4.3 / §4.5：查询与推送都是 13 位压缩数组。
     * 旧服务端 10/12 位回包补齐缺省位；[11] 列表内恒 -1（推送的新增下标单独取 item[11]），
     * [12] 占座玩家数组缺失或类型异常时按空数组处理，渲染端不再猜测人数占位。
     */
    private NormalizeRoomRow(room:any[]):any[]
    {
        const row:any[] = room.slice(0,13);
        while(row.length < 13)
            row.push(row.length === 12 ? [] : "");
        row[11] = -1;
        if(!Array.isArray(row[12]))
            row[12] = [];
        return row;
    }

    /** 同一帧内多条推送只重排一次，按 room_id 锚定滚动位置、不打断惯性。 */
    private ScheduleRoomListRefresh()
    {
        if(this.roomListPushRefreshScheduled)
            return;
        this.roomListPushRefreshScheduled = true;
        this.scheduleOnce(()=>{
            this.roomListPushRefreshScheduled = false;
            if(!cc.isValid(this.node) || this.scrollRoom2 == null)
                return;
            const page = Tool.GetChild(this.node,"Main/发现");
            if(page != null && !page.activeInHierarchy)
                return;
            const anchor = this.scrollRoom2.GetTopRoomId();
            this.scrollRoom2.Init(this.arrayRoomData,false,true);
            this.scrollRoom2.RestoreTopRoom(anchor);
        },0);
    }

    /** 筛选态下新房间合并成一次约 1 秒防抖全量查询，回包按 room_id 保留滚动。 */
    private ScheduleFilteredRoomRefresh()
    {
        if(this.roomListFilteredRefreshScheduled)
            return;
        this.roomListFilteredRefreshScheduled = true;
        this.scheduleOnce(this.roomListFilteredRefreshHandler,1);
    }

    /** [10] club_guuid 只用于切换俱乐部/重连期间的残留推送兜底过滤，不展示。 */
    private IsPushedRoomInScope(item:any[],roomId:string,clubId:string):boolean
    {
        // 稳态下服务端已按最近查询的 club_id 订阅，推送范围可信，不要按 [10] 误杀联盟共享房。
        if(this.roomListAppliedClubId === clubId)
            return true;
        const roomClub = String(item[10] == null ? "" : item[10]).trim();
        if(roomClub === "" || roomClub === clubId)
            return true;
        // 订阅切换窗口：本地已有的一定属于当前可见集；联盟共享房归属总群主俱乐部。
        if(this.FindRoomRowIndex(roomId) >= 0)
            return true;
        const unionName = this.ResolveClubUnionName(clubId);
        const roomUnionName = String(item[9] == null ? "" : item[9]).trim();
        if(unionName !== "" && roomUnionName !== "" && unionName === roomUnionName)
            return true;
        const unionId = this.ResolveClubUnionId(clubId);
        return unionId !== "" && this.ResolveClubUnionId(roomClub) === unionId;
    }

    private IsPushedRoomFull(row:any[]):boolean
    {
        const maxNumber = Number(row[4]);
        if(!(maxNumber > 0))
            return false;
        return (Number(row[3]) || 0) >= maxNumber;
    }

    private ParseRoomRemarkMinutes(value:any):number
    {
        const match = String(value == null ? "" : value).match(/^(\d+)\s*分钟$/);
        return match == null ? -1 : Number(match[1]);
    }

    /** 文档 §4.4-10：收到 AllRoomInfo 全量或 ClubRoomInfo 推送，都以服务端 [2] 值校准。 */
    private CalibrateRoomRemarks(rows:any[],reset:boolean)
    {
        if(reset)
            this.roomRemarkBase = {};
        const now = Date.now();
        for(const row of rows)
        {
            if(!Array.isArray(row) || row[0] == null)
                continue;
            const minutes = this.ParseRoomRemarkMinutes(row[2]);
            if(minutes < 0)
                continue;
            this.roomRemarkBase[String(row[0])] = {minutes:minutes,at:now};
        }
    }

    /** 按房间基准算剩余分钟；无基准或备注格式不符时原样返回。 */
    private LocalRoomRemark(roomId:string,remark:any):any
    {
        const base = this.roomRemarkBase[roomId];
        if(base == null || this.ParseRoomRemarkMinutes(remark) < 0)
            return remark;
        const elapsed = Math.floor((Date.now() - base.at) / 60000);
        return Math.max(0,base.minutes - elapsed) + "分钟";
    }

    /** 服务端不推备注变化，客户端每 30 秒按首见基准推进倒计时。 */
    private TickRoomRemarks()
    {
        let changed = false;
        for(const row of this.arrayRoomData)
        {
            if(!Array.isArray(row) || row[0] == null)
                continue;
            const local = this.LocalRoomRemark(String(row[0]),row[2]);
            if(local !== row[2])
            {
                row[2] = local;
                changed = true;
            }
        }
        if(changed && this.scrollRoom2 != null)
            this.scrollRoom2.RefreshVisible();
    }

    //设置房间信息
    setRoomItemInfo(node:cc.Node,jRoom:any,bToTop:boolean = false)
    {
        let room_id = jRoom.room_id;
        let creater_guuid = jRoom.creater_guuid;
        let room_status = jRoom.room_status;
        let remark = jRoom.remark;
        let is_sitedowned = jRoom.is_sitedowned;
        let inhold_count = jRoom.inhold_count;
        let play_mode = jRoom.play_mode;

        node.active = true;
        node.name = room_id.toString();
        return;

        let strRoomName = "";
        let strDiPi = "";
        let strMangGuo = "";
        let strDefTime = "";
        let strRule = "";
        let bSpecialMode = false;
        for(let i=0;i<jRoom.special_rule.length;i++)
        {
            let strTemp:string = jRoom.special_rule[i];
            if(strTemp.indexOf("房间名称:")>=0)
            {
                strRoomName = strTemp.replace("房间名称:","");
            }
            if (strTemp.indexOf("芒果") >= 0 && strTemp.indexOf("/") >= 0)
            {
                strMangGuo = strTemp;
            }
            if (strTemp.indexOf("底皮") >= 0)
            {
                strDiPi = strTemp;
            }
            if(strTemp.indexOf("分钟")>=0)
            {
                strDefTime = strTemp;
            }

            if(strTemp.indexOf("地九王")>=0)
            {
                bSpecialMode = true;
            }
        }
        if(strRoomName.indexOf("私密房")<0)
        {
            node.getChildByName("name").getComponent(cc.Label).string = strRoomName;
            node.getChildByName("私密房").active = false;
        }
        else
        {
            node.getChildByName("name").getComponent(cc.Label).string = "";
            node.getChildByName("私密房").active = true;
        }
        node.getChildByName("地九王").active = bSpecialMode;        
        node.getChildByName("底皮").getComponent(cc.Label).string = strDiPi.replace("底皮","");
        node.getChildByName("人数").getComponent(cc.Label).string = (jRoom.player_list.length+inhold_count).toString()+"/"+jRoom.max_number.toString();
        node.getChildByName("时间").getComponent(cc.Label).string = strDefTime;
        node.getChildByName("倒计时").getComponent(cc.Label).string = "剩余 "+remark+"";

        if(is_sitedowned === "True")
        {             
            cc.loader.loadRes("other/状态_参与过",cc.SpriteFrame,(err,obj)=>{
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                if(cc.isValid(node))
                    node.getChildByName("状态").getComponent(cc.Sprite).spriteFrame = obj;
            });

            //更新背景
            cc.loader.loadRes("other/背景_参与过",cc.SpriteFrame,(err,obj)=>{
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                if(cc.isValid(node))
                    node.getComponent(cc.Sprite).spriteFrame = obj;
            });
        }
        else
        {
            cc.loader.loadRes("other/状态_"+room_status,cc.SpriteFrame,(err,obj)=>{
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                if(cc.isValid(node))
                    node.getChildByName("状态").getComponent(cc.Sprite).spriteFrame = obj;
            });     
            
            //更新背景
            cc.loader.loadRes("other/背景_"+room_status,cc.SpriteFrame,(err,obj)=>{
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                if(cc.isValid(node))
                    node.getComponent(cc.Sprite).spriteFrame = obj;
            }); 
        }

        let btn = node.getComponent(cc.Button);
        
        btn.node.targetOff(this);
        btn.node.on("click",()=>{
            this.onButtonClick(btn);
        },this);
    }

    onEnterRoom(nCode:number,nRoomID:number)
    {
        if(QueueMatchManager.getInstance().isHandlingRoomNavigation())
            return;
        //准备进入游戏
        if(nCode === 0x200) //进入房间成功！
        {
            WebSceneLoader.loadScene("drh8");
        }
        else
        {
            let strMsg = "";
            if (nCode == 0x301)
            {
                strMsg = "进入房间失败!";
            }
            else if (nCode == 0x302)
            {
                strMsg = "房间不存在！";
            }
            else if (nCode == 0x303)
            {
                strMsg = "房间已满！";
            }
            else if (nCode == 0x304)
            {
                strMsg = this.ResolveRoomClub() !== "" ? "俱乐部金币不足！" : "钱不够啦！";
            }
            else if (nCode == 0x305)
            {
                strMsg = "房间已经解散！";
            }
            else if (nCode == 0x306)
            {
                strMsg = "规则不允许相同IP客户端加入游戏！";
            }


            UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,strMsg);
        }
    }

    //恢复房间
    onGetReturnedRoom(nCode:number,nRoomID:number)
    {
        UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
        if(nCode === 0x200) //需要恢复房间
        {
            if(!GpsManager.getInstance().IsGpsOpen()&&ConfigManager.getInstance().enalbe_gps=="True")
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"未打开GPS不能进入房间！")
                return;
            }
            const account = GameDataManager.getAccount();
            const clubId = resolveRoomClubId(account, "", true);
            account.reqEnterRoom(RoomType.Custom,nRoomID,withRoomClubId("",clubId));
        }
    }
    public createQR(ctx:cc.Graphics,url:string) 
    {
        ctx.clear();
        Debug.Log(url);
		let qrcode:QRCode = new QRCode(-1, QRErrorCorrectLevel.H);
		qrcode.addData(url);
		qrcode.make();

        ctx.fillColor = cc.Color.BLACK;  
        
		//块宽高
		let tileW = ctx.node.width / qrcode.getModuleCount();
		let tileH = ctx.node.height / qrcode.getModuleCount();

		// draw in the Graphics
		for (let row = 0; row < qrcode.getModuleCount(); row++) {
			for (let col = 0; col < qrcode.getModuleCount(); col++) {
				if (qrcode.isDark(row, col)) {
					// ctx.fillColor = cc.Color.BLACK;
					let w = (Math.ceil((col + 1) * tileW) - Math.floor(col * tileW));
					let h = (Math.ceil((row + 1) * tileW) - Math.floor(row * tileW));
					ctx.rect(Math.round(col * tileW)-ctx.node.width/2 , Math.round(row * tileH)-ctx.node.height/2, w, h);
					ctx.fill();
				}
			}
		}
    }
    
    public onExChange(nCode:number)
    {
        // 大厅里同时可能开着「兑换钻石」弹窗，它自己也监听 onExChange。
        // 这里的文案是给「赠送/转账」用的，兑换这笔要让它先说，别抢着弹「交易成功」。
        if(panelExchangeStone.ShouldIgnoreHallExchange())
        {
            // 兑换会消耗群主钻石池，回大厅后立即补查一次；非群主会被 IsClubOwner 拦住。
            this.RequestClubStonePool(this.ResolveRoomClub(),true);
            return;
        }

        let strMsg = "";
        if (nCode == 0x200) //成功
        {
            strMsg = "交易成功！";
            this.GetAllExchangeInfo();
            this.ClearGiftInputs();
        }
        else if (nCode == 0x302)
        {
            strMsg = "余额不足，转账失败！";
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
    public GetAllExchangeInfo(nPage:number = 0)
    {
        const clubId = this.ResolveRoomClub();
        if(clubId !== "")
        {
            this.clubGiftRecordClubId = clubId;
            this.clubGiftRecordPage = nPage;
            const context = "club:gold:add-record:" + clubId + ":" + nPage;
            // 赠送记录改查玩家积分流水（§11.1）：only_add=1 只返回「添加积分」和「积分赠送」，
            // 正好是这一页要看的上下分与赠送；user_id 留空 = 查自己。
            // 同步回包只有空壳，列表由 ClubGoldWater 异步推送。
            this.clubGoldWaterClubId = clubId;
            this.clubGoldWaterRequestContext = context;
            // 赠送行要显示「送给谁」，但积分流水只给 opter_name，先补一份成员表把名字换成 ID。
            this.EnsureClubGiftMemberMap(clubId);
            const strParam = JSON.stringify({
                header:"查询_俱乐部_积分流水",
                club_id:clubId,
                user_id:"",
                only_add:1,
                count:this.PAGE_PER_COUNT,
                page:nPage,
                context
            });
            GameDataManager.getAccount().reqHallCommand(strParam,"P@" + context);
            return;
        }

        this.clubGiftRecordClubId = "";
        GameDataManager.getAccount().reqGetExchangeInfo(nPage);
    }
    public OnGetExchangeList(strMsg:string)
    {
        this.scrollExchangeInfo.UpdateList(strMsg,"ExchangeInfo","赠送记录对象",this.PAGE_PER_COUNT,this.setExchangeItemInfo.bind(this));
    }
    /** 俱乐部金币赠送/上下分成功后，成员列表、玩家设置卡和「我的 → 赠送」记录都要刷新。 */
    public OnClubGoldGiftChanged(clubId:string,userId?:string)
    {
        if(String(clubId || "") !== this.ResolveRoomClub())
            return;
        this.GetAllExchangeInfo(0);
        // 赠送扣的是自己的积分，上下分会动自己的额度，顶部与「我的」的金币/额度必须跟着换。
        this.set_gold(0);
        this.RefreshDiscoveryClubFunds(true);
        if(this.clubManagement)
            this.clubManagement.OnPlayerGoldChanged(userId == null ? "" : String(userId));
    }

    /** 兼容列表直返、result 包装和同名对象包装。 */
    private NormalizeClubGiftRecordList(strMsg:string):string
    {
        if(strMsg == null || strMsg === "")
            return null;
        let data:any = null;
        try { data = JSON.parse(strMsg); }
        catch(error) { return null; }
        if(data == null)
            return null;

        const listKeys:string[] = [
            "ClubGoldAddRecord", "ClubGoldAddRecordList", "ListClubGoldAddRecord", "AddMemberGoldList",
            "ClubGoldAddInfo", "ClubGoldAddList", "records", "list", "result"
        ];
        const find = (value:any,depth:number):any => {
            if(value == null || depth > 4)
                return null;
            if(Array.isArray(value))
                return {rows:value,owner:null};
            if(typeof value !== "object")
                return null;
            for(const key of listKeys)
            {
                const child = value[key];
                if(Array.isArray(child))
                    return {rows:child,owner:value};
            }
            for(const key of ["ClubGoldAddRecord","ClubGoldAddRecordList","ListClubGoldAddRecord","AddMemberGoldList","result","data","payload"])
            {
                const child = value[key];
                if(child && typeof child === "object")
                {
                    const found = find(child,depth + 1);
                    if(found)
                        return found;
                }
            }
            return null;
        };

        const found = find(data,0);
        if(!found || !Array.isArray(found.rows))
            return null;
        const owner:any = found.owner || data;
        const result:any = {ClubGoldAddRecord:found.rows};
        for(const key of ["number","count","pageIndex","pageNum","rowsTotal","context","club_id"])
        {
            if(data[key] != null) result[key] = data[key];
            else if(owner[key] != null) result[key] = owner[key];
        }
        return JSON.stringify(result);
    }

    public OnClubGiftRecordList(strMsg:string)
    {
        if(this.scrollExchangeInfo == null || this.clubGiftRecordClubId === "")
            return;
        const normalized = this.NormalizeClubGiftRecordList(strMsg);
        if(normalized == null)
            return;
        try
        {
            const payload:any = JSON.parse(normalized);
            const payloadClubId = payload && payload.club_id != null ? String(payload.club_id) : "";
            if(payloadClubId !== "" && payloadClubId !== this.clubGiftRecordClubId)
                return;
        }
        catch(error) { return; }
        this.scrollExchangeInfo.UpdateList(normalized,"ClubGoldAddRecord","赠送记录对象",
            this.PAGE_PER_COUNT,this.setClubGiftRecordItemInfo.bind(this));
    }

    private ReadClubGiftRecordValue(item:any,keys:string[],fallback:any = ""):any
    {
        if(item == null)
            return fallback;
        for(const key of keys)
        {
            if(item[key] != null && String(item[key]) !== "")
                return item[key];
        }
        return fallback;
    }

    /** 俱乐部成员表 → 名字对 ID。赠送流水只下发 opter_name，靠它补出对方 ID。 */
    private EnsureClubGiftMemberMap(clubId:string)
    {
        const account = GameDataManager.getAccount();
        if(account == null || clubId === "")
            return;
        const accountKey = String((account as any).guuid || "");
        if(this.clubGiftMemberClubId === clubId && this.clubGiftMemberAccount === accountKey)
            return;
        if(this.clubGiftMemberContext !== "")
            return;
        this.clubGiftMemberClubId = clubId;
        this.clubGiftMemberAccount = accountKey;
        this.clubGiftMemberIds = {};
        const context = "club:gift-members:" + clubId + ":" + Date.now();
        this.clubGiftMemberContext = context;
        const strParam = JSON.stringify({
            header:"查询_俱乐部_成员",
            club_id:clubId,
            user_id:"ALL",
            count:200,
            page:0,
            context
        });
        try
        {
            account.reqHallCommand(strParam,"P@" + context);
        }
        catch(error)
        {
            this.clubGiftMemberContext = "";
        }
        // 没有权限或服务端不回包时别把空闲标记一直占着，10 秒后放行重试。
        setTimeout(()=>{
            if(!cc.isValid(this.node))
                return;
            if(this.clubGiftMemberContext !== context)
                return;
            this.clubGiftMemberContext = "";
            // 一条都没拿到（无权限/超时）就清掉俱乐部标记，下次翻页还能再试。
            if(Object.keys(this.clubGiftMemberIds).length === 0)
                this.clubGiftMemberClubId = "";
        },10000);
    }

    /** NumberList：{NumberList:[{guuid,name,...}]}。只用来给赠送行补对方 ID。 */
    public OnClubGiftMemberList(strMsg:any)
    {
        if(this.clubGiftMemberContext === "")
            return;
        let data:any = strMsg;
        if(typeof strMsg === "string")
        {
            try { data = JSON.parse(strMsg); }
            catch(error) { return; }
        }
        if(data == null || typeof data !== "object")
            return;
        const rows:any[] = Array.isArray(data["NumberList"]) ? data["NumberList"] :
            (data["result"] && Array.isArray(data["result"]["NumberList"]) ? data["result"]["NumberList"] : null);
        if(rows == null)
            return;
        for(const row of rows)
        {
            if(row == null)
                continue;
            const id = String(row["guuid"] || row["user_id"] || "");
            const name = String(row["name"] || row["user_name"] || "");
            if(id !== "" && name !== "" && this.clubGiftMemberIds[name] == null)
                this.clubGiftMemberIds[name] = id;
        }
        this.clubGiftMemberContext = "";
        // 首屏多半是用「未知 ID」渲染的，补到名字后重放一次。
        if(this.clubGiftPendingPayload !== "" && this.scrollExchangeInfo != null)
        {
            const payload = this.clubGiftPendingPayload;
            this.clubGiftPendingPayload = "";
            this.scrollExchangeInfo.UpdateList(payload,"ClubGoldWater","赠送记录对象",
                this.PAGE_PER_COUNT,this.setClubGiftRecordItemInfo.bind(this));
        }
    }

    private ClubGiftMemberId(name:string):string
    {
        if(name == null || name === "")
            return "";
        const id = this.clubGiftMemberIds[name];
        return id == null ? "" : String(id);
    }

    private FillGiftRecordAvatar(node:cc.Node,rootName:string,userId:string)
    {
        const root = node.getChildByName(rootName);
        const mask = root ? root.getChildByName("mask") : null;
        const img = mask ? mask.getChildByName("img") : null;
        const avatar = img ? img.getComponent(cc.Sprite) : null;
        if(avatar == null)
            return;
        // 不知道 ID 时清空，避免复用行残留上一条的头像。
        if(userId === "")
        {
            avatar.spriteFrame = null;
            return;
        }
        if(!ImageManager.getInstance().GetImageByName(userId,"",avatar))
            ImageManager.getInstance().AddWaitFreshImage2Catch(userId,avatar);
    }

    /** 一行「谁 → 谁」：sender 在左、receiver 在右，两边都写名字和 ID。 */
    private FillGiftRecordRow(node:cc.Node,
        senderName:string,senderId:string,receiverName:string,receiverId:string,
        typeText:string,countText:string,amountNumber:number,hasAmount:boolean,timeText:string)
    {
        const setLabel = (childName:string,text:string)=>{
            const child = node.getChildByName(childName);
            const label = child ? child.getComponent(cc.Label) : null;
            if(label) label.string = text;
        };
        setLabel("type",typeText);
        setLabel("id",(senderName !== "" ? senderName : "—") + "\r\nID:" + (senderId !== "" ? senderId : "—"));
        setLabel("id2",(receiverName !== "" ? receiverName : "—") + "\r\nID:" + (receiverId !== "" ? receiverId : "—"));
        setLabel("time",timeText);

        const countNode = node.getChildByName("count");
        if(countNode)
        {
            const label = countNode.getComponent(cc.Label);
            if(label) label.string = countText;
            // 客户口径（2026-11-07 测试反馈）：红色 = 加分，绿色 = 减分。
            if(hasAmount && amountNumber > 0)
                countNode.color = new cc.Color(255,65,52,255);
            else if(hasAmount && amountNumber < 0)
                countNode.color = new cc.Color(167,231,29,255);
            else
                countNode.color = new cc.Color(239,225,194,255);
        }
        this.FillGiftRecordAvatar(node,"头像",senderId);
        this.FillGiftRecordAvatar(node,"头像2",receiverId);
    }

    /**
     * 「我的 → 赠送」的历史记录行，显示「谁 → 谁」，两边都给名字 + ID。
     * 数据源有两套：积分流水（ClubGoldWater）和旧的添加记录（AddMemberGoldList）。
     * 积分流水的 guuid/name 是流水归属人（查自己时就是自己），opter_name 是交易对方。
     */
    public setClubGiftRecordItemInfo(node:cc.Node,objOne:any)
    {
        node.active = true;
        const account:any = GameDataManager.getAccount();
        const selfId = account == null ? "" : String(account.guuid || "");
        const selfName = account == null ? "" : String(account.name || account.nickname || "");

        // 流水归属玩家（查自己时就是自己）；旧的添加记录是「被操作的人」。
        const ownerId = String(this.ReadClubGiftRecordValue(objOne,["guuid","user_guuid","user_id"],""));
        const ownerName = String(this.ReadClubGiftRecordValue(objOne,["name","user_name","member_name"],""));
        // 操作人 / 交易对方：积分赠送里是收礼人，积分受赠和上下分里是对方。
        let opterName = String(this.ReadClubGiftRecordValue(objOne,
            ["opter_name","operator_name","op_name","oper_name"],"")).trim();
        const opterRawId = String(this.ReadClubGiftRecordValue(objOne,
            ["opter_guuid","actor_guuid","target_guuid","to_user_id","member_guuid"],""));

        const amount = this.ReadClubGiftRecordValue(objOne,
            ["user_add_gold","add_gold","add_gold_num","change_gold","amount","money_value","money","gold","club_gold","score"],"");
        let strDate = String(this.ReadClubGiftRecordValue(objOne,
            ["date","time","create_time","created_at","op_time"],"")).replace("T"," ").replace(/\r?\n/g," ");
        const dateMatch = strDate.match(/^\d{4}[-\/]([0-9]{1,2})[-\/]([0-9]{1,2})\s+([0-9]{1,2}):([0-9]{2})/);
        if(dateMatch)
        {
            const month = dateMatch[1].length === 1 ? "0" + dateMatch[1] : dateMatch[1];
            const day = dateMatch[2].length === 1 ? "0" + dateMatch[2] : dateMatch[2];
            const hour = dateMatch[3].length === 1 ? "0" + dateMatch[3] : dateMatch[3];
            strDate = month + "/" + day + " " + hour + ":" + dateMatch[4];
        }
        else
        {
            strDate = strDate.replace(/^\d{4}[-\/]/,"").replace(/:[0-9]{2}(\.[0-9]+)?$/,"");
        }
        const rawType = String(this.ReadClubGiftRecordValue(objOne,["type","record_type"],""));
        // 服务端偶有千分位，去掉逗号再解析，否则金额会被当成 0 而丢掉正负判断。
        const amountNumber = Number(String(amount).replace(/,/g,""));
        const hasAmount = isFinite(amountNumber) && String(amount) !== "";
        const isMinus = hasAmount && amountNumber < 0;
        // type 列只有两个字宽，服务端的长类型名要缩成短标签。
        let typeText = rawType;
        if(typeText === "添加积分")
            typeText = isMinus ? "下分" : "上分";
        else if(typeText === "积分赠送" || typeText === "赠出")
            typeText = "赠送";
        else if(typeText === "积分受赠" || typeText === "赠入")
            typeText = "收到";
        else if(typeText === "修改积分")
            typeText = "修改";
        if(typeText === "")
            typeText = isMinus ? "下分" : "上分";

        const isGift = rawType.indexOf("赠送") >= 0 || rawType.indexOf("受赠") >= 0 ||
            rawType.indexOf("赠出") >= 0 || rawType.indexOf("赠入") >= 0;
        const ownerIsSelf = ownerId === "" || selfId === "" || ownerId === selfId;
        const ownerTitle = ownerName !== "" ? ownerName : (ownerIsSelf ? selfName : "");
        const ownerUid = ownerId !== "" ? ownerId : (ownerIsSelf ? selfId : "");
        // 2026-11-02 前的旧赠送记录 opter_name 记的是发起人自己，按「对方缺失」处理。
        if(isGift && opterName !== "" && opterName === ownerTitle)
            opterName = "";
        const opterId = opterRawId !== "" ? opterRawId : this.ClubGiftMemberId(opterName);

        let senderName = "", senderId = "", receiverName = "", receiverId = "";
        if(isGift && isMinus)
        {
            // 送出去：我 → 对方
            senderName = ownerTitle;
            senderId = ownerUid;
            receiverName = opterName;
            receiverId = opterId;
        }
        else
        {
            // 别人给我上分 / 送我：对方 → 我
            senderName = opterName;
            senderId = opterId;
            receiverName = ownerTitle;
            receiverId = ownerUid;
        }

        // 金额保留原符号：负数是扣减（下分/送出），正数补「+」与其它记录页一致。
        const countText = hasAmount ? (amountNumber > 0 ? "+" + String(amount) : String(amount)) : String(amount);
        this.FillGiftRecordRow(node,senderName,senderId,receiverName,receiverId,
            typeText,countText,amountNumber,hasAmount,strDate);
    }
    public setExchangeItemInfo(node:cc.Node,objOne:any)
    {
        node.active = true;

        let strTarID = objOne["target_guuid"];
        let strTarName = objOne["target_name"];
        let strSrcID = objOne["user_guuid"];
        let strSrcName = objOne["user_name"];

        // 确认稿的时间为单行“月/日 时:分”，不能沿用旧版两行日期。
        let strDate:string = String(objOne["date"] || "").replace("T"," ").replace(/\r?\n/g," ");
        let dateMatch = strDate.match(/^\d{4}[-\/]([0-9]{1,2})[-\/]([0-9]{1,2})\s+([0-9]{1,2}):([0-9]{2})/);
        if(dateMatch)
        {
            let month = dateMatch[1].length == 1 ? "0"+dateMatch[1] : dateMatch[1];
            let day = dateMatch[2].length == 1 ? "0"+dateMatch[2] : dateMatch[2];
            let hour = dateMatch[3].length == 1 ? "0"+dateMatch[3] : dateMatch[3];
            strDate = month+"/"+day+" "+hour+":"+dateMatch[4];
        }
        else
        {
            strDate = strDate.replace(/^\d{4}[-\/]/,"").replace(/:[0-9]{2}(\.[0-9]+)?$/,"");
        }
        let strStoneNum = objOne["stone_number"];

        // 大厅赠送记录：user_guuid 是发起人、target_guuid 是收礼人，直接按「谁 → 谁」渲染。
        const account:any = GameDataManager.getAccount();
        const strUserID = account == null ? "" : String(account.guuid || "");
        const isOutgoing = String(objOne["user_guuid"] || "") === strUserID;
        const amountNumber = Number(String(strStoneNum == null ? "" : strStoneNum).replace(/,/g,""));
        this.FillGiftRecordRow(node,
            isOutgoing ? String(strSrcName || "") : String(strTarName || ""),
            isOutgoing ? String(strSrcID || "") : String(strTarID || ""),
            isOutgoing ? String(strTarName || "") : String(strSrcName || ""),
            isOutgoing ? String(strTarID || "") : String(strSrcID || ""),
            isOutgoing ? "赠送" : "收到",
            strStoneNum == null ? "" : String(strStoneNum),
            amountNumber,isFinite(amountNumber) && strStoneNum != null && String(strStoneNum) !== "",
            strDate);
    }
    
    private GetMyClubIds():string[]
    {
        const account = GameDataManager.getAccount();
        const result:string[] = [];
        if(account == null)
            return result;
        for(const value of [account.club_make,account.club_join,account.club_join2,account.club_manage])
        {
            for(const raw of String(value || "").split(","))
            {
                const id = raw.trim();
                if(/^\d{6}$/.test(id) && result.indexOf(id) < 0)
                    result.push(id);
            }
        }
        return result;
    }

    /** 是否是代理：既不是创建者也不是管理员，且服务端 is_agent=1（代理必须由老板/上级设置）。 */
    private IsClubAgentIn(clubId:string):boolean
    {
        const account = GameDataManager.getAccount();
        if(account == null || !clubId)
            return false;
        const listOf = (value:any)=>String(value || "").split(",").map(id=>id.trim());
        if(listOf(account.club_make).indexOf(clubId) >= 0 || listOf(account.club_manage).indexOf(clubId) >= 0)
            return false;
        return this.IsClubAgent(this.clubAgentInfo[clubId]);
    }

    private GetClubAgentIds():string[]
    {
        return this.GetMyClubIds().filter(id=>this.IsClubAgentIn(id));
    }

    private IsClubAgent(info:any):boolean
    {
        if(!info)
            return false;
        // 创建者按「老板」显示，不算代理。
        if(Number(info.is_creator) === 1)
            return false;
        // 服务端实际会返回 is_agent（文档未记录）：普通成员 is_agent=0，但**身上照样带一个邀请码**，
        // 所以「有码」不能当判据，必须只认这个字段。
        if(info.is_agent != null)
            return Number(info.is_agent) === 1;
        if(info.is_proxy != null)
            return Number(info.is_proxy) === 1;
        // 老口径（服务端不返回 is_agent 时）：文档 §2.1 普通成员 invite_code 为空串。
        const code = info.invite_code == null ? "" : String(info.invite_code).trim();
        return code !== "";
    }

    /**
     * 兼容路由：服务端「查询_俱乐部_代理_信息」的推送实际走 ClubAgentReqInfo。
     * 报文 {number,count,result:{club_id,...}}（与文档 §4.4 一致，只有路由名不同），
     * 而 ClubAgentReqInfo 的数组形态才是待审申请 —— 这里只挑「单条代理信息」转交，
     * 其余留给 ClubManagementApi 的申请列表处理。
     */
    public OnClubAgentReqInfo(raw:any):void
    {
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { return; }
        }
        if(!data || typeof data !== "object")
            return;
        const body:any = data.result !== undefined ? data.result : data;
        const single:any = Array.isArray(body) ?
            (body.length === 1 && body[0] && typeof body[0] === "object" ? body[0] : null) :
            (body && typeof body === "object" ? body : null);
        if(!single || single.club_id == null)
            return;
        // 申请行（ClubAgentReq）只有 req_id/user_id/date/invite_code/agent_*，没有身份字段；
        // 代理信息带 is_agent / is_creator / is_leader / downline —— 只认后者，别把申请吃掉。
        // 不能用 user_id 或 invite_code 判：代理信息本身也带 user_id，申请行也带 invite_code。
        if(single.is_agent === undefined && single.is_creator === undefined &&
            single.is_leader === undefined && single.downline === undefined)
            return;
        // fromPush=false：不再触发 RecheckClubAgent 的两次补查，避免「查不到→再查」的回声。
        this.OnClubAgentInfo(data,undefined,false);
    }

    /** 俱乐部代理接口只返回当前玩家自己的邀请码，列表不得展示下级邀请码。 */
    public OnClubAgentInfo(raw:any, secondaryRaw?:any, fromPush:boolean = true)
    {
        // 兼容事件总线可能携带的 (code, payload) 形式；正式路由通常只传 payload。
        if(secondaryRaw !== undefined && (typeof raw === "number" || typeof raw === "boolean"))
            raw = secondaryRaw;
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { return; }
        }
        if(data && data.result && !data.club_id)
            data = data.result;
        if(data && Array.isArray(data.result) && !data.club_id)
            data = data.result.length > 0 ? data.result[0] : null;
        if(!data || !data.club_id)
            return;
        // 只接受「本人」的代理信息：服务端若把上级/创建者的记录当成本人的回包，
        // 这条会把人误显示成代理（列表右下角）。
        // 注意：后台绑定「账号ID靓号」后，服务端在客户端通道会把下发的个人 ID 值换成靓号，
        // 报文里的 user_id 与 account.guuid 不再相等（但仍然是本人）。原先只比 guuid，
        // 绑定后整条记录被当成别人的丢掉，邀请码/身份/比例一起消失（2026-11-15 反馈）。
        if(data.user_id != null && String(data.user_id).trim() !== "" &&
            !GameDataManager.IsSelfPlayerId(data.user_id))
            return;
        const clubId = String(data.club_id);
        // 推送可能只是「精简通知」（只带 club_id / user_id）：整条覆盖会把上一次拿到的
        // invite_code 冲成空，邀请码行自己消失。完整快照（带 is_agent / is_creator）才是权威。
        const info = this.MergeClubAgentInfo(this.clubAgentInfo[clubId],data);
        this.clubAgentInfo[clubId] = info;
        // 本地还没选中任何俱乐部时（刚入会/刚登录），直接选中推送的这家，
        // 否则「我的」卡片会停在「暂无俱乐部」上，看着像没刷新。
        if(!this.ResolveRoomClub() && this.GetMyClubIds().indexOf(clubId) >= 0)
        {
            this.selectedRoomClubId = clubId;
            const current = GameDataManager.getAccount();
            if(current && current.guuid)
                cc.sys.localStorage.setItem("lastRoomClub:" + current.guuid,clubId);
        }
        // 上级把我设为代理后，服务端推来的这条快照可能还是设置前的（is_agent=0、
        // percent=0、invite_code 为空）。此时必须先刷新一次保证俱乐部列表和
        // 「我的」当前俱乐部卡片跟上推送，再补查一次拿真正生效后的状态。
        // requestDetails=true 只在本地没有缓存时才发查询，不会重复拉已有数据。
        this.RefreshClubList(true);
        this.RefreshDiscoveryClubFunds(true);
        if(this.clubManagement) this.clubManagement.Refresh();
        if(this.clubManagementApi) this.clubManagementApi.RefreshBadges();
        // 推广页开着的场合（大厅「我的」里点进去），邀请码这行要跟着刷新。
        this.RefreshPromotionInviteCode();
        if(Number(info.is_creator) === 1)
        {
            this.RequestClubStonePool(clubId);
            if(this.currentMainTab === "我的")
            {
                this.unschedule(this.clubStonePoolPoll);
                this.schedule(this.clubStonePoolPoll,30);
            }
        }
        if(!fromPush || Number(info.is_agent) === 1 || Number(info.is_creator) === 1)
            return;
        const now = Date.now();
        if(now - (this.clubAgentRecheck[clubId] || 0) < 10000)
            return;
        this.clubAgentRecheck[clubId] = now;
        if(!GameDataManager.getAccount())
            return;
        // 服务端推送常带设置前的快照，补查两次给「生效后」的数据留出落库和推送的时间。
        this.RecheckClubAgent(clubId,0.5);
        this.RecheckClubAgent(clubId,2);
    }

    /**
     * 合并代理信息缓存。
     * 完整快照（带 is_agent / is_creator 身份字段，正常回包都长这样）直接覆盖；
     * 缺身份的「精简通知」（绑定靓号、改比例后的短推送）只补字段，
     * 保留已有邀请码、比例、上级，避免整条卡片被刷成空白。
     */
    private MergeClubAgentInfo(previous:any,next:any):any
    {
        if(!previous || !next)
            return next || previous || null;
        if(next.is_agent !== undefined || next.is_creator !== undefined)
            return next;
        const merged:any = Object.assign({},previous);
        for(const key in next)
        {
            if(next[key] !== null && next[key] !== undefined)
                merged[key] = next[key];
        }
        return merged;
    }

    private RecheckClubAgent(clubId:string,delay:number):void
    {
        this.scheduleOnce(()=>{
            const account = GameDataManager.getAccount();
            if(!cc.isValid(this.node) || !account)
                return;
            account.reqHallCommand(
                JSON.stringify({header:"查询_俱乐部_代理_信息",club_id:clubId}),"p@club:agent:" + clubId);
        },delay);
    }

    /** 登录进大厅默认分页：没有任何俱乐部时直接进俱乐部页（等价点击底栏「俱乐部」）。 */
    private ResolveLobbyEntryTab():boolean
    {
        if(this.lobbyEntryResolved)
            return true;
        const account = GameDataManager.getAccount();
        if(account == null)
            return false;
        // 账号实体已到但俱乐部属性还没下发时先不下结论，等 set_club_join/make/manage 推送。
        if(account.club_make === undefined && account.club_join === undefined && account.club_manage === undefined)
            return false;
        this.lobbyEntryResolved = true;
        // 只判断「有没有俱乐部关系」，不按 6 位 ID 格式过滤，避免位数不同的老数据被误判成无俱乐部。
        const hasClub = [account.club_make,account.club_join,account.club_manage].some(value=>
            String(value == null ? "" : value).split(",").some(id=>id.trim() !== ""));
        this.switchTabSel(hasClub ? "发现" : "俱乐部");
        if(!hasClub)
            this.RefreshClubList();
        return true;
    }

    /** 「数据统计」入口只看管理范围（union_manage / club_manage），属性变化后立即重算。 */
    private RefreshBossEntryVisibility():void
    {
        const node = Tool.GetChild(this.node,"Main/我的/滚动区/view/content/数据统计");
        if(node)
            node.active = GameDataManager.HasManageScope();
    }

    public OnClubMembershipChanged():void
    {
        // KBE 登录/重连会逐条下发 make/join/manage/union_manage 多个关系属性。
        // 旧逻辑每来一条就清缓存并强刷俱乐部信息、联盟状态、排行榜哈希，启动时对同一俱乐部
        // 连续发多轮完全相同的请求。按 0.25 秒静默窗口合并，属性到齐后只刷新一次。
        if(this.clubMembershipRefreshPending)
            this.unschedule(this.clubMembershipRefreshHandler);
        else
            this.clubMembershipRefreshPending = true;
        this.scheduleOnce(this.clubMembershipRefreshHandler,0.25);
    }

    /** 关系属性静默窗口结束后的实际刷新，保留原刷新内容，仅在最后一条属性到达后执行。 */
    private ApplyClubMembershipChanged():void
    {
        this.RefreshBossEntryVisibility();
        this.clubAgentInfo = {};
        this.clubAgentRecheck = {};
        this.clubInfoAsked = {};
        this.clubUnionStatus = {};
        this.clubUnionAsked = {};
        this.clubUnionPendingClubId = "";
        // 俱乐部/联盟关系变了，之前记下的「我当总群主的联盟」也要作废，等下面的重新查询确认。
        this.ownedUnionIds = [];
        this.clubUnionNames = {};
        this.clubUnionNameAsked = {};
        this.clubUnionNamePendingClubId = "";
        this.unionCreateName = "";
        this.clubStonePools = {};
        this.clubStonePoolAsked = {};
        this.clubStonePoolBalanceContexts = {};
        if(!this.lobbyEntryResolved)
            this.ResolveLobbyEntryTab();
        // 刚创建 / 刚入会的俱乐部在这里落成默认俱乐部，后面的卡片、列表、房间筛选都取新值。
        this.ApplyPendingDefaultClub();
        // 关系变化后俱乐部归属（union_id）要重新取，排行榜入口跟着新归属重判。
        this.RequestClubInfo(this.ResolveRoomClub());
        this.RefreshLeaderboardEntry(true);
        this.RefreshClubFinanceMenuVisibility();
        this.RefreshDiscoveryClubFunds(true);
        if(this.clubManagement) this.clubManagement.Refresh();
        if(this.clubManagementApi) this.clubManagementApi.RefreshBadges();
        const page = Tool.GetChild(this.node,"Main/俱乐部");
        if(page && page.active)
            this.RefreshClubList();
        if(this.scrollRoom && this.GetRoomListFilter().key !== this.roomListDesiredFilterKey)
            this.getAllRooms(0,true);
        this.RequestClubUnionStatus(this.ResolveRoomClub(),false);
        // 联盟总群主身份只从服务端拿，不能靠本机残留：登录/刷新时把「我创建的俱乐部」逐一问一遍，
        // 否则当前选中的俱乐部若不是自己那家（在别人俱乐部里点进来的），这次登录就拿不到 is_owner。
        for(const clubId of this.GetMyClubIds())
            if(clubId !== this.selectedRoomClubId && this.IsClubCreator(clubId))
                this.RequestClubUnionStatus(clubId,false);
    }

    public OnClubGoldChanged()
    {
        // 俱乐部积分变化要同步「我的」和资金明细顶部，否则玩家看到的是旧余额。
        this.set_gold(0);
        this.RefreshDiscoveryClubFunds(false);
        const page = Tool.GetChild(this.node,"Main/俱乐部");
        if(page && page.active)
            this.RefreshClubList(false);
    }

    /** 查询当前俱乐部是否已有 V2 联盟；只有俱乐部创建者需要这个状态。 */
    private RequestClubUnionStatus(clubId:string,force:boolean = false):void
    {
        if(!clubId || !this.IsClubCreator(clubId))
            return;
        const account:any = GameDataManager.getAccount();
        if(!account || !account.guuid)
            return;
        const now = Date.now();
        if(!force && now - (this.clubUnionAsked[clubId] || 0) < 5000)
            return;
        if(force && now - (this.clubUnionAsked[clubId] || 0) < 1000)
            return;
        this.clubUnionAsked[clubId] = now;
        this.clubUnionPendingClubId = clubId;
        account.reqHallCommand(JSON.stringify({
            header:"查询_联盟_额度",context:"club:union:status:" + clubId
        }),"p@club:union:status:" + clubId);
    }

    /** ClubUnionQuota 没有固定携带 club_id，优先使用请求 context 绑定当前俱乐部。 */
    public OnClubUnionQuota(raw:any,secondaryRaw?:any):void
    {
        if(secondaryRaw !== undefined && (typeof raw === "number" || typeof raw === "boolean"))
            raw = secondaryRaw;
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { return; }
        }
        if(!data || typeof data !== "object")
            return;
        let body:any = data.ClubUnionQuota;
        if(!body && data.result !== undefined)
        {
            let result:any = data.result;
            if(typeof result === "string")
            {
                try { result = JSON.parse(result); }
                catch(error) { result = null; }
            }
            if(result && typeof result === "object")
                body = result.ClubUnionQuota || result;
        }
        if(!body)
            body = data;
        if(typeof body === "string")
        {
            try { body = JSON.parse(body); }
            catch(error) { return; }
        }
        const context = String(data.context || (body && body.context) || "");
        const match = context.match(/(?:^|:)union:(?:status|quota):([0-9]+)$/);
        const pushUnionId = String(body.union_id || data.union_id || "").trim();
        let clubId = String(body.club_id || data.club_id || (match ? match[1] : ""));
        if(!clubId)
        {
            // 既没带 club_id 也没带请求 context：先按 union_id 反查「我名下属于该联盟的俱乐部」。
            // 登录时会同时问自己创建的好几家，只拿「最近一次请求的俱乐部」兜底会串台。
            if(pushUnionId !== "")
            {
                for(const id of this.GetMyClubIds())
                {
                    if(this.ResolveClubUnionId(id) === pushUnionId)
                    {
                        clubId = id;
                        break;
                    }
                }
            }
            if(!clubId)
                clubId = this.clubUnionPendingClubId || this.ResolveRoomClub();
        }
        if(!clubId)
            return;
        const previous = this.clubUnionStatus[clubId];
        const infoUnionId = String((this.clubDetails[clubId] && this.clubDetails[clubId].union_id) || "").trim();
        const previousUnionId = previous && previous.hasUnion ? String(previous.unionId || "").trim() : "";
        // 结论必须和这家俱乐部已知的联盟对得上（俱乐部信息优先，其次上次结论）：同一账号可能
        // 「自己办一个联盟、又拿另一家俱乐部入伙别人的联盟」，回包缺字段/并发时不能把 A 联盟的
        // 总群主身份写到 X 联盟的俱乐部头上。
        const knownUnionId = infoUnionId || previousUnionId;
        if(pushUnionId !== "" && knownUnionId !== "" && pushUnionId !== knownUnionId)
            return;
        // 推送里缺 union_id 时不能用空串覆盖：按「本次推送 → 俱乐部信息 → 上次确认」取第一个非空值。
        const unionId = pushUnionId || infoUnionId || previousUnionId;
        const bodyName = String(body.union_name || body.unionName || data.union_name || "").trim();
        const cachedName = unionId ? this.CachedUnionName(unionId) : "";
        const unionName = bodyName || cachedName;
        // union_quota 单位分：总群主是联盟池，盟主是自己俱乐部额度。
        const quotaRaw = body.union_quota !== undefined ? body.union_quota : data.union_quota;
        const quotaNumber = Number(quotaRaw);
        const quotaKnown = quotaRaw !== undefined && quotaRaw !== null && String(quotaRaw).trim() !== "" &&
            Number.isFinite(quotaNumber);
        // is_owner=1 才是联盟总群主；部分 ClubUnionQuota 推送不带该字段（例如额度刷新），
        // 缺席时要沿用上一次结论，不能把已确认的总群主改回 false。
        const ownerValue = body.is_owner !== undefined ? body.is_owner : data.is_owner;
        const ownerKnown = ownerValue !== undefined && ownerValue !== null && String(ownerValue).trim() !== "";
        const ownerFlag = ownerValue === 1 || ownerValue === "1" ||
            ownerValue === true || String(ownerValue).toLowerCase() === "true";
        const reuseOwner = previous && (previous.unionId === unionId ||
            (!previous.unionId && previous.isOwner === true));
        // is_owner 是服务端给这条联盟身份的权威字段（文档 §8：1=看联盟池=总群主，0=自己俱乐部的额度=盟主），
        // **有值就以它为准**。旧写法让「查询_我的_联盟 / 创建_联盟」确认过的 ownerConfirmed 无条件压过
        // is_owner=0，盟主一旦被误判成大盟主就再也纠不回来（2026-11-18 A3：服务端一直下发 is_owner=0）。
        // ownerConfirmed 只在回包缺 is_owner 字段时兜底（额度刷新类推送可能不带该字段）。
        const previousConfirmed = !!(previous && previous.ownerConfirmed &&
            (!previous.unionId || previous.unionId === unionId));
        const ownerConfirmed = ownerKnown ? (unionId !== "" && ownerFlag) : previousConfirmed;
        const isOwner = unionId === "" ? false : ownerKnown ? ownerFlag :
            (ownerConfirmed ? true : (reuseOwner ? previous.isOwner : undefined));
        const quotaFen = quotaKnown ? quotaNumber :
            (previous && previous.unionId === unionId ? previous.quotaFen : undefined);
        // union_percent 只对 is_owner=0 的盟主有意义（100=不抽）；总群主没有这一层比例。
        const percentRaw = body.union_percent !== undefined ? body.union_percent : data.union_percent;
        const percentNumber = Number(percentRaw);
        const percentKnown = percentRaw !== undefined && percentRaw !== null &&
            String(percentRaw).trim() !== "" && Number.isFinite(percentNumber);
        const unionPercent = isOwner === false ?
            (percentKnown ? percentNumber :
                (previous && previous.isOwner === false && previous.unionId === unionId ? previous.unionPercent : undefined)) :
            undefined;
        this.clubUnionStatus[clubId] = {known:true,hasUnion:unionId !== "",unionId:unionId || undefined,
            unionName:unionName || undefined,isOwner,ownerConfirmed:ownerConfirmed || undefined,quotaFen,unionPercent};
        // 记下「哪个联盟是我当总群主的」：联盟级入口要按当前俱乐部所属联盟判断，
        // 不能只看账号级结论（2026-11-16）。未知（undefined）不动缓存。
        if(typeof isOwner === "boolean")
            this.RememberOwnedUnion(unionId,isOwner);
        // 「上下分记录」「钻石池消耗」的入口跟着大群主/盟主身份走，身份结论一变就重算，
        // 否则首次进「我的」时状态还没回来，藏起来的入口不会再出现。
        if((previous ? previous.isOwner : undefined) !== isOwner)
            this.RefreshClubFinanceMenuVisibility();
        if(unionName) this.RememberUnionName(unionId,unionName);
        const info = this.clubDetails[clubId];
        if(info)
        {
            if(unionId)
            {
                info.union_id = unionId;
                if(unionName) info.union_name = unionName;
                // is_owner=0 的 union_quota 是本俱乐部额度；is_owner=1 是联盟池，不能写进俱乐部额度。
                // is_owner 缺失（额度刷新类回包可能不带该字段）时也按本俱乐部额度写回，
                // 否则「查询_俱乐部_信息」缓存会一直停在旧值，卡片额度怎么点都不变。
                if(isOwner !== true && quotaKnown) info.union_quota = quotaFen;
            }
            else
            {
                info.union_id = "";
                delete info.union_name;
                delete info.union_quota;
            }
        }
        // 名称已知但 is_owner 缺失时也要探一次「我的联盟」：该命令只有总群主能成功，
        // 用它兜底确认「大盟主」，避免按钮因为额度推送缺字段而一直收起。
        if(unionId)
            this.RequestClubUnionName(clubId);
        if(this.clubManagement)
        {
            this.clubManagement.Refresh();
            // 盟友弹窗按俱乐部展示额度，额度推送只带池/本俱乐部数值，需重拉「我的联盟」。
            this.clubManagement.OnUnionQuotaPushed();
        }
        // 发现页顶部「额度」也依赖这次推送；不刷新的话要切一次俱乐部页再回来才显示。
        this.RefreshDiscoveryClubFunds(false);
        this.RefreshClubList(false);
        // 入盟/换盟后排行榜入口改为读联盟开关，身份结论更新就重算一次。
        if(clubId === this.ResolveRoomClub())
            this.RefreshLeaderboardEntry();
    }

    /** 联盟名缓存：内存 + localStorage，重启后仍能显示名称而不是退化成联盟号。 */
    private CachedUnionName(unionId:string):string
    {
        if(!unionId) return "";
        const memory = this.clubUnionNames[unionId];
        if(memory) return memory;
        const stored = cc.sys.localStorage.getItem("unionName:" + unionId);
        if(stored) { this.clubUnionNames[unionId] = stored; return stored; }
        return "";
    }
    private RememberUnionName(unionId:string,name:string):void
    {
        const text = String(name || "").trim();
        if(!unionId || !text) return;
        this.clubUnionNames[unionId] = text;
        cc.sys.localStorage.setItem("unionName:" + unionId,text);
    }

    private ResolveClubUnionId(clubId:string):string
    {
        // 新文档：俱乐部信息里的 union_id 是权威归属；状态缓存只是补充。
        const info = this.clubDetails[clubId];
        const infoUnionId = String(info && info.union_id || "").trim();
        if(infoUnionId) return infoUnionId;
        const status = this.clubUnionStatus[clubId];
        return status && status.known && status.hasUnion ? String(status.unionId || "").trim() : "";
    }

    private ResolveClubUnionName(clubId:string):string
    {
        const info = this.clubDetails[clubId];
        const infoName = String(info && (info.union_name || info.unionName) || "").trim();
        if(infoName) return infoName;
        const status = this.clubUnionStatus[clubId];
        const statusName = String(status && status.unionName || "").trim();
        if(statusName) return statusName;
        return this.CachedUnionName(this.ResolveClubUnionId(clubId));
    }

    /** 联盟号已知但名称或总群主身份缺失时补查「我的联盟」；盟主无权限时静默退化为只显示联盟号。 */
    private RequestClubUnionName(clubId:string,force:boolean = false):void
    {
        if(!clubId || !this.IsClubCreator(clubId))
            return;
        const unionId = this.ResolveClubUnionId(clubId);
        const status = this.clubUnionStatus[clubId];
        // isOwner=false 也可能是额度推送缺字段造成的旧结论，仍要探一次才能纠正。
        const needOwner = !status || status.isOwner !== true;
        // 只缺名称或只缺总群主身份都要探一次；两者都已知才跳过。
        if(!unionId || (this.CachedUnionName(unionId) && !needOwner))
            return;
        const now = Date.now();
        const asked = this.clubUnionNameAsked[clubId] || 0;
        // 失败后 asked 会被写成未来时间，作为冷却；成功前 10 秒内不重复查。
        // 进「我的」时 force=true，绕过早先失败留下的长冷却，保证总群主能重新确认。
        if(!force && (now < asked || now - asked < 10000))
            return;
        const account:any = GameDataManager.getAccount();
        if(!account || !account.guuid)
            return;
        this.clubUnionNameAsked[clubId] = now;
        this.clubUnionNamePendingClubId = clubId;
        account.reqHallCommand(JSON.stringify({
            header:"查询_我的_联盟",context:"club:union:name:" + clubId
        }),"p@club:union:name:" + clubId);
    }

    /** ClubMyUnion 同时带回联盟名称和成员俱乐部，可补齐列表卡片上其他俱乐部的联盟归属。 */
    public OnClubMyUnion(raw:any,secondaryRaw?:any):void
    {
        if(secondaryRaw !== undefined && (typeof raw === "number" || typeof raw === "boolean"))
            raw = secondaryRaw;
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { return; }
        }
        if(!data || typeof data !== "object")
            return;
        let body:any = data.ClubMyUnion;
        if(!body && data.result !== undefined)
        {
            let result:any = data.result;
            if(typeof result === "string")
            {
                try { result = JSON.parse(result); }
                catch(error) { result = null; }
            }
            if(result && typeof result === "object")
                body = result.ClubMyUnion || result;
        }
        if(!body) body = data;
        if(typeof body === "string")
        {
            try { body = JSON.parse(body); }
            catch(error) { return; }
        }
        if(!body || typeof body !== "object")
            return;
        // 只认真正的联盟数据。服务端对「无权限的查询」也会回 200 + `result:{}`（同一连接里
        // club:union:status 就是这样），而 `{}` 是 truthy：旧写法会用请求 context 反推出联盟号，
        // 然后直接写 isOwner=true，结果每个盟主都被判成「大盟主」（2026-11-18 A3 复现）。
        const hasMembers = Array.isArray(body.members) && body.members.length > 0;
        const hasUnionId = String(body.union_id || body.unionId || "").trim() !== "";
        const hasUnionName = String(body.union_name || body.unionName || "").trim() !== "";
        const hasPool = body.union_quota !== undefined || body.unionQuota !== undefined ||
            body.union_percent !== undefined;
        if(!hasMembers && !hasUnionId && !hasUnionName && !hasPool)
        {
            // 空壳只是 ack，不构成「我是总群主」的证据；冷却 1 分钟，别每次刷新都白问。
            if(this.clubUnionNamePendingClubId)
                this.clubUnionNameAsked[this.clubUnionNamePendingClubId] = Date.now() + 60000;
            this.clubUnionNamePendingClubId = "";
            return;
        }
        // 有的 ClubMyUnion 推送只带 union_name/members，不带 union_id；用请求 context 或待查询俱乐部反推。
        const context = String(data.context || (body && body.context) || "");
        const nameMatch = context.match(/(?:^|:)union:name:([0-9]+)$/);
        const pendingClub = nameMatch ? nameMatch[1] : this.clubUnionNamePendingClubId;
        let unionId = String(body.union_id || body.unionId || "").trim();
        if(!unionId && pendingClub)
            unionId = this.ResolveClubUnionId(pendingClub);
        if(!unionId)
            return;
        const unionName = String(body.union_name || body.unionName || "").trim();
        const poolRaw = body.union_quota !== undefined ? body.union_quota : body.unionQuota;
        const poolNumber = Number(poolRaw);
        const poolKnown = poolRaw !== undefined && poolRaw !== null && String(poolRaw).trim() !== "" &&
            Number.isFinite(poolNumber);
        if(unionName)
            this.RememberUnionName(unionId,unionName);
        for(const id in this.clubUnionStatus)
        {
            const status = this.clubUnionStatus[id];
            if(status && status.unionId === unionId && unionName)
                status.unionName = unionName;
        }
        for(const id in this.clubDetails)
        {
            const info = this.clubDetails[id];
            if(!info || String(info.union_id || "").trim() !== unionId)
                continue;
            if(unionName && !info.union_name)
                info.union_name = unionName;
        }
        // members 里的俱乐部属于同一联盟；即使当前玩家只加入了其中几家，也能拿到名字和归属。
        const members:any[] = Array.isArray(body.members) ? body.members : [];
        for(const member of members)
        {
            const id = String(member && (member.club_id || member.clubId) || "").trim();
            if(!id)
                continue;
            if(!this.clubDetails[id])
                this.clubDetails[id] = {club_id:id,club_name:member.club_name || member.clubName || ""};
            const info = this.clubDetails[id];
            info.union_id = unionId;
            if(unionName)
                info.union_name = info.union_name || unionName;
            const memberQuotaRaw = member.union_quota;
            const memberQuota = Number(memberQuotaRaw);
            if(memberQuotaRaw !== undefined && memberQuotaRaw !== null && String(memberQuotaRaw).trim() !== "" &&
                Number.isFinite(memberQuota))
                info.union_quota = memberQuota;
            const status = this.clubUnionStatus[id];
            if(status && status.known)
            {
                status.hasUnion = true;
                status.unionId = unionId;
                if(unionName)
                    status.unionName = unionName;
            }
        }
        // 总群主的卡片额度来自联盟池；ClubMyUnion 的 union_quota 就是池余额，拿到就同步到当前总群主俱乐部。
        const currentClubId = this.ResolveRoomClub();
        const currentStatus = currentClubId ? this.clubUnionStatus[currentClubId] : null;
        if(currentStatus && currentStatus.unionId === unionId && currentStatus.isOwner === true && poolKnown)
            currentStatus.quotaFen = poolNumber;
        const pending = pendingClub;
        this.clubUnionNamePendingClubId = "";
        if(pending)
        {
            // 「查询_我的_联盟」只用来补联盟号 / 名称 / 成员归属，**不能当总群主证据**：
            // 文档写的是「仅总群主」，但后台开过联盟读权限的账号（小BOSS、管理员）照样成功返回，
            // 盟主也可能被放行。总群主身份唯一权威来源是 ClubUnionQuota 的 is_owner 和「创建_联盟」。
            // 旧写法在没有 is_owner 结论时直接写 isOwner=true，A3 这类已入盟盟主会被亮成联盟创始人
            // （游戏设置入口、大盟主身份牌一起错，2026-11-18）。
            const decided = this.clubUnionStatus[pending];
            const quotaDecided = !!(decided && decided.known && typeof decided.isOwner === "boolean");
            // 身份已有权威结论时，这条命令只剩补联盟名的用途，冷却 5 分钟，别每 10 秒问一遍。
            this.clubUnionNameAsked[pending] = quotaDecided ? Date.now() + 300000 : Date.now();
            // 只有目标俱乐部确实属于这个联盟时才落到它头上，避免多俱乐部账号串到别家联盟。
            const pendingUnionId = this.ResolveClubUnionId(pending);
            if(!pendingUnionId || pendingUnionId === unionId)
            {
                const status = this.clubUnionStatus[pending];
                if(status)
                {
                    status.known = true;
                    status.hasUnion = true;
                    status.unionId = unionId;
                    if(unionName) status.unionName = unionName;
                    // 联盟池只有总群主能看（is_owner=1）；盟主拿到的池值不能写进自己的额度。
                    if(poolKnown && status.isOwner === true) status.quotaFen = poolNumber;
                }
                else this.clubUnionStatus[pending] = {known:true,hasUnion:true,unionId:unionId,
                    unionName:unionName || undefined};
                const info = this.clubDetails[pending];
                if(info)
                {
                    info.union_id = unionId;
                    if(unionName) info.union_name = unionName;
                }
            }
        }
        // 联盟归属/名称可能刚被补齐，入口与卡片按新状态立即重算（身份仍只等 is_owner 结论）。
        this.RefreshClubFinanceMenuVisibility();
        if(this.clubManagement) this.clubManagement.Refresh();
        this.RefreshDiscoveryClubFunds(false);
        this.RefreshClubList(false);
    }

    /** 创建联盟完成后由 ClubUnionCreate 推送联盟号；状态先落本地，按钮立即隐藏。 */
    public OnClubUnionCreate(raw:any,secondaryRaw?:any):void
    {
        if(secondaryRaw !== undefined && (typeof raw === "number" || typeof raw === "boolean"))
            raw = secondaryRaw;
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { return; }
        }
        if(!data || typeof data !== "object")
            return;
        let body:any = data.ClubUnionCreate;
        if(!body && data.result !== undefined)
        {
            let result:any = data.result;
            if(typeof result === "string")
            {
                try { result = JSON.parse(result); }
                catch(error) { result = null; }
            }
            if(result && typeof result === "object")
                body = result.ClubUnionCreate || result;
        }
        if(!body) body = data;
        const context = String(data.context || (body && body.context) || "");
        const match = context.match(/(?:^|:)union:create:([0-9]+)$/);
        const clubId = String((match && match[1]) || this.unionCreateClubId || this.ResolveRoomClub());
        const unionId = String(body.union_id || data.union_id || "").trim();
        if(!clubId || !unionId)
            return;
        this.unionCreatePushReceived = true;
        const unionName = this.unionCreateName.trim();
        this.clubUnionStatus[clubId] = {known:true,hasUnion:true,unionId,unionName:unionName || undefined,isOwner:true,ownerConfirmed:true};
        // 自己创建的联盟一定是我当总群主，联盟级入口按联盟归属判断时要认这一条。
        this.RememberOwnedUnion(unionId,true);
        // 创建成功即把 union_id 写回俱乐部信息，后续额度查询即使竞态失败也不会把入口改回创建/加入。
        if(!this.clubDetails[clubId])
            this.clubDetails[clubId] = {club_id:clubId,club_name:""};
        this.clubDetails[clubId].union_id = unionId;
        if(this.clubDetails[clubId].union_quota === undefined)
            this.clubDetails[clubId].union_quota = 0;
        if(unionName)
        {
            this.RememberUnionName(unionId,unionName);
            this.clubDetails[clubId].union_name = unionName;
        }
        this.unionCreateName = "";
        // 创建者成为大盟主，联盟专属入口要立即出现。
        this.RefreshClubFinanceMenuVisibility();
        if(this.clubManagement) this.clubManagement.Refresh();
        this.RefreshClubList(false);
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"联盟创建成功，联盟号：" + unionId);
    }

    /** 刷新发现页额度条：俱乐部额度与联盟池。额度未确认有权限前显示占位。 */
    private RefreshDiscoveryClubFunds(requestQuota:boolean = true):void
    {
        const quotaBar = Tool.GetChild(this.node,"Main/发现/额度条");
        if(!quotaBar)
            return;

        const clubId = this.ResolveRoomClub();
        const unionQuota = this.UnionQuotaDisplay(clubId);
        const quotaLabelNode = quotaBar.getChildByName("俱乐部额度值");
        if(quotaLabelNode != null)
            quotaLabelNode.getComponent(cc.Label).string = unionQuota.visible ? this.FormatThousand(unionQuota.text) : "--";
        // 联盟池只给总群主；额度条始终保留位置，没有权限时显示占位。
        const poolFen = this.UnionPoolFen(clubId);
        const poolLabelNode = quotaBar.getChildByName("联盟池值");
        if(poolLabelNode != null)
            poolLabelNode.getComponent(cc.Label).string = poolFen !== undefined ? this.FormatThousand(this.FormatFen(poolFen)) : "--";

        if(clubId && requestQuota)
        {
            const info = this.clubDetails[clubId];
            // 登录后 clubDetails 往往还没加载，发现页要主动补拉，否则要等进俱乐部页才显示额度。
            if(!info || info.union_id === undefined || info.union_quota === undefined)
                this.RequestClubInfo(clubId);
            this.RequestClubUnionStatus(clubId,false);
        }
    }

    /**
     * Account.club_gold 是 JSON 字符串，键为俱乐部 ID，值为当前玩家在该俱乐部的积分。
     * 兼容引擎已经把属性解析成对象的情况，不能把平台 Account.gold 当作俱乐部积分。
     */
    private GetClubGold(clubId:string):string
    {
        const account:any = GameDataManager.getAccount();
        if(!account || !clubId)
            return "";
        let value:any = account.club_gold;
        if(typeof value === "string")
        {
            try { value = JSON.parse(value); }
            catch(error) { return ""; }
        }
        if(!value || typeof value !== "object")
            return "";
        const raw = value[clubId];
        if(raw === undefined || raw === null || String(raw).trim() === "")
            return "";
        const number = Number(raw);
        // 服务端约定 -99 表示该俱乐部没有积分数据，不能把它当实际余额显示。
        if(!Number.isFinite(number) || number === -99)
            return "";
        return number.toString();
    }

    /**
     * V2 额度显示口径：
     * - 俱乐部创建者（老板）才显示；
     * - 联盟总群主（is_owner=1）显示联盟池；
     * - 加盟俱乐部老板（is_owner=0）显示本俱乐部 union_quota。
     */
    private UnionQuotaDisplay(clubId:string):{visible:boolean;label:string;text:string}
    {
        if(!clubId || !this.IsClubCreator(clubId))
            return {visible:false,label:"",text:""};
        const info = this.clubDetails[clubId];
        // 俱乐部信息（查询_俱乐部_信息）是权威归属：只要已入盟且带回 union_quota，
        // 即使 查询_联盟_额度 还没回包，发现页也应立即显示本俱乐部额度。
        const infoUnionId = String(info && info.union_id || "").trim();
        const infoRaw = info && info.union_quota;
        const infoNumber = Number(infoRaw);
        const infoKnown = infoRaw !== undefined && infoRaw !== null && String(infoRaw).trim() !== "" &&
            Number.isFinite(infoNumber);
        const status = this.clubUnionStatus[clubId];
        const knownUnion = !!infoUnionId || !!(status && status.known && status.hasUnion);
        if(!knownUnion)
            return {visible:false,label:"",text:""};
        // 额度位统一显示本俱乐部额度；总群主的联盟池另在名字下面显示。
        const fen = infoKnown ? infoNumber :
            (status && status.isOwner !== true && status.quotaFen !== undefined &&
                Number.isFinite(Number(status.quotaFen)) ? Number(status.quotaFen) : undefined);
        if(fen === undefined)
            return {visible:false,label:"",text:""};
        const yuan = fen / 100;
        const text = Number.isInteger(yuan) ? String(yuan) : yuan.toFixed(2).replace(/\.?0+$/,"");
        return {visible:true,label:"额度",text};
    }
    private FormatFen(fen:any):string
    {
        const number = Number(fen);
        if(!Number.isFinite(number)) return "";
        const yuan = number / 100;
        return Number.isInteger(yuan) ? String(yuan) : yuan.toFixed(2).replace(/\.?0+$/,"");
    }
    /** 大厅额度条按设计稿显示千分位；非数字原样返回。 */
    private FormatThousand(text:string):string
    {
        const raw = String(text == null ? "" : text).trim();
        if(raw === "") return "--";
        const n = Number(raw.replace(/,/g,""));
        if(!Number.isFinite(n)) return raw;
        return n.toLocaleString("en-US");
    }
    /** 联盟池只对总群主显示（is_owner=1 的 union_quota）。 */
    private UnionPoolFen(clubId:string):number
    {
        const status = this.clubUnionStatus[clubId];
        if(!status || status.isOwner !== true || status.quotaFen === undefined)
            return undefined;
        const fen = Number(status.quotaFen);
        return Number.isFinite(fen) ? fen : undefined;
    }

    /** 登录/发现页补拉俱乐部信息：v2.1 回包带 union_id / union_apply / union_quota。 */
    private RequestClubInfo(clubId:string):void
    {
        if(!clubId) return;
        const account:any = GameDataManager.getAccount();
        if(!account || !account.guuid) return;
        const now = Date.now();
        if(now - (this.clubInfoAsked[clubId] || 0) < 5000) return;
        this.clubInfoAsked[clubId] = now;
        account.reqHallCommand(JSON.stringify({
            header:"查询_俱乐部_信息",club_id:clubId
        }),"p@club:info:" + clubId);
    }

    /**
     * 当前俱乐部生效的排行榜入口配置 key：
     * 已入盟读联盟 key（联盟统一设置），未入盟读俱乐部 key。
     * 联盟归属未知时返回空串——俱乐部信息没回来前不能按「未入盟」处理，
     * 否则独立俱乐部开过榜、后来入盟的，会拿残留的俱乐部 key 继续显示入口。
     */
    private LeaderboardEntryKey(clubId:string):string
    {
        if(!clubId)
            return "";
        const unionId = this.ResolveClubUnionId(clubId);
        if(unionId !== "")
            return LEADERBOARD_ENTRY_UNION_PREFIX + unionId;
        const info = this.clubDetails[clubId];
        const status = this.clubUnionStatus[clubId];
        if(!info && !(status && status.known))
            return "";
        return LEADERBOARD_ENTRY_CLUB_PREFIX + clubId;
    }

    /** 只切换「发现」页排行榜按钮的显隐，别的入口状态一律不动。 */
    private ApplyLeaderboardEntry(show:boolean):void
    {
        const node = Tool.GetChild(this.node,"Main/发现/排行榜");
        if(node && node.active !== show)
            node.active = show;
    }

    /**
     * 按当前俱乐部/联盟刷新排行榜入口。默认关闭：没有配置、查询失败、超时都不显示。
     * 切俱乐部、入盟/退盟、进入发现页都会调这里；同 key 10 秒内不重复发哈希查询。
     */
    private RefreshLeaderboardEntry(force:boolean = false):void
    {
        const account:any = GameDataManager.getAccount();
        if(!account || !account.guuid)
            return;
        const clubId = this.ResolveRoomClub();
        if(!clubId)
        {
            this.leaderboardEntryActiveKey = "";
            this.ApplyLeaderboardEntry(false);
            return;
        }
        // 联盟归属决定读哪个 key，没拿到俱乐部信息就先补一次，回包后会自动重算。
        if(!this.clubDetails[clubId])
            this.RequestClubInfo(clubId);
        const key = this.LeaderboardEntryKey(clubId);
        if(key === "")
        {
            this.leaderboardEntryActiveKey = "";
            this.ApplyLeaderboardEntry(false);
            return;
        }
        this.leaderboardEntryActiveKey = key;
        this.ApplyLeaderboardEntry(this.leaderboardEntryValues[key] === true);
        const now = Date.now();
        if(!force && now - (this.leaderboardEntryAsked[key] || 0) < LEADERBOARD_ENTRY_ASK_INTERVAL)
            return;
        this.leaderboardEntryAsked[key] = now;
        this.leaderboardEntryPendingKey = key;
        this.unschedule(this.leaderboardEntryTimeoutHandler);
        this.scheduleOnce(this.leaderboardEntryTimeoutHandler,LEADERBOARD_ENTRY_TIMEOUT);
        ConfigManager.getInstance().GetOneHashKey(key,LEADERBOARD_ENTRY_CONTEXT_PREFIX + clubId);
    }

    /** 后台哈希查询回包：按 context/key 认领，只有仍对应当前俱乐部时才改按钮。 */
    private OnLeaderboardEntryHash(key:string,content:string,context:string):boolean
    {
        // Hall 可能把命令 context 拼成「P@排行榜入口_x」，按包含判断，两种形式都认。
        if(!context || context.indexOf(LEADERBOARD_ENTRY_CONTEXT_PREFIX) < 0)
            return false;
        if(key.indexOf(LEADERBOARD_ENTRY_CLUB_PREFIX) !== 0 &&
            key.indexOf(LEADERBOARD_ENTRY_UNION_PREFIX) !== 0)
            return false;
        const enabled = this.IsLeaderboardEntryOn(content);
        this.leaderboardEntryValues[key] = enabled;
        if(key === this.leaderboardEntryActiveKey)
        {
            this.leaderboardEntryPendingKey = "";
            this.unschedule(this.leaderboardEntryTimeoutHandler);
            this.ApplyLeaderboardEntry(enabled);
        }
        return true;
    }

    /** 兼容 1 / "1" / true / "True" / 开；其余（含空串）一律按关闭。 */
    private IsLeaderboardEntryOn(content:any):boolean
    {
        if(content === null || content === undefined)
            return false;
        const text = String(content).trim().toLowerCase();
        return text === "1" || text === "true" || text === "on" ||
            text === "yes" || text === "开" || text === "开启";
    }

    private RefreshClubList(requestDetails:boolean = true)
    {
        const page = Tool.GetChild(this.node,"Main/俱乐部");
        if(!page)
            return;
        const currentId = this.ResolveRoomClub();
        this.RequestClubUnionStatus(currentId,requestDetails);
        const joinedIds = this.GetMyClubIds();
        // 当前俱乐部固定排在第一位，其余保持原有关系顺序。
        const ids = currentId && joinedIds.indexOf(currentId) >= 0 ?
            [currentId].concat(joinedIds.filter(id=>id !== currentId)) : joinedIds;
        const list = Tool.GetChild(page,"俱乐部列表");
        const content = Tool.GetChild(list,"view/content");
        const template = content.getChildByName("俱乐部条目模板");
        for(const row of content.children.slice())
        {
            if(row !== template)
            {
                row.removeFromParent();
                row.destroy();
            }
        }
        // V10 条目高 150，三行 462（含顶部 12）；底部留独立提示行。
        const rowPitch = Math.max(150,template.height);
        content.height = Math.max(list.height,12 + ids.length * rowPitch);
        Tool.GetChild(page,"空状态").active = ids.length === 0;
        list.active = true;
        if(ids.length === 0)
            return;

        ids.forEach((id,index)=>{
            const row = cc.instantiate(template);
            row.name = "俱乐部条目_" + id;
            row.parent = content;
            row.setPosition(0,-12 - index * rowPitch);
            row.active = true;
            row.on("click",this.onButtonClickVirtual,this);
            const info = this.clubDetails[id];
            const name = info && info.club_name ? String(info.club_name) : "俱乐部 " + id;
            const agent = this.clubAgentInfo[id];
            const account = GameDataManager.getAccount();
            const ownerIds = String((account && account.club_make) || "").split(",");
            const isOwner = ownerIds.indexOf(id) >= 0 || !!(agent && Number(agent.is_creator) === 1);
            // 管理员（club_manage）只表示被创建者授权管理这家俱乐部，和创建者/代理是两个维度；
            // 身份牌优先级沿用「我的」卡片口径：创建者 > 管理员 > 合伙人。
            const manageIds = String((account && account.club_manage) || "").split(",");
            const isManager = !isOwner && manageIds.indexOf(id) >= 0;
            const isAgent = this.IsClubAgent(agent);
            const status = this.clubUnionStatus[id];
            const infoUnionId = String(info && info.union_id || "").trim();
            const statusUnionId = status && status.known && status.hasUnion ? String(status.unionId || "").trim() : "";
            // 俱乐部信息的 union_id 为权威归属；额度查询失败/竞态不能把已入盟清掉。
            const unionId = infoUnionId || statusUnionId;
            const unionName = String((status && status.unionName) ||
                (info && (info.union_name || info.unionName)) || this.CachedUnionName(unionId) || "").trim();
            const nameLabel = row.getChildByName("俱乐部名称");
            if(nameLabel)
            {
                // 联盟俱乐部显示「俱乐部名(联盟名)」；名称未回来时先显示联盟号，避免卡片只剩一个图标。
                const suffix = unionName || (unionId ? "联盟" + unionId : "");
                const label = nameLabel.getComponent(cc.Label);
                label.string = unionId ? name + "(" + suffix + ")" : name;
                // 条目标题 36px；带联盟后缀时降到 32px，避免压住右侧身份牌。
                label.fontSize = unionId ? 32 : 36;
                label.lineHeight = unionId ? 36 : 40;
                label.overflow = cc.Label.Overflow.SHRINK;
            }
            const idLabel = row.getChildByName("俱乐部ID");
            if(idLabel)
            {
                const label = idLabel.getComponent(cc.Label);
                label.string = "ID " + id;
                label.overflow = cc.Label.Overflow.SHRINK;
            }
            const unionBadge = row.getChildByName("联盟徽记");
            if(unionBadge)
                unionBadge.active = unionId !== "";
            if(unionId)
                this.RequestClubUnionName(id);
            const gold = this.GetClubGold(id);
            const showGold = gold !== "";
            const goldLabel = row.getChildByName("俱乐部金币");
            if(goldLabel)
            {
                goldLabel.active = showGold;
                const label = goldLabel.getComponent(cc.Label);
                label.string = showGold ? gold : "";
                label.overflow = cc.Label.Overflow.SHRINK;
            }
            const goldCaption = row.getChildByName("金币标题");
            if(goldCaption)
                goldCaption.active = showGold;
            const goldIcon = row.getChildByName("金币图标容器");
            if(goldIcon)
                goldIcon.active = showGold;
            const unionQuota = this.UnionQuotaDisplay(id);
            const quotaLabel = row.getChildByName("额度");
            if(quotaLabel)
            {
                // 额度只对创建者/有额度权限的俱乐部显示；成员不占位，和旧逻辑保持一致。
                quotaLabel.active = unionQuota.visible;
                const label = quotaLabel.getComponent(cc.Label);
                label.string = unionQuota.visible ? "额度 " + unionQuota.text : "";
                label.overflow = cc.Label.Overflow.SHRINK;
            }
            const poolFen = this.UnionPoolFen(id);
            const poolLabel = row.getChildByName("联盟池");
            if(poolLabel)
            {
                // 联盟池只给总群主；普通成员不显示，和旧逻辑保持一致。
                const showPool = poolFen !== undefined;
                poolLabel.active = showPool;
                const label = poolLabel.getComponent(cc.Label);
                label.string = showPool ? "联盟池 " + this.FormatFen(poolFen) : "";
                label.overflow = cc.Label.Overflow.SHRINK;
            }
            // 邀请码每人都展示：代理/老板显示自己的码，普通成员回包里带的就是他上级的码（服务端口径）。
            // 未回包时不伪造占位，保持旧版“没有就不显示”的逻辑。
            const agentCode = agent && agent.invite_code ? String(agent.invite_code).trim() : "";
            const infoCode = info && info.invite_code ? String(info.invite_code).trim() : "";
            const inviteCode = agentCode || infoCode;
            const inviteLabel = row.getChildByName("邀请码");
            if(inviteLabel)
            {
                const label = inviteLabel.getComponent(cc.Label);
                label.string = inviteCode ? "邀请码 " + inviteCode : "";
                label.overflow = cc.Label.Overflow.SHRINK;
            }
            const inviteIcon = row.getChildByName("邀请码图标");
            if(inviteIcon)
                inviteIcon.active = inviteCode !== "";
            // 左侧是该俱乐部创建者的真实头像，不再固定显示皇冠徽记。
            const ownerId = this.ClubOwnerId(id) ||
                (info && String(info.club_owner || info.owner_guuid || info.owner_id || "").trim()) ||
                (isOwner && account ? String(account.guuid || "") : "");
            const avatarNode = row.getChildByName("头像") || row.getChildByName("徽记");
            const avatar = avatarNode ? avatarNode.getComponent(cc.Sprite) : null;
            if(avatar)
            {
                // 先清掉模板里的皇冠占位，避免加载真实头像前闪一下错误图标。
                avatar.spriteFrame = null;
                if(ownerId)
                    ImageManager.getInstance().BindPlayerListAvatar(ownerId,avatar);
                else
                    ImageManager.getInstance().SetLocalAvatar(avatar,"1");
            }
            const role = isOwner ? (unionId ? (status && status.isOwner === true ? "大盟主" : "盟主") : "群主") :
                isAgent ? "合伙人" : "";
            const playerBase = row.getComponent(cc.Sprite);
            if(playerBase)
                playerBase.enabled = true;
            // V10 行底由 row 自身承担；身份牌只在有角色时显示，普通成员不占位。
            // V10 行底由 row 自身承担；旧 V8 的 690×150 整卡底图必须保持隐藏，
            // 否则会把上一版的蓝色卡片重新盖到 V10 美术上。
            const roleBase = row.getChildByName("角色条目底图");
            if(roleBase)
                roleBase.active = false;
            // 身份底与身份字必须同显同隐；成员按旧逻辑不占位，避免留下一个空徽章。
            const roleBadge = row.getChildByName("身份底");
            if(roleBadge)
                roleBadge.active = role !== "";
            const roleLabel = row.getChildByName("身份");
            if(roleLabel)
            {
                roleLabel.active = role !== "";
                const label = roleLabel.getComponent(cc.Label);
                label.string = role;
                roleLabel.color = isOwner ? cc.color(255,239,206) :
                    isAgent ? cc.color(255,224,185) : cc.color(216,202,184);
            }
            // 「我是这家俱乐部的管理员」仍是独立标记，不占身份牌；管理员兼合伙人/群主时两者同时显示。
            // 齿轮图标已右移，避开最右侧箭头。
            const adminIcon = row.getChildByName("管理员图标");
            if(adminIcon)
                adminIcon.active = isManager;
            console.log("[俱乐部列表]",id,"club_manage=",String((account && account.club_manage) || ""),
                "isManager=",isManager,"图标=",!!adminIcon);
            if(requestDetails && !info)
            {
                // 统一走 RequestClubInfo 的 5 秒节流，避免多入口/连续推送重复补拉同一俱乐部。
                this.RequestClubInfo(id);
            }
            if(requestDetails && !agent)
            {
                // 走统一节流：以前这里每次都直发，代理信息又因为路由名不对收不回来，
                // 于是「发查询→空回包→再发」无限循环，控制台被刷满。
                this.RequestCurrentClubAgent(id);
            }
        });
        list.getComponent(cc.ScrollView).scrollToTop(0);
    }

    private HandleClubUnionAction(action:"create"|"join"):void
    {
        if(action === "create")
            this.OpenCreateUnionDialog();
        else
            this.OpenJoinUnionDialog();
    }

    /**
     * 游戏设置入口：只有两种身份可见（2026-11-18 A3 第二次修正）。
     * ① 当前俱乐部所属联盟的总群主（大盟主）；
     * ② 当前俱乐部确认未加入联盟，且我是这家俱乐部的创建者（群主）。
     * 已入盟的盟主一律不显示——联盟是别人办的，游戏设置归联盟创始人管。
     * 判定必须落到「当前俱乐部 / 当前联盟」这一级：多俱乐部账号（一家盟主 + 一家大盟主）里，
     * 旧写法扫账号级「任意一个 status.isOwner===true」就把入口亮出来了，选中的明明是盟主那家；
     * 首次进大厅时另一家的 is_owner=1 还没回包所以藏对了，点进「我的」补查回包后 1 秒内又冒出来。
     * 这里与「上下分记录」「钻石池消耗」统一用 IsUnionOwnerOfClub，口径一致。
     * 联盟归属未知时一律藏，只补查不猜（known=false 的失败兜底不算结论）。
     */
    private RefreshGameSettingsEntry():void
    {
        const entry = Tool.GetChild(this.node,"Main/发现/游戏设置入口");
        if(!entry)
            return;
        const clubId = this.ResolveRoomClub();
        let show = false;
        if(clubId)
        {
            const union:any = this.clubUnionStatus[clubId];
            const unionId = this.ResolveClubUnionId(clubId);
            const unionKnown = !!(union && union.known) || unionId !== "";
            const hasUnion = unionId !== "" || !!(union && union.known && union.hasUnion);
            // 只认当前俱乐部所在的这个联盟；别的俱乐部（哪怕是我自己办的联盟）不参与判断。
            const unionOwner = this.IsUnionOwnerOfClub(clubId);
            show = unionKnown && (unionOwner || (!hasUnion && this.IsClubCreator(clubId)));
            if(!unionKnown)
            {
                const asked = this.clubUnionAsked[clubId] || 0;
                // 接口失败时不每秒重试，30 秒补一次，等回包再定。
                if(Date.now() - asked >= 30000)
                    this.RequestClubUnionStatus(clubId,false);
            }
        }
        if(entry.active !== show)
            entry.active = show;
    }

    private IsClubCreator(clubId:string):boolean
    {
        const account:any = GameDataManager.getAccount();
        if(!account || !clubId)
            return false;
        const ids = String(account.club_make || "").split(",").map(id=>id.trim());
        if(ids.indexOf(clubId) >= 0)
            return true;
        const agent = this.clubAgentInfo[clubId];
        return !!agent && Number(agent.is_creator) === 1;
    }

    private CanOpenUnionAction(showMessage:boolean = true):boolean
    {
        const clubId = this.ResolveRoomClub();
        if(!clubId || !this.IsClubCreator(clubId))
        {
            if(showMessage)
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"只有当前俱乐部创建者可以操作联盟！");
            return false;
        }
        const status = this.clubUnionStatus[clubId];
        if(!status || !status.known)
        {
            this.RequestClubUnionStatus(clubId,true);
            if(showMessage)
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"正在查询联盟状态，请稍后再试！");
            return false;
        }
        if(status.hasUnion)
        {
            if(showMessage)
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"当前俱乐部已经加入联盟！");
            return false;
        }
        return true;
    }

    private OpenCreateUnionDialog():void
    {
        if(!this.CanOpenUnionAction())
            return;
        this.clubCreateDialogMode = "union";
        this.unionCreateName = "";
        this.SetCreateDialogText("union");
        Tool.GetChild(this.node,"创建俱乐部弹窗/面板/名称输入").getComponent(cc.EditBox).string = "";
        this.RefreshUnionCreateCostHint();
        this.node.getChildByName("创建俱乐部弹窗").active = true;
    }

    private SetCreateDialogText(mode:"club"|"union"):void
    {
        const union = mode === "union";
        const values:{[path:string]:string} = union ? {
            "创建俱乐部弹窗/面板/标题底/标题":"创建联盟",
            "创建俱乐部弹窗/面板/名称标题":"联盟名称",
            "创建俱乐部弹窗/面板/名称输入/PLACEHOLDER_LABEL":"请输入联盟名称",
            "创建俱乐部弹窗/面板/确认创建俱乐部/确定文字":"确认创建联盟",
            "创建俱乐部弹窗/面板/说明":"创建后您将成为大盟主"
        } : {
            "创建俱乐部弹窗/面板/标题底/标题":"创建俱乐部",
            "创建俱乐部弹窗/面板/名称标题":"俱乐部名称",
            "创建俱乐部弹窗/面板/名称输入/PLACEHOLDER_LABEL":"请输入俱乐部名称",
            "创建俱乐部弹窗/面板/确认创建俱乐部/确定文字":"确认创建",
            "创建俱乐部弹窗/面板/说明":"创建后可邀请好友加入"
        };
        Object.keys(values).forEach(path=>{
            const node = Tool.GetChild(this.node,path);
            const label = node && node.getComponent(cc.Label);
            if(label) label.string = values[path];
        });
    }

    private RefreshUnionCreateCostHint():void
    {
        const node = Tool.GetChild(this.node,"创建俱乐部弹窗/面板/费用提示");
        const label = node == null ? null : node.getComponent(cc.Label);
        if(label == null)
            return;
        const cost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CREATE_UNION);
        const account = GameDataManager.getAccount();
        const stone = account == null || account.stone == null ? 0 : Number(account.stone);
        if(cost <= 0)
        {
            label.string = "创建联盟免费";
            node.color = new cc.Color(244,224,191);
        }
        else if(stone < cost)
        {
            label.string = "创建联盟需消耗" + cost + "钻石，当前余额" + stone + "，钻石不足";
            node.color = new cc.Color(230,151,122);
        }
        else
        {
            label.string = "创建联盟需消耗" + cost + "钻石（当前余额" + stone + "）";
            node.color = new cc.Color(244,224,191);
        }
    }

    private CreateUnion():void
    {
        if(!this.CanOpenUnionAction())
            return;
        const edit = Tool.GetChild(this.node,"创建俱乐部弹窗/面板/名称输入").getComponent(cc.EditBox);
        const name = edit.string.trim();
        if(!name)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入联盟名称！");
            return;
        }
        const cost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CREATE_UNION);
        if(cost > 0)
        {
            const account:any = GameDataManager.getAccount();
            const stone = account == null || account.stone == null ? 0 : Number(account.stone);
            if(stone < cost)
            {
                this.RefreshUnionCreateCostHint();
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "钻石不足" + cost + "，无法创建联盟！");
                return;
            }
        }
        const clubId = this.ResolveRoomClub();
        this.unionCreateCostPending = cost;
        this.unionCreateClubId = clubId;
        this.unionCreateName = name;
        this.unionCreatePushReceived = false;
        this.SendClubCommand({header:"创建_联盟",club_id:clubId,
            union_name:name,context:"club:union:create:" + clubId},"union:create:" + clubId);
    }

    private OpenJoinUnionDialog():void
    {
        if(!this.CanOpenUnionAction())
            return;
        this.clubJoinDialogMode = "union";
        this.clubInputId = "";
        this.SetJoinDialogText("union");
        this.RefreshClubIdDisplay();
        this.node.getChildByName("加入俱乐部弹窗").active = true;
    }

    private SetJoinDialogText(mode:"club"|"union"):void
    {
        const union = mode === "union";
        const title = Tool.GetChild(this.node,"加入俱乐部弹窗/面板/标题底/标题");
        if(title && title.getComponent(cc.Label)) title.getComponent(cc.Label).string = union ? "加入联盟" : "加入俱乐部";
        const inputLabel = Tool.GetChild(this.node,"加入俱乐部弹窗/面板/俱乐部ID输入框/俱乐部ID显示");
        if(inputLabel && inputLabel.getComponent(cc.Label)) inputLabel.getComponent(cc.Label).string = union ? "请输入联盟号" : "请输入邀请码";
        const confirm = Tool.GetChild(this.node,"加入俱乐部弹窗/面板/申请加入俱乐部/确定文字");
        if(confirm && confirm.getComponent(cc.Label)) confirm.getComponent(cc.Label).string = union ? "申请加入联盟" : "申请加入俱乐部";
    }

    private JoinUnion():void
    {
        if(!/^\d{6}$/.test(this.clubInputId))
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入6位联盟号！");
            return;
        }
        if(!this.CanOpenUnionAction())
            return;
        const clubId = this.ResolveRoomClub();
        this.unionJoinPendingClubId = clubId;
        this.unionJoinPendingUnionId = this.clubInputId;
        this.SendClubCommand({header:"申请_加入_联盟",club_id:clubId,union_id:this.clubInputId,
            context:"club:union:join:" + clubId},"union:join:" + clubId);
    }

    private RefreshClubIdDisplay()
    {
        const node = Tool.GetChild(this.node,"加入俱乐部弹窗/面板/俱乐部ID输入框/俱乐部ID显示");
        const label = node.getComponent(cc.Label);
        label.string = this.clubInputId || (this.clubJoinDialogMode === "union" ? "请输入联盟号" : "请输入邀请码");
        // 空状态显示弱化占位色，输入后切回象牙白数字。
        node.color = this.clubInputId ? new cc.Color(255,241,216) : new cc.Color(190,154,116);
    }

    private SendClubCommand(request:any,context:string)
    {
        if(this.clubCommandBusy)
            return;
        this.clubCommandBusy = true;
        this.unschedule(this.clubCommandTimeoutHandler);
        this.scheduleOnce(this.clubCommandTimeoutHandler,10);
        GameDataManager.getAccount().reqHallCommand(JSON.stringify(request),"p@club:" + context);
    }

    /**
     * 刷新「创建俱乐部」弹窗里的费用提示（要花多少钻、余额够不够）。
     * 价格走后台「钻石消费价格」页，未配置时用 ConfigManager 内置默认（10000 钻）。
     */
    private RefreshClubCreateCostHint()
    {
        const node = Tool.GetChild(this.node,"创建俱乐部弹窗/面板/费用提示");
        const label = node == null ? null : node.getComponent(cc.Label);
        if(label == null)
            return;
        const nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CREATE_CLUB);
        const account = GameDataManager.getAccount();
        const nStone = account == null || account.stone == null ? 0 : Number(account.stone);
        if(nCost <= 0)
        {
            label.string = "创建免费";
            node.color = new cc.Color(244,224,191);
        }
        else if(nStone < nCost)
        {
            label.string = "创建需消耗" + nCost + "钻石，当前余额" + nStone + "，钻石不足";
            node.color = new cc.Color(230,151,122);
        }
        else
        {
            label.string = "创建需消耗" + nCost + "钻石（当前余额" + nStone + "）";
            node.color = new cc.Color(244,224,191);
        }
    }

    private CreateClub()
    {
        if(this.clubCreateDialogMode === "union")
        {
            this.CreateUnion();
            return;
        }
        const edit = Tool.GetChild(this.node,"创建俱乐部弹窗/面板/名称输入").getComponent(cc.EditBox);
        const name = edit.string.trim();
        if(!name)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入俱乐部名称！");
            return;
        }
        // 创建费＝后台「钻石消费价格」里的「创建俱乐部」（默认 10000 钻）。余额不够就地拦。
        const nCost = ConfigManager.getInstance().GetConsumeStone(ConfigManager.CONSUME_CREATE_CLUB);
        if(nCost > 0)
        {
            const account = GameDataManager.getAccount();
            const nStone = account == null || account.stone == null ? 0 : Number(account.stone);
            if(nStone < nCost)
            {
                this.RefreshClubCreateCostHint();
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "钻石不足" + nCost + "，无法创建俱乐部！");
                return;
            }
        }
        this.clubCreateCostPending = nCost;
        // ⚠️ 扣费排在「创建被服务端受理」之后：名字重复 / 超过 10 家这类失败是同步返回 0x301 的，
        //    先扣再创建会让玩家白扣一笔，所以顺序是「先创建、受理成功再扣」，见 ChargeClubCreateFee。
        // 创建成功后新俱乐部会通过 set_club_make 推送出现，届时自动设为默认俱乐部。
        this.MarkPendingDefaultClub();
        this.SendClubCommand({header:"创建_俱乐部",club_name:name,club_mode:"1"},"create");
    }

    /**
     * 创建请求受理后再扣钻石。扣费本身由服务端执行（`玩家_消费_命令` + `money_type=stone`），
     * 这里只负责发命令与提示。CreateClub 已经拦过一次余额，这里不再重复判断。
     */
    private ChargeClubCreateFee()
    {
        const nCost = this.clubCreateCostPending;
        if(nCost <= 0)
        {
            this.clubCreateCostPending = 0;
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                "创建请求已受理，俱乐部创建后会显示在列表中。");
            return;
        }
        // 弹窗在这一步已经关掉，玩家点不到「确认创建」，所以不需要再加防重复提交。
        const strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_CREATE_CLUB);
        this.clubChargeBusy = true;
        this.unschedule(this.clubChargeTimeoutHandler);
        this.scheduleOnce(this.clubChargeTimeoutHandler,8);
        GameDataManager.getAccount().reqHallCommand(strParam,"P@玩家_消费_命令_创建俱乐部");
    }

    /** 创建联盟受理后扣除默认/后台配置的联盟创建费。 */
    private ChargeUnionCreateFee():void
    {
        const nCost = this.unionCreateCostPending;
        if(nCost <= 0)
        {
            this.unionCreateCostPending = 0;
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"联盟创建请求已受理。");
            return;
        }
        const strParam = ConfigManager.getInstance().BuildConsumeStoneParam(ConfigManager.CONSUME_CREATE_UNION);
        this.unionChargeBusy = true;
        this.unschedule(this.unionChargeTimeoutHandler);
        this.scheduleOnce(this.unionChargeTimeoutHandler,8);
        GameDataManager.getAccount().reqHallCommand(strParam,"P@玩家_消费_命令_创建联盟");
    }

    private JoinClub()
    {
        // 新规则：凭 6 位邀请码入会，码里带俱乐部，不再单独输入俱乐部 ID。
        if(!/^\d{6}$/.test(this.clubInputId))
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请输入6位邀请码！");
            return;
        }
        // 审批通过后 set_club_join 推送出现新俱乐部，届时自动设为默认俱乐部。
        this.MarkPendingDefaultClub();
        this.SendClubCommand({header:"申请_加入_俱乐部",invite_code:this.clubInputId},"join");
    }

    private HandleClubHallCommand(nCode:number,param:string):boolean
    {
        if(param.indexOf("club:") < 0)
            return false;
        let response:any = null;
        try { response = JSON.parse(param); }
        catch(error) { Debug.Error("解析俱乐部回包失败：" + error); return false; }
        let context = response && response.context ? String(response.context) : "";
        if(context.indexOf("p@") === 0 || context.indexOf("P@") === 0)
            context = context.substr(2);
        // Hall 服务端会把回调标签拼到客户端 context 前面，例如：
        // 赠送_俱乐部_积分_club:gold:give-main:567671:718968。
        // 截出真正的 club context，确保 0x200/0x301 都能进入对应提示分支。
        const clubContextIndex = context.indexOf("club:");
        if(clubContextIndex > 0)
            context = context.substr(clubContextIndex);
        if(context.indexOf("club:") !== 0)
            return false;
        if(context.indexOf("club:stone:pool:") === 0)
        {
            // 专用余额查询是 onHallCommand 同步回包（不是 ClubStoneWater 推送）：
            // 成功 result={club_id,owner_stone}；失败（无权/代理数据加载中）保留旧缓存，不能当作余额 0。
            const match = context.match(/^club:stone:pool:([^:]+)/);
            const clubId = match ? match[1] : "";
            if(nCode === 0x200 && response.result && typeof response.result === "object")
                this.OnClubStonePoolBalance(response.result,context);
            else if(nCode !== 0x200 && clubId !== "")
                this.clubStonePoolBalanceContexts[clubId] = "";
            return true;
        }
        if(context.indexOf("club:info:") === 0)
        {
            const id = context.substr("club:info:".length);
            if(nCode === 0x200 && response.result && response.result.club_id)
            {
                const result:any = response.result;
                const oldInfo = this.clubDetails[id];
                if(oldInfo)
                {
                    const has=Object.prototype.hasOwnProperty;
                    // union_id 一旦有值不会回到空；旧服务端/竞态下回包可能缺字段或给空串，不能把已入盟清掉。
                    const knownUnion = this.ResolveClubUnionId(id) || String(oldInfo.union_id || "").trim();
                    if(!has.call(result,"union_id") || (!String(result.union_id || "").trim() && knownUnion))
                        result.union_id = knownUnion;
                    if(!has.call(result,"union_name") && oldInfo.union_name)
                        result.union_name = oldInfo.union_name;
                    if(!has.call(result,"union_apply") && oldInfo.union_apply)
                        result.union_apply = oldInfo.union_apply;
                    if(!has.call(result,"union_quota") && oldInfo.union_quota !== undefined)
                        result.union_quota = oldInfo.union_quota;
                }
                this.clubDetails[id] = result;
                const unionId = String(result.union_id || "").trim();
                const unionName = String(result.union_name || result.unionName || "").trim();
                if(unionId && unionName)
                    this.RememberUnionName(unionId,unionName);
                if(unionId)
                    this.RequestClubUnionName(id);
                if(this.clubManagement) this.clubManagement.Refresh();
                this.RefreshDiscoveryClubFunds(false);
                this.RefreshClubList(false);
                // 俱乐部信息带回 union_id：入盟/未入盟决定排行榜入口读联盟 key 还是俱乐部 key。
                if(id === this.ResolveRoomClub())
                    this.RefreshLeaderboardEntry();
            }
            return true;
        }
        if(context.indexOf("club:agent:") === 0)
        {
            const id = context.substr("club:agent:".length);
            if(nCode === 0x200 && response.result && response.result.club_id)
                this.OnClubAgentInfo(response.result,undefined,false);
            // 代理信息的正式结果通过 ClubAgentInfo 推送，0x200 的同步结果通常为空。
            return true;
        }
        if(context.indexOf("club:union:name:") === 0)
        {
            const id = context.substr("club:union:name:".length);
            if(nCode === 0x200)
            {
                // 正式名称通常走 ClubMyUnion 推送；同步 result 也兼容处理。
                if(response.result || response.ClubMyUnion)
                    this.OnClubMyUnion(response);
            }
            else
            {
                // 盟主可能没有「我的联盟」权限；冷却 5 分钟，避免每次刷新都发无效请求。
                const error = this.GetHallCommandError(param,"");
                const notOwner = error.indexOf("总群主") >= 0 || error.indexOf("你还没有联盟") >= 0;
                // 明确非总群主冷却 5 分钟；网络/其它失败 10 秒后可重探，避免总群主被一次失败卡住。
                this.clubUnionNameAsked[id] = Date.now() + (notOwner ? 300000 : 10000);
                this.clubUnionNamePendingClubId = "";
                // 明确不是总群主时落 isOwner=false，避免把「大群主」和入盟申请按钮误显示给盟主。
                if(notOwner)
                {
                    const noUnion = error.indexOf("你还没有联盟") >= 0;
                    const status = this.clubUnionStatus[id];
                    // 创建成功或上一次「查询_我的_联盟」已确认 owner 时，单次失败不改身份。
                    if(!(status && status.ownerConfirmed))
                    {
                        if(status)
                        {
                            status.isOwner = false;
                            if(noUnion)
                            {
                                status.known = true;
                                status.hasUnion = false;
                                status.unionId = undefined;
                            }
                        }
                        else this.clubUnionStatus[id] = {known:true,hasUnion:!noUnion,isOwner:false};
                        // 确认不是总群主后立即收起「钻石池消耗」，不等下一次刷新。
                        this.RefreshClubFinanceMenuVisibility();
                        if(this.clubManagement) this.clubManagement.Refresh();
                    }
                }
            }
            return true;
        }
        if(context.indexOf("club:union:status:") === 0)
        {
            const id = context.substr("club:union:status:".length);
            if(nCode === 0x200)
            {
                // 正式数据通常通过 ClubUnionQuota 推送；同步 result 也兼容处理。
                if(response.result || response.ClubUnionQuota)
                    this.OnClubUnionQuota(response);
            }
            else
            {
                const error = this.GetHallCommandError(param,"");
                // 新文档：俱乐部 union_id 一旦有值不会回到空。额度查询失败/竞态时不能用空结果覆盖已入盟状态。
                const existing = this.ResolveClubUnionId(id);
                const previous = this.clubUnionStatus[id];
                if(existing)
                {
                    this.clubUnionStatus[id] = {known:true,hasUnion:true,unionId:existing,
                        unionName:(previous && previous.unionName) || this.CachedUnionName(existing) || undefined,
                        isOwner:previous ? previous.isOwner : undefined};
                }
                else if(error.indexOf("你还没有联盟") >= 0)
                    this.clubUnionStatus[id] = {known:true,hasUnion:false,isOwner:false};
                else
                    this.clubUnionStatus[id] = {known:false,hasUnion:false,isOwner:false};
                // 身份结论变化（尤其「你还没有联盟」）要立即重算入口可见性。
                this.RefreshClubFinanceMenuVisibility();
                if(this.clubManagement) this.clubManagement.Refresh();
            }
            return true;
        }
        if(context.indexOf("club:gold:water:") === 0)
        {
            // 查询接口的同步回包通常只有空壳，列表由 ClubGoldWater 推送；
            // 若服务端直接把列表放进 result，也在这里兼容显示。
            if(nCode === 0x200 && response.result)
                this.OnClubGoldWaterList(JSON.stringify(response.result));
            else if(nCode !== 0x200 && context === this.clubGoldWaterRequestContext)
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    this.GetHallCommandError(param,"俱乐部金币流水查询失败，请稍后重试！"));
            return true;
        }
        if(context.indexOf("club:gold:give-main:") === 0)
        {
            if(!this.clubGoldGiftPending)
                return true;
            this.clubGoldGiftPending = false;
            if(nCode === 0x200 || nCode === 0x500)
            {
                this.ClearGiftInputs();
                this.RefreshDiscoveryClubFunds(false);
                if(this.clubManagement) this.clubManagement.Refresh();
                this.GetAllExchangeInfo(0);
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"俱乐部金币赠送成功！");
            }
            else
            {
                this.ShowClubGoldGiftError(this.GetHallCommandError(param,"俱乐部金币赠送失败，请稍后重试！"));
            }
            return true;
        }
        if(context.indexOf("club:gold:add-record:") === 0)
        {
            // 赠送记录现在查「查询_俱乐部_积分流水」：列表由 ClubGoldWater 异步推送，
            // 同步回包通常只有空壳；若服务端把列表塞进同步 result，也在这里立刻显示。
            if(nCode === 0x200 && response.result)
                this.OnClubGoldWaterList(JSON.stringify(response.result));
            else if(nCode !== 0x200)
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    this.GetHallCommandError(param,"赠送记录查询失败，请稍后重试！"));
            return true;
        }
        const isUnionCreate = context.indexOf("club:union:create:") === 0;
        const isUnionJoin = context.indexOf("club:union:join:") === 0;
        if(context !== "club:create" && context !== "club:join" && !isUnionCreate && !isUnionJoin)
            return false;
        this.unschedule(this.clubCommandTimeoutHandler);
        this.clubCommandBusy = false;
        if(nCode !== 0x200)
        {
            // 命令没被受理就不会有新俱乐部出现，撤掉待切换标记，避免以后误切默认俱乐部。
            this.CancelPendingDefaultClub();
            // 名字重复 / 超过 10 家都在这里同步失败，没受理就不扣费。
            if(isUnionCreate)
                this.unionCreateCostPending = 0;
            else if(isUnionJoin)
            {
                this.unionJoinPendingClubId = "";
                this.unionJoinPendingUnionId = "";
            }
            else
                this.clubCreateCostPending = 0;
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                this.GetHallCommandError(param,isUnionCreate ? "创建联盟失败！" :
                    isUnionJoin ? "申请加入联盟失败！" :
                    context === "club:create" ? "创建俱乐部失败！" : "申请加入俱乐部失败！"));
            return true;
        }
        if(isUnionCreate)
        {
            const clubId = context.substr("club:union:create:".length);
            this.unionCreateClubId = clubId;
            // ClubUnionCreate 推送通常晚于同步回包；这里保留已有状态，别把推送写入的名称覆盖掉。
            const previous = this.clubUnionStatus[clubId] || {};
            this.clubUnionStatus[clubId] = {known:true,hasUnion:true,isOwner:true,
                unionId:previous.unionId,unionName:previous.unionName || this.unionCreateName || undefined};
            this.node.getChildByName("创建俱乐部弹窗").active = false;
            this.clubCreateDialogMode = "club";
            this.SetCreateDialogText("club");
            this.ChargeUnionCreateFee();
        }
        else if(isUnionJoin)
        {
            const clubId = context.substr("club:union:join:".length) || this.unionJoinPendingClubId;
            if(clubId)
            {
                if(!this.clubDetails[clubId])
                    this.clubDetails[clubId] = {club_id:clubId,club_name:""};
                // 新文档用 union_apply 表示审核中的联盟码；只用于状态展示，不再隐藏创建/加入入口。
                this.clubDetails[clubId].union_apply = this.unionJoinPendingUnionId;
            }
            this.unionJoinPendingClubId = "";
            this.unionJoinPendingUnionId = "";
            this.node.getChildByName("加入俱乐部弹窗").active = false;
            this.clubJoinDialogMode = "club";
            if(this.clubManagement) this.clubManagement.Refresh();
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"加入联盟申请已提交，请等待大盟主审批。");
        }
        else if(context === "club:create")
        {
            this.node.getChildByName("创建俱乐部弹窗").active = false;
            // 受理成功才扣费，提示语由扣费回包给出（带真实扣费金额）。
            this.ChargeClubCreateFee();
        }
        else
        {
            this.node.getChildByName("加入俱乐部弹窗").active = false;
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"加入申请已提交，请等待俱乐部管理员审批。");
        }
        this.RefreshClubList();
        return true;
    }

    public onHallCommand(nCode:number, param:string)
    {
        if(param && param.indexOf("ClubAgentInfo") >= 0)
        {
            this.OnClubAgentInfo(param,undefined,false);
            return;
        }
        if(param && this.HandleRoomDissolveHallCommand(nCode,param))
            return;
        if(this.HandleClubHallCommand(nCode,param))
            return;
        const isUnionCreateChargeReply = param.indexOf("玩家_消费_命令_创建联盟") >= 0 ||
            (this.unionChargeBusy && param.indexOf("玩家_消费_命令") >= 0 && param.indexOf("创建联盟") >= 0);
        if(isUnionCreateChargeReply)
        {
            const nCharged = this.unionCreateCostPending;
            this.unionCreateCostPending = 0;
            this.unschedule(this.unionChargeTimeoutHandler);
            this.unionChargeBusy = false;
            if(nCode == 0x200)
            {
                if(!this.unionCreatePushReceived)
                    UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                        nCharged > 0 ? "创建联盟成功，已扣除" + nCharged + "钻石。" : "创建联盟成功！");
            }
            else
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "联盟已创建，但钻石扣除失败：" + this.GetHallCommandError(param,"未知原因") + "。请联系客服处理！");
            }
            return;
        }
        const isClubCreateChargeReply = param.indexOf("玩家_消费_命令_创建俱乐部") >= 0 ||
            (this.clubChargeBusy && param.indexOf("玩家_消费_命令") >= 0 && param.indexOf("创建俱乐部") >= 0);
        if(isClubCreateChargeReply)
        {
            const nCharged = this.clubCreateCostPending;
            this.clubCreateCostPending = 0;
            this.unschedule(this.clubChargeTimeoutHandler);
            this.clubChargeBusy = false;
            if(nCode == 0x200)
            {
                if(nCharged <= 0)
                    return;
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "创建请求已受理，已扣除" + nCharged + "钻石，俱乐部创建后会显示在列表中。");
            }
            else
            {
                // 创建本身已被受理，这里只失败在扣费：不能装作成功，交给客服对账最稳。
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    "创建请求已受理，但钻石扣除失败：" + this.GetHallCommandError(param,"未知原因")
                    + "。请联系客服处理！");
            }
            return;
        }
        const isAvatarChargeReply = param.indexOf("玩家_消费_命令_换头像") >= 0 ||
            (this.avatarChargeBusy && param.indexOf("玩家_消费_命令") >= 0 && param.indexOf("换头像") >= 0);
        if(isAvatarChargeReply)
        {
            let profileName = this.pendingPaidProfileName;
            let avatarIndex = this.pendingPaidAvatarIndex;
            this.FinishAvatarChargeRequest();
            if(nCode == 0x200)
            {
                if(ImageManager.getInstance().IsAvatarIndex(avatarIndex))
                {
                    this.pendingPaidProfileName = "";
                    this.pendingPaidAvatarIndex = "";
                    this.ApplyProfileChange(profileName,avatarIndex);
                    // 提示里报本次实际扣的钻石数（后台可配，别再写死"10元"）
                    let nCharged = this.pendingPaidAvatarCost;
                    this.pendingPaidAvatarCost = 0;
                    UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                        nCharged > 0 ? ("头像修改成功，已扣除" + nCharged + "钻石！") : "头像修改成功！");
                }
            }
            else
            {
                this.pendingPaidAvatarCost = 0;
                Tool.GetChild(this.node,"确定修改个人信息").active = false;
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                    this.GetHallCommandError(param,"头像修改失败，未完成扣费，请稍后重试！"));
            }
        }
        else if(param.indexOf("修改_玩家_登录密码")>=0 || param.indexOf("修改_玩家_交易密码")>=0)
        {
            const isTradePassword = param.indexOf("修改_玩家_交易密码")>=0;
            // 初始化交易密码 Prefab 自己发命令，回包也由它收尾，这里只做转发，避免重复提示。
            const initPanel = isTradePassword ? this.GetInitTradePasswordPanel() : null;
            if(initPanel != null)
            {
                if(nCode == 0x200)
                    this.bNeedInitJYPwd = false;
                initPanel.OnSubmitResult(nCode,param);
                return;
            }
            if (nCode == 0x200)
            {
                if(isTradePassword)
                {
                    this.ClearTransactionPasswordInputs();
                    this.bNeedInitJYPwd = false;
                }
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, "修改密码成功！");                
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
        else if(param.indexOf("提取_玩家_代金券")>=0)
        {
            if (nCode == 0x200)
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                let content = data["LetPaperToGold"]["prompt"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, content);                
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
        else if(param.indexOf("玩家_查询_VIP")>=0)
        {
            if (nCode == 0x200)
            {
                
                //更新vip信息
                let msg = JSON.parse(param);
                let data = msg["result"];
                if(data["is_vip"] == 1)
                {
                    let level = data["vip_level"].toString()
                    // V10 资料卡用右侧姓名行的一枚小号 VIP 牌，旧 V8 蓝底 VIP 大卡不再显示。
                    Tool.GetChild(this.node,"Main/我的/信息/VIP").active = false
                    const myVipPill = Tool.GetChild(this.node,"Main/我的/信息/V10VIP");
                    if(myVipPill != null)
                    {
                        myVipPill.active = true;
                        const myVipText = myVipPill.getChildByName("V10VIP文字");
                        if(myVipText != null)
                            myVipText.getComponent(cc.Label).string = "VIP " + level;
                    }
                    this.LayoutMyNameRow();
                    const lobbyVip = Tool.GetChild(this.node,"Main/发现/资料卡/VIP文字");
                    if(lobbyVip != null)
                    {
                        lobbyVip.active = true;
                        lobbyVip.getComponent(cc.Label).string = "VIP " + level;
                    }
                }
                else
                {
                    Tool.GetChild(this.node,"Main/我的/信息/VIP").active = false
                    const myVipPillOff = Tool.GetChild(this.node,"Main/我的/信息/V10VIP");
                    if(myVipPillOff != null) myVipPillOff.active = false;
                    this.LayoutMyNameRow();
                    const lobbyVip = Tool.GetChild(this.node,"Main/发现/资料卡/VIP文字");
                    if(lobbyVip != null) lobbyVip.active = false;
                }
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, data["error"]);
            }
        }
        else if(param.indexOf("校验_玩家_交易密码")>=0)
        {
            if (nCode == 0x200)
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
               
                this.bNeedInitJYPwd = true
            }
            else
            {
                let msg = JSON.parse(param);
                let data = msg["result"];
                this.bNeedInitJYPwd = false
            }
        }

    }
    //查询资金流水
    public GetLiuShuiInfo(nPage:number = 0)
    {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return;

        const clubId = this.ResolveRoomClub();
        if(clubId !== "")
        {
            // §11.1：俱乐部积分流水必须按俱乐部查询，数据从 ClubGoldWater 异步推送。
            this.clubGoldWaterClubId = clubId;
            this.clubGoldWaterRequestContext = "club:gold:water:" + clubId + ":" + nPage;
            const strParam = JSON.stringify({
                header:"查询_俱乐部_积分流水",
                club_id:clubId,
                user_id:"",
                count:this.PAGE_PER_COUNT,
                page:nPage,
                context:this.clubGoldWaterRequestContext
            });
            account.reqHallCommand(strParam,"P@" + this.clubGoldWaterRequestContext);
            return;
        }

        // 无俱乐部时保留大厅平台金币的存量流水接口。
        this.clubGoldWaterClubId = "";
        this.clubGoldWaterRequestContext = "";
        const strParam = "{\"header\":\"查询_玩家_现金流水\",\"user_id\":\"" + account.guuid + "\",\"page\":\"" + nPage.toString() + "\",\"count\":\"" + this.PAGE_PER_COUNT + "\"}";
        account.reqHallCommand(strParam, "P@查询_玩家_现金流水");
    }

    //--------------------------------------------------------------------------
    // 群主钻石池
    //--------------------------------------------------------------------------
    private IsClubOwner(clubId:string):boolean
    {
        const id = clubId == null ? "" : String(clubId).trim();
        if(id === "")
            return false;
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return false;
        const guuid = String(account.guuid || "");
        if(guuid && String(account.club_make || "").split(",").map(x=>x.trim()).indexOf(id) >= 0)
            return true;
        const agent = this.clubAgentInfo[id];
        return !!(agent && Number(agent.is_creator) === 1);
    }

    /**
     * 「额度授权记录」入口的可见性：只有当前俱乐部的创建者才有授信流水可看。
     * 创建者再按联盟归属分身份——联盟总群主=大盟主、已入盟=盟主（两者都放行）；
     * 未入盟的群主、管理员/合伙人/普通成员一律不放行。
     * 联盟归属还没查回来时先对创建者放行，等 `查询_联盟_额度` 回包触发刷新后再纠正，
     * 避免查询失败把盟主的入口永久藏起来。
     */
    private CanViewQuotaGrantRecord(clubId:string):boolean
    {
        // 全局关闭俱乐部额度时，额度授信已整体停用，常用功能入口和点击兜底一起隐藏。
        if(!ConfigManager.getInstance().IsClubQuotaEnabled())
            return false;
        if(!this.IsClubOwner(clubId))
            return false;
        if(this.ResolveClubUnionId(clubId) !== "")
            return true;
        const status = this.clubUnionStatus[clubId];
        return !(status && status.known && !status.hasUnion);
    }

    /**
     * 我当总群主的联盟号（只在本次登录的内存里）。
     *
     * 联盟级入口（上下分记录 / 钻石池消耗 / 逃跑惩罚统计）必须按「当前俱乐部所属的联盟」
     * 判断，不能只看账号级「任一联盟 is_owner=1」：大盟主走到别人联盟的俱乐部里，
     * 那几个入口照样亮，而俱乐部级入口（我的成员 / 我的收益）按俱乐部身份全藏，
     * 界面看着像身份识别坏了（2026-11-16 反馈：在别人俱乐部「踩踩踩」里以为按钮丢了）。
     * 归属结论只放**本次登录的内存**，来源限定为服务端回包（`查询_联盟_额度` 的 is_owner /
     * `ClubUnionQuota` 推送）：权限类结论一律不落盘。旧版曾存 localStorage，换账号后残留，
     * 把大盟主的入口送给了后登录的合伙人（2026-11-18 a2 复现，清缓存后正常）。
     */
    private OwnedUnionIds():string[]
    {
        // 旧版把这条结论持久化在全局 key `unionOwned`；现在没人读它了，顺手把残留清掉。
        if(!this.ownedUnionLegacyCleared)
        {
            this.ownedUnionLegacyCleared = true;
            cc.sys.localStorage.removeItem("unionOwned");
        }
        return this.ownedUnionIds;
    }
    private RememberOwnedUnion(unionId:any,owned:boolean):void
    {
        const id = unionId == null ? "" : String(unionId).trim();
        // 未登录/断线重置期间不记：等下次查询回包再说。
        if(id === "" || GameDataManager.getAccount() == null)
            return;
        const index = this.ownedUnionIds.indexOf(id);
        if(owned && index < 0)
            this.ownedUnionIds.push(id);
        else if(!owned && index >= 0)
            this.ownedUnionIds.splice(index,1);
    }

    /**
     * 当前俱乐部的联盟是不是我自己当总群主的那个。
     * 判定来源只有服务端结论（本俱乐部 status / 本次登录确认过的联盟号），没有本机持久化。
     * 联盟归属还不知道时只对自己的俱乐部放行（不能一上来就把入口藏掉，等回包再纠正）。
     */
    private IsUnionOwnerOfClub(clubId:string):boolean
    {
        const id = clubId == null ? "" : String(clubId).trim();
        if(id === "")
            return false;
        const status = this.clubUnionStatus[id];
        if(status && status.isOwner === true)
            return true;
        // 服务端已经明确「不是总群主」时，别的俱乐部的结论不能翻盘。
        // `known=false` 是请求失败（网络/未知错误）的兜底写法，那里的 isOwner=false 不算结论，
        // 不能拿它去否决，否则大盟主一次请求失败入口就掉了。
        if(status && status.isOwner === false && status.known !== false)
            return false;
        const unionId = this.ResolveClubUnionId(id);
        if(unionId === "")
            return this.IsClubOwner(id);
        return this.OwnedUnionIds().indexOf(unionId) >= 0;
    }

    /**
     * 「上下分记录」入口可见性：只有大群主（当前俱乐部所在联盟的总群主）和盟主
     * （已入盟的俱乐部创建者）能看，管理员 / 合伙人 / 普通玩家一律不显示。
     */
    private CanViewUpDownRecord(clubId:string):boolean
    {
        if(this.IsUnionOwnerOfClub(clubId))
            return true;
        return this.CanViewQuotaGrantRecord(clubId);
    }

    /**
     * 「钻石池消耗」入口可见性：只给大群主（当前俱乐部所在联盟的总群主）。
     * 联盟归属未知时仍对俱乐部创建者放行，等 `查询_联盟_额度` / `查询_我的_联盟`
     * 的结论回来再纠正，避免大盟主入口被首屏状态藏掉。
     */
    private CanViewStonePoolCost(clubId:string):boolean
    {
        if(this.IsUnionOwnerOfClub(clubId))
            return true;
        if(!this.IsClubOwner(clubId))
            return false;
        const status = this.clubUnionStatus[clubId];
        return !(status && status.known && status.isOwner === false);
    }

    /**
     * 「逃跑惩罚统计」入口可见性：只给大盟主（当前俱乐部所在联盟的总群主）。
     * 与「钻石池消耗」同口径：联盟归属还没回包时先对俱乐部创建者放行，结论回来再纠正。
     */
    private CanViewEscapePenalty(clubId:string):boolean
    {
        return this.CanViewStonePoolCost(clubId);
    }

    /**
     * 刷新群主钻石池当前余额：走 2026-12-24 专用同步接口 `查询_俱乐部_钻石池余额`，
     * 不再把「查询_俱乐部_钻石流水」count=100 当余额探针。
     * 仅群主/管理者需要展示；失败保留旧缓存，不把加载中/无权限误写成 0。
     */
    public RequestClubStonePool(clubId:string,force:boolean = false):void
    {
        const id = clubId == null ? "" : String(clubId).trim();
        if(id === "" || !this.IsClubOwner(id))
            return;
        const now = Date.now();
        if(!force && now - (this.clubStonePoolAsked[id] || 0) < 15000)
            return;
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return;
        this.clubStonePoolAsked[id] = now;
        const context = "club:stone:pool:" + id + ":" + now;
        this.clubStonePoolBalanceContexts[id] = context;
        account.reqHallCommand(JSON.stringify({
            header:"查询_俱乐部_钻石池余额",
            club_id:id,
            context
        }),"P@" + context);
    }

    /** 专用余额接口成功回包：`result={club_id,owner_stone}`，单位个、0 为合法真实余额。 */
    private OnClubStonePoolBalance(result:any,context:string):void
    {
        if(!result || result.club_id === undefined || result.club_id === null)
            return;
        if(result.owner_stone === undefined || result.owner_stone === null)
            return;
        const valueText = String(result.owner_stone).trim();
        if(valueText === "")
            return;
        const value = Number(valueText);
        if(!isFinite(value))
            return;
        const id = String(result.club_id).trim();
        if(id === "")
            return;
        const contextMatch = context.match(/^club:stone:pool:([^:]+)/);
        if(contextMatch && contextMatch[1] !== id)
            return;
        const pending = this.clubStonePoolBalanceContexts[id] || "";
        if(pending !== "" && context !== "" && context !== pending)
            return;
        this.clubStonePoolBalanceContexts[id] = "";
        this.clubStonePools[id] = Math.max(0,Math.trunc(value));
        if(this.ResolveRoomClub() === id && this.clubManagement)
            this.clubManagement.Refresh();
    }

    private ClubOwnerId(clubId:string):string
    {
        const info = this.clubDetails[clubId];
        const owner = info && info.club_owner != null ? String(info.club_owner).trim() : "";
        if(owner !== "")
            return owner;
        const agent = this.clubAgentInfo[clubId];
        return agent && Number(agent.is_creator) === 1 ? String(agent.user_id || "").trim() : "";
    }

    /** ClubStoneWater 推送/同步回包：取日期最新的一条，读 remark 箭头后的池子数量。 */
    public OnClubStoneWater(raw:any, secondaryRaw?:any):void
    {
        if(secondaryRaw !== undefined && (typeof raw === "number" || typeof raw === "boolean"))
            raw = secondaryRaw;
        let data:any = raw;
        if(typeof data === "string")
        {
            try { data = JSON.parse(data); }
            catch(error) { return; }
        }
        if(data && data.result && !data.ClubStoneWater)
            data = data.result;
        if(data && data.ret_result && !data.ClubStoneWater)
            data = data.ret_result;
        if(data == null || !Array.isArray(data["ClubStoneWater"]))
            return;

        const rows = data["ClubStoneWater"];
        // 余额已改走专用同步接口；这里只被动兼容「钻石池消耗」流水页的 ClubStoneWater 推送，
        // 推送不带 club_id，只接受当前俱乐部且流水归属人确为该俱乐部群主的数据。
        const clubId = this.ResolveRoomClub();
        if(clubId === "" || !this.IsClubOwner(clubId))
            return;
        const ownerId = this.ClubOwnerId(clubId);
        const rowOwner = rows.length > 0 && rows[0] && rows[0].guuid != null ?
            String(rows[0].guuid).trim() : "";
        if(ownerId !== "" && rowOwner !== "" && ownerId !== rowOwner)
            return;

        if(rows.length === 0)
        {
            this.clubStonePools[clubId] = 0;
            if(this.clubManagement) this.clubManagement.Refresh();
            return;
        }

        let latest:any = rows[0];
        let latestTime = -Infinity;
        for(const row of rows)
        {
            const time = Date.parse(String(row && row.date || "").replace(" ","T"));
            if(!isFinite(time))
                continue;
            // 服务端按最新在前返回；同一秒可能连续扣多次（date 只到秒），
            // 必须用严格大于保留第一条，否则会取到同秒里较旧的一条，池余额显示偏大。
            if(time > latestTime)
            {
                latest = row;
                latestTime = time;
            }
        }
        const remark = latest == null || latest.remark == null ? "" : String(latest.remark);
        const parts = remark.split(/→|->/);
        const afterText = parts.length > 1 ? parts[parts.length - 1] : remark;
        const pool = Number(String(afterText).replace(/[^\d.-]/g,""));
        if(!isFinite(pool))
            return;

        this.clubStonePools[clubId] = Math.max(0,Math.trunc(pool));
        if(this.clubManagement) this.clubManagement.Refresh();
    }

    public ListPlayerCashWater(strMsg:string)
    {
        // 俱乐部页面只接受 ClubGoldWater，避免旧路由回包覆盖俱乐部积分流水。
        if(this.ResolveRoomClub() !== "")
            return;
        this.scrollLiushui.UpdateList(strMsg,"ListPlayerCashWater","金币流向对象",this.PAGE_PER_COUNT,this.setLiushuiItemInfo.bind(this));
    }

    /** 俱乐部积分流水推送：{"ClubGoldWater":[...]}。推送样例不带 club_id，按最近一次请求配对。 */
    public OnClubGoldWaterList(strMsg:any)
    {
        if(this.clubGoldWaterClubId === "")
            return;
        if(this.ResolveRoomClub() !== this.clubGoldWaterClubId)
            return;

        const payload = this.NormalizeClubGoldWaterList(strMsg);
        if(payload == null)
            return;
        // 「我的 → 赠送」记录和「资金明细」页现在都查这一条流水接口，
        // 按最近一次请求的 context 决定渲染到哪个列表。
        if(this.clubGoldWaterRequestContext.indexOf("club:gold:add-record:") === 0)
        {
            if(this.scrollExchangeInfo == null)
                return;
            // 成员表还没回来时对方 ID 会缺，先记住这份流水，补到名字后重放。
            if(this.clubGiftMemberContext !== "")
                this.clubGiftPendingPayload = payload;
            this.scrollExchangeInfo.UpdateList(payload,"ClubGoldWater","赠送记录对象",
                this.PAGE_PER_COUNT,this.setClubGiftRecordItemInfo.bind(this));
            return;
        }
        if(this.scrollLiushui == null)
            return;
        this.scrollLiushui.UpdateList(payload,"ClubGoldWater","金币流向对象",
            this.PAGE_PER_COUNT,this.setClubGoldWaterItemInfo.bind(this));
    }

    private NormalizeClubGoldWaterList(strMsg:any):string
    {
        if(strMsg == null || strMsg === "")
            return null;
        let data:any = strMsg;
        if(typeof strMsg === "string")
        {
            try { data = JSON.parse(strMsg); }
            catch(error) { return null; }
        }
        if(data == null || typeof data !== "object")
            return null;
        if(Array.isArray(data["ClubGoldWater"]))
            return JSON.stringify(data);
        const result = data["result"];
        if(result && Array.isArray(result["ClubGoldWater"]))
            return JSON.stringify(result);
        return null;
    }

    public setClubGoldWaterItemInfo(node:cc.Node,jItem:any)
    {
        node.active = true;

        const type = jItem["type"] == null ? "" : String(jItem["type"]);
        node.getChildByName("type").getComponent(cc.Label).string = type || "—";

        // §11.1 的 gold 是整数元，负数表示减少；不要沿用旧流水的 old_money/new_money。
        const gold = Number(jItem["gold"]);
        const validGold = !isNaN(gold) && isFinite(gold);
        const amount = validGold ? Math.trunc(gold) : 0;
        const countNode = node.getChildByName("count");
        countNode.getComponent(cc.Label).string = validGold ?
            (amount > 0 ? "+" + amount.toString() : amount.toString()) : "--";

        // 新接口返回 remark（前→后），对应列表中的「流向后」列；接口没有当前余额字段。
        const remark = jItem["remark"] == null ? "" : String(jItem["remark"]);
        node.getChildByName("now").getComponent(cc.Label).string = remark || "—";

        const date = jItem["date"] == null ? "" : String(jItem["date"]);
        const match = date.match(/^\d{4}[-\/]([0-9]{1,2})[-\/]([0-9]{1,2})[ T]([0-9]{1,2}):([0-9]{2})/);
        const month = match && match[1].length === 1 ? "0" + match[1] : match ? match[1] : "";
        const day = match && match[2].length === 1 ? "0" + match[2] : match ? match[2] : "";
        const hour = match && match[3].length === 1 ? "0" + match[3] : match ? match[3] : "";
        node.getChildByName("time").getComponent(cc.Label).string = match ?
            month + "/" + day + " " + hour + ":" + match[4] : date;

        const roomId = jItem["room_id"] == null ? "" : String(jItem["room_id"]).trim();
        const iconType = roomId !== "" || type === "带入" || type === "结算" ? "game" :
            (type === "添加积分" || type === "修改积分") ? "gift" :
            amount > 0 ? "in" : amount < 0 ? "out" : "";
        for(const key of ["in","out","gift","game"])
        {
            const icon = node.getChildByName("V8类型图标_" + key);
            if(icon != null) icon.active = key === iconType;
        }

        // 客户口径（2026-11-07 测试反馈）：红色 = 加分，绿色 = 减分，与旧实现相反。
        if(amount > 0)
            countNode.color = new cc.Color(255,90,72,255);
        else if(amount < 0)
            countNode.color = new cc.Color(167,231,29,255);
        else
            countNode.color = new cc.Color(239,225,194,255);
    }
    public setLiushuiItemInfo(node:cc.Node,jItem:any)
    {
        node.active = true;

        node.getChildByName("type").getComponent(cc.Label).string = jItem["option_type"];
        let oldBalance = Number(jItem["old_money"]);
        let newBalance = Number(jItem["new_money"]);
        let change = Number(jItem["add_money"]);
        if(!isNaN(oldBalance) && isFinite(oldBalance) && !isNaN(newBalance) && isFinite(newBalance))
            change = newBalance - oldBalance;

        let countNode = node.getChildByName("count");
        let countText = this.FormatCashWaterNumber(change);
        countNode.getComponent(cc.Label).string = change > 0 ? "+" + countText : countText;
        node.getChildByName("now").getComponent(cc.Label).string = this.FormatCashWaterNumber(newBalance);
        const date = jItem["date"] == null ? "" : jItem["date"].toString();
        const match = date.match(/^\d{4}[-\/]([0-9]{2})[-\/]([0-9]{2})[ T]([0-9]{2}):([0-9]{2})/);
        node.getChildByName("time").getComponent(cc.Label).string = match ?
            match[1]+"/"+match[2]+" "+match[3]+":"+match[4] : date;
        const type = jItem["option_type"] == null ? "" : jItem["option_type"].toString();
        // These server operation names are game transactions, too (same as the
        // management backend's transactionGameCondition).
        const gameOperations = ["带入", "打局", "结算", "芒皮", "揍芒", "休芒"];
        const iconType = type.indexOf("充值") >= 0 ? "in" : type.indexOf("提现") >= 0 ? "out" :
            (type.indexOf("赠送") >= 0 || type.indexOf("受赠") >= 0) ? "gift" :
            (type.indexOf("游戏") >= 0 || type.indexOf("牌局") >= 0 || gameOperations.indexOf(type) >= 0) ? "game" : "";
        for(const key of ["in","out","gift","game"])
        {
            const icon = node.getChildByName("V8类型图标_"+key);
            if(icon != null) icon.active = key === iconType;
        }

        // 客户口径（2026-11-07 测试反馈）：红色 = 加分，绿色 = 减分，与旧实现相反。
        if(change > 0)
        {
            countNode.color = new cc.Color(255,90,72,255);
        }
        else if(change < 0)
        {
            countNode.color = new cc.Color(167,231,29,255);
        }
        else
            countNode.color = new cc.Color(239,225,194,255);
    }

    private FormatCashWaterNumber(value:number):string
    {
        if(isNaN(value) || !isFinite(value))
            return "--";
        let rounded = Math.round(value * 100) / 100;
        if(Math.abs(rounded) < 0.005)
            rounded = 0;
        return rounded.toString();
    }

    public OnUserHashInfo(strMsg:string)
    {
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let info = data["UserHashInfo"];
        let strKey:string = info["key"];
        let strContent:string = info["content"];
        let context:string = info["context"];
        // 大厅排行榜入口的哈希回包（排行榜_俱乐部_/排行榜_联盟_），与公告等其它 key 互不影响。
        if(this.OnLeaderboardEntryHash(strKey == null ? "" : strKey,strContent == null ? "" : strContent,
            context == null ? "" : context))
            return;
        if(context === "大厅查询公告")
        {
            if(strContent!="")
            {
                UIManager.getInstance().showPanel("panelNotifyView",ShowPanelMode.Cover,strContent);
            }
        }
        else  if(context === "充值公告")
        {
            if(strContent!="")
            {
                UIManager.getInstance().showPanel("panelNotifyViewCZ",ShowPanelMode.Cover,strContent);
            }
        }
        else  if(context === "活动公告")
        {
            if(strContent!="")
            {
                UIManager.getInstance().showPanel("panelNotifyViewHD",ShowPanelMode.Cover,strContent);
            }
        }
        else if(context === "公告6")
        {
            this.SetScrollableAnnouncement("公告6",strContent==""?"":Tool.Base64Decode(strContent));
        }
        else if(context === "公告7")
        {
            Tool.GetChild(this.node,"公告7/list/view/content/msg").getComponent(cc.Label).string = strContent==""?"":Tool.Base64Decode(strContent);;
        }
        else if(context === "公告8")
        {
            this.SetScrollableAnnouncement("公告8",strContent==""?"":Tool.Base64Decode(strContent));
        }
        else if(context === "世界杯2")
        {
            if(strContent == "1")
            {
                UIManager.getInstance().showPanel("panelSJB",ShowPanelMode.Cover);
            }
            else
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,strContent);
            }
        }
    }

    /** 根据公告文字的实际换行高度刷新内容区，确保长公告可以完整滚动。 */
    private SetScrollableAnnouncement(panelName:string,message:string)
    {
        let list = Tool.GetChild(this.node,panelName+"/list");
        let content = list == null ? null : Tool.GetChild(list,"view/content");
        let messageNode = content == null ? null : content.getChildByName("msg");
        let label = messageNode == null ? null : messageNode.getComponent(cc.Label);
        let scrollView = list == null ? null : list.getComponent(cc.ScrollView);
        if(label == null || content == null || scrollView == null)
            return;

        message = Tool.NormalizeMultilineText(message);
        label.string = message;
        this.scheduleOnce(() =>
        {
            if(!cc.isValid(this.node) || !cc.isValid(label.node) || !cc.isValid(content))
                return;
            let forceUpdate = (label as any)._forceUpdateRenderData;
            if(typeof forceUpdate === "function")
                forceUpdate.call(label, true);
            // RESIZE_HEIGHT 会先根据620像素正文宽度算出自动换行后的真实高度；
            // 不能只按显式换行数回写，否则一段很长但没有换行符的公告会被压成一行。
            let explicitLineHeight = message.split("\n").length * label.lineHeight;
            label.node.height = Math.max(label.lineHeight, label.node.height, explicitLineHeight);
            let layout = content.getComponent(cc.Layout);
            if(layout != null && layout.enabled)
                layout.updateLayout();
            // 公告详情的高清背景与标题均已预制在Prefab中；这里只根据
            // 服务端正文长度扩展滚动范围，不在运行时生成或调整美术节点。
            const v7MessageTop = 25;
            const v7MessageBottomPadding = 30;
            const v7ViewportHeight = content.parent == null ?
                scrollView.node.height : content.parent.height;
            content.height = Math.max(
                v7ViewportHeight,
                v7MessageTop + label.node.height + v7MessageBottomPadding
            );
            scrollView.stopAutoScroll();
            scrollView.scrollToTop(0);
        },0);
    }
    public UserHash2Info(strMsg:string)
    {
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let info = data["UserHash2Info"];
        let strKey:string = info["key"];
        let strContent:string = info["content"];
        let context:string = info["context"];
        if(context === "查询_处罚记录")
        {
            
            Tool.GetChild(this.node,"公告7/list/view/content/msg").getComponent(cc.Label).string = Tool.Base64Decode(strContent);
            
        }
    }
    public set_client_status()
    {
        // 封号/解封状态变化统一交给 GameDataManager：封号会立刻断线并踢回登录界面（带封号文本）。
        GameDataManager.getInstance().set_client_status();
    }
    public AccountProp(strMsg:string)
    {
        let json = JSON.parse(strMsg);
        if(json == null)
            return;

        let context = json["context"];
        let result_name = json["result_name"];
        let result_value = json["result_value"];

        if(context === "名字查重")
        {
            let bCanChange = false;
            
            if(result_value.length <= 0)
            {
                bCanChange = true;
            }
            else if(result_value.length == 1)
            {
                if(result_value[0] == GameDataManager.getAccount().guuid)
                {
                    bCanChange = true;
                }
            }

            if(bCanChange)
            {
                if(Tool.GetChild(this.node,"修改个人信息").active)
                {
                    let strName = Tool.GetChild(this.node,"修改个人信息/昵称").getComponent(cc.EditBox).string;
                    if(strName == "")
                    {
                        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称不能为空！");
                        return; 
                    }
                    if(strName.length>10)
                    {
                        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称太长！");
                        return; 
                    }

                    //名字只能是中文数字英文
                    if(!strName.match(new RegExp('^[A-Za-z0-9\u3400-\u4DBF\u4E00-\u9FFF]+$')))
                    {
                        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"昵称只能使用中文、英文字母或数字！");
                        return; 
                    }

                    //是否选择头像
                    let imgName = Tool.GetChild(this.node,"修改个人信息/头像/name").getComponent(cc.Label).string;

                    if(imgName == "")
                    {
                       //UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"请选择头像");
                                   //是否选择头像
                        this.node.getChildByName("确定随机头像提示面板").active = true;
                        return; 
                    }
        
        
                    this.ApplyProfileChange(strName,imgName);
                }
                else if(Tool.GetChild(this.node,"修改个人信息2").active)
                {
                    let strName = Tool.GetChild(this.node,"修改个人信息2/昵称").getComponent(cc.EditBox).string;
                    let imgName = Tool.GetChild(this.node,"修改个人信息2/头像/name").getComponent(cc.Label).string;
                    let selectedAvatar = ImageManager.getInstance().NormalizeAvatarIndex(imgName);
                    let currentAvatar = this.EnsureAccountAvatar();
                    if(selectedAvatar != currentAvatar)
                    {
                        this.QueuePaidAvatarChange(strName,selectedAvatar);
                        return;
                    }
                    this.ApplyProfileChange(strName,selectedAvatar);
                }
            }
            else
            {
                UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"名字已被占用！");
            }
        }
    }

    //----------------------测试分布代码-------------------
    private MoveItemPos(item:cc.Node)
    {
        Tool.GetChild(this.node,"Main/我的/功能").active = false;

        let arrayPos = []
        //if(Number(strLevel)>=50)
       // {
            arrayPos = [[0,227],[215.88,70.14],[133.42,-183.64],[-133.42,-183.64],[-215.88,70.14]]
        // }
        // else
        // {
        //     arrayPos = [[0,227],[227,0],[0,-227],[-227,0]];
        // }
        let nPos = 0;
        for(let i=0;i<arrayPos.length;i++)
        {
            let one = arrayPos[i]
            if(Math.abs(one[0] - item.x)<=1 && Math.abs(one[1] - item.y)<=1)
            {
                nPos = i
                break;
            }
        }




        let nDir = 0; //方向
        if(nPos<=2)
        {
            nDir = 0
        }
        else
        {
            nDir = -1
        }
        if(arrayPos.length >4)
        {
            if(nPos == 3)
            nPos = 2
        }
        else
        {
            if(nPos == 3)
            nPos = 1
        }

        if(nPos == 4)
            nPos = 1

        let maxLen = arrayPos.length-1;

        //开始全体转
        for(let one of item.parent.children)
        {
            //找到one 的位置
            let nSelfPos = 0;
            for(let i=0;i<arrayPos.length;i++)
            {
                let temp = arrayPos[i]
                if(Math.abs(temp[0] - one.x)<=1 && Math.abs(temp[1] - one.y)<=1)
                {
                    nSelfPos = i
                    break;
                }
            }

            let arrayAction = [];
            let lastPos = [];
            let tempArray = []
            for(let i=1;i<=nPos;i++) //连续转几次
            {
                //下一个位置
                let nextPos = [];
                if(nDir == 0) //逆时针
                {
                    let nNextPos = nSelfPos-i;
                    if(nNextPos<0)
                    {
                        nNextPos = maxLen+nNextPos+1
                    }
                    nextPos = arrayPos[nNextPos];
                    tempArray.push(nNextPos)
                }
                else{ //顺时针
                    let nNextPos = nSelfPos+i;
                    if(nNextPos>maxLen)
                    {
                        if(nNextPos == 5)
                            nNextPos = 0
                        else if(nNextPos == 6)
                            nNextPos = 1
                        else if(nNextPos == 7)
                            nNextPos = 3
                        else if(nNextPos == 4)
                            nNextPos = 0
                        else 
                            nNextPos = 4
                    }
                    nextPos = arrayPos[nNextPos];
                    tempArray.push(nNextPos)
                }   
                arrayAction.push(cc.moveTo(0.3,cc.v2(nextPos[0],nextPos[1])))
                lastPos = nextPos;
                
            }
            arrayAction.push(cc.callFunc(()=>{
                one.x = lastPos[0];
                one.y = lastPos[1];
                //显示菜单  
                this.ShowToolMenu(item.name)
            }))
            if(arrayAction.length>1)
                one.runAction(cc.sequence(arrayAction));
            else
                this.ShowToolMenu(item.name)
            
        }
    }
    private ShowToolMenu(strName:string)
    {
        strName = strName.replace('a','');        
        Tool.GetChild(this.node,"Main/我的/功能").active = true;
        for(let one of Tool.GetChild(this.node,"Main/我的/功能").children)
        {
            if(one.name === strName)
            {
                one.active = true;
            }
            else
            {
                one.active = false
            }
        }
        
    }
    public openGG8()
    {
        this.node.getChildByName("公告8").active = true;

        ConfigManager.getInstance().GetOneHashKey("充值提现公告","公告8");
        
    }
    //查询惩罚公告
    public GetCFNotifyInfo(nPage:number = 1)
    {
        Tool.HTTP_GET("http://"+WEB_TX_IP+"/fmis/DataGamePunishs/getitems?pagetotal=10&pageindex="+nPage,(ret)=>{
            Debug.Log(ret)
            if(ret.status == 200)
            {
                let jRet = JSON.parse(ret.response)
                Debug.Log(jRet)
                this.OnCFNotifyReturn(ret.response)
            }
        },(err)=>{
            UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
            // UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,"支付网络异常！")
        })
    }

    public OnCFNotifyReturn(strMsg:string)
    {
        this.scrollCFNotify.UpdateList(strMsg,"data","惩罚公告对象",this.PAGE_PER_COUNT,this.setCFNotifyItem.bind(this));
    }
    public setCFNotifyItem(node:cc.Node,jItem:any)
    {
        node.active = true
        //刷新数据
        let arrayAll = node.children

        let i =0
        for(;i<jItem["UUIDS"].length;i++)
        {
            arrayAll[i].active = true
            let one = jItem["UUIDS"][i]
            Tool.GetChild(arrayAll[i],"name").getComponent(cc.Label).string = one["UUID"]+" "+one["NAME"]
            Tool.GetChild(arrayAll[i],"type").getComponent(cc.Label).string = i==0?jItem["REASON_INFO"]:""
            Tool.GetChild(arrayAll[i],"result").getComponent(cc.Label).string = i==0?jItem["RESULT_INFO"]:""
        }

        Tool.GetChild(node,"时间/txt").getComponent(cc.Label).string = jItem["CREATE_TIME"]
        //多余的隐藏
        for(;i<arrayAll.length;i++)
        {
            if(arrayAll[i].name == "分隔线" || arrayAll[i].name == "时间")
                continue
            arrayAll[i].active = false
        }
    }
}
