import GameDataManager from "../GameDataManager";
import Debug from "../common/Debug";
import Tool from "../common/Tool";
import { WEB_CUSTOMER_SERVICE_URL,HHHH,REG_HOST } from "../common/GameDef";
var KBEngine = require("kbengine");
//配置管理

const {ccclass, property} = cc._decorator;

@ccclass
export default class ConfigManager extends cc.Component {

    /**
     * 消费项 key。三端必须完全一致：
     * 客户端调用点 → 后台「钻石消费价格」页 → 服务端 `玩家_消费_命令` 的 consume_type。
     * 改名/新增都要三端同批，否则后台配的价格客户端取不到、会退回默认值。
     */
    public static readonly CONSUME_AVATAR:string = "换头像";
    public static readonly CONSUME_LOOK_DATA:string = "看数据";
    public static readonly CONSUME_PROP:string = "道具";
    public static readonly CONSUME_FORCE_SHOW:string = "强制秀牌";
    public static readonly CONSUME_LOOK_NEXT:string = "看下一张牌";
    public static readonly CONSUME_CUT_CARD:string = "切牌";
    public static readonly CONSUME_REPORT:string = "举报";
    /**
     * 对局加时（延时）：每手牌最多 3 次，**第 1 次固定免费**，第 2/3 次按后台价格扣钻。
     * 只给第 2、3 次配价（第 1 次没得配，后台也不提供该项）。
     * 延时的**流水类型**统一写「延时」（见 CONSUME_DELAY_TYPE），这两项只是取价用的 key。
     */
    public static readonly CONSUME_DELAY_2:string = "延时第2次";
    public static readonly CONSUME_DELAY_3:string = "延时第3次";
    /** 延时扣费写进 `玩家_消费_命令` 的 consume_type。 */
    public static readonly CONSUME_DELAY_TYPE:string = "延时";
    /** 每手牌允许的加时次数（第 1 次免费，2/3 次收费）。 */
    public static readonly DELAY_MAX_TIMES:number = 3;
    /**
     * 搓牌：牌桌「实时战绩」里的搓牌开关打开后，每搓一次扣一次钻（默认 20）。
     * 扣费点 = 搓牌窗口松手揭开那一刻，见 panelGameView.ConsumeCuoSqueeze。
     */
    public static readonly CONSUME_CUO_CARD:string = "搓牌";
    /** 牌局回顾一键翻牌，默认 500 钻；只翻本局已发的牌，见 panelGameView.ConsumeAndFlipReviewCards。 */
    public static readonly CONSUME_FLIP:string = "翻牌";
    /** 创建俱乐部收一次费，默认 10000 钻；成功受理后才扣，见 panelMain.CreateClub。 */
    public static readonly CONSUME_CREATE_CLUB:string = "创建俱乐部";
    /** 创建联盟收一次费，默认 10000 钻；成功受理后才扣，见 panelMain.CreateUnion。 */
    public static readonly CONSUME_CREATE_UNION:string = "创建联盟";
    /**
     * 俱乐部实时房时长费：服务端建房/续周期自动从群主钻石池扣，客户端只读价展示，
     * 禁止再调 `玩家_消费_命令`，否则双扣。0 = 未开启。
     */
    public static readonly CONSUME_CLUB_ROOM_FEE:string = "俱乐部实时房间时长费";
    // 注：VIP 三档（购买VIP月卡/半年卡/年卡）已停用，2026-10-26 起没有 VIP 消费，
    //     后台配置页也不再维护这三项；客户端 VIP 面板只保留信息展示。

    /** usr_hash_info 里存钻石价格 JSON 的 key（后台「钻石消费价格」页读写的就是这条）。 */
    public static readonly CONSUME_PRICE_HASH_KEY:string = "消费钻石价格";
    /** 后台「全局设置 → 是否启用俱乐部额度」写入的 HASH 键；1=启用，0=停用，缺省启用。 */
    public static readonly CLUB_QUOTA_ENABLED_HASH_KEY:string = "是否启用俱乐部额度";
    /** 后台「全局设置 → 进入优化界面密码」写入的 HASH 键；客户端打开优化界面前校验。 */
    public static readonly OPTIMIZE_ENTRY_PASSWORD_HASH_KEY:string = "进入优化界面密码";
    private static readonly OPTIMIZE_ENTRY_PASSWORD_CONTEXT:string = "优化入口密码";
    /**
     * 俱乐部配分模式「入座扣钻」的积分→钻石比例，后台按纯小数字符串维护（如 0.1）。
     * 带入积分 × 比例 = 扣玩家钻石；结算按最终积分 × 比例退回。0 = 不扣，缺省 1:1。
     * 扣/退都由服务端完成，客户端只读来做文案提示。
     */
    public static readonly CLUB_SEAT_STONE_RATIO_HASH_KEY:string = "俱乐部积分对应钻石输赢比";
    /** 比例未下发/非法时的兜底，与服务端默认一致。 */
    public static readonly CLUB_SEAT_STONE_RATIO_DEFAULT:number = 1;

