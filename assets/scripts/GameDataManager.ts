import { SERVER_IP, SERVER_PORT, IS_USE_WSS, LOGIN_BY_IP, SERVER_URL, ClosePanelMode, ShowPanelMode, WEB_IP, SERVER_IP_TEST, BASE_SERVER_IP, WEB_KB_WSS_PROXY_BASE_URL, WEB_KB_WSS_ALLOWED_PORTS } from "./common/GameDef";
import Debug from "./common/Debug";
import UIManager from "./common/UIManager";
import DrhNameManager from "./logic/DrhNameManager";
import MobileManager from "./mobile/MobileManager";
import Tool from "./common/Tool";
import DeviceIdentityManager from "./logic/DeviceIdentityManager";
import { isOfficialAndroidClient, CLIENT_INTEGRITY_MESSAGE } from "./logic/AppIntegrity";
import PasswordSecureClient from "./logic/PasswordSecureClient";
import { buildLocalTicketExtras } from "./logic/LocalFallback";
import QueueMatchManager from "./logic/QueueMatchManager";
import WebSceneLoader from "./common/WebSceneLoader";
import WebWakeLockManager from "./common/WebWakeLockManager";
import RoomInviteManager from "./logic/RoomInviteManager";
import { resolveMyRoomClubId, resolveRoomSettingClubId, resolveRoomSettingUnionId } from "./logic/RoomClubContext";

import { setupGatewaySocket } from "./logic/GatewayBootstrap";
import { setupNativeGateway } from "./logic/GatewayNative";
var KBEngine = require("kbengine");

const {ccclass, property} = cc._decorator;

@ccclass
export default class GameDataManager extends cc.Component {

    isInitSystem: boolean = false; //是否已经初始化过
    strLocalVertion:string = "-"; //本地版本
    strRemoteVertion:string = ""; //服务器版本


    public strLastUserName:string = ""; //最后一次登陆的id
    public strLastPass:string = ""; //最后一次密码
    public bLoginSuccess:boolean = false; //是否已经成功连接到服务器，成功则发送心跳
    private _loginAttempt:number = 0;
    /** 自动重连只保留一个等待任务：多入口失败事件会同时调用 loginDelay，不能重复排登录。 */
    private _reconnectDelayPending:boolean = false;
    private readonly reconnectDelayHandler = ()=>{
        this._reconnectDelayPending = false;
        if(this._antiTheftLoginStopped || this._automaticReconnectStoppedByKick || this._loginTicketStopped)
            return;
        this.loginGame(this.strLastUserName,this.strLastPass,"重连");
    };
    private _antiTheftLoginStopped:boolean = false;
    /** 本次登录是否已经处理过防盗号自动绑定（登录后只尝试一次，进出牌桌/大厅面板重建不重复发送）。 */
    public antiTheftAutoBindDoneThisLogin:boolean = false;
    private _automaticReconnectStoppedByKick:boolean = false;
    // 取票明确失败（密码错误/限流/完整性/网络等）后停止本轮自动重连，避免 KBE 因无票返回泛化错误后每 3 秒无限重试。
    private _loginTicketStopped:boolean = false;
    /** 封号踢回登录界面进行中：set_client_status 事件同时被多个面板监听，避免重复断线/切场景。 */
    private _banKickInProgress:boolean = false;
    private _pendingForcedLogoutMessage:string = "";
    // 踢线原因仍在判定（探测登录服是否在线）时，登录页先挂着等结果，不能先弹中性文案。
    private _forcedLogoutReasonPending:boolean = false;
    private _forcedLogoutListeners:((message:string)=>void)[] = [];

    // 同一账号连续 5 次登录密码错误 → 本机锁 10 分钟，提示“连接异常了，稍事休息”。
    // 说明：这是官方客户端内的防手滑/防连点。真正的账号级锁定必须由 KB 登录服按账号计数，
    // 客户端拦不住改包脚本，这一段只负责体验与自助止损。
    private static readonly LoginPasswordFailLimit:number = 5;
    private static readonly LoginPasswordLockMs:number = 10 * 60 * 1000;
    private static readonly LoginFailWindowMs:number = 30 * 60 * 1000;
    private static readonly LoginPasswordLockMessage:string = "连接异常了，稍事休息";
    private _lastLoginManual:boolean = true;

    // KB 的防盗号专用登录错误码没登记进 server_errors.xml，客户端拿到的 name 是
    // UNKNOWN_SERVER_ERROR_<数字>，只能按数字识别。实测 2563 = 设备与绑定不一致
    // （已绑定的号在另一台设备登录）。KB 若调整号段，同步改这里。
    private static readonly KbAntiTheftDeviceMismatchCode:number = 2563;
    // KB 登录失败码 0xA05（2565）：账号被封禁。datas（serverdatas）是 UTF-8 字节的封号文本，不是 JSON。
    private static readonly KbAccountBannedCode:number = 0xA05;

    // 踢线提示分两种：只有确认是账号在别处登录时才报顶号，
    // 服务器重启/停机仍沿用既有的中性失效提示（历史上误报异地登录会被玩家投诉）。
    private static readonly KickMessageOtherDevice:string = "该账号已被其他设备登录";
    private static readonly KickMessageConnectionLost:string = "当前登录连接已失效，请重新登录";
    // 判定踢线原因时等待登录服握手的上限：正常几十毫秒，超过即按服务端不可用处理。
    private static readonly KickProbeTimeoutMs:number = 1500;

    public dtLastSend = new Date().getTime() + 1000*10; //最后一次发送心跳时间
    public dtLastSuccess = new Date().getTime() + 1000*10; //最后一次成功时间;
    public nNetworkDelay:number = 0; //网络延迟

    public nSelfPlayerSit = 0;

    public dtLastExit = new Date().getTime(); //最后一次退出后台时间

    public nShowNotify = true; //是否显示公告， 进入游戏只显示一次

    static instance: GameDataManager
    static getInstance() {
        if (!GameDataManager.instance) {            
            let node = new cc.Node("GameDataManager");
            cc.game.addPersistRootNode(node);
            this.instance = node.addComponent(GameDataManager);
            this.instance.initDataManager();
        }
        return GameDataManager.instance;
    }

    onDestroy(){
        this.cancelReconnectDelay();
        WebWakeLockManager.shutdown();
        KBEngine.Event.deregisterAll(this);
        // GameDataManager 是常驻节点，热更新完成调用 cc.game.restart() 时也会被销毁。
        // 此时 KBEngine 的消息表可能已经开始清理，继续触发 logout 会让
        // Bundle.newMessage 收到 undefined，并阻断 Cocos 的重启销毁流程。
        // Native 重启会直接关闭旧连接，不需要在 onDestroy 中再发送登出包。
        GameDataManager.instance = null;
    }


    public static GetSerVerIP():string
    {
        let strType = Tool.GetConfigString("登陆模式","外网");
        Debug.Log("当前热更服务器:"+strType);
        return strType==="外网"?SERVER_IP:SERVER_IP_TEST;
    }


    //返回account对象
    static getAccount():any
    {
        // 切换账号/热更重启前会调用 KBEngine.destroy()，那段窗口里 app 是 undefined，
        // 场景销毁期间的遗留回调可能走到这里；返回 null 让调用方的判空生效。
        if(KBEngine.app == null || typeof KBEngine.app.player !== "function")
            return null;
        return KBEngine.app.player();
    }

