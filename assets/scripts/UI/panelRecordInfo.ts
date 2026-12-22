import UIPanelViewBase from "../common/UIPanelViewBase";
import GameDataManager from "../GameDataManager";
import ScrollViewEx from "../common/ScrollViewEx";
import Tool from "../common/Tool";
import ImageManager from "../logic/ImageManager";
import UIManager from "../common/UIManager";
import { CardInfo, ShowPanelMode } from "../common/GameDef";
import PKCardInfoScript from "../logic/PKCardInfoScript";
import DrhNameManager from "../logic/DrhNameManager";
import DrhLogicMgr from "../logic/DrhLogicMgr";
import Debug from "../common/Debug";
import MobileManager from "../mobile/MobileManager";
import { resolve } from "path";
import WebLoadingManager from "../common/WebLoadingManager";
import PanelGameView from "./panelGameView";
import QueueMatchManager from "../logic/QueueMatchManager";

var KBEngine = require("kbengine");
const {ccclass, property} = cc._decorator;

@ccclass
export default class panelRecordInfo extends UIPanelViewBase {

    private PAGE_PER_COUNT:string = "50";
    private strRoomID:string = "";
    private scrollRecordList:ScrollViewEx = null;
    private scrollRecordPlays:ScrollViewEx = null;
    private strCurDi:string = ""; //当前底皮
    private reviewCardBackFrame:cc.SpriteFrame = null; // 牌局回顾 V10 固定黑红金牌背

    /** 取牌局回顾 V10 的固定牌背；节点不存在时返回 null（回退到玩家设置）。 */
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

    private strGameTime:string = "";
    private strGameJiangChi:string = "";
    private strGameName:string = "";
    private strGameDipi:string = "";
    private strGameTimeDef:string = "";
    private strPlayMode:string = "";
    private strRound:string = "";
    private nTotleIn:number = 0;
    private nMaxWin:number = -9999999; //赢最多的人          
    private nMinWin:number = 99999999;     //输最多的人
    private nMaxIn:number = -1;            //最多带入的人
    private strMaxWinID:string = "";
    private strMinWinID:string = "";
    private strMaxInID:string = "";
    private strMaxWinName:string = "";
    private strMinWinName:string = "";
    private strMaxInName:string = "";

    private nLaoMo:number = 999999999;
    private strLaoMoID:string = "";
    private strLaoMoName:string = "";

    private strPingtai:string = "0"; //平台得到的奖励

    private nCurPage = 1;
    private queueButton:cc.Node = null;
    /** 牌局回顾标题行展示的「芒果」（奖池沿用 strOther9，与牌桌内那份同口径）。 */
    private strReviewMang:string = "";
    /** V19 结算回顾/文字牌谱：标题、标签与方向箭头贴图缓存（取自已隐藏的 V19资源 节点）。 */
    private reviewV19Frames:{[k:string]:cc.SpriteFrame} = {};
    /** V19 文字牌谱三轮手风琴展开状态：默认第一轮展开。 */
    private paipuExpanded:boolean[] = [true, true, true];
    /** 同步切换回顾/文字牌谱 Toggle 时禁止重入：工程兼容脚本开启了 isChecked 变更也派发 toggle 事件。 */
    private syncingReviewTab:boolean = false;

    onLoad () {
        super.onLoad();

        // 这个详情页会被多个面板打开（我的战绩 / 数据统计 / 玩家资料 / 玩家战绩）。
        // 默认 zIndex 是 0，从高层级面板点进来会被压在下层「点了没反应」。
        // 按 Tool.PanelBaseZ 的基准 +3（它是第三级子页，不能写死 300 这类大数）。
        this.node.zIndex = Tool.PanelBaseZ(this.node) + 3;

        this.scrollRecordList = Tool.GetChild(this.node,"战绩列表").getComponent(ScrollViewEx);
        this.scrollRecordPlays = Tool.GetChild(this.node,"牌局回顾/回顾列表").getComponent(ScrollViewEx);
        this.queueButton = Tool.GetChild(this.node,"排行/排队");
        // 「翻牌」只在牌桌内右上角点出来的那份牌局回顾里提供，这个详情页（玩家战绩 /
        // 大厅历史战绩 / 结算回顾 / 后台查看战绩）一律不显示，节点留着不用。
        let flipEntry = Tool.GetChild(this.node,"牌局回顾/翻牌");
        if(flipEntry != null)
            flipEntry.active = false;
        this.CacheReviewV19Frames();
        this.ApplyReviewModeVisual(false);
        this.RefreshQueueButtonVisibility();
        KBEngine.Event.register("ClubRoomPlayedScore", this, "OnClubRoomPlayedScore");
        KBEngine.Event.register("RoundScore", this, "OnRoundScore");
        KBEngine.Event.register("Paipu", this, "Paipu"); //文字牌谱
        KBEngine.Event.register("QueueMatchStateChanged", this, "OnQueueMatchStateChanged");
    }

    start () {
        const entry = this.ReadEntryData();
        this.strRoomID = entry.roomId;
        // 牌桌结算弹窗自身也携带房间号。作为第四层上下文来源立即写入
        // 常驻缓存，避免旧结算代码提前清空Account.roomID影响退房和排队。
        // **浏览态（数据统计里查别人的历史局）不是"我进的房"，绝不能写进去**，
        // 否则排队/退房会拿这间别人的房间号做基准。
        if(!entry.browse && cc.director.getScene().name == "drh8")
            QueueMatchManager.getInstance().rememberEnteredRoom(this.strRoomID);

        this.RefreshReviewExtra();
        this.GetCreateRecord();
    }

