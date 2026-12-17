export const enum ShowPanelMode
{
    CloseOther=0,  //关闭其他
    Cover,         //层叠
    Top            //置顶 
}

export const enum ClosePanelMode
{
    Normal=0, //普通层
    Top       //Top层
}

export const enum ScrollEvent
{
    Normal = 0,
    ToTop,
    ToBottom
}

export const enum RoomType
{
    Custom = "Custom", //自定义
    Easy = "Easy"
}

export const enum PlayerPos
{
    self = 0,
    other
}

//203.107.62.30

export const WEB_TX_IP:string = "1.1.1.1:803";    //支付成功推送    
export const WEB_IP:string = "72679781.tjkdplus.com.cname.hcnamedns.com."
export const WEB_PORT:number = 9000; //WEB端口
export const SERVER_IP:string = "72679781.tjkdplus.com.cname.hcnamedns.com."
// export const SERVER_IP      = "220.185.184.144";
// export const BASE_SERVER_IP = "220.185.184.144";
export const SERVER_PORT:string = "30013";
export const BASE_SERVER_IP:string = "72679781.tjkdplus.com.cname.hcnamedns.com."
export const LOGIN_BY_IP:boolean = true;
export const IS_USE_WSS:boolean = false;
export const SERVER_URL:string = "";

// Web Mobile/浏览器专用的KB WSS入口。原生客户端继续使用上面的IP、端口和WS配置。
// BaseApp端口来自登录服下发，只允许连接服务器已明确开放的代理端口。
export const WEB_PUBLIC_HOST:string = "1.1.1.1";
export const WEB_PUBLIC_HTTPS_ORIGIN:string = "https://" + WEB_PUBLIC_HOST;
export const WEB_PUBLIC_WSS_ORIGIN:string = "wss://" + WEB_PUBLIC_HOST;
export const WEB_KB_WSS_PROXY_BASE_URL:string = WEB_PUBLIC_WSS_ORIGIN + "/ws/";
export const WEB_KB_WSS_ALLOWED_PORTS:number[] = [30013, 30015, 30016, 30017, 30018, 30019];


export const HHHH:string = "72679781.tjkdplus.com.cname.hcnamedns.com.:28800"
/** 注册独立端口：后端只挂注册接口并关闭 keep-alive，便于四层高防按连接数限速。 */
export const REG_HOST:string = "72679781.tjkdplus.com.cname.hcnamedns.com.:28802"
// 注册安全通道：与注册 HTTP 同端口；新客户端只走 WS，不再提交 JSON。
export const REG_WS_URL:string = "ws://"+REG_HOST+"/api/game/reg-ws";
// 服务端注册通道长期公钥（base64，未压缩点）。生产构建必须填入；
// 为空时开发期会从 /api/game/reg-server-key 拉取并缓存（TOFU，不可用于正式包）。
export const REG_SERVER_PUBKEY:string = "BN4P2jKiX5sbwh4eUMUI4wbxqVoc+NxzBlBsy22C3VKuCJNTvwnif0X8JQm41uqBfJTETZ/hNMfiH0FUq2Wy36w=";

/**
 * 运行环境判定集中在这里：调用方只表达「我要什么能力」，不再自己写平台三元表达式。
 * 平台字符串仍然只在握手时上报一次（协议字段不变）。
 */
export function isBrowserRuntime(): boolean {
    try {
        return typeof cc !== "undefined" && cc.sys != null && cc.sys.isNative !== true;
    } catch (error) { return true; }
}

export function isNativeRuntime(): boolean {
    return !isBrowserRuntime();
}