    /**
     * 平台 boss 口径：`level >= 99` 或 董事长/总裁。
     * 仅用于平台级能力（战绩、扩展信息等仍只放行 boss/bigboss 的查询）；
     * 「数据统计」和「点头像进 BOSS 面板」两个入口改用 HasManageScope()。
     */
    public static IsBossAccount():boolean
    {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return false;
        const level = Number(account.level);
        if(isFinite(level) && level >= 99)
            return true;
        // 老平台账号（董事长/总裁）没有 99 级，但同样是运营视角。
        const role = account.role == null ? "" : String(account.role);
        return role.indexOf("董事长") >= 0 || role.indexOf("总裁") >= 0;
    }

    /**
     * 游戏内两个 BOSS 入口的唯一判定：账号是否配置了可管理范围。
     * `union_manage` 或 `club_manage` 任一非空即为大小BOSS；不再看 level / 角色。
     */
    public static HasManageScope():boolean
    {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return false;
        return GameDataManager.SplitIdList(account.club_manage).length > 0 ||
            GameDataManager.SplitIdList(account.union_manage).length > 0;
    }

    /**
     * 牌桌内「牌局优化」（电量连点 3 下）的入口口径：账号是否被后台配成了**管理员 / 大小BOSS**。
     *
     * 后台「设置管理员」写的是两类范围（见 `XuanManager` 玩家列表「设置管理员」）：
     * - `club_manage`：可管理的俱乐部编号（俱乐部管理员）；
     * - `union_manage`：可管理的联盟编号（**联盟小BOSS 走这个**，`club_manage` 是空的）。
     * 所以只看 `club_manage` 会把联盟小BOSS 挡在门外，两类都要认。level / 角色不再参与。
     *
     * 能拿到房间 ID 时尽量按范围比对：
     * - `roomSetting.club_id` 命中 `club_manage` → 放行；
     * - 联盟共享房 `roomSetting.union_id` 非空 → 只认管理该联盟的账号（这一步是真拦）。
     * 普通俱乐部房的 `roomSetting` 里没有 `union_id`，客户端也查不到「本俱乐部属于哪个联盟」，
     * 无法精确比对联盟范围，此时按「已配置管理范围」放行；服务端仍会按 club_id 再复核。
     */
    public static IsCurrentClubAdmin():boolean
    {
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return false;
        const manages = GameDataManager.SplitIdList(account.club_manage);
        const unions = GameDataManager.SplitIdList(account.union_manage);
        if(manages.length === 0 && unions.length === 0)
            return false;

        const clubId = resolveRoomSettingClubId(account) || resolveMyRoomClubId(account, "");
        if(clubId !== "" && manages.indexOf(clubId) >= 0)
            return true;

        const unionId = resolveRoomSettingUnionId(account);
        if(unionId !== "")
            return unions.indexOf(unionId) >= 0;

        return true;
    }

    /**
     * 这个 ID 值是否代表「本账号」。真实 guuid 与后台绑定的靓号 `custom_id` 都算本人。
     *
     * 后台绑定「账号ID靓号」后，服务端在**客户端通道**会把下发的个人 ID 值换成靓号，
     * 报文里的 `user_id` 就不再等于 `account.guuid`；凡是拿 ID 相等做归属判断的地方
     * 都必须走这里，否则本人数据会被当成别人的丢掉（2026-11-15 邀请码消失即此因）。
     * 传空值或自身两个 ID 都拿不到时返回 true（不拦），由调用方其它判据决定。
     */
    public static IsSelfPlayerId(value:any):boolean
    {
        const text = value == null ? "" : String(value).trim();
        if(text === "")
            return true;
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return true;
        const selfIds:string[] = [];
        if(account.guuid != null && String(account.guuid).trim() !== "")
            selfIds.push(String(account.guuid).trim());
        if(account.custom_id != null && String(account.custom_id).trim() !== "")
            selfIds.push(String(account.custom_id).trim());
        // 两个 ID 都没拿到（属性还没下发）时不拦，避免整条链路被误挡。
        if(selfIds.length === 0)
            return true;
        return selfIds.indexOf(text) >= 0;
    }

    /** 逗号分隔编号列表：去空、去重；null/undefined 视为空。 */
    public static SplitIdList(value:any):string[]
    {
        const result:string[] = [];
        const text = value == null ? "" : String(value);
        for(const raw of text.split(","))
        {
            const id = raw.trim();
            if(id !== "" && result.indexOf(id) < 0)
                result.push(id);
        }
        return result;
    }

    //全局初始化
    initDataManager()
    {
        if(this.isInitSystem === true)
            return;
        this.isInitSystem = true;

        this.initKBE();

        DrhNameManager.getInstance().initManager();
        MobileManager.getInstance().InitGvoice();
        MobileManager.getInstance().InitTalkingData();
        WebWakeLockManager.init();
        // 提前准备设备标识，减少用户点击登录后的等待时间。
        DeviceIdentityManager.getInstance().prepare();
        QueueMatchManager.getInstance();
        RoomInviteManager.getInstance();

        
        
        //注册事件
        KBEngine.Event.register("onConnectionState", this, "onConnectionState");
        KBEngine.Event.register("onLoginFailed", this, "onLoginFailed");
        KBEngine.Event.register("onLoginBaseappFailed", this, "onLoginBaseappFailed");		
        KBEngine.Event.register("onReloginBaseappFailed", this, "onReloginBaseappFailed");
        KBEngine.Event.register("onReloginBaseappSuccessfully", this, "onReloginBaseappSuccessfully");
        KBEngine.Event.register("onLoginBaseapp", this, "onLoginBaseapp");   
        KBEngine.Event.register("onDisconnected", this, "onDisconnected");
        
        KBEngine.Event.register("onLoginSuccessfully", this, "onLoginSuccessfully");   

        
        KBEngine.Event.register("onEnterRoom", this, "onEnterRoom");
        KBEngine.Event.register("onGoToMain", this, "onGoToMain");        
        KBEngine.Event.register("onKicked", this, "onKicked");

        KBEngine.Event.register("set_client_status", this, "set_client_status");
        KBEngine.Event.register("SystemInfo", this, "SystemInfo"); //全局通知
        // §8.4 积分变动推送复用 PromptInfo 路由。牌桌面板只在游戏内存活，大厅会丢消息，
        // 因此由常驻层统一接收，保证大厅 / 游戏内都能弹提示。
        KBEngine.Event.register("PromptInfo", this, "onClubGoldChangePrompt");

        //初始化游戏配置

        //启动重连校验
        this.autoSendHeart();
        this.autoCheckConnectState();


        //注册程序切换后台前台消息
        cc.game.on(cc.game.EVENT_HIDE,()=>{
            //程序进入后台
            Debug.Log("程序进入后台了！！！！！！！！！！！！！！");
            this.dtLastExit = new Date().getTime();
        },this);
        cc.game.on(cc.game.EVENT_SHOW,()=>{
            //程序进入前台
            Debug.Log("程序恢复前台了！！！！！！！！！！！！！！");
            this.dtLastSuccess = new Date().getTime();

            // 回前台补一次 iOS 音频会话恢复：切后台时原生侧会停用会话，
            // OpenAL 的 context 不会自己重连，等引擎恢复运行后再让原生接管一次。
            setTimeout(()=>{ MobileManager.RestoreIOSAudio(); },800);

            //检验退出时长
            let span = new Date().getTime()-this.dtLastExit;
            Debug.Log("退出时长:"+span);
            if(span>1000*60*30 && !cc.sys.isBrowser)//超过30分钟需要重新登陆
            {
                UIManager.getInstance().closePanelByName("panelKefu",ClosePanelMode.Normal);
                cc.game.restart();
            }
        },this);
    }