    onEnable()
    {
        super.onEnable();
    }

    // update (dt) {}

    /**
     * 入口参数：可能是一个纯房间号（牌桌结算 / 大厅历史战绩 / 我的战绩），
     * 也可能是 `{roomId, browse:true}`（数据统计 → 玩家信息/代理链 → 战绩 查到的历史局）。
     *
     * 每次现解而不是缓存在成员变量里：UIManager 遇到同名面板已存在时会复用实例、
     * 只替换 strUserData，不会再走一遍 start()，缓存会串味。
     */
    private ReadEntryData():{roomId:string, browse:boolean} {
        const raw = String(this.strUserData == null ? "" : this.strUserData).trim();
        if(raw.charAt(0) === "{") {
            try {
                const data = JSON.parse(raw);
                if(data != null) {
                    const roomId = String(data.roomId == null ? "" : data.roomId);
                    return {roomId:roomId, browse:data.browse === true};
                }
            }
            catch(error) {
                // 不是合法 JSON 就当纯房间号往下走。
            }
        }
        return {roomId:raw, browse:false};
    }

    /**
     * 浏览态：从「数据统计 → 玩家信息/代理链 → 战绩」点进来的历史局。
     * 这不是真实结算，关闭/返回只关这个窗口，**不能退房也不能回大厅**。
     */
    private IsBrowseEntry():boolean {
        return this.ReadEntryData().browse;
    }

    public onButtonClick(button:cc.Button)
    {
        // 文字牌谱三轮固定全部展开，不支持收起
        if(button.node.name === "关闭" || button.node.name === "关闭上上层")
        {
            // 浏览别人的历史局：这里没有"当前房间"可退，关掉自己就完事。
            // （牌局回顾子页用的是同一个关闭键，一起走这条分支。）
            if(this.IsBrowseEntry())
            {
                UIManager.getInstance().closePanelByName(this.node.name);
                return;
            }
            if(cc.director.getScene().name == "drh8")
            {
                let gameView = this.GetActiveGameView();
                if(gameView != null && gameView.HandleRecordInfoClose())
                {
                    return;
                }
                const roomLogic = cc.director.getScene().getComponentInChildren(DrhLogicMgr);
                if(roomLogic != null)
                    roomLogic.PrepareLeaveRoom();
                GameDataManager.getAccount().reqStopGame();
                GameDataManager.getAccount().reqLeaveRoom();
    
                UIManager.getInstance().showPanel("panelLoading",ShowPanelMode.Top);
                MobileManager.getInstance().OnTalkingEvent("退出房间","退出房间");
                return;
            }
            // 非牌桌场景（大厅历史战绩 / 我的战绩 / 数据统计等）：详情页是独立面板，
            // 主页面和牌局回顾子页的返回都关闭整个详情页，直接回到来源列表；
            // 旧写法把「关闭上上层」改成隐藏父节点，只会把回顾子页藏掉，露出底下的
            // 结算主页面，玩家会以为返回无效/界面卡住。
            UIManager.getInstance().closePanelByName(this.node.name);
        }
        else if(button.node.name === "牌局回顾")
        {
            this.node.getChildByName("牌局回顾").active = true;
            Tool.GetChild(this.node,"牌局回顾/回顾列表").active = true;
            Tool.GetChild(this.node,"牌局回顾/文字牌谱").active = false;
            Tool.GetChild(this.node,"牌局回顾/title/地九王").active = this.strPlayMode === "地方"?true:false;
            let hgToggle = Tool.GetChild(this.node,"牌局回顾/操作/牌局回顾");
            let ppToggle = Tool.GetChild(this.node,"牌局回顾/操作/文字牌谱");
            this.syncingReviewTab = true;
            try
            {
                if(hgToggle != null && hgToggle.getComponent(cc.Toggle) != null)
                    hgToggle.getComponent(cc.Toggle).isChecked = true;
                if(ppToggle != null && ppToggle.getComponent(cc.Toggle) != null)
                    ppToggle.getComponent(cc.Toggle).isChecked = false;
            }
            finally
            {
                this.syncingReviewTab = false;
            }
            this.ApplyReviewModeVisual(false);
            this.ShowHistoryInfo(1);
        }
        else if(button.node.name === "排队")
        {
            let gameView = this.GetActiveGameView();
            let snapshot = QueueMatchManager.getInstance().getSnapshot();
            // 已经排队时这里是“查看排队状态”入口，不应再按新申请资格拦截。
            let canOpen = gameView != null && (snapshot.queueActive || gameView.CanOpenQueuePanelFromRecordInfo());
            if(!canOpen || !gameView.OpenQueuePanelFromRecordInfo())
            {
                UIManager.getInstance().showPanel("panelMsgView", ShowPanelMode.Cover,
                    snapshot.queueActive ? "排队状态正在切换，请稍后查看" : "当前状态不能申请排队");
                this.RefreshQueueButtonVisibility();
                return;
            }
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
            if(this.nCurPage+1 > Number(this.strRound))
                return;
            this.ShowHistoryInfo(this.nCurPage+1);
        }
        else if(button.node.name === "尾页")
        {
            if(Number(this.strRound)<=1)
                return;
            this.ShowHistoryInfo(Number(this.strRound));
        }
    }