    /**
     * 后台未配置时的兜底价格，口径按 1 钻 ≈ 1 元折算原金币价。
     * 只用于「后台配置没下发」这一种情况，日常以服务端下发的为准。
     */
    private static readonly CONSUME_STONE_DEFAULT:{[type:string]:number} = {
        "换头像":10,
        "看数据":1,
        "道具":1,
        "强制秀牌":5,
        "看下一张牌":1,
        "切牌":1,
        "举报":50,
        "延时第2次":200,
        "延时第3次":400,
        "搓牌":20,
        "翻牌":500,
        "创建俱乐部":10000,
        "创建联盟":10000,
        // 俱乐部房费不能填非 0 兜底：后台没配就等于未开启，服务端同样按 0 处理。
        "俱乐部实时房间时长费":0
    };

    /** 后台下发的钻石单价，key 为消费项名。 */
    private consumeStonePrice:{[type:string]:number} = {};
    /** 后台下发的「俱乐部积分对应钻石输赢比」；默认 1:1。 */
    private clubSeatStoneRatio:number = ConfigManager.CLUB_SEAT_STONE_RATIO_DEFAULT;
    /** 俱乐部额度全局开关：缺省/回包异常保持启用，只有明确下发停用值才隐藏相关界面。 */
    private clubQuotaEnabled:boolean = true;
    private clubQuotaEnabledAskedAt:number = 0;
    /** 后台全局设置「进入优化界面密码」；空串表示后台未配置。 */
    private optimizeEntryPassword:string = "";
    private optimizePasswordLoaded:boolean = false;
    private optimizePasswordAskedAt:number = 0;
    /** 最近一次主动补拉价目表的时间，见 RefreshConsumePrice。 */
    private consumePriceAskedAt:number = 0;

    public android_down_url:string = "";
    public ios_down_url:string = "";
    public enalbe_gps:string = "True"; 
    public user_promission:string = "";
    public downloadurl:string = "http://www.baidu.com";
    public resetPwdUrl:string = "http://www.163.com";
    public kefuUrl:string = WEB_CUSTOMER_SERVICE_URL;

    static instance: ConfigManager
    static getInstance() {
        if (!ConfigManager.instance) {            
            let node = new cc.Node("ConfigManager");
            cc.game.addPersistRootNode(node);
            this.instance = node.addComponent(ConfigManager);   
            
            KBEngine.Event.register("UserHashInfo", this.instance, "OnUserHashInfo"); 
        }

        return ConfigManager.instance;
    }
    public onDestroy()
    {
        KBEngine.Event.deregisterAll(this);
        ConfigManager.instance = null;
    }
 
    public GetDownLoadUrl()
    {
        if(cc.sys.os === cc.sys.OS_ANDROID)
        {
            return this.android_down_url;
        }
        else if(cc.sys.os === cc.sys.OS_IOS)
        {
            return this.ios_down_url;
        }
    }

    //更新默认配置
    public UpdateDefConfig()
    {
       this.GetOneHashKey("强制GPS");
       this.GetOneHashKey("下载url");
       // this.GetOneHashKey("用户权限");
       this.GetOneHashKey("客服2","客服地址");
       // 各消费项扣多少钻石，后台「钻石消费价格」页维护
       this.GetOneHashKey(ConfigManager.CONSUME_PRICE_HASH_KEY,ConfigManager.CONSUME_PRICE_HASH_KEY);
       // 俱乐部配分模式带入/结算的积分→钻石比例，后台「钻石消费价格」页维护
       this.GetOneHashKey(ConfigManager.CLUB_SEAT_STONE_RATIO_HASH_KEY,ConfigManager.CLUB_SEAT_STONE_RATIO_HASH_KEY);
       // 俱乐部额度全局开关：决定盟友管理额度操作/联盟池与常用功能额度授权记录是否显示。
       this.GetOneHashKey(ConfigManager.CLUB_QUOTA_ENABLED_HASH_KEY,ConfigManager.CLUB_QUOTA_ENABLED_HASH_KEY);
       // 优化界面进入密码：点击巡查/牌桌入口前需要校验的全局密码。
       this.RefreshOptimizeEntryPassword(true);
    }