export function clientPlatform(): string {
    if (isBrowserRuntime()) return "web";
    try {
        return cc.sys.os === cc.sys.OS_IOS ? "ios" : "android";
    } catch (error) { return "android"; }
}
// 自研语音和客服：浏览器统一使用已确认的 nip.io HTTPS/WSS 域名。
export const AUDIO_SERVER_HTTP_BASE:string = "http://"+HHHH+"/audio";
export const AUDIO_SERVER_WS_URL:string = "ws://"+HHHH+"/audio/v1/stream";
export const AUDIO_SERVER_PROXY_PATH:string = "/audio";
export const WEB_AUDIO_SERVER_HTTP_BASE:string = "http://"+HHHH + AUDIO_SERVER_PROXY_PATH;
export const WEB_AUDIO_SERVER_WS_URL:string = "ws://"+HHHH + AUDIO_SERVER_PROXY_PATH + "/v1/stream";
export const WEB_CUSTOMER_SERVICE_URL:string = "http://"+HHHH + "/chattool/player?d={info}";
// 游戏内官方客服直聊复用客服玩家端接口（同一 ChatTool 进程），与直聊 /api/direct 独立。
export const KEFU_CHAT_HTTP_BASE:string = "http://"+HHHH+"/chattool";
export const WEB_KEFU_CHAT_HTTP_BASE:string = "http://"+HHHH + "/chattool";

// 俱乐部 1 对 1 私聊（direct chat）。与客服 /chattool/player 共用同一个 ChatTool 进程，
// 但走独立的 /api/direct/* 路由和独立令牌；客服入口和接口不受影响。
export const DIRECT_CHAT_API_PATH:string = "/chattool/api/direct";
export const DIRECT_CHAT_HTTP_BASE:string = "http://"+HHHH + DIRECT_CHAT_API_PATH;
export const WEB_DIRECT_CHAT_HTTP_BASE:string = "http://"+HHHH + DIRECT_CHAT_API_PATH;
// 直聊使用独立 WebSocket 长连接；历史、媒体、已读和断线补偿仍走 HTTP。
export const DIRECT_CHAT_WS_URL:string = "ws://"+HHHH + DIRECT_CHAT_API_PATH + "/ws";
export const WEB_DIRECT_CHAT_WS_URL:string = "ws://"+HHHH + DIRECT_CHAT_API_PATH + "/ws";
export const DIRECT_CHAT_WS_CONNECT_TIMEOUT_MS:number = 10000;
export const DIRECT_CHAT_WS_REQUEST_TIMEOUT_MS:number = 12000;
export const DIRECT_CHAT_WS_RECONNECT_BASE_MS:number = 1000;
export const DIRECT_CHAT_WS_RECONNECT_MAX_MS:number = 30000;


export const SERVER_IP_TEST:string = "192.168.2.96";
export const LOCAL_HOT_UPDATE:string = "192.168.2.250";

export enum PlayerState
{
    init,       //进入房间还没按准备
    ready,      //已经准备
    running,    //游戏中
    offline,     //已经断线
    leave       //已经离开游戏
}

const {ccclass, property} = cc._decorator;

@ccclass
export default class GameDef extends cc.Component {

}

@ccclass
export class CardInfo
{
    public nType:number = 0;
    public nNum:number = 0;
    public nCheck:number = -1;
    public nHideType:number = 0;
    public nHideNum:number = 0;
    public nCount:number = 0; //张数
    constructor(type:number,index:number,check:number = 0,hidetype:number = 0,hidenum:number = 0,count:number = 0)
    {
        this.nType = type;
        this.nNum = index;
        this.nCheck = check;
        this.nHideType = hidetype;
        this.nHideNum = hidenum;
        this.nCount = count;
    }

    public Reset()
    {
        this.nType = 0;
        this.nNum = 0;
        this.nCheck = -1;
        this.nHideType = 0;
        this.nHideNum = 0;
        this.nCount = 0;
    }
}


@ccclass
export class PlayerInfoBase
{
    public strUserID = "init";
    public nSitNum = -1;                    //座位号
    public strUserName = "";
    public strSex = "male";           //性别
    public strLang = "pt";          //语言
    public strPhoto = "";            //头像
    public strIP = "0.0.0.0";        //IP
    public nGoldNum = 0;
    public nTableNum = 0;                   //桌面上的金币数
    public nDiamondNum = 0;
    public emState:PlayerState;
    public emStateSave:PlayerState; //结算缓存
    public strDeadState = "False";   //控制显示在线离线的标志