    private GetActiveGameView():PanelGameView
    {
        let scene = cc.director.getScene();
        if(scene == null || scene.name != "drh8")
            return null;
        return scene.getComponentInChildren(PanelGameView);
    }

    private RefreshQueueButtonVisibility()

    {
        if(this.queueButton == null || !cc.isValid(this.queueButton))
            return;
        // 浏览态是只读的历史局，别把「排队」摆在这里——点了会真去申请排队。
        if(this.IsBrowseEntry())
        {
            this.queueButton.active = false;
            return;
        }
        let gameView = this.GetActiveGameView();
        this.queueButton.active = gameView != null && gameView.CanOpenQueuePanelFromRecordInfo();
    }

    public OnQueueMatchStateChanged(snapshot:any)
    {
        if(snapshot == null)
            return;
        this.RefreshQueueButtonVisibility();
        // 排队等待期间保留战局详情供玩家继续查看；只有真正匹配到座位、即将
        // 进入房间流程时才关闭，避免挡住后续预坐和带入窗口。
        if(snapshot.status == "assigning" || snapshot.status == "switching" || snapshot.status == "pre_sitting")
            UIManager.getInstance().closePanelByName(this.node.name);
    }

    public onToggleClick(toggle:cc.Toggle)
    {
        if(this.syncingReviewTab)
            return;
        if(toggle.node.name === "牌局回顾" || toggle.node.name === "文字牌谱")
        {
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
                this.ApplyReviewModeVisual(false);
                this.ShowHistoryInfo(this.nCurPage);
            }
            else
            {
                Tool.GetChild(this.node,"牌局回顾/回顾列表").active = false;
                Tool.GetChild(this.node,"牌局回顾/文字牌谱").active = true;  
                this.ApplyReviewModeVisual(true);
                this.ShowHistoryPaiPuInfo(this.nCurPage);
            }
        }
    }

    public GetCreateRecord(nPage:number = 0)
    {
        let strParam:string = "{\"header\":\"查询_俱乐部_房间_参与的牌局_信息\",\"room_id\":\"" + this.strRoomID + "\",\"page\":\"" + nPage.toString() + "\",\"count\":\"" + this.PAGE_PER_COUNT + "\"}";
        GameDataManager.getAccount().reqHallCommand(strParam, "P@查询_俱乐部_房间_参与的牌局_信息");
    }

    
    public OnClubRoomPlayedScore(strMsg:string)
    {
        if(!cc.isValid(this.node) || this.scrollRecordList == null || !cc.isValid(this.scrollRecordList.node))
            return;
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let jList = data["ClubRoomPlayedScore"];
        // A refreshed settlement response must not accumulate the previous
        // request's totals or award candidates.
        this.nTotleIn = 0;
        this.nMaxWin = -9999999;
        this.nMinWin = 99999999;
        this.nMaxIn = -1;
        this.nLaoMo = 999999999;
        let arrayTask = []
        for(let i=0;i<jList.length;i++)
        {
            let jItem = jList[i];
            if(i>=this.scrollRecordList.content.childrenCount)
            {
                let task = new Promise((resolve,reject)=>{
                    WebLoadingManager.loadBlockingRes("Prefabs/战绩玩家对象","正在加载战绩详情",(err,obj)=>{
                        if(err)
                        {
                            cc.error(err.message || err);
                            return reject;
                        }
                        if(!cc.isValid(this.node))
                        {
                            reject("panel closed");
                            return;
                        }
                        let node = cc.instantiate(obj);
                        // node.parent = this.scrollRecordList.content;
                        // node.setSiblingIndex(i);
                        //this.setRecordItemInfo(node,jItem,i,i==jList.length-1?this.UpdateMainShowInfo.bind(this):null);
                        resolve([node,jItem])
                    });
                })
                arrayTask.push(task)
            }
            else
            {
                let task = new Promise((resolve,reject)=>{
                    return resolve([this.scrollRecordList.content.children[i],jItem])
                })
                arrayTask.push(task)
            }
        }


        Promise.all(arrayTask).then((ret)=>{
            if(!cc.isValid(this.node) || this.scrollRecordList == null || !cc.isValid(this.scrollRecordList.node))
                return;
            for(var i=0;i<ret.length;i++)
            {
                let one = ret[i]
                let node = one[0]
                let jItem = one[1]
                node.parent = this.scrollRecordList.content;
                node.setSiblingIndex(i);
                this.setRecordItemInfo(node,jItem,i,i==ret.length-1?this.UpdateMainShowInfo.bind(this):null);
            }
        }).catch((err)=>{
            Debug.Log("有问题！")
        })



        //多余的对象全部删除
        let arrayDel = new Array<cc.Node>();
        for(let i=jList.length;i<this.scrollRecordList.content.childrenCount;i++)
        {
            arrayDel.push(this.scrollRecordList.content.children[i]);
        }
        for(let item of arrayDel)
        {
            item.destroy();
        }

 
    }

    public UpdateMainShowInfo()
    {
       //更新总体数据
       Tool.GetChild(this.node,"基本/房间名").getComponent(cc.Label).string = "◆ 房间号:" + this.strRoomID;
       Tool.GetChild(this.node,"基本/时长").getComponent(cc.Label).string = this.strGameTime;
       Tool.GetChild(this.node,"扩展/底皮").getComponent(cc.Label).string = "◆ 底皮:" + this.FormatBottomStake(this.strGameDipi);
       Tool.GetChild(this.node,"扩展/总手数").getComponent(cc.Label).string = this.strRound;
       Tool.GetChild(this.node,"扩展/总带入").getComponent(cc.Label).string = this.nTotleIn.toString();

       Tool.GetChild(this.node,"扩展/奖池").getComponent(cc.Label).string = "◆ 总奖池:" + this.strGameJiangChi;

       //更新排行
       Tool.GetChild(this.node,"排行/土豪/name").getComponent(cc.Label).string = this.strMaxInName;
       let imgth = Tool.GetChild(this.node,"排行/土豪/mask/img").getComponent(cc.Sprite);
       if (!ImageManager.getInstance().GetImageByName(this.strMaxInID, "", imgth))
       {
           ImageManager.getInstance().AddWaitFreshImage2Catch(this.strMaxInID, imgth);
       }

       Tool.GetChild(this.node,"排行/MVP/name").getComponent(cc.Label).string = this.strMaxWinName;
       let imgmvp = Tool.GetChild(this.node,"排行/MVP/mask/img").getComponent(cc.Sprite);
       if (!ImageManager.getInstance().GetImageByName(this.strMaxWinID, "", imgmvp))
       {
           ImageManager.getInstance().AddWaitFreshImage2Catch(this.strMaxWinID, imgmvp);
       }

       Tool.GetChild(this.node,"排行/大鱼/name").getComponent(cc.Label).string = this.strMinWinName;
       let imgdy = Tool.GetChild(this.node,"排行/大鱼/mask/img").getComponent(cc.Sprite);
       if (!ImageManager.getInstance().GetImageByName(this.strMinWinID, "", imgdy))
       {
           ImageManager.getInstance().AddWaitFreshImage2Catch(this.strMinWinID, imgdy);
       }

       Tool.GetChild(this.node,"排行/劳模/name").getComponent(cc.Label).string = this.strLaoMoName;
       let imglm = Tool.GetChild(this.node,"排行/劳模/mask/img").getComponent(cc.Sprite);
       if (!ImageManager.getInstance().GetImageByName(this.strLaoMoID, "", imglm))
       {
           ImageManager.getInstance().AddWaitFreshImage2Catch(this.strLaoMoID, imglm);
       }

       Tool.GetChild(this.node,"基本/地九王").active = this.strPlayMode === "地方"?true:false;

        //平台奖励
        // Tool.GetChild(this.node,"扩展/平台").getComponent(cc.Label).string = this.strPingtai;
        // if(Number(this.strPingtai)>0)
        // {
        //     Tool.GetChild(this.node,"扩展/平台").color = cc.Color.RED; 
        // }
        // else 
        // {
        // Tool.GetChild(this.node,"扩展/平台").color = cc.Color.WHITE; 
        // }
    }


    public setRecordItemInfo(node:cc.Node,jItem:any,index:number,action:Function = null)
    {
        node.active = true;

        let strID:string = jItem["user_guuid"].toString();
        let strName:string = jItem["user_name"].toString();
        let strIn:string = jItem["remark"].toString();
        let strEx:string = jItem["remark2"].toString();
        let strTemp:string = jItem["all_remark"].toString();
        this.strRound = jItem["rounds"].toString();
        let strScore:string = jItem["score"].toString();

        let arrayTemp = strTemp.split(',');

        let arrayEx = strEx.split(',');
        this.strGameTime = this.FormatSummaryTime(arrayEx.length > 1 ? arrayEx[1] : arrayEx[0]);
        this.strGameJiangChi = arrayEx[2];
        let strShou:string = arrayEx[3];
        this.strGameName = arrayEx[4];
        this.strGameDipi = arrayEx[5];
        this.strGameTimeDef = arrayEx[6];
        this.strPingtai = arrayEx[7];

        this.strPlayMode = arrayTemp.length <= 10 ? "" : arrayTemp[10];
        this.strCurDi = this.strGameDipi;

        let nScore = Number(strScore);
        let nIn = Number(strIn);
        if (nScore > this.nMaxWin)
        {
            this.nMaxWin = nScore;
            this.strMaxWinID = strID;
            this.strMaxWinName = strName;
        }
        if (nScore < this.nMinWin)
        {
            this.nMinWin = nScore;
            this.strMinWinID = strID;
            this.strMinWinName = strName;
        }
        if (nIn > this.nMaxIn)
        {
            this.nMaxIn = nIn;
            this.strMaxInID = strID;
            this.strMaxInName = strName;
        }
        this.nTotleIn += nIn;


        if (Math.abs(nScore) <= this.nLaoMo)
        {
            this.nLaoMo = Math.abs(nScore);
            this.strLaoMoID = strID;
            this.strLaoMoName = strName;
        }

        
        let nameNode = node.getChildByName("名字");
        let idNode = node.getChildByName("id");
        let bringNode = node.getChildByName("带入");
        let handsNode = node.getChildByName("手数");
        let scoreNode = node.getChildByName("输赢");
        let penaltyNode = node.getChildByName("惩罚");
        nameNode.getComponent(cc.Label).string = jItem["user_name"];
        idNode.getComponent(cc.Label).string = "ID:"+strID;
        bringNode.getComponent(cc.Label).string = this.CheckSmallPlay(strIn);
        handsNode.getComponent(cc.Label).string = strShou;

        // V10 牌局结算：前三名炫彩卡（金红冠军 / 冰蓝亚军 / 古铜季军），其余黑玻璃红描边卡
        let rowTier:string = index === 0 ? "1" : (index === 1 ? "2" : (index === 2 ? "3" : "n"));
        let bgMap = { "1": "底_1", "2": "底_2", "3": "底_3", "n": "底_普通" };
        for (let key in bgMap)
        {
            let bgNode = node.getChildByName(bgMap[key]);
            if (bgNode != null)
                bgNode.active = key === rowTier;
        }
        // 旧根节点金色底不再参与显示
        let bgGold = node.getComponent(cc.Sprite);
        if (bgGold != null)
            bgGold.enabled = false;

        // 文本色：V18 牌局结算 —— 白名 / 灰 ID / 白色带入手数 / 盈利红、亏损绿
        nameNode.color = cc.color(245, 245, 245, 255);
        idNode.color = cc.color(150, 146, 145, 255);
        let mainColor = cc.color(242, 242, 242, 255);
        bringNode.color = mainColor;
        handsNode.color = mainColor;

        // V18 行卡与分值光效：盈利红（整卡红光 + 红胶囊），亏损绿（右下绿光），0 分均不亮
        let winGlow = node.getChildByName("光_赢");
        let loseGlow = node.getChildByName("光_输");
        let redScoreBg = node.getChildByName("分值_红");
        let greenScoreBg = node.getChildByName("分值_绿");
        if (winGlow != null) winGlow.active = nScore > 0;
        if (loseGlow != null) loseGlow.active = nScore < 0;
        if (redScoreBg != null) redScoreBg.active = nScore > 0;
        if (greenScoreBg != null) greenScoreBg.active = nScore < 0;

        if (nScore > 0)
        {
            scoreNode.getComponent(cc.Label).string = "+" + this.CheckSmallPlay(strScore);
            scoreNode.color = cc.color(255, 74, 84, 255);
        }
        else if (nScore < 0)
        {
            scoreNode.getComponent(cc.Label).string = this.CheckSmallPlay(strScore);
            scoreNode.color = cc.color(124, 244, 96, 255);
        }
        else
        {
            scoreNode.getComponent(cc.Label).string = this.CheckSmallPlay(strScore);
            scoreNode.color = cc.color(240, 235, 225, 255);
        }

        // 头像细环：冠军红金环 / 亚军冰青环 / 季军古铜环 / 其余香槟金环
        let avatarNode = node.getChildByName("头像");
        let ringMap = { "1": "环_1", "2": "环_2", "3": "环_3", "n": "环_普通" };
        for (let key in ringMap)
        {
            let ringNode = avatarNode == null ? null : avatarNode.getChildByName(ringMap[key]);
            if (ringNode != null)
                ringNode.active = key === rowTier;
        }

        // 惩罚问题（设计稿：惩罚说明为冰青色，带入列在带说明时上移）
        let hasPenalty = arrayTemp[9] != "0" && arrayTemp[9] != "";
        if (penaltyNode != null)
        {
            penaltyNode.active = hasPenalty;
            if (hasPenalty)
            {
                if (arrayTemp[9].indexOf("-") >= 0)
                {
                    penaltyNode.getComponent(cc.Label).string = "逃跑被惩罚 " + this.CheckSmallPlay(arrayTemp[9]);
                    penaltyNode.color = cc.color(150, 238, 255, 255);
                }
                else
                {
                    penaltyNode.getComponent(cc.Label).string = "赢得逃跑惩罚 " + this.CheckSmallPlay(arrayTemp[9]);
                    penaltyNode.color = cc.color(255, 128, 124, 255);
                }
            }
        }
        if (bringNode != null)
            bringNode.y = hasPenalty ? 17 : 0;

        //头像
        let img = Tool.GetChild(node,"头像/mask/img").getComponent(cc.Sprite);
        if (!ImageManager.getInstance().GetImageByName(strID, "", img))
        {
            ImageManager.getInstance().AddWaitFreshImage2Catch(strID, img);
        }

        // V10 行内不再显示皇冠与名次数字（前三名由炫彩卡 + 细环区分），保留节点与文本写入契约
        let crown = node.getChildByName("皇冠");
        if (crown != null)
            crown.active = false;

        let idx:number = index+1;
        let idxNode = node.getChildByName("idx");
        let idx2Node = node.getChildByName("idx2");
        if (idx <= 3)
        {
            idxNode.active = false;
            idx2Node.active = false;
            idxNode.getComponent(cc.Label).string = idx.toString();
        }
        else
        {
            idxNode.active = false;
            idx2Node.active = false;
            idx2Node.getComponent(cc.Label).string = idx.toString();
        }

        if(action)
        {
            action();
        }

    }

    private FormatSummaryTime(raw:any):string
    {
        let value = raw == null ? "" : raw.toString().trim();
        let match = value.match(/(\d{1,2}:\d{2})(?::\d{2})?/);
        return match == null ? value : match[1];
    }

    private FormatBottomStake(raw:any):string
    {
        let value = raw == null ? "" : raw.toString().trim();
        return value.replace(/^底皮\s*/, "");
    }

    //检测是否小皮玩法,
    public CheckSmallPlay(strNum:string):string
    {        
        if ((this.strCurDi.indexOf("0.1/0.3") >= 0 || this.strCurDi.indexOf("0.2/0.5") >= 0) && strNum != "敲" && strNum != "")
        {

            let fOut =  Number(strNum) / 10;
            return parseInt(fOut.toString()).toString();
        }
        else
        {
            return strNum;
        }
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
            Tool.GetChild(this.node,"牌局回顾/分页/页码").getComponent(cc.Label).string = nRound.toString()+" / "+this.strRound;
            let strParam = "{\"header\":\"查询_房间_玩家_战绩_信息\",\"room_id\":\"" + this.strRoomID + "\",\"round_id\":\"" + nRound.toString() + "\"}";
            GameDataManager.getAccount().reqAccountCommand(strParam, "@查询_房间_玩家_战绩_信息");
        }
    }
    public ShowHistoryPaiPuInfo(nRound:number)
    {
        if (nRound > 0)
        {
            this.nCurPage = nRound;
            Tool.GetChild(this.node,"牌局回顾/分页/页码").getComponent(cc.Label).string = nRound.toString()+" / "+this.strRound;
            let strParam = "{\"header\":\"查询_房间_玩家_牌谱_信息\",\"room_id\":\"" + this.strRoomID + "\",\"round_id\":\"" + nRound.toString() + "\"}";
            GameDataManager.getAccount().reqAccountCommand(strParam, "@查询_房间_玩家_牌谱_信息");
        }
    }


    private strOther9:string = "";
    private strShowPai:string = "";
    public OnRoundScore(strMsg:string)
    {
        if(!cc.isValid(this.node) || this.scrollRecordPlays == null || !cc.isValid(this.scrollRecordPlays.node))
            return;
        Tool.GetChild(this.node,"牌局回顾/title/平台").getComponent(cc.Label).string = "";
        // 换一局就清掉上一局的奖池/芒果，避免没有该段数据时残留。
        this.strOther9 = "";
        this.strReviewMang = "";
        this.RefreshReviewExtra();
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let jList = data["RoundScore"];
        if (jList.length > 0)
        {
            let  jRound = jList[0];                      
            if (jRound.hasOwnProperty("remark2"))
            {
                this.strShowPai = jRound["remark2"].toString();
            }

            let jPlayers = jRound["players"];            
            for (let i = 0; i < jPlayers.length; i++)
            {
                let jItem = jPlayers[i];
                if(i>=this.scrollRecordPlays.content.childrenCount)
                {
                    WebLoadingManager.loadBlockingRes("Prefabs/回顾对象2","正在加载牌局回顾",(err,obj)=>{
                        if(err)
                        {
                            cc.error(err.message || err);
                            return null;
                        }
                        if(!cc.isValid(this.node) || !cc.isValid(this.scrollRecordPlays.node))
                            return null;
                        let node = cc.instantiate(obj);
                        node.parent = this.scrollRecordPlays.content;
                        this.setItemInfo(node,jItem);
                    });
                }
                else
                {
                    this.setItemInfo(this.scrollRecordPlays.content.children[i],jItem);
                }
            }
            //多余的对象全部删除
            let arrayDel = new Array<cc.Node>();
            for(let i=jPlayers.length;i<this.scrollRecordPlays.content.childrenCount;i++)
            {
                arrayDel.push(this.scrollRecordPlays.content.children[i]);
            }
            for(let item of arrayDel)
            {
                item.destroy();
            }
        }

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
        // 奖池在 remark 第 10 段(index 9)、芒果在第 12 段(index 11)，
        // 与牌桌内右上角的牌局回顾同一口径；老记录缺这两段就隐藏。
        this.strOther9 = arrayAll.length > 9 && arrayAll[9] != null ? arrayAll[9].trim() : "";
        let strMang = arrayAll.length > 11 && arrayAll[11] != null ? arrayAll[11].trim() : "";
        if(strMang.length > 0)
            this.strReviewMang = strMang;
        this.RefreshReviewExtra();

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
           let idNode = objNew.getChildByName("id");
           if(idNode != null)
               idNode.active = false;

           //objNew.getChildByName("小家").active = (strPeiXiaoJia == "赔小家" ? true : false);

           objNew.getChildByName("庄").active = (strBank == "庄家");
           // V19 参考图：只有弃牌/休牌显示状态胶囊，开牌/花牌/关牌/空状态不显示
           objNew.getChildByName("state").active = (strState === "弃牌" || strState === "休牌");

           let strShowScore = strScore.indexOf("-") >= 0 ? strScore : (strScore == "0" ? strScore : "+" + strScore);
           let scoreNode = objNew.getChildByName("score");
           scoreNode.active = true;
           scoreNode.getComponent(cc.Label).string = strShowScore;
           if (strShowScore.indexOf("-") >= 0)
               scoreNode.color = cc.color(80, 225, 125, 255);
           else if (strShowScore.indexOf("+") >= 0)
               scoreNode.color = cc.color(255, 74, 84, 255);
           else
               scoreNode.color = cc.color(252, 248, 242, 255);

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
               one.node.color = one.node.name === "1" ? cc.color(255, 214, 150, 255) : cc.color(195, 188, 183, 255);
               if (strTxt == "")
               {
                   one.string = "";
                   one.node.active = (one.node.name === "3");
                   continue;
               }
               let nP = strTxt.indexOf(":");
               if(nP>0)
               {
                   if(strTxt.indexOf(',')>=0) //有喜金
                   {
                       let arrayTemp = strTxt.split(",");
                       strTxt = arrayTemp[0];
                       let strPing = arrayTemp[1];
                       Tool.GetChild(this.node,"牌局回顾/title/平台").getComponent(cc.Label).string = strPing;
                   }
                   let strSub1 = strTxt.substr(0, nP+1);
                   let strSub2 = strTxt.substr(nP + 1);
                   strSub2 = this.CheckSmallPlay(strSub2);
                   one.string = strSub1 + strSub2;
                   if(strTxt.indexOf("喜金")>=0)
                   {
                       if(Number(strSub2)>=0)
                           one.node.color = cc.color(255, 216, 128, 255);
                       else if(Number(strSub2)<0)
                           one.node.color = cc.color(100, 235, 168, 255);
                   }
               }
               else
               {
                   one.string = this.CheckSmallPlay(strTxt);
               }
               one.node.active = (one.node.name === "3") || one.string.trim().length > 0;
           }

        //    if (strShowScore.indexOf("-") >= 0)
        //    {
        //        objNew.getChildByName("score").color = cc.color(21, 255, 139, 255);
        //    }
        //    else if (strShowScore.indexOf("+") >= 0)
        //    {
        //        objNew.getChildByName("score").color = cc.Color.RED;
        //    }

           //刷新手牌
           let handCard:Array<PKCardInfoScript> = objNew.getChildByName("手牌").getComponentsInChildren(PKCardInfoScript);

        //牌背跟随「设置 → 牌背」当前选择（不再固定 V10 牌背）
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
                            let imgLine = handCard[nPos].node.getChildByName("line")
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

           // 这一局已经付过翻牌费用的话，重新渲染后也要保持全开
           if(PanelGameView.IsReviewRoundFlipped(this.strRoomID, this.nCurPage))
           {
               PanelGameView.RevealFaceDownCards([objNew]);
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

           PanelGameView.ApplyReviewRowVisual(objNew, strState, strBank);
           PanelGameView.ApplyReviewHandLayout(objNew);

           let img = Tool.GetChild(objNew,"head/img").getComponent(cc.Sprite);
           if (!ImageManager.getInstance().GetImageByName(strID, "", img))
           {
               ImageManager.getInstance().AddWaitFreshImage2Catch(strID, img);
           }
    }

    /**
     * 刷新结算页 V19 信息条的「奖池」「芒池」：左侧奖池值暖白，右侧芒果值金色；
     * 信息条底图里「奖池:」字样已烘焙，两个数值始终显示，无数据回退 0。
     */
    private RefreshReviewExtra():void
    {
        let bar = Tool.GetChild(this.node,"牌局回顾/信息条");
        if(bar == null)
            return;
        let jackpotValue = bar.getChildByName("奖池");
        if(jackpotValue != null)
        {
            let label = jackpotValue.getComponent(cc.Label);
            let strJackpot = String(this.strOther9 == null ? "" : this.strOther9).trim();
            if(strJackpot.indexOf("+") === 0)
                strJackpot = strJackpot.substr(1);
            label.string = strJackpot.length > 0 ? strJackpot : "0";
            jackpotValue.color = cc.color(248, 244, 235, 255);
            jackpotValue.active = true;
        }
        let mang = bar.getChildByName("芒池");
        if(mang != null)
        {
            let strMang = String(this.strReviewMang == null ? "" : this.strReviewMang).trim();
            let strShowMang = strMang;
            let nColon = Math.max(strShowMang.indexOf(":"), strShowMang.indexOf("："));
            if(nColon >= 0)
                strShowMang = strShowMang.substr(nColon + 1).trim();
            if(strShowMang.indexOf("芒果") === 0)
                strShowMang = strShowMang.substr(2).trim();
            if(strShowMang.length <= 0)
                strShowMang = "0";
            mang.getComponent(cc.Label).string = strShowMang;
            mang.color = cc.color(252, 218, 132, 255);
            mang.active = true;
        }
    }

    // ===================== V19 结算页牌局回顾 / 文字牌谱 =====================
    private CacheReviewV19Frames():void
    {
        this.reviewV19Frames = {};
        let res = Tool.GetChild(this.node,"牌局回顾/V19资源");
        if(res == null)
            return;
        for(let child of res.children)
        {
            let sp = child.getComponent(cc.Sprite);
            if(sp != null && sp.spriteFrame != null)
                this.reviewV19Frames[child.name] = sp.spriteFrame;
        }
    }

    private SetReviewFrame(node:cc.Node, key:string):void
    {
        if(node == null)
            return;
        let sp = node.getComponent(cc.Sprite);
        let frame = this.reviewV19Frames[key];
        if(sp != null && frame != null && sp.spriteFrame !== frame)
            sp.spriteFrame = frame;
    }

    /** 切换回顾/文字牌谱两种模式：标题字色、Tab 选中态、底部 Tab 与分页整体高度（参考图两态差 30~45px）。 */
    private ApplyReviewModeVisual(isPaipu:boolean):void
    {
        let root = this.node.getChildByName("牌局回顾");
        if(root == null)
            return;
        let title = root.getChildByName("title");
        if(title != null)
        {
            let titleImg = title.getChildByName("标题图");
            this.SetReviewFrame(titleImg, isPaipu ? "标题_文字" : "标题_回顾");
            if(titleImg != null)
                titleImg.setPosition(-205, isPaipu ? -33 : -47);
            let modeBadge = title.getChildByName("地九王");
            if(modeBadge != null)
            {
                this.SetReviewFrame(modeBadge, isPaipu ? "模式徽标_文字" : "模式徽标_回顾");
                modeBadge.setContentSize(242, 78);
                modeBadge.setPosition(246, isPaipu ? -33 : -53);
            }
        }

        let ops = root.getChildByName("操作");
        let tabHg = ops != null ? ops.getChildByName("牌局回顾") : null;
        let tabPp = ops != null ? ops.getChildByName("文字牌谱") : null;
        if(tabHg != null)
        {
            this.SetReviewFrame(tabHg, isPaipu ? "标签_回顾关" : "标签_回顾开");
            tabHg.setContentSize(isPaipu ? 338 : 326, isPaipu ? 104 : 106);
            tabHg.setPosition(isPaipu ? -166 : -160, 0);
        }
        if(tabPp != null)
        {
            this.SetReviewFrame(tabPp, isPaipu ? "标签_文字开" : "标签_文字关");
            tabPp.setContentSize(isPaipu ? 332 : 322, isPaipu ? 108 : 108);
            tabPp.setPosition(isPaipu ? 168 : 171, isPaipu ? 2 : 3);
        }
        if(ops != null)
        {
            let w = ops.getComponent(cc.Widget);
            if(w != null)
            {
                w.bottom = isPaipu ? 232 : 277;
                w.updateAlignment();
            }
        }
        let pager = root.getChildByName("分页");
        if(pager != null)
        {
            let w = pager.getComponent(cc.Widget);
            if(w != null)
            {
                w.bottom = isPaipu ? 123 : 155;
                w.updateAlignment();
            }
            let dots = pager.getChildByName("页脚圆点");
            if(dots != null)
                dots.setPosition(0, isPaipu ? -60.5 : -62);
        }
    }

    /** 文字牌谱手风琴排版：刷新后延迟一帧再排一次，等异步实例化的行挂进 list。 */
    private RefreshPaipuLayout():void
    {
        let root = this.node.getChildByName("牌局回顾");
        PanelGameView.LayoutSettlePaipu(root, this.paipuExpanded);
        this.scheduleOnce(() => {
            if(cc.isValid(this.node))
                PanelGameView.LayoutSettlePaipu(this.node.getChildByName("牌局回顾"), this.paipuExpanded);
        }, 0);
    }

    public Paipu(strMsg:string)
    {
        // Tool.GetChild(this.node,"牌局回顾/平台").getComponent(cc.Label).string = "";
        let data = JSON.parse(strMsg);
        if(data == null)
            return;
        let jList = data["Paipu"];
        this.paipuExpanded = [true, true, true];
        let jCurCount = [0,0,0,0]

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
                WebLoadingManager.loadBlockingRes("Prefabs/文字牌谱对象2","正在加载文字牌谱",(err,obj)=>{
                    if(err)
                    {
                        cc.error(err.message || err);
                        return null;
                    }
                    let node = cc.instantiate(obj);
                    node.parent = curComplet;
                    this.setPaiPuItem(node,item);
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
        this.RefreshPaipuLayout();
    }
    public setPaiPuItem(objNew:cc.Node,one:any)
    {
        if(objNew == undefined)
        {
            console.log('null')
        }
        objNew.active = true;
        objNew.getChildByName("name").getComponent(cc.Label).string = one[1]+'('+one[2]+')'
        let img = objNew.getChildByName("决策").getComponent(cc.Sprite);
        let strDec = String(one[5] == null ? "" : one[5]).trim();
        if(strDec === "休" || strDec === "丢" || strDec === "大" || strDec === "敲")
            Tool.LoadImg(img,"other/牌谱V19/"+strDec);
        else
            Tool.LoadImg(img,"other/牌谱/"+strDec);
        objNew.getChildByName("操作").getComponent(cc.Label).string = one[6];
        objNew.getChildByName("剩余").getComponent(cc.Label).string = one[7];

        if(one[5] == '挨')
        {
            objNew.setSiblingIndex(0)
        }
        // 行可能是异步实例化后才挂进 list，挂入后重算所属轮次盒与 content 高度。
        let group = objNew.parent != null ? objNew.parent.parent : null;
        if(group != null && group.name !== "牌局回顾")
            group.active = true;
        this.scheduleOnce(() => {
            if(cc.isValid(this.node))
                PanelGameView.LayoutSettlePaipu(this.node.getChildByName("牌局回顾"), this.paipuExpanded);
        }, 0);
    }
}