    /**
     * 取某项消费要扣的钻石数量。
     * 顺序：后台下发值 → 内置默认值 → 0。返回 0 表示免费，调用方不要再拦「余额不足」。
     */
    public GetConsumeStone(strType:string):number
    {
        let nPrice = this.consumeStonePrice[strType];
        if(nPrice === undefined || nPrice === null)
            nPrice = ConfigManager.CONSUME_STONE_DEFAULT[strType];
        if(nPrice === undefined || nPrice === null)
            nPrice = 0;
        return Math.max(0,Math.floor(nPrice));
    }

    /** 测试/切号时清掉已下发的价格，回到默认表。 */
    public ResetConsumeStonePrice()
    {
        this.consumeStonePrice = {};
    }

    /** 俱乐部实时房单次时长费；0 表示未开启（服务端不扣，客户端也不提示费用）。 */
    public GetClubRoomFee():number
    {
        return this.GetConsumeStone(ConfigManager.CONSUME_CLUB_ROOM_FEE);
    }

    /** 俱乐部配分模式「入座扣钻」比例；0 表示不扣钻石，未配置时 1:1。 */
    public GetClubSeatStoneRatio():number
    {
        return this.clubSeatStoneRatio;
    }

    /** 后台全局设置「是否启用俱乐部额度」；未下发或值非法时维持默认启用。 */
    public IsClubQuotaEnabled():boolean
    {
        return this.clubQuotaEnabled;
    }

    /** 打开盟友管理/我的页时补拉全局开关；短节流避免多面板同帧重复查询。 */
    public RefreshClubQuotaEnabled(force:boolean = false):void
    {
        const now = Date.now();
        if(!force && now - this.clubQuotaEnabledAskedAt < 3000)
            return;
        this.clubQuotaEnabledAskedAt = now;
        this.GetOneHashKey(ConfigManager.CLUB_QUOTA_ENABLED_HASH_KEY,ConfigManager.CLUB_QUOTA_ENABLED_HASH_KEY);
    }

    /** 后台全局设置「进入优化界面密码」；未下发/空值返回空串。 */
    public GetOptimizeEntryPassword():string
    {
        return this.optimizeEntryPassword;
    }

    /** 是否已收到后台密码配置回包（用于区分“尚未读取”与“后台未设置”）。 */
    public IsOptimizeEntryPasswordLoaded():boolean
    {
        return this.optimizePasswordLoaded;
    }

    /** 打开优化界面前补拉一次最新密码；短节流防抖。 */
    public RefreshOptimizeEntryPassword(force:boolean = false):void
    {
        const now = Date.now();
        if(!force && now - this.optimizePasswordAskedAt < 3000)
            return;
        this.optimizePasswordAskedAt = now;
        this.optimizePasswordLoaded = false;
        this.GetOneHashKey(ConfigManager.OPTIMIZE_ENTRY_PASSWORD_HASH_KEY,ConfigManager.OPTIMIZE_ENTRY_PASSWORD_CONTEXT);
    }

    /**
     * 重新拉一次价目表。客户端只在登录时读价，后台调价后不重登会一直显示旧价；
     * 打开创建规则弹窗前补拉一次，节流避免反复请求。
     */
    public RefreshConsumePrice(force:boolean = false)
    {
        const now = Date.now();
        if(!force && now - this.consumePriceAskedAt < 60000)
            return;
        this.consumePriceAskedAt = now;
        this.GetOneHashKey(ConfigManager.CONSUME_PRICE_HASH_KEY,ConfigManager.CONSUME_PRICE_HASH_KEY);
        this.GetOneHashKey(ConfigManager.CLUB_SEAT_STONE_RATIO_HASH_KEY,ConfigManager.CLUB_SEAT_STONE_RATIO_HASH_KEY);
    }