    //初始化KB
    initKBE(){


        Debug.Error("初始化了一次KB");

        var args = new KBEngine.KBEngineArgs();
        const useWebWss = false//cc.sys.isBrowser;
        // 安全网关引导：
        //   原生（APK/IPA）—— 网关公钥、Noise 在 so/framework；协议由服务器动态下发，JS 只收发字节
        //   网页调试     —— 注入纯 JS 的 Noise 实现（构建时由 strip 脚本移除）
        if (cc.sys.isNative) {
            setupNativeGateway(KBEngine, "prod");
        } else {
            setupGatewaySocket(KBEngine);
        }
    
        args.ip = GameDataManager.GetSerVerIP();
        args.port = SERVER_PORT;
        args.isWss = useWebWss ? true : IS_USE_WSS; // Web统一WSS；Android/iOS保持原有WS
        args.wssProxyBaseURL = useWebWss ? WEB_KB_WSS_PROXY_BASE_URL : "";
        args.wssProxyAllowedPorts = useWebWss ? WEB_KB_WSS_ALLOWED_PORTS : [];
        args.isByIP = LOGIN_BY_IP;             //用ip还是用域名登录服务器   有修改官方的kbengine.js
        args.serverURL = SERVER_URL;

        args.defBaseAppIP = BASE_SERVER_IP //指定登录的BASEAPP地址

        KBEngine.create(args);
    }

    private cancelReconnectDelay():void {
        if(!this._reconnectDelayPending)
            return;
        this._reconnectDelayPending = false;
        this.unschedule(this.reconnectDelayHandler);
    }

    loginDelay(){
        // 静态协议表摘要不匹配：协议版本已变，自动重连只会无限重试，
        // 必须让玩家更新客户端，因此这里直接放弃重连。
        if(KBEngine.__staticMD5Mismatch)
            return;
        if(this._antiTheftLoginStopped || this._automaticReconnectStoppedByKick || this._loginTicketStopped)
            return;
        // onDisconnected 与连接失败事件可能同批到达，只保留一个3秒重连任务。
        if(this._reconnectDelayPending)
            return;
        this._reconnectDelayPending = true;
        this.scheduleOnce(this.reconnectDelayHandler,3);
    }

    onConnectionState(success) {
        if(!success)
        {
            Debug.Error(" Connect(" + KBEngine.app.ip + ":" + KBEngine.app.port + ") is error! (连接错误)");
            this.bLoginSuccess = false;

            this.loginDelay();
        }
        else
        {
            Debug.Log(" Connect(" + KBEngine.app.ip + ":" + KBEngine.app.port + ") 成功！");
        }
    }

    onLoginFailed(failedcode, datas?:any, ...rest:any[]) {
        // 封号：服务端用自定义失败码 0xA05 下发，并在 serverdatas 里带 UTF-8 封号文本。
        // 该码不在 server_errors.xml 中，必须在这里优先识别并把文本原样弹给玩家，同时停止自动重试。
        if(failedcode === GameDataManager.KbAccountBannedCode) {
            const raw = datas != null ? datas : (KBEngine.app != null ? KBEngine.app.serverdatas : null);
            const banText = this.decodeKbLoginFailureText(raw);
            KBEngine.INFO_MSG("Login is failed(登陆失败), 封号原因: " + banText);
            this._antiTheftLoginStopped = true;
            UIManager.getInstance().closePanelByName("panelLoading", ClosePanelMode.Top);
            UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover,
                banText !== "" ? banText : "账号已被封禁，请联系客服");
            return;
        }
        var logStr = '';
        if(failedcode == 20)
        {
           logStr = "Login is failed(登陆失败), err=" + KBEngine.app.serverErr(failedcode) + ", " + KBEngine.app.serverdatas;
        }
        else
        {
           logStr = "Login is failed(登陆失败), err=" + KBEngine.app.serverErr(failedcode);
        }    
        KBEngine.INFO_MSG(logStr);	