    public bBanker:boolean;    //做庄

    //游戏状态相关定义
    public strServerState = "";
    public strServerStatePre = "";   //上一个服务器状态

    //申请或者表决
    public game_command = "";

    public is_win = ""; //结算中是否获胜

    public is_proxy = ""; //是否托管

    public is_exit = ""; //是否结束游戏
    //public string over_type = ""; //结束类型
    public game_over_type = ""; //游戏结束状态
    public player_over_type = ""; //玩家结束状态

    //决策内容
    public role = "";
    public is_action = "";  //当前操作对象
    public strCurCountDown:string; //当前倒计时
    public strCountDownAll:string; //当前倒计时总
    public take = "无";    //自动操作字段

    public bClone = false;    //数据是否来自克隆
    public totale_win = "0"; //      大赢家

    public auto_ready = ""; //下局是否自动准备
    public fapai_info = ""; //用于校验的发牌信息   True,Count

    public BaseClone(src:PlayerInfoBase)
    {
        this.strUserID = src.strUserID;
        this.nSitNum = src.nSitNum;
        this.strUserName = src.strUserName;
        this.strSex = src.strSex;
        this.strLang = src.strLang;
        this.strPhoto = src.strPhoto;
        this.strIP = src.strIP;
        this.nGoldNum = src.nGoldNum;
        this.nTableNum = src.nTableNum;
        this.nDiamondNum = src.nDiamondNum;
        this.emState = src.emState;
        this.strDeadState = src.strDeadState;
        this.auto_ready = src.auto_ready;
    }

    public ResetAll(bFull:boolean = true)
    {
        this.strUserID = "init";
        //nSitNum = -1;
        this.strUserName = "";
        this.strSex = "male";
        this.strLang = "pt";
        this.strPhoto = "";
        this.nGoldNum = 0;
        this.nTableNum = 0;
        this.nDiamondNum = 0;
        this.emState = PlayerState.init;
        this.bBanker = false;
        //strServerState = "";
    }
    public ResetGameInfo(){};
}

@ccclass
export class DrhPlayerInfo extends PlayerInfoBase
{
    public handCardEx = new Array<CardInfo>(); //手牌列表
    public huoCard:CardInfo = new CardInfo(0,0,0,0,0,0); //一张活牌存储
    public nHandCount:number;
    public index:number;
    public beicount = "0"; //倍数
    public one_bei_shu = 0; //本轮下注
    public begin_score = ""; //开局积分
    public table_times = ""; //桌面上的分
    public take_all_score = ""; //总资产
    public cur_buy = "0"; //当前买入
    public bj_score = "0"; //当前用户设置的簸箕
    public min_score = ""; //当前最低下注
    public bei_shu_type = "";   //下注类型 0:正常 -1：跟    -3：敲    -6：滚
    public oney_score = "";  //簸箕外资产
    public gen_score = "0"; //跟得分
    public mang_pi_times = ""; //芒皮（实际累计皮池，仅兼容/内部用，不作为每手皮池展示）
    public mang_pi_hand_amount = ""; //每手皮池展示值 = di_times(底注) × 在座人数（皮池行显示用）
    public xiu_mang_times = ""; //休芒
    public xiu_mang_count = "";// 几芒
    // 芒果分类显示字段（服务端 当前_玩家_消息 追加，字符串数值；有 mang_show_state 才走新单状态口径）
    public mang_show_state = ""; // 0=圈芒，1=休芒，2=揍芒
    public mang_show_pool_amount = ""; // 圈/休/揍统一显示的当前真实芒果池
    public mang_show_xiu_count = ""; //休芒倍率等级（圈 x1、首休 x2、后续 x3/x4）
    public mang_show_xiu_amount = ""; //休芒实际累计扣款（内部/对账用，不直接显示）
    public mang_show_quan_count = ""; //圈芒固定次数（默认 1）
    public mang_show_zou_count = ""; //揍芒倍率等级（圈 x1、首揍 x2、后续 x3/x4）
    public mang_show_zou_amount = ""; //揍芒实际累计扣款（内部/对账用，不直接显示）
    // 补芒账本与本次带入约束，服务端下发，老服务端不下发时保持空值走旧逻辑
    public mang_required = ""; //当前周期累计需要
    public mang_paid = ""; //该玩家已付
    public mang_need = ""; //还差多少
    public mang_pi_current = ""; //本局每个在座玩家要投的芒皮数（圈芒动画用，皮数不做 0.1/0.3 折算）
    public mang_xiu_current = ""; //本手每个在座玩家要投的芒数（开局投芒动画「芒X」显示用，当前口径）
    public buy_in_min = ""; //本次最少带入
    public buy_in_step = ""; //该房一簸
    public buy_in_max = ""; //本次可带入上限
    public buy_in_default = ""; //带入弹窗默认值
    public buyin_update_time = 0; //本地：最近一次收到补芒/带入字段的时间
    public last_add_xiazhu_score = "0"; //本轮最近一次下注分数