    /**
     * 生成钻石消费报文，价格自动从配置取。
     * ⚠️ `money` 在钻石消费下是**钻石个数**（金币消费才是"分"），`money_type` 必须是 `stone`。
     */
    public BuildConsumeStoneParam(strType:string):string
    {
        let nStone = this.GetConsumeStone(strType);
        return "{\"header\":\"玩家_消费_命令\",\"consume_type\":\"" + strType
            + "\",\"money\":" + nStone + ",\"money_type\":\"stone\"}";
    }

    /**
     * 第 nTimes 次加时的钻石单价（nTimes 从 1 起）。0 表示免费。
     * **第 1 次固定免费**（不读配置、也不发扣费命令）；第 2、3 次取后台
     * 「钻石消费价格」页的 `延时第2次` / `延时第3次`，运营改价不用发客户端。
     */
    public GetDelayStone(nTimes:number):number
    {
        if(nTimes <= 1)
            return 0;
        if(nTimes === 2)
            return this.GetConsumeStone(ConfigManager.CONSUME_DELAY_2);
        return this.GetConsumeStone(ConfigManager.CONSUME_DELAY_3);
    }

    /**
     * 延时扣费报文：取价按第几次加时，但 `consume_type` 统一写「延时」（流水类型要求）。
     * 注意延时是客户端走统一扣费接口扣的，不再由服务端 `延长时间_命令` 扣。
     */
    public BuildDelayConsumeParam(nTimes:number):string
    {
        let nStone = this.GetDelayStone(nTimes);
        return "{\"header\":\"玩家_消费_命令\",\"consume_type\":\"" + ConfigManager.CONSUME_DELAY_TYPE
            + "\",\"money\":" + nStone + ",\"money_type\":\"stone\"}";
    }

    /**
     * 解析后台下发的价格 JSON。容忍三种形态：
     * `{"看数据":1,...}`、`{"items":{"看数据":1}}`、`[{"type":"看数据","stone":1}]`。
     * 单条非法只跳过该条，不影响其他项。
     */
    private ParseConsumeStonePrice(strContent:string)
    {
        if(strContent == null || strContent.trim() === "")
            return;

        let data:any = null;
        try
        {
            data = JSON.parse(strContent);
        }
        catch(error)
        {
            Debug.Log("消费钻石价格解析失败：" + strContent);
            return;
        }

        if(data == null || typeof data !== "object")
            return;

        let source:any = Array.isArray(data) ? data : (data["items"] != null ? data["items"] : data);
        let result:{[type:string]:number} = {};

        if(Array.isArray(source))
        {
            for(let one of source)
            {
                if(one == null)
                    continue;
                let key = one["type"] != null ? one["type"] : one["key"];
                let value = one["stone"] != null ? one["stone"] : one["price"];
                if(key != null && value != null)
                    result[String(key)] = value;
            }
        }
        else
        {
            for(let key in source)
            {
                if(typeof source[key] === "object")
                    continue;
                result[key] = source[key];
            }
        }

        for(let key in result)
        {
            let nValue = Number(result[key]);
            if(!isFinite(nValue) || nValue < 0)
            {
                Debug.Log("消费钻石价格非法，已忽略：" + key + "=" + result[key]);
                continue;
            }
            this.consumeStonePrice[key] = Math.floor(nValue);
        }

        // 已打开的界面（如 VIP 面板）据此刷新价格文案
        KBEngine.Event.fire("ConsumeStonePriceUpdated");
    }
    public GetOneHashKey(strKey:string,strEx:string = "")
    {
        let strTemp = strEx==""?"查询哈希_"+strKey:strEx;
        let strParam = "{\"header\":\"查询_哈希_信息\",\"key\":\""+strKey+"\",\"context\":\""+strTemp+"\"}";
        GameDataManager.getAccount().reqAccountCommand(strParam, "P@"+strEx);
    }
    public SetOneHashKey(strkey:string,strValue:string)
    {
        let strParam = "{\"header\":\"设置_哈希_信息\",\"key\":\""+strkey+"\",\"content\":\"" + strValue + "\",\"context\":\"设置哈希_"+strkey+"\"}";
        GameDataManager.getAccount().reqAccountCommand(strParam, "");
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

        if(context == "查询哈希_强制GPS")
        {
            this.enalbe_gps = strContent;
        }
        else if(context == "查询哈希_用户权限")
        {
            this.user_promission = strContent;
        }
        else if(context == "查询哈希_下载url")
        {
            this.downloadurl = strContent;
        }
        else if(context === "客服地址")
        {
            this.kefuUrl = strContent
        }
        else if(context === ConfigManager.CONSUME_PRICE_HASH_KEY)
        {
            // 现网存储是 base64(encodeURIComponent(json))；文档示例是纯 URL 编码。
            // 两种都试，最后再按明文，避免服务端编码方式变动时整份价目表读不到。
            const strJson = ConfigManager.DecodePriceContent(strContent);
            if(strJson != null)
                this.ParseConsumeStonePrice(strJson);
        }
        else if(context === ConfigManager.CLUB_SEAT_STONE_RATIO_HASH_KEY)
        {
            this.ParseClubSeatStoneRatio(strContent);
        }
        else if(context === ConfigManager.CLUB_QUOTA_ENABLED_HASH_KEY)
        {
            const enabled = ConfigManager.ParseBoolSwitch(strContent);
            if(enabled === null)
                return;
            if(this.clubQuotaEnabled !== enabled)
            {
                this.clubQuotaEnabled = enabled;
                KBEngine.Event.fire("ClubQuotaEnabledUpdated");
            }
        }
        else if(context === ConfigManager.OPTIMIZE_ENTRY_PASSWORD_CONTEXT ||
            info["key"] === ConfigManager.OPTIMIZE_ENTRY_PASSWORD_HASH_KEY)
        {
            const password = strContent == null ? "" : String(strContent).trim();
            this.optimizeEntryPassword = password;
            this.optimizePasswordLoaded = true;
            KBEngine.Event.fire("OptimizeEntryPasswordUpdated");
        }
    }