        if(this.isAntiTheftLoginError(failedcode))
        {
            this._antiTheftLoginStopped = true;
            UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,this.antiTheftLoginMessage(failedcode));
        }
        else if(!this.hasServerErrorDefinition(failedcode))
        {
            // 未登记的服务端错误不能自动重试，否则会反复登录、反复报错。
            // 数字错误码只保留在引擎日志中，不向玩家界面展示。
            this._antiTheftLoginStopped = true;
            UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,
                "登录失败，服务端拒绝了本次登录，请联系客服");
        }
        else if(this.isPasswordLoginError(failedcode))
        {
            // 账号或密码错误：不自动重试；同一账号连续错 5 次，本机锁 10 分钟。
            UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
            let locked = this._lastLoginManual && this.recordLoginPasswordFailure(this.strLastUserName);
            let message = "";
            try { message = (KBEngine.app.serverErrDes(failedcode) || "").toString(); } catch(error) { message = ""; }
            if(locked)
                message = GameDataManager.LoginPasswordLockMessage;
            else if(message == "")
                message = "账号或密码错误，请重新输入";
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,message);
        }
        else if(failedcode>=3 && failedcode<=6)
        {
            UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,KBEngine.app.serverErrDes(failedcode));
        }
        else
        {
            this.loginDelay();
        }

        
     }

     onReloginBaseappFailed(failedcode){
        KBEngine.INFO_MSG("reogin is failed(断线重连失败), err=" + KBEngine.app.serverErr(failedcode))
        this.loginDelay();
     }

     onReloginBaseappSuccessfully() {
        KBEngine.INFO_MSG("reogin is successfully!(断线重连成功!)")
    }

     onLoginBaseappFailed(failedcode) {
        KBEngine.INFO_MSG("LoginBaseapp is failed(登陆网关失败), err=" + KBEngine.app.serverErr(failedcode));
        this.loginDelay();
     }

     onLoginBaseapp() {
        KBEngine.INFO_MSG("Connect to loginBaseapp, please wait...(连接到网关， 请稍后...)");
     }

     onDisconnected() {
        KBEngine.INFO_MSG("onDisconnected：");
        // 1006 等异常关闭后原 socket 已不可用：立即停心跳和在线校验，避免往死连接发包并二次触发重连。
        this.bLoginSuccess = false;
        this.unschedule(this.callbackSendHeart);
        this.unschedule(this.callbackCheckConnectState);
        this.loginDelay();
     }

     onKicked(failedcode:number){
        KBEngine.INFO_MSG("服务器终止当前连接，停止自动重连！failedcode=" + failedcode);
        if(this._automaticReconnectStoppedByKick)
            return;

        // onKicked表示本次连接已经被服务端终止，与普通断网分开处理。
        // 多设备互踢时若旧客户端继续自动重连，会造成两个客户端循环互踢。
        this._automaticReconnectStoppedByKick = true;
        this.cancelReconnectDelay();
        this._loginAttempt++;
        this.bLoginSuccess = false;
        this.unschedule(this.callbackSendHeart);
        this.unschedule(this.callbackCheckConnectState);

        // 地址必须在切场景前取：login 场景会重建 KBEngine，这次连接的服务器信息届时已丢失。
        let serverAddr = "";
        try {
            if(KBEngine.app != null)
                serverAddr = KBEngine.app.getServerAddr(KBEngine.app.ip, KBEngine.app.port);
        } catch(error) {}

        let finishKick = (message:string)=>{
            // 探测期间玩家可能已经手动登录成功（会解除踢线锁），迟到结果不能再弹提示。
            if(!this._automaticReconnectStoppedByKick)
                return;
            // 留一条可核对的日志：线上出现误报时，靠它确认 failedcode 与判定结果。
            KBEngine.INFO_MSG("踢线提示判定：" + message + "，failedcode=" + failedcode);
            this._pendingForcedLogoutMessage = message;
            this._forcedLogoutReasonPending = false;
            let listeners = this._forcedLogoutListeners;
            this._forcedLogoutListeners = [];
            for(let i=0;i<listeners.length;i++)
            {
                try { listeners[i](message); } catch(error) {}
            }
        };

        // 踢线后本机已无法继续游戏：先把玩家送回登录页，提示文案等判定完成再推给登录页，
        // 避免先弹中性文案再改口。
        this._forcedLogoutReasonPending = true;
        this._pendingForcedLogoutMessage = "";
        UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
        WebSceneLoader.loadScene("login");

        // 服务器重启/关停/代理销毁是基础设施原因，绝不能因为登录入口还能握手就误报顶号。
        if(this.IsServerShutdownKick(failedcode)){
            finishKick(GameDataManager.KickMessageConnectionLost);
            return;
        }
        // 服务端为顶号定义了专属错误码时直接按错误名识别，不必探测。
        if(this.IsAnotherDeviceKick(failedcode)){
            finishKick(GameDataManager.KickMessageOtherDevice);
            return;
        }
        // 封禁/后台管理类踢人不能算成异地登录，同样保持中性提示。
        if(this.IsAdministrativeKick(failedcode)){
            finishKick(GameDataManager.KickMessageConnectionLost);
            return;
        }
        // 否则用登录服是否仍在提供服务来区分：服务器重启/停机时握手必然失败，
        // 保持中性提示；能连上说明服务端还在跑，本次踢线来自业务层（顶号）。
        this.ProbeKickReason(serverAddr,(byAnotherDevice:boolean)=>{
            finishKick(byAnotherDevice ? GameDataManager.KickMessageOtherDevice : GameDataManager.KickMessageConnectionLost);
        });
     }

     /**
      * 服务端错误码是否明确表示“账号在其他地方登录”。
      * 未定义或无法识别时返回 false，交由 ProbeKickReason 兜底，不能凭猜测报顶号。
      */
     private IsAnotherDeviceKick(failedcode:number):boolean
     {
        let code = "";
        let description = "";
        try { code = (KBEngine.app.serverErr(failedcode) || "").toString().toUpperCase(); } catch(error) {}
        try { description = (KBEngine.app.serverErrDes(failedcode) || "").toString(); } catch(error) {}
        if(code == "")
            return false;

        let keywords:string[] = ["ANOTHER_PLACE","ANOTHER_DEVICE","OTHER_DEVICE","OTHER_LOGIN","LOGIN_ANOTHER","KICKED_BY_LOGIN"];
        for(let i=0;i<keywords.length;i++)
        {
            if(code.indexOf(keywords[i]) >= 0)
                return true;
        }
        return description.indexOf("其他设备") >= 0 ||
            description.indexOf("异地登录") >= 0 ||
            description.indexOf("其他地方登录") >= 0;
     }

     /**
      * 服务端错误码是否明确表示服务器关闭/重启/连接代理被销毁。
      * 例如重启时 KBEngine 会踢线 SERVER_ERR_PROXY_DESTROYED (failedcode=11)，
      * 而登录入口可能还在/很快恢复，不能走 ProbeKickReason 的“能握手=顶号”推断。
      */
     private IsServerShutdownKick(failedcode:number):boolean
     {
        // 实测线上重启/代理销毁踢线 failedcode=11（SERVER_ERR_PROXY_DESTROYED）；
        // serverErrs 描述尚未导入时也保留数字兜底，避免再次被 Probe 误判成顶号。
        if(failedcode === 11)
            return true;
        let code = "";
        let description = "";
        try { code = (KBEngine.app.serverErr(failedcode) || "").toString().toUpperCase(); } catch(error) {}
        try { description = (KBEngine.app.serverErrDes(failedcode) || "").toString(); } catch(error) {}
        let keywords:string[] = ["PROXY_DESTROYED","SERVER_SHUTDOWN","SERVER_SHUTTING_DOWN","SERVER_RESTART","SERVER_RESTARTING","SERVER_MAINTENANCE"];
        for(let i=0;i<keywords.length;i++)
        {
            if(code.indexOf(keywords[i]) >= 0)
                return true;
        }
        let text = description.toString();
        return text.indexOf("服务器重启") >= 0 || text.indexOf("服务器关闭") >= 0 ||
            text.indexOf("服务器维护") >= 0 || text.indexOf("服务端维护") >= 0 ||
            text.indexOf("服务器正在关闭") >= 0 || text.indexOf("服务器即将关闭") >= 0;
     }

     /**
      * 服务端错误码是否表示封禁、后台管理等非登录类踢人：这类同样只给中性提示，
      * 不能因为服务端在线就误报成“其他设备登录”。
      */
     private IsAdministrativeKick(failedcode:number):boolean
     {
        let code = "";
        try { code = (KBEngine.app.serverErr(failedcode) || "").toString().toUpperCase(); } catch(error) {}
        if(code == "")
            return false;
        let keywords:string[] = ["BAN","FORBID","FREEZE","BLOCK","ADMIN","GM_"];
        for(let i=0;i<keywords.length;i++)
        {
            if(code.indexOf(keywords[i]) >= 0)
                return true;
        }
        return false;
     }

     /**
      * 探测登录服是否仍在提供服务，用来区分顶号与服务器重启。
      * 只做 WebSocket 握手、连上即关闭，不发送登录包，不会产生新的在线会话。
      */
     private ProbeKickReason(serverAddr:string,done:(byAnotherDevice:boolean)=>void)
     {
        let finished = false;
        let pending = 0;
        let sockets:any[] = [];
        let timer:any = null;

        let closeAll = ()=>{
            for(let i=0;i<sockets.length;i++)
            {
                let socket:any = sockets[i];
                if(socket == null)
                    continue;
                try {
                    socket.onopen = null;
                    socket.onerror = null;
                    socket.onclose = null;
                    socket.close();
                } catch(error) {}
            }
            sockets = [];
        };

        let finish = (online:boolean)=>{
            if(finished)
                return;
            finished = true;
            if(timer != null)
            {
                clearTimeout(timer);
                timer = null;
            }
            closeAll();
            done(online);
        };

        // 拿不到地址、客户端不支持 WebSocket 时按服务端不可用处理，保持中性提示。
        let WebSocketCtor:any = (typeof WebSocket === "undefined") ? null : WebSocket;
        if(WebSocketCtor == null)
        {
            finish(false);
            return;
        }

        let candidates:string[] = [];
        if(serverAddr != "")
            candidates.push(serverAddr);
        // 原生端直连 KBEngine 的握手在部分环境会被服务端协议头校验拒绝，
        // 因此再补一个公网 WSS 反代入口：两个入口任一握手成功都说明服务端仍在跑，
        // 而服务器停机/重启时两个入口都会失败。
        let proxyAddr = this.GetKickProbeProxyAddr(serverAddr);
        if(proxyAddr != "" && proxyAddr != serverAddr)
            candidates.push(proxyAddr);
        if(candidates.length == 0)
        {
            finish(false);
            return;
        }

        let failOne = ()=>{
            pending--;
            if(pending <= 0)
                finish(false);
        };

        timer = setTimeout(()=>{ finish(false); },GameDataManager.KickProbeTimeoutMs);
        for(let i=0;i<candidates.length;i++)
        {
            // 前一个入口可能同步抛错并已判负，别再建新连接，否则这个 socket 不会被关掉。
            if(finished)
                break;
            pending++;
            try {
                let socket:any = new WebSocketCtor(candidates[i]);
                sockets.push(socket);
                let settled = false;
                socket.onopen = ()=>{
                    settled = true;
                    finish(true);
                };
                socket.onerror = ()=>{
                    if(settled)
                        return;
                    settled = true;
                    failOne();
                };
                socket.onclose = ()=>{
                    if(settled)
                        return;
                    settled = true;
                    failOne();
                };
            } catch(error) {
                failOne();
            }
        }
     }

     /**
      * 公网 WSS 反代入口（与网页版登录同一个地址），仅在端口白名单内拼接。
      * 传入的已经是代理地址时返回空串，避免重复探测同一入口。
      */
     private GetKickProbeProxyAddr(serverAddr:string):string
     {
        if(serverAddr.indexOf("wss://") == 0 || serverAddr.indexOf("https://") == 0)
            return "";

        let portText = "";
        try { portText = String(KBEngine.app.port); } catch(error) {}
        if(!/^\d+$/.test(portText))
            return "";
        let portNumber = parseInt(portText,10);
        if(WEB_KB_WSS_ALLOWED_PORTS.length > 0 && WEB_KB_WSS_ALLOWED_PORTS.indexOf(portNumber) < 0)
            return "";

        let proxyBaseURL = WEB_KB_WSS_PROXY_BASE_URL;
        if(proxyBaseURL == "")
            return "";
        if(proxyBaseURL.charAt(proxyBaseURL.length - 1) != "/")
            proxyBaseURL += "/";
        return proxyBaseURL + portText + "/";
     }

     onLoginSuccessfully(){
        KBEngine.INFO_MSG("登陆服务器成功！");
        
        // 成功登录后取消任何尚未触发的延迟重连，避免旧定时器再次发起登录。
        this.cancelReconnectDelay();
        //登陆成功，启动心跳校验
        this.dtLastSuccess = new Date().getTime();
        this.bLoginSuccess = true;
        // 登录成功即清掉该账号的密码错误计数（锁定中的账号本来也走不到这里）。
        this.clearLoginPasswordFailure(this.strLastUserName);
        this._antiTheftLoginStopped = false;
        this.antiTheftAutoBindDoneThisLogin = false;
        this._automaticReconnectStoppedByKick = false;
        this._loginTicketStopped = false;
        // 重新登录成功说明上一次踢线提示已经过期，清掉残留，避免下次进登录页又弹一次。
        this._forcedLogoutReasonPending = false;
        this._pendingForcedLogoutMessage = "";
        this._forcedLogoutListeners = [];
        UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);

        //恢复重连校验        
        this.autoSendHeart();
        this.autoCheckConnectState();
     }

     //自动发送心跳
     autoSendHeart()
     {
        this.unschedule(this.callbackSendHeart);
        this.schedule(this.callbackSendHeart,2,cc.macro.REPEAT_FOREVER,0.1); //每2秒发送一次心跳
     }
     //发送心跳处理回调
     callbackSendHeart()
     {
        if(!this.bLoginSuccess) //没有登陆成功，不发送心跳
        {
            Debug.Info("没有登陆，暂不获取心跳!");
            return;
        }
        var account = KBEngine.app.player();
 
        try
        {
            account.reqHeart();
        }
        catch(e)
        {

        }

        
     }

     //自动断网检测
     autoCheckConnectState()
     {
        this.unschedule(this.callbackCheckConnectState);
        this.schedule(this.callbackCheckConnectState,1,cc.macro.REPEAT_FOREVER,1);
     }
     //断网检测回调
     callbackCheckConnectState()
     {
        if(!this.bLoginSuccess) //没有登陆不校验
        {
            Debug.Info("没有登陆不校验55555");
            return;
        }
        //Debug.Log("dtLastSuccess:"+this.dtLastSuccess);
        let span = new Date().getTime()-this.dtLastSuccess;
        //Debug.Log("校验结果:"+span);
        if(span>1000*6)
        {
            Debug.Log("网络校验异常，准备重新连接!");
            this.bLoginSuccess = false;
            this.cancelReconnectDelay();
            UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);

            //超时，直接重连
            this.loginGame(this.strLastUserName,this.strLastPass,"重连");
        }
        
     }

    
    // ---- 登录密码连续失败锁定（按账号，存本机） ----

    private loginPasswordFailKey(account:string):string
    {
        return "qing_login_fail_" + (account || "").trim().toLowerCase();
    }

    private readLoginPasswordFailState(account:string):{n:number,first:number,lock:number}
    {
        try
        {
            let raw = cc.sys.localStorage.getItem(this.loginPasswordFailKey(account));
            if(raw == null || raw == "")
                return {n:0,first:0,lock:0};
            let data = JSON.parse(raw);
            return {
                n:Number(data != null && data.n != null ? data.n : 0) || 0,
                first:Number(data != null && data.first != null ? data.first : 0) || 0,
                lock:Number(data != null && data.lock != null ? data.lock : 0) || 0
            };
        }
        catch(error)
        {
            return {n:0,first:0,lock:0};
        }
    }

    private writeLoginPasswordFailState(account:string,state:{n:number,first:number,lock:number})
    {
        try
        {
            cc.sys.localStorage.setItem(this.loginPasswordFailKey(account),JSON.stringify(state));
        }
        catch(error) {}
    }

    /** 剩余锁定毫秒数，0 表示未锁定；锁定过期或窗口过期会把计数清零。 */
    private loginPasswordLockRemainMs(account:string):number
    {
        let state = this.readLoginPasswordFailState(account);
        let now = new Date().getTime();
        if(state.lock > now)
            return state.lock - now;
        if(state.lock > 0)
        {
            this.writeLoginPasswordFailState(account,{n:0,first:0,lock:0});
            return 0;
        }
        if(state.first > 0 && now - state.first > GameDataManager.LoginFailWindowMs)
            this.writeLoginPasswordFailState(account,{n:0,first:0,lock:0});
        return 0;
    }

    /** 记一次密码错误，返回 true 表示本次刚好触发 10 分钟锁定。 */
    private recordLoginPasswordFailure(account:string):boolean
    {
        let now = new Date().getTime();
        let state = this.readLoginPasswordFailState(account);
        if(state.lock > now)
            return true;
        if(state.lock > 0 || state.first <= 0 || now - state.first > GameDataManager.LoginFailWindowMs)
            state = {n:0,first:0,lock:0};
        state.n += 1;
        if(state.first <= 0)
            state.first = now;
        if(state.n >= GameDataManager.LoginPasswordFailLimit)
            state.lock = now + GameDataManager.LoginPasswordLockMs;
        this.writeLoginPasswordFailState(account,state);
        return state.lock > now;
    }

    private clearLoginPasswordFailure(account:string)
    {
        this.writeLoginPasswordFailState(account,{n:0,first:0,lock:0});
    }

    async loginGame(strUserName:string,strPass:string,other:string)
    {
        // 改包/测试签名/重签名 APK 不允许进入游戏；服务端完整性强校验见注册/改密 WS。
        if (!isOfficialAndroidClient())
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,CLIENT_INTEGRITY_MESSAGE);
            return;
        }
        this.strLastUserName = strUserName;
        this.strLastPass = strPass;
        this._lastLoginManual = other !== "重连";
        if(other !== "重连")
        {
            this._antiTheftLoginStopped = false;
            this._automaticReconnectStoppedByKick = false;
            this._loginTicketStopped = false;
            this._banKickInProgress = false;
        }
        if(this._antiTheftLoginStopped || this._automaticReconnectStoppedByKick || this._loginTicketStopped)
            return;
        this.cancelReconnectDelay();
        // 手动登录被锁定时直接拦在本地，不再发包；重连不拦（重连用的是上次成功的密码）。
        if(this._lastLoginManual && this.loginPasswordLockRemainMs(strUserName) > 0)
        {
            UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,GameDataManager.LoginPasswordLockMessage);
            return;
        }
        let attempt = ++this._loginAttempt;
        UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);
        let loginData = await DeviceIdentityManager.getInstance().createLoginData(other === "重连" ? "reconnect" : "login");
        if(attempt !== this._loginAttempt || this._antiTheftLoginStopped || this._automaticReconnectStoppedByKick)
            return;
        // 每次 Loginapp_login（含重连）都申请一张新的一次性登录票据，放进 clientdatas.login_ticket。
        // 取票失败不能再把无票登录发给 KBE：KBE 会返回泛化的 SERVER_ERR_OP_FAILED，客户端旧逻辑会每 3 秒无限重试。
        let ticketResult = await this.requestLoginTicket(strUserName, strPass);
        if(attempt !== this._loginAttempt || this._antiTheftLoginStopped || this._automaticReconnectStoppedByKick || this._loginTicketStopped)
            return;
        if(!ticketResult.ok)
        {
            this.stopLoginOnTicketFailure(ticketResult.code, ticketResult.message);
            return;
        }
        if(ticketResult.ticket !== "")
            loginData = this.withLoginTicket(loginData, ticketResult.ticket);
        KBEngine.Event.fire("login", strUserName, strPass, loginData);
    }

    /** 取票业务失败：关闭加载、按错误类型弹窗并停止自动重试（账号密码错误仍沿用本机 5 次/10 分钟锁定）。 */
    private stopLoginOnTicketFailure(code:string, message:string):void
    {
        this._loginTicketStopped = true;
        UIManager.getInstance().closePanelByName("panelLoading",ClosePanelMode.Top);
        const normalized = String(code || "").toUpperCase();
        let text = String(message || "").trim();
        if(normalized === "ACCOUNT_OR_PAY_PASSWORD_WRONG")
        {
            const locked = this._lastLoginManual && this.recordLoginPasswordFailure(this.strLastUserName);
            if(locked)
                text = GameDataManager.LoginPasswordLockMessage;
            else if(text === "")
                text = "账号或登录密码错误，请重新输入";
        }
        else if(text === "")
        {
            if(normalized === "RATE_LIMITED") text = "请求过于频繁，请稍后再试";
            else if(normalized === "ATTEST_REQUIRED") text = "当前设备环境异常，请使用官方客户端后重试";
            else if(normalized === "ENV_REJECTED") text = "当前设备环境异常，请使用官方客户端后重试";
            else if(normalized === "TIMEOUT") text = "登录请求超时，请检查网络后重试";
            else text = "登录失败，请检查网络后重试";
        }
        Debug.Log("登录失败(" + normalized + "):" + text);
        UIManager.getInstance().showPanel("panelMsgView",ShowPanelMode.Cover,text);
    }

    /** 通过加密安全通道向 XuanManager 申请 KBE 登录票据；返回明确错误码与文案，不再用空串掩盖失败原因。 */
    private async requestLoginTicket(account:string, password:string):Promise<{ok:boolean;ticket:string;code:string;message:string}>
    {
        // 仅 localhost 预览：由本地回退模块返回额外字段；发布构建该模块被替换为空实现，不携带任何调试字段。
        let extraFields: { [key: string]: string } = {};
        try { extraFields = await buildLocalTicketExtras(account); } catch(error) { extraFields = {}; }
        let deviceId = "";
        try
        {
            const identity = await DeviceIdentityManager.getInstance().prepare();
            if(identity != null && identity.available === true)
                deviceId = identity.deviceId;
        }
        catch(error) { deviceId = ""; }
        return await new Promise<{ok:boolean;ticket:string;code:string;message:string}>((resolve)=>{
            let done = false;
            let timer:any = null;
            const finish = (ok:boolean, ticket:string, code:string, message:string)=>{
                if(done) return;
                done = true;
                if(timer != null) clearTimeout(timer);
                resolve({ok:ok,ticket:ticket,code:code,message:message});
            };
            timer = setTimeout(()=>finish(false,"","TIMEOUT","登录请求超时，请检查网络后重试"), 8000);
            try
            {
                PasswordSecureClient.issueLoginTicket({
                    account: account,
                    loginPassword: password,
                    deviceId: deviceId,
                    extraFields: extraFields,
                }, (result)=>{
                    const data = result != null ? result.data : null;
                    const ticket = data != null && data.ticket != null ? String(data.ticket) : "";
                    if(!result.ok || ticket === "")
                    {
                        const code = result != null && result.error != null && result.error.code != null
                            ? String(result.error.code) : "TICKET_FAILED";
                        const message = result != null && result.error != null && result.error.message
                            ? String(result.error.message) : "登录票据获取失败";
                        Debug.Log("登录票据获取失败:" + message);
                        finish(false,"",code,message);
                        return;
                    }
                    finish(true,ticket,"","");
                });
            }
            catch(error)
            {
                Debug.Log("登录票据请求异常:" + error);
                finish(false,"","CLIENT_ERROR","登录请求失败，请重试");
            }
        });
    }

    /** 把一次性票据并入 clientdatas JSON；原字段（version/platform/device_id/scene）保持不变。 */
    private withLoginTicket(loginData:string, ticket:string):string
    {
        try
        {
            const parsed:any = JSON.parse(loginData);
            if(parsed != null && typeof parsed === "object" && !Array.isArray(parsed))
            {
                parsed.login_ticket = ticket;
                return JSON.stringify(parsed);
            }
        }
        catch(error) { /* 非 JSON 的历史数据保持原样 */ }
        return loginData;
    }

    public consumeForcedLogoutMessage():string
    {
        let message = this._pendingForcedLogoutMessage;
        this._pendingForcedLogoutMessage = "";
        return message;
    }

    /**
     * 踢线原因是否还在判定。登录页必须先问这个再决定：
     * 判定中说明文案稍后由 AddForcedLogoutListener 推送，不能当成“没有提示”。
     */
    public IsForcedLogoutReasonPending():boolean
    {
        return this._forcedLogoutReasonPending;
    }

    public AddForcedLogoutListener(listener:(message:string)=>void)
    {
        if(listener == null)
            return;
        this._forcedLogoutListeners.push(listener);
    }

    public RemoveForcedLogoutListener(listener:(message:string)=>void)
    {
        let index = this._forcedLogoutListeners.indexOf(listener);
        if(index >= 0)
            this._forcedLogoutListeners.splice(index,1);
    }

    /**
     * 退出登录 / 切换账号的统一入口。
     * 本地只清空密码（pass），账号（unionid）等其它信息全部保留，
     * 登录页仍会回填上次的账号，玩家只需重新输入密码。
     * 设置页的“切换账号”和登录状态异常弹窗的“切换账号”必须都走这里，
     * 否则两条入口的行为会分叉。
     */
    public logoutToLogin()
    {
        // 先按当前账号清房间邀请等会话数据：这一步要用 unionid 解析账号，
        // 必须排在清密码之前，这样保留账号后也能命中同一份本地记录。
        RoomInviteManager.getInstance().clearCurrentAccountSession();
        // 仅清空密码字段；unionid 等账号信息保留。
        cc.sys.localStorage.setItem("pass","");
        this.strLastPass = "";
        this.cancelReconnectDelay();
        this.bLoginSuccess = false;
        // cc.game.restart() 只重跑场景、不重置模块，KBEngine.app 是模块级单例，
        // 旧实例不清掉会在新场景 initKBE() 时命中
        // “Assertion of KBEngine.app not is null”，并且旧实例的 update 定时器和
        // login/logout 事件处理器会留到新场景，导致登录包和心跳被发两遍。
        // KBEngine.destroy() 会清定时器、卸事件、关掉旧 socket 后置空，是干净拆卸，
        // 不会像 app.logout() 那样在消息表已清理时抛异常。
        try
        {
            if(typeof KBEngine.destroy === "function")
                KBEngine.destroy();
        }
        catch(error)
        {
            Debug.Error("切换账号时注销 KBEngine 失败:" + error);
        }
        cc.game.restart();
    }

    /** 把 KBEngine 登录失败事件里的 serverdatas（Uint8Array / ArrayBuffer / 字符串）解码成 UTF-8 文本。 */
    private decodeKbLoginFailureText(datas:any):string
    {
        if(datas == null)
            return "";
        if(typeof datas === "string")
            return datas.replace(/\u0000+$/g, "").trim();
        let bytes:Uint8Array = null;
        try {
            if(datas instanceof Uint8Array)
                bytes = datas;
            else if(datas instanceof ArrayBuffer)
                bytes = new Uint8Array(datas);
            else if(typeof ArrayBuffer !== "undefined" && typeof ArrayBuffer.isView === "function" && ArrayBuffer.isView(datas))
                bytes = new Uint8Array(datas.buffer, datas.byteOffset || 0, datas.byteLength);
            else if(Array.isArray(datas))
                bytes = new Uint8Array(datas);
        } catch(error) { bytes = null; }
        if(bytes == null || bytes.length === 0)
            return "";
        let text = "";
        try {
            if(typeof TextDecoder !== "undefined")
                text = new TextDecoder("utf-8").decode(bytes);
        } catch(error) { text = ""; }
        if(text === "") {
            try { text = KBEngine.utf8ArrayToString(bytes) || ""; } catch(error) { text = ""; }
        }
        return text.replace(/\u0000+$/g, "").trim();
    }

    private hasServerErrorDefinition(failedcode:number):boolean
    {
        return KBEngine.app != null &&
            KBEngine.app.serverErrs != null &&
            KBEngine.app.serverErrs[failedcode] != null;
    }

    private isAntiTheftLoginError(failedcode:number):boolean
    {
        if(failedcode === GameDataManager.KbAntiTheftDeviceMismatchCode)
            return true;
        let code = "";
        let description = "";
        try { code = (KBEngine.app.serverErr(failedcode) || "").toString(); } catch(error) {}
        try { description = (KBEngine.app.serverErrDes(failedcode) || "").toString(); } catch(error) {}
        let text = (code + " " + description).toUpperCase();
        return text.indexOf("ANTI_THEFT_DEVICE_REQUIRED") >= 0 ||
            text.indexOf("ANTI_THEFT_DEVICE_INVALID") >= 0 ||
            text.indexOf("ANTI_THEFT_DEVICE_MISMATCH") >= 0 ||
            text.indexOf("ANTI_THEFT_VERIFY_UNAVAILABLE") >= 0 ||
            text.indexOf("当前设备不是绑定设备") >= 0 ||
            text.indexOf("防盗号校验暂不可用") >= 0;
    }

    /**
     * 服务端错误码是否表示“账号或密码不正确”。
     * 名字优先（各服 server_errors 可能不同），名字里看不出时按描述兜底。
     * 未登记的码在上游分支已经拦掉，这里只处理有明确登记的情况。
     */
    private isPasswordLoginError(failedcode:number):boolean
    {
        let code = "";
        let description = "";
        try { code = (KBEngine.app.serverErr(failedcode) || "").toString().toUpperCase(); } catch(error) {}
        try { description = (KBEngine.app.serverErrDes(failedcode) || "").toString(); } catch(error) {}
        if(code.indexOf("NAME_PASSWORD") >= 0 || code.indexOf("PASSWORD") >= 0 ||
            code.indexOf("NOT_MATCH") >= 0 || code.indexOf("ACCOUNT_LOGIN_FAILED") >= 0)
            return true;
        return description.indexOf("密码") >= 0 || description.toUpperCase().indexOf("PASSWORD") >= 0;
    }

    private antiTheftLoginMessage(failedcode:number):string
    {
        if(failedcode === GameDataManager.KbAntiTheftDeviceMismatchCode)
            return "当前账号已绑定设备，请先解绑";
        let code = "";
        let description = "";
        try { code = (KBEngine.app.serverErr(failedcode) || "").toString().toUpperCase(); } catch(error) {}
        try { description = (KBEngine.app.serverErrDes(failedcode) || "").toString(); } catch(error) {}
        if(code.indexOf("ANTI_THEFT_DEVICE_REQUIRED") >= 0)
            return "防盗号已开启，请升级或重新打开最新版客户端";
        if(code.indexOf("ANTI_THEFT_DEVICE_INVALID") >= 0)
            return "当前设备信息获取失败，请重启游戏后再试";
        if(code.indexOf("ANTI_THEFT_DEVICE_MISMATCH") >= 0 || description.indexOf("当前设备不是绑定设备") >= 0)
            return "当前账号已绑定设备，请先解绑";
        if(code.indexOf("ANTI_THEFT_VERIFY_UNAVAILABLE") >= 0 || description.indexOf("防盗号校验暂不可用") >= 0)
            return "防盗号校验暂不可用，请稍后再试或联系客服";
        return description == "" ? "防盗号校验失败，请联系客服" : description;
    }

    //回到大厅
    onGoToMain()
    {
        WebSceneLoader.loadScene("login");
    }
    onEnterRoom(nCode:number,nRoomID:number)
    {
        // 进房成功回包是房间上下文的最早权威节点。先交给常驻排队管理器
        // 保存，避免结算或旧退出逻辑提前清空Account.roomID后丢失原房间号。
        if(nCode == 0x200)
            QueueMatchManager.getInstance().rememberEnteredRoom(nRoomID);
        if(QueueMatchManager.getInstance().isHandlingRoomNavigation())
            return;
        if(nCode != 0x200 && cc.director.getScene().name != "login")
        {
            this.onGoToMain();
        }
    }

    public set_client_status()
    {
        let account = GameDataManager.getAccount();
        let client_status = account == null ? "" : String(account.client_status == null ? "" : account.client_status);
        if(client_status.trim() == "")
        {
            this._banKickInProgress = false;
            UIManager.getInstance().closePanelByName("panelLoginErrorEx",ClosePanelMode.Top);
            return;
        }
        this.kickToLoginForBan(client_status);
    }

    /**
     * 账号被后台封禁：服务端下发 client_status（封号文本）后不能只弹全屏提示留在游戏里，
     * 必须立刻断开连接并切回登录界面；封号文本交给登录页的强制下线提示弹出。
     * 仿照 onKicked：停止自动重连/心跳/连接检查并复位登录尝试计数。
     */
    private kickToLoginForBan(clientStatus:string)
    {
        if(this._banKickInProgress)
            return;
        this._banKickInProgress = true;
        this._antiTheftLoginStopped = true;
        this._automaticReconnectStoppedByKick = true;
        this.cancelReconnectDelay();
        this._loginAttempt++;
        this.bLoginSuccess = false;
        try { this.unschedule(this.callbackSendHeart); } catch(error) {}
        try { this.unschedule(this.callbackCheckConnectState); } catch(error) {}
        try
        {
            if(KBEngine.app != null && typeof KBEngine.app.disconnect === "function")
                KBEngine.app.disconnect();
        }
        catch(error) {}
        try { RoomInviteManager.getInstance().clearCurrentAccountSession(); } catch(error) {}
        const message = clientStatus.trim() !== "" ? clientStatus.trim() : "账号已被封禁，请联系客服";
        KBEngine.INFO_MSG("账号被封禁，断开连接并回登录界面: " + message);
        this._forcedLogoutReasonPending = false;
        let listeners = this._forcedLogoutListeners;
        this._forcedLogoutListeners = [];
        if(listeners.length > 0)
        {
            this._pendingForcedLogoutMessage = "";
            for(let i = 0; i < listeners.length; i++)
            {
                try { listeners[i](message); } catch(error) {}
            }
        }
        else
        {
            this._pendingForcedLogoutMessage = message;
        }
        let ui = UIManager.getInstance();
        ui.closePanelByName("panelLoading", ClosePanelMode.Top);
        ui.closePanelByName("panelLoginErrorEx", ClosePanelMode.Top);
        WebSceneLoader.loadScene("login");
    }
    private _callAUtoSendNotify = null;
    public StartAutoSendNotify(strMsg:string,nDelay:number)
    {
        if(this._callAUtoSendNotify != null)
            this.unschedule(this._callAUtoSendNotify);
        this._callAUtoSendNotify = this.callAutoSendNotify.bind(this,strMsg);
        this.schedule(this._callAUtoSendNotify,nDelay,cc.macro.REPEAT_FOREVER,0.1);
    }
    public callAutoSendNotify(strMsg:string)
    {
        GameDataManager.getAccount().reqHallCommand(strMsg, "P@通知_所有玩家_信息");
    }
    public StopAutoSendNotify()
    {
        if(this._callAUtoSendNotify != null)
            this.unschedule(this._callAUtoSendNotify);
    }

    // ------------------------------------------------------------------
    // §8.4 俱乐部积分变动推送（上分 / 下分 / 改分 / 赠送）
    // 服务端复用 PromptInfo 路由推给被操作的玩家 B，不新增路由、不改 Account.def。
    // 这里常驻注册：panelGameView 只在游戏内活着，大厅收到的 PromptInfo 原本会被丢掉。
    // ------------------------------------------------------------------

    /** 推送里的 type 枚举；老 PromptInfo（坐下失败、留座、结算等）不带这个字段。 */
    private static readonly ClubGoldPushTypes:string[] = ["上分", "下分", "积分调整", "赠送"];

    private _clubGoldPushSeen:string[] = [];
    private _clubGoldPushSeenMap:{[key:string]:boolean} = {};

    /** 供牌桌面板复用：命中时它不再走牌桌内嵌 Label，避免同一次通知出现两种提示。 */
    public static IsClubGoldChangePush(json:any):boolean
    {
        if(json == null || typeof json !== "object")
            return false;
        const type = json["type"];
        if(type == null)
            return false;
        return GameDataManager.ClubGoldPushTypes.indexOf(String(type)) >= 0;
    }

    public onClubGoldChangePrompt(strMsg:any):void
    {
        if(!strMsg)
            return;
        let json:any = null;
        if(typeof strMsg === "object")
            json = strMsg;
        else
        {
            try
            {
                // 与 panelGameView.ParsePromptInfo 一致：容忍服务端历史消息里的尾逗号。
                json = JSON.parse(String(strMsg).replace(/,\s*([}\]])/g, "$1"));
            }
            catch(error)
            {
                return;
            }
        }
        if(!GameDataManager.IsClubGoldChangePush(json))
            return;

        // word 是服务端拼好的完整文案，客户端不自己拼。
        const word = json["word"] == null ? "" : String(json["word"]);
        if(word === "")
            return;

        const clubId = json["club_id"] == null ? "" : String(json["club_id"]);
        const balance = json["balance"] == null ? "" : String(json["balance"]);
        // 服务端可能重发同一条通知：按业务字段 + 服务端时间做幂等，避免重复弹窗。
        const key = [json["id"], clubId, json["type"], json["gold"], balance,
                     json["opter_guuid"], json["date"], word].join("|");
        if(this.IsDuplicateClubGoldPush(key))
            return;

        this.ApplyClubGoldBalance(clubId, balance);
        UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover, word);
    }

    private IsDuplicateClubGoldPush(key:string):boolean
    {
        if(this._clubGoldPushSeenMap[key] === true)
            return true;
        this._clubGoldPushSeenMap[key] = true;
        this._clubGoldPushSeen.push(key);
        if(this._clubGoldPushSeen.length > 64)
        {
            const oldest = this._clubGoldPushSeen.shift();
            if(oldest)
                delete this._clubGoldPushSeenMap[oldest];
        }
        return false;
    }

    /** 用 balance 覆盖本地俱乐部积分，再走现成的 set_club_gold 事件刷新各面板余额显示。 */
    private ApplyClubGoldBalance(clubId:string, balance:string):void
    {
        if(!clubId || balance.trim() === "" || !Number.isFinite(Number(balance)))
            return;
        const account:any = GameDataManager.getAccount();
        if(account == null)
            return;
        let value:any = account.club_gold;
        const wasString = typeof value === "string";
        if(wasString)
        {
            try { value = JSON.parse(value); }
            catch(error) { value = {}; }
        }
        if(value == null || typeof value !== "object" || Array.isArray(value))
            value = {};
        value[clubId] = balance;
        account.club_gold = wasString ? JSON.stringify(value) : value;
        KBEngine.Event.fire("set_club_gold", account.club_gold);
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
        let strContent:string = data["system_content"]
        let arrayAll = strContent.split(',');

        UIManager.getInstance().showPanel("panelCloudNotify",ShowPanelMode.Top,arrayAll[4]);        
        
    }

}