    //结算信息消息
    public round_score = "";   //本局积分
    public total_score = ""; //总分
    public is_poker_win = ""; //扑克大小

    public first_deal_name = "";


    public is_qiang_over = ""; //本局是否有敲牌的操作
    public is_shuffled = ""; //是否已经错过牌了
    public is_chepai = ""; //是否扯过牌
    public player_setting = "" //用户设置，目前只保存是否开启搓牌开关

    public remark = ""; //用户扩展信息
    public site_countdown = "0";
    public is_can_return = ""; //是否能够回坐

    public bei_shu_unit = "";  //下的倍数列表
    public count_times = ""; //剩余可延时次数

    public bei_shu_max = ""; //倍数需要加上的底分

    public req_club_id = ""; //这个人在这个房间已经申请过的俱乐部ID

    public turn_pai = ""; //是否已经秀牌

    public handSave = new Array<CardInfo>(); //手牌列表

    public strLastSay = "";


    public strGps = "";

    public is_qiepai = ""; //本局是否切牌
    public qiepai_status = "";
    public all_start_player_name = ""; //本局参与了游戏需要发牌的所欲人


    public no_used_pai = []; //剩余拍

    public is_show_tou_pai = ""; //是否能看第一二张牌

    public BaseClone(src:PlayerInfoBase)
    {
        super.BaseClone(src);
        let srctemp:DrhPlayerInfo = <DrhPlayerInfo>src;
        if (srctemp != null)
        {
            this.site_countdown = srctemp.site_countdown;
            this.is_can_return = srctemp.is_can_return;
            this.begin_score = srctemp.begin_score;
            this.strLastSay = srctemp.strLastSay;
        }
        this.bClone = true;
    }

    public ResetAll(bFull:boolean = true)
    {
        super.ResetAll(bFull);
    }
    public ResetGameInfo()
    {
        super.ResetGameInfo();    
    }
}

// ---------------------------------------------------------------------------
// 安全网关（网页版调试用；原生构建由 tools/strip_web_gateway.py 处理）
// ---------------------------------------------------------------------------
//<WEB_ONLY_BEGIN>
/** 是否启用安全网关（Noise NK + 记录头 + 分片） */
export const GATEWAY_ENABLED: boolean = true;
/** 服务端网关静态公钥（X25519，32 字节 hex）。测试服与正式服不同。 */
export const GATEWAY_SERVER_PUBKEY: string = "1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f";
/** 环境标识，必须与服务端一致 */
export const GATEWAY_ENVIRONMENT: "prod" | "test" = "prod";
//<WEB_ONLY_END>