    /** 解析全局布尔开关：1/0、true/false、on/off、yes/no、开/关、开启/关闭；其它值返回 null 保留旧值。 */
    private static ParseBoolSwitch(value:any):boolean
    {
        if(value === null || value === undefined)
            return null;
        switch(String(value).trim().toLowerCase())
        {
            case "1": case "true": case "on": case "yes": case "开": case "开启": return true;
            case "0": case "false": case "off": case "no": case "关": case "关闭": return false;
            default: return null;
        }
    }

    /**
     * 解析「俱乐部积分对应钻石输赢比」。服务端按纯小数存（如 `0.1`），
     * 这里只做展示用；缺失/空/非法保留旧值，0 是合法的“不扣钻石”。
     */
    private ParseClubSeatStoneRatio(strContent:string)
    {
        let nValue = ConfigManager.ToFiniteNumber(strContent);
        if(nValue === null)
        {
            // 防御后台误存成 base64/URL 编码；正常路径不会走到这里。
            try
            {
                nValue = ConfigManager.ToFiniteNumber(decodeURIComponent(Tool.Base64Decode(strContent)));
            }
            catch(error) {}
        }
        if(nValue === null || nValue < 0)
        {
            Debug.Log("俱乐部积分对应钻石输赢比非法，保留旧值：" + strContent);
            return;
        }
        this.clubSeatStoneRatio = nValue;
        KBEngine.Event.fire("ClubSeatStoneRatioUpdated");
    }

    private static ToFiniteNumber(strContent:string):number
    {
        if(strContent == null)
            return null;
        const strText = String(strContent).trim();
        if(strText === "")
            return null;
        const nValue = Number(strText);
        return isFinite(nValue) ? nValue : null;
    }

    /** 兼容 base64 + URL 编码 / 纯 URL 编码 / 明文三种价目表内容。 */
    private static DecodePriceContent(strContent:string):string
    {
        if(strContent == null)
            return null;
        const candidates:string[] = [];
        try
        {
            candidates.push(Tool.Base64Decode(strContent));
        }
        catch(error) {}
        try
        {
            candidates.push(decodeURIComponent(strContent));
        }
        catch(error) {}
        candidates.push(strContent);
        for(const one of candidates)
        {
            try
            {
                JSON.parse(one);
                return one;
            }
            catch(error) {}
        }
        Debug.Log("消费钻石价格解码失败：" + strContent);
        return null;
    }
}
