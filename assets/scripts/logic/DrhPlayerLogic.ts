import DrhLogicMgr from "./DrhLogicMgr";
import { PlayerPos, DrhPlayerInfo, PlayerState, CardInfo } from "../common/GameDef";
import Tool from "../common/Tool";
import PKCardInfoScript from "./PKCardInfoScript";
import GameDataManager from "../GameDataManager";
import Debug from "../common/Debug";
import DrhNameManager from "./DrhNameManager";
import UIManager from "../common/UIManager";
import MobileManager from "../mobile/MobileManager";
import DaojuManager from "./DaojuManager";

var KBEngine = require("kbengine");

const {ccclass, property} = cc._decorator;

@ccclass
export default class DrhPlayerLogic extends cc.Component {

    gameLogic:DrhLogicMgr = null;
    playerPos:PlayerPos = null;

    info:DrhPlayerInfo = new DrhPlayerInfo();
    /** 芒果行左侧名称美术字当前挂的资源（圈芒 / 休芒 / 揍芒 / 芒果），用于避免重复 loadRes */
    private strMangNameRes = "V7/游戏内/圈芒_100x60";
    /** 三张分类美术字直接序列化到场景，避免从非 resources 目录 loadRes 失败后仍保留默认圈芒。 */
    @property(cc.SpriteFrame)
    private mangCircleFrame:cc.SpriteFrame = null;
    @property(cc.SpriteFrame)
    private mangXiuFrame:cc.SpriteFrame = null;
    @property(cc.SpriteFrame)
    private mangZouFrame:cc.SpriteFrame = null;
    private transHand:cc.Node;    //手牌控件
    private arrayHand:PKCardInfoScript[];   //手牌组件列表
    private transHandEnd:cc.Node; //比牌是显示的手牌控件
    private transZhuang:cc.Node;
    private transOffline:cc.Node;
    private transCardUP:cc.Node;
    private transCardDown:cc.Node;
    private arrayShow:PKCardInfoScript[] = null;

    private transLightBK:cc.Node;

    //决策倒计时相关
    private transLightBKBar:cc.ProgressBar;
    private transLigtBKBlackBKBar:cc.ProgressBar;
    private txtActionTime:cc.Label;
    private bActionUiRecoveryAttempted = false;
    private bActionUiFullStateRequested = false;
    /** 本槽位上一轮刷新是否处于留座（site_countdown 非 0），用于回座时恢复打牌倒计时。 */
    private bSeatSitOut = false;

    //扯牌倒计时相关
    private transCheTimeBar:cc.ProgressBar;
    private txtCheTime:cc.Label



    public transAnimateOut:cc.Node;  //动画显示控件
    private vcStopPos:cc.Vec2 = cc.Vec2.ZERO;
    private transPlayerInfo:cc.Node;

    //策略消息ID
    private nCaptureID = 100;    //策略编号
    private transName:cc.Node;
    private transScore:cc.Node;

    private nTableNum = 0;      //缓存的桌面分数
    private strKeepCoin = "";   //本手真实下注额的显示缓存，发牌后继续保留，新一局清
    private bMangPayShowing = false; //投芒动画期间显示的临时芒数，不参与真实下注缓存
    private bMangAnimationRunning = false; //同一座位的重复开局推送不能重复启动投芒动画
    private nMangAnimationSerial = 0;
    private nMangPayShowExpire = 0;  //临时芒数的有效期（ms 时间戳）；动画被打断时靠它自愈，不能让下注位永久停在「芒N」

    public moveAction:cc.Action = null; //状态图标动画实例（每次播放新建，不要复用）
    public moveActionTar:cc.Action = null;

    // onLoad () {}

    private transOverCount:cc.Node = null; //小节分
    /** 当局结算时赢家头像上播放的火焰环（PlayerInfo/Head/赢家火焰），播放一遍后自动隐藏。 */
    private transWinnerFire:cc.Node = null;
    /** 火焰环播放序号：重新显示或隐藏时自增，避免上一轮的延时隐藏误收新一轮的火焰。 */
    private winnerFireSerial:number = 0;
    onLoad(){
        this.transOverCount = Tool.GetChild(this.node,"PlayerInfo/小结分");
    }
    onDestroy(){
        this.PrepareLeaveRoom();
    }
    start () {
        this.ShowHideLightBK(false);
        this.ShowHideZhuang(false);
    }

    
    // update (dt) {}
   //消息处理
   public DeelMsg(data:any)
   {
       let strEvent = data["event"].toString();
       let strState = data["state"].toString();
       let strMsg = data["msg"].toString();
       //修改状态
       this.info.strServerStatePre = this.info.strServerState;
       this.info.strServerState = strState;

       //参数解析
       this.MsgJieXi(strEvent, strMsg, data);
       this.DeelState(strState, data);
       this.ModifyNotifyTxt(this.info.strServerState,"", strMsg);

       if(this.playerPos == PlayerPos.self)
       {
           if(strState.indexOf("已经_弃牌_状态")<0)
           {
            //    if(this.arrayHand == null)
            //        this.arrayHand =  this.transHand.getComponentsInChildren(PKCardInfoScript);
                this.GetArrayHandList();
           }

           if(strState.indexOf("决策")<0 || this.info.role != "搓牌")
           {
               if(this.gameLogic.node.getChildByName("搓牌窗口").active)
                this.gameLogic.node.getChildByName("搓牌窗口").active = false;
           }
       }

       if(this.info.is_action != "True")
       {
           this.ShowCuoPaiZhong(false,false);
       }

       if (strState.indexOf("已经_弃牌_状态") < 0 && strState.indexOf("_结算_状态")<0)
       {
           if (this.arrayShow == null)
               this.arrayShow = this.node.getChildByName("展示牌").getComponentsInChildren(PKCardInfoScript);

           this.node.getChildByName("展示牌").active = false;
           
           for(let one of this.arrayShow)
           {
               one.node.active = false;;
           }
       }



       //事件分类处理
       if (strEvent == "开始_发牌_事件")
       {
           //新一局开始前若桌面还被上一局清桌状态收起，这里恢复手牌区
           this.ShowRoundCardsHandArea();
           this.gameLogic.BeginBettingSpotlightDealAnimation();
           //每手牌重新发牌时把加时次数归档清零（加时按手牌计，不跨手累计）
           if (this.playerPos == PlayerPos.self)
               KBEngine.Event.fire("SelfRoundDealt");
       }
       else if(strEvent == "玩家_开局_事件")
       {
           //同一手重复补推开局消息时，不要清掉已经收到的真实下注额缓存。
           let bMangAlreadyRunning = this.bMangAnimationRunning;
           if(!bMangAlreadyRunning)
           {
               //新一手开始：清掉上手的下注额缓存
               this.ResetKeepBet();
               // 芒数属于本手投芒数据。开局消息未携带新值时不能沿用上一手的旧值。
               if(data.hasOwnProperty("mang_xiu_current"))
                   this.info.mang_xiu_current = data["mang_xiu_current"].toString();
               else
                   this.info.mang_xiu_current = "";
               // 新一手尚未下注时不能沿用上一手的倍数，等后续下注事件再写入真实值。
               if(data.hasOwnProperty("bei_shu"))
                   this.info.beicount = data["bei_shu"].toString();
               else
                   this.info.beicount = "";
               this.info.one_bei_shu = data.hasOwnProperty("one_bei_shu") ? Number(data["one_bei_shu"]) : 0;
           }
           this.ShowRoundCardsHandArea();
           this.gameLogic.BeginBettingSpotlightDealAnimation();
           //投钱入芒池
           if(!bMangAlreadyRunning)
               this.ThrowGold2Mang();
       }
       else if(strEvent == "玩家_带分_事件")
       {           
           if (strMsg == "当前_玩家_消息")
           {
               this.ShowDaiRu(true);
           }
       }
       else if(strEvent == "带分_结束_事件")
       {

            //this.UpdateFenAnimate(true, this.info.beicount,true,true);
       }
       else if(strEvent == "东家_下注_事件")
       {           
           Debug.Log("[BET] 东家下注 " + this.info.strUserName + " bei_shu=" + this.info.beicount
               + " one_bei_shu=" + this.info.one_bei_shu + " state=" + this.info.strServerState);
           this.UpdateFenAnimate(true, this.info.beicount);
           this.ShowCurState();
       }
       else if(strEvent == "东家_自动_下注_事件")
       {
        this.UpdateFenAnimate(false, this.info.beicount);
        this.ShowCurState();
       }
       else if(strEvent == "东家_过牌_事件")
       {
           this.ShowCurState();
       }
       else if (strEvent == "大家_押完_事件")
       {
           if (strMsg == "一张_活牌_消息")
           {
               this.SetOneCardInfo(this.info.index);
           }
           if(strMsg == "当前_玩家_消息" && strState.indexOf("决策_看牌_状态")>=0)
           {
                //显示已分牌中
                this.ShowKanPaiZhong(true,true)
                Debug.Error("已显示");
           }
       }
       else if(strEvent == "倒计时_玩家_看牌_事件")
       {
            //显示已分牌中
            this.ShowKanPaiZhong(true,true)
            Debug.Error("已显示");
       }
       else if(strEvent.indexOf("强制")>=0)
       {
           if (strMsg == "一张_活牌_消息")
           {
               this.SetOneCardInfo(this.info.index);
           }
       }
       else if (strEvent == "玩家_有花_事件")
       {
           if (strMsg == "一张_活牌_消息")
           {
               this.SetOneCardInfo(this.info.index);
           }
       }
       else if (strEvent == "玩家_没花_事件")
       {
           if (strMsg == "一张_活牌_消息")
           {
               this.SetOneCardInfo(this.info.index);
           }
       }
       else if (strEvent == "玩家_看牌_事件")
       {
           if(this.playerPos == PlayerPos.self && strMsg == "持有_手牌_消息")
           {
               let strUserID = GameDataManager.getAccount().guuid;
               if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID == strUserID)
               {
                   //修改手牌顺序
                   this.UpdateChePaiHand();
                   this.ShowCardType(0, Tool.GetArrayRange(this.info.handCardEx,0,2), true, 2, true);
                   this.ShowCardType(1, Tool.GetArrayRange(this.info.handCardEx,2,2), true, 2, true);
               }
               else
               {
                   this.ShowHideHandshow(false);
                   this.ShowCardType(0, null, false);
                   this.ShowCardType(1, null, false);
               } 
           }
           if(strMsg == "当前_玩家_消息")
           {
              // this.ShowKanPaiZhong(false);
           }
       }
       else if (strEvent == "获取_全量_状态_事件")
       {
           //gameLogic.transform.Find("扯牌提示").gameObject.SetActive(false);
           //发出4张手牌
           if (strMsg == "持有_手牌_消息")
           {
               //全量恢复时手牌区需要重新可见（清桌后切后台回来/断线重连都走这里）
               this.ShowRoundCardsHandArea();
               if(this.info.handCardEx.length > 0 && strState.indexOf("决策") >= 0 && (strState.indexOf("下注") >= 0 || strState.indexOf("押牌") >= 0))
                   this.gameLogic.ConfirmBettingSpotlightCardsDealtFromFullState();
               if(strState.indexOf("等待_结算_状态")>0)
               {
                   if(this.playerPos == PlayerPos.self)
                   {
                       let strUserID = GameDataManager.getAccount().guuid;
                       if(this.gameLogic.GetPlayerCtlByID(0).info.strUserID == strUserID)
                       {
                           this.UpdateChePaiHand(0, false);
                           this.ShowCardType(0, Tool.GetArrayRange(this.info.handCardEx,0,2), true, 2, false);
                           this.ShowCardType(1,Tool.GetArrayRange(this.info.handCardEx,2,2), true, 2, false);
                       }
                       else
                       {
                           this.ShowHideHandshow(false);
                           this.ShowCardType(0, null, false);
                           this.ShowCardType(1, null, false);
                       }

                       if(strUserID != this.info.strUserID)
                           this.UpdateHandCard(false, false, strState.indexOf("结算_状态") < 0 ? 1 : 0);

                   }
                   else
                   {
                       this.UpdateHandCard(false, false, strState.indexOf("结算_状态") < 0 ? 1 : 0);
                   }
                //    if(this.info.is_chepai == "True")
                //        this.ShowYiKanPai(true, false);
               }
               else
               {
                   this.UpdateHandCard(false, false, strState.indexOf("结算_状态") < 0 ? 1 : 0);
               }

               if(this.info.role == "看牌" && this.info.player_setting == "True" && this.info.is_shuffled != "True")
               {
                    this.ShowCuoPaiZhong(true,false);
               }
           }
           if (strMsg == "一张_活牌_消息")
           {
               this.UpdateLastCard(false);
           }
           if (strMsg == "当前_玩家_消息")
           {
               
               this.ShowHideZhuang(this.info.bBanker);

               if(this.transPlayerInfo == null)
                this.transPlayerInfo = this.node.getChildByName("PlayerInfo");
               let bNoKan = strState.indexOf("看牌") >= 0|| strState.indexOf("结算") >= 0 ? false : true;
               
               this.ClearCoin();

               //if(strState.indexOf("弃牌_状态")<0)
                   this.UpdateFenAnimate(true, this.info.beicount, false, bNoKan);
 
               if(this.info.is_action == "True")
               {
                   this.ShowCurState(false);
                   if(this.info.role == "搓牌" && this.info.strServerState.indexOf("决策")>=0)
                   {
                       this.ShowCuoPaiZhong(true,false);
                   }
               }
               else
               {
                   if (strState.indexOf("等待_结算_状态") < 0)
                   {
                       if (strState.indexOf("已经_带分_状态") >= 0)
                           this.ShowDaiRu(true);
                       else
                           this.ShowCurState(true, false);
                   }
                //    else
                //        this.ShowYiKanPai(true, false);
               }

               if(strState.indexOf("决策_看牌_状态")>=0)
               {
                   this.ShowKanPaiZhong(true,false);
               }
               else if(strState.indexOf("等待_结算_状态")>=0)
               {
                    this.ShowKanPaiZhong(true,false);
               }
               else
               {
                   
               }
           }
       }
       else if (strEvent == "玩家_结算_事件")
       {
           if(strMsg == "持有_手牌_消息" && this.playerPos == PlayerPos.self)
           {
               if(this.info.player_over_type != "荒" && this.info.player_over_type != "弃" && this.info.player_over_type != "花")
               {
                   if(this.info.handCardEx.length >4)
                   {
                       //刷新手牌到正确顺序
                       this.UpdateChePaiHand();
                       this.ShowCardType(0, Tool.GetArrayRange(this.info.handCardEx,0,2), true, 2, false);
                       if (this.info.handCardEx.length < 4)
                       {
                           this.ShowCardType(1, null, false);
                       }
                       else
                           this.ShowCardType(1, Tool.GetArrayRange(this.info.handCardEx,2,2), true, 2, false);
                   }
               }

               this.info.emStateSave = this.info.emState; //缓存游戏结束状态

           }
           if(strMsg == "持有_手牌_消息")
           {
               if(this.info.player_over_type == "花")
               {
                   this.UpdateHandCard(false, false,  0);
                   this.node.getChildByName("三花").active = true;
               }
               else
               {
                   this.node.getChildByName("三花").active = false;
               }
           }

           if(strMsg == "结算_结束_消息")  //启动比牌
           {
               this.gameLogic.bGuanzhanFirst = false;
               this.gameLogic.StartGameCompare(this.info.game_over_type);
           }
       }
       else if(strEvent == "大家_搓完_事件")
       {

       }
       else if(strEvent == "显示_头牌_事件")
       {
           this.PlayCover12();
       }


       if(strState.indexOf("搓牌_等待")>=0&&this.info.player_setting=="True")
       {
           if(strEvent == "玩家_搓牌_事件")
           {
             this.PlayCoverLast();
           }
           else
            this.UpdateHandCard(false,false,0);
       }

       if(this.gameLogic != null)
           this.gameLogic.NotifyBettingSpotlightState(this);
   }
   public PlayCoverLast()
   {
        this.GetArrayHandList();
        //刷新所有牌
        for (let i = 0; i < this.info.handCardEx.length; i++)
        {
            let card = this.info.handCardEx[i];
            let one = this.arrayHand[i];

            let nShowCover = 0;
            if (i == 3)
                nShowCover = 1;

            one.SetCardValue(card.nType, card.nNum, this.playerPos == PlayerPos.self ? 0 : 1, nShowCover);
            //翻最后一张
            if(i == 3)
            {
                one.PlayCoverAnimate((this.playerPos == PlayerPos.self&&one.node.parent.name!="handcardlist2")?1:0.8);
            }
        }

   }

   public PlayCover12()
   {
        if(this.playerPos != PlayerPos.self)
            return;

        this.GetArrayHandList();
        //刷新所有牌
        for (let i = 0; i < this.info.handCardEx.length; i++)
        {
            let card = this.info.handCardEx[i];
            let one = this.arrayHand[i];

            let nShowCover = 0;
            if (i <2)
                nShowCover = 1;

            one.SetCardValue(card.nType, card.nNum, this.playerPos == PlayerPos.self ? 0 : 1, nShowCover);
            //翻最后一张
            if(i <2)
            {
                one.PlayCoverAnimate((this.playerPos == PlayerPos.self&&one.node.parent.name!="handcardlist2")?1:0.8);
            }
        }

   }


   //根据服务器传递的结构体名字解析对应参数
   public MsgJieXi(strEvent:string, strMsg:string, data:any)
   {
        if (strMsg == "持有_手牌_消息")
        {
            if (data.hasOwnProperty("game_over_type"))
            {
                this.info.game_over_type = data["game_over_type"].toString();
            }
            if (data.hasOwnProperty("player_over_type"))
            {
                this.info.player_over_type = data["player_over_type"].toString();
            }
            if(data.hasOwnProperty("player_setting"))
            {
                this.info.player_setting = data["player_setting"];
                //Debug.Error("搓牌开关状态:"+this.info.strUserName+":"+this.info.player_setting);
            }
            if (data.hasOwnProperty("is_shuffled"))
            {
                this.info.is_shuffled = data["is_shuffled"].toString();
                //Debug.Error("搓牌状态:"+this.info.strUserName+":"+this.info.is_shuffled);
            }
            if (data.hasOwnProperty("is_chepai"))
            {
                this.info.is_chepai = data["is_chepai"].toString();
            }

            if (data.hasOwnProperty("is_qiang_over"))
            {
                // let strUserID = GameDataManager.getAccount().guuid;
                // if (this.playerPos == PlayerPos.self && strUserID != this.info.strUserID) //观战玩家不搓牌
                // {

                // }
                // else
                // {                    
                 this.info.is_qiang_over = data["is_qiang_over"];
                // }
            }

            if (data.hasOwnProperty("now_pai"))
            {
                let now_pai = data["now_pai"];
                Tool.ClearArray(this.info.handCardEx);                
                for (let i = 0; i < now_pai.length; i++)
                {
                    let oneCard = now_pai[i];
                    let card = new CardInfo(Number(oneCard[0]), Number(oneCard[1]));
                    this.info.handCardEx.push(card);
                }
            }
            if (data.hasOwnProperty("now_pai_count"))
            {
                this.info.nHandCount = Number(data["now_pai_count"]);
            }
            if (data.hasOwnProperty("first_deal_name"))
            {
                this.info.first_deal_name = data["first_deal_name"].toString();
            }
        }
        else if (strMsg == "一张_活牌_消息") //摸的最后一张牌
        {
            if (data.hasOwnProperty("pai"))
            {
                let pai = data["pai"];
                if (pai.length > 0)
                {
                    this.info.huoCard.nType = Number(pai[0].toString());
                    this.info.huoCard.nNum = Number(pai[1].toString());
                }
            }
            if(data.hasOwnProperty("index"))
            {
                this.info.index = Number(data["index"]);
            }
        }
        else if (strMsg == "决策_信息_消息")
        {
            if (this.playerPos == PlayerPos.self) //真人才更新策略ID，其他人的不管
            {
                //策略ID更新
                this.nCaptureID++;
            }
        }
        else if (strMsg == "决策_倒计时_消息")
        {

        }
        else if (strMsg == "结算_信息_消息")
        {
            if (data.hasOwnProperty("no_used_pai"))
            {
                this.info.no_used_pai = data["no_used_pai"];
            }
            if (data.hasOwnProperty("round_score"))
            {
                this.info.round_score = data["round_score"].toString();
            }
            if (data.hasOwnProperty("table_times"))
            {
                this.info.table_times = data["table_times"].toString();
                this.info.beicount = data["table_times"].toString();
            }
            if (data.hasOwnProperty("total_score"))
            {
                this.info.nGoldNum = Number(data["total_score"]);
                this.UpdateUserBaseInfo();
            }
            if (data.hasOwnProperty("is_win"))
            {
                this.info.is_win = data["is_win"].toString();
            }
            if(data.hasOwnProperty("is_poker_win"))
            {
                this.info.is_poker_win = data["is_poker_win"].toString();
            }
            if (data.hasOwnProperty("game_over_type"))
            {
                this.info.game_over_type = data["game_over_type"].toString();
            }
            if(data.hasOwnProperty("player_over_type"))
            {
                this.info.player_over_type = data["player_over_type"].toString();
            }
            if(data.hasOwnProperty("take_pai"))
            {
                let take_pai = data["take_pai"];
                Tool.ClearArray(this.info.handSave);
                
                for (let i = 0; i < take_pai.length; i++)
                {
                    let oneCard = take_pai[i];
                    let card = new CardInfo(Number(oneCard[0]), Number(oneCard[1]));
                    this.info.handSave.push(card);
                }
            }
            if (data.hasOwnProperty("turn_pai"))
            {
                this.info.turn_pai = data["turn_pai"];

                let arrayTemp = new Array<CardInfo>();
                if(this.info.turn_pai[0].toString() == "1")
                {
                    arrayTemp.push(this.info.handSave[0]);
                }
                if (this.info.turn_pai[1].toString() == "1")
                {
                    arrayTemp.push(this.info.handSave[1]);
                }
                if (this.arrayShow == null)
                this.arrayShow = this.node.getChildByName("展示牌").getComponentsInChildren(PKCardInfoScript);
                if (arrayTemp.length==2)
                {
                    this.node.getChildByName("展示牌").active = true;
                    this.arrayShow[0].SetCardValue(arrayTemp[0].nType, arrayTemp[0].nNum, 1, 1);
                    this.arrayShow[1].SetCardValue(arrayTemp[1].nType, arrayTemp[1].nNum, 1, 1);
                    this.arrayShow[0].node.active = true;
                    this.arrayShow[1].node.active = true;
                    this.arrayShow[0].PlayCoverAnimate();
                    this.arrayShow[1].PlayCoverAnimate();

                    this.arrayHand[0].node.active = false;
                    this. arrayHand[1].node.active = false;
                }
                else if(arrayTemp.length == 1)
                {
                    this.node.getChildByName("展示牌").active = true;
                    this.arrayShow[0].SetCardValue(arrayTemp[0].nType, arrayTemp[0].nNum, 1, 1);
                    this.arrayShow[0].node.active = true;
                    this.arrayShow[1].node.active = false;
                    this.arrayShow[0].PlayCoverAnimate();
                    this.arrayHand[0].node.active = false;
                    
                }
                else
                {
                    this.node.getChildByName("展示牌").active = false;
                    this.arrayShow[1].node.active = false;
                    this.arrayShow[0].node.active = false;
                }
            }
        }
        else if (strMsg == "结算_结束_消息")
        {
            this.gameLogic.node.getChildByName("搓牌窗口").active = false;
            if (data.hasOwnProperty("is_exit"))
            {
                this.info.is_exit = data["is_exit"].toString();
                if (this.info.is_exit == "True" && this.playerPos == PlayerPos.self)
                {
                    
                }

            }
            if (data.hasOwnProperty("game_over_type"))
            {
                this.info.game_over_type = data["game_over_type"].toString();
            }
            if (data.hasOwnProperty("player_over_type"))
            {
                this.info.player_over_type = data["player_over_type"].toString();
            }
            if (data.hasOwnProperty("money_score"))
            {
                this.info.nGoldNum = Number(data["money_score"]);
                this.UpdateUserBaseInfo();
            }
        }
        else if (strMsg == "当前_玩家_消息")
        {
            // 新协议必须带 mang_show_state；缺少该字段时本次按老客户端口径处理，避免沿用上一条新状态。
            let bHasMangShowState = this.ParseMangShowFields(data);
            // 下注位刷新发生在 MsgJieXi 返回后，必须先写入当前消息的 bei_shu，
            // 否则庄位会先按开局的 0 隐藏筹码，再错过本条带分结束消息里的真实下注额。
            if (data.hasOwnProperty("bei_shu"))
            {
                this.info.beicount = data["bei_shu"].toString();
                this.UpdatePlayerTotleFen();
            }
            if (data.hasOwnProperty("one_bei_shu"))
            {
                this.info.one_bei_shu = Number(data["one_bei_shu"]);
            }
            if(data.hasOwnProperty("is_show_tou_pai")) //是否能看第一二张牌
            {
                this.info.is_show_tou_pai = data["is_show_tou_pai"]
            }
            if (data.hasOwnProperty("is_zhuang"))
            {
                this.info.bBanker = data["is_zhuang"] == "True" ? true : false;

                this.ShowHideZhuang(this.info.bBanker);
            }
            if(data.hasOwnProperty("fapai_info"))
            {
                this.info.fapai_info = data ["fapai_info"];
                let strState = data["state"].toString();
                //if (strEvent.indexOf("全量")<0 && strState.indexOf("决策")>=0)
                //{
                //    StopCoroutine("DelayCheckCard");
                //    StartCoroutine("DelayCheckCard");
                //}

            }
            if(data.hasOwnProperty("total_reward_money"))
            {
                if(this.info.bBanker)
                {
                    this.gameLogic.UpdateCurJiangChi(data["total_reward_money"].toString());
                }
            }

            if(data.hasOwnProperty("turn_pai"))
            {
                this.info.turn_pai = data["turn_pai"].toString();
                if(this.playerPos == PlayerPos.self)
                {
                    if (this.info.turn_pai == "")
                        this.info.turn_pai = "00"; 

                    // if(this.arrayHand == null)
                    //     this.arrayHand = this.transHand.getComponentsInChildren(PKCardInfoScript);
                    this.GetArrayHandList();
                    if(this.info.strUserID == GameDataManager.getAccount().guuid)
                    {
                        if (this.info.turn_pai[0].toString() == "0")
                        {
                            Tool.GetChild(this.arrayHand[0].node,"秀牌/眼睛").active = false;                        
                        }
                        else
                        {
                            Tool.GetChild(this.arrayHand[0].node,"秀牌/眼睛").active = true;
                        }
                        if(this.info.turn_pai[1].toString() == "0")
                        {
                            Tool.GetChild(this.arrayHand[1].node,"秀牌/眼睛").active = false;
                        }
                        else
                        {
                            Tool.GetChild(this.arrayHand[1].node,"秀牌/眼睛").active = true;
                        }
                    }

                }
            }


            if(data.hasOwnProperty("count_times"))
            {
            
                
            }
            if(data.hasOwnProperty("round_counttimes_money"))
            {
                this.info.count_times = data["round_counttimes_money"].toString();

                if (this.playerPos == PlayerPos.self)
                {

                    if (this.playerPos == PlayerPos.self)
                    {
                        let strUserID = GameDataManager.getAccount().guuid;
                        if (this.gameLogic.GetPlayerCtlByID(0).info.strUserID == strUserID && Number(this.info.count_times)>=0)
                            this.node.getChildByName("延时").active = true;
                        else
                            this.node.getChildByName("延时").active = false;
                    }
                    else
                    {
                        this.node.getChildByName("延时").active = false;
                    }
                }
            }

            if (data.hasOwnProperty("game_end_time"))
            {
                this.gameLogic.game_end_time = data["game_end_time"];
                this.gameLogic.SyncRoomCountdownFromPlayMessage(data);
            }

            if (data.hasOwnProperty("table_times"))
            {
                this.info.table_times = data["table_times"].toString();
                this.nTableNum = Number(data["table_times"]);
            }
            if(data.hasOwnProperty("all_bei_shu")) //当前底分
            {
                this.info.table_times = data["all_bei_shu"].toString();
                this.UpdateDiFenShow(true);
            }
            if(data.hasOwnProperty("bei_shu_unit")) //显示可下分列表
            {
                this.info.bei_shu_unit = data["bei_shu_unit"].toString();
            }
            if (data.hasOwnProperty("bei_shu_max")) //显示可下分列表
            {
                this.info.bei_shu_max = data["bei_shu_max"].toString();
            }
            if (data.hasOwnProperty("bj_score"))
            {
                this.info.bj_score = data["bj_score"].toString();
                //UpdateUserBaseInfo();
            }
            if (data.hasOwnProperty("gold"))
            {
                //info.nGoldNum = Convert.ToInt32(temp.toString()); 
            }

            if(data.hasOwnProperty("min_bj"))
            {
                this.info.begin_score = data["min_bj"].toString();
            }
            if (data.hasOwnProperty("init_money"))   //新版本修复上面 min_bj带入错误，同时兼容老版本
            {
                this.info.begin_score = data["init_money"].toString();
            }
            if (data.hasOwnProperty("max_bj"))
            {
                this.info.take_all_score = data["max_bj"].toString();
            }
            if(data.hasOwnProperty("min_score"))
            {
                this.info.min_score = data["min_score"].toString();
            }
            if(data.hasOwnProperty("bei_shu_type"))
            {
                this.info.bei_shu_type = data["bei_shu_type"];
                if(this.info.bei_shu_type != "-3")
                {
                    Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;
                }
            }
            if(data.hasOwnProperty("money_score"))
            {
                this.info.nGoldNum = Number(data["money_score"]);
                this.UpdateUserBaseInfo();
            }
            if(data.hasOwnProperty("gen_score"))
            {
                this.info.gen_score = data["gen_score"].toString();
            }
            if(data.hasOwnProperty("mang_pi_times"))
            {
                this.info.mang_pi_times = data["mang_pi_times"] == null ? "0" : data["mang_pi_times"].toString();
            }
            if(data.hasOwnProperty("xiu_mang_times"))
            {
                this.info.xiu_mang_times = data["xiu_mang_times"].toString();
                
            }
            if(data.hasOwnProperty("xiu_mang_count"))
            {
                this.info.xiu_mang_count = data["xiu_mang_count"].toString();
                if(!bHasMangShowState)
                    this.UpdateMangpiXiumang();
            }
            //最新协议由 mang_show_state 决定只显示一行；状态存在时，其他缺失字段按 0 处理。
            if(bHasMangShowState)
            {
                // 新协议字段缺失按 0 处理，不能沿用上一条当前玩家消息的展示值。
                if(!data.hasOwnProperty("mang_pi_hand_amount"))
                    this.info.mang_pi_hand_amount = "0";
                this.UpdateMangpiXiumang();
            }
            else
            {
                // 当前消息没有状态字段时立即回到老合并显示，不能残留上一条新协议的单状态行。
                this.UpdateMangpiXiumang();
            }
            if(data.hasOwnProperty("mang_required"))
            {
                this.info.mang_required = data["mang_required"].toString();
            }
            if(data.hasOwnProperty("mang_paid"))
            {
                this.info.mang_paid = data["mang_paid"].toString();
            }
            if(data.hasOwnProperty("mang_need"))
            {
                this.info.mang_need = data["mang_need"].toString();
            }
            if(data.hasOwnProperty("mang_pi_current"))
            {
                this.info.mang_pi_current = data["mang_pi_current"].toString();
            }
            if(data.hasOwnProperty("mang_xiu_current"))
            {
                this.info.mang_xiu_current = data["mang_xiu_current"].toString();
            }
            if(data.hasOwnProperty("buy_in_min"))
            {
                this.info.buy_in_min = data["buy_in_min"].toString();
            }
            if(data.hasOwnProperty("buy_in_step"))
            {
                this.info.buy_in_step = data["buy_in_step"].toString();
            }
            if(data.hasOwnProperty("buy_in_max"))
            {
                this.info.buy_in_max = data["buy_in_max"].toString();
            }
            if(data.hasOwnProperty("buy_in_default"))
            {
                this.info.buy_in_default = data["buy_in_default"].toString();
            }
            if(data.hasOwnProperty("mang_required") || data.hasOwnProperty("mang_paid")
                || data.hasOwnProperty("mang_need") || data.hasOwnProperty("buy_in_min")
                || data.hasOwnProperty("buy_in_step") || data.hasOwnProperty("buy_in_max")
                || data.hasOwnProperty("buy_in_default"))
            {
                this.info.buyin_update_time = Date.now();
                if(this.playerPos == PlayerPos.self && this.gameLogic != null && this.gameLogic.playingView != null)
                    this.gameLogic.playingView.OnSelfBuyinInfoUpdated();
            }
            if(data.hasOwnProperty("last_add_xiazhu_score"))
            {
                this.info.last_add_xiazhu_score = data["last_add_xiazhu_score"].toString();

            }
            if(data.hasOwnProperty("player_setting"))
            {
                this.info.player_setting = data["player_setting"];
                //Debug.Error("搓牌开关状态:"+this.info.strUserName+":"+this.info.player_setting);
            }
            if (data.hasOwnProperty("is_qiang_over"))
            {
                // let strUserID = GameDataManager.getAccount().guuid;
                // if (this.playerPos == PlayerPos.self && strUserID != this.info.strUserID) //观战玩家不搓牌
                // {

                // }
                // else
                // {

                 this.info.is_qiang_over = data["is_qiang_over"].toString();
                // }
            }
            
            if (data.hasOwnProperty("is_shuffled"))
            {
                this.info.is_shuffled = data["is_shuffled"].toString();
                //Debug.Error("搓牌状态:"+this.info.strUserName+":"+this.info.is_shuffled);
            }

            if (data.hasOwnProperty("proxy_countdown"))
            {
                this.info.strCurCountDown = data["proxy_countdown"].toString();
            }
            if (data.hasOwnProperty("proxy_allcount"))
            {
                this.info.strCountDownAll = data["proxy_allcount"].toString();
            }

            if (data.hasOwnProperty("role"))
            {
                this.info.role = data["role"].toString();
                let  strState:string = data["state"].toString();

                if (this.info.role == "带分")
                {
                    this.ShowCmdPad(true, 4, strEvent.indexOf("全量") < 0?true:false);
                }
                else if(this.info.role == "搓牌")
                {
                    if (strEvent.indexOf("全量")<0)
                    {
                        if(this.info.is_action == "True" && this.info.strServerState.indexOf("决策")>=0)
                        {
                            this.DelayShowCuo(1);
                        }
                    }
                    else{
                        if(this.info.is_action == "True" && this.info.strServerState.indexOf("决策")>=0)
                        {
                            this.DelayShowCuo(0.2);
                        }
                    }
                }
                else if (this.info.role == "看牌")
                {
                    if (strEvent.indexOf("全量")<0)
                    {
                        //有敲，并且打开了搓牌开关才搓牌
                        // if(this.info.is_qiang_over == "True" && this.info.player_setting === "True")
                        // {
                        //     this.DelayShowCuo(1);                            
                        // }
                        // else
                        {
                            this.DelayShowCmd(2);                     
                        }
                        
                    }
                    else
                    {
                        if(this.info.is_shuffled == "True")
                        {
                            this.ShowCmdPad(true, 2);

                            if (this.playerPos == PlayerPos.self)
                            {
                                if (strState.indexOf("等待_结算_状态") < 0)
                                    this.ShowHideHandshow(false);
                                let strUserID = GameDataManager.getAccount().guuid;
                                if(strUserID == this.info.strUserID)
                                    this.transHand.opacity = 0;
                            }
                        }
                        else
                        {
                            // if(this.info.is_qiang_over == "True" && this.info.player_setting === "True")
                            // {
                            //     this.DelayShowCuo(0.2);  
                            // }          
                            if(this.info.player_setting != "True")                
                            {
                                this.ShowCmdPad(true, 2);
                            }
                        }


                    }
                    
                }
                else if(this.info.role == "敲牌")
                {
                    //if (strEvent.indexOf("全量") >= 0)
                        this.ShowCmdPad(true, 5, strEvent.indexOf("全量") >= 0?false:true);
                }
                if(strState.indexOf("决策") > 0 && this.info.role.length == 6 && this.info.role != "")
                {
                    //if(strEvent != "大家_押完_事件" && strEvent != "带分_结束_事件")
                    if (strEvent.indexOf("全量") >= 0)
                        this.ShowCmdPad(true, 1,false);
                    if (strEvent == "上家_已押_事件" || strEvent == "大家_搓完_事件")
                    {
                        this.ShowCmdPad(true, 1);
                    }
                }
                if(strState == "东家_决策_第一次_下注_状态")
                {
                    
                }
                if (strState.indexOf("决策") < 0)
                {

                    this.ShowCmdPad(false, 0);
                    
                }
                
                if(strState.indexOf("看牌")>=0)
                {
                    Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;                    
                }

            }

            if (data.hasOwnProperty("is_action"))
            {
                let bWasAction = this.info.is_action == "True";
                this.info.is_action = data["is_action"].toString();
                if (this.info.is_action == "True")
                {
                    if(!bWasAction)
                    {
                        this.bActionUiRecoveryAttempted = false;
                        this.bActionUiFullStateRequested = false;
                    }
                    this.ShowHideLightBK(true);
                }
                else
                {
                    this.bActionUiRecoveryAttempted = false;
                    this.bActionUiFullStateRequested = false;
                    this.ShowHideLightBK(false);
                }
            }

            if(data.hasOwnProperty("take"))
            {
                let strState:string = data["state"].toString();
                this.info.take = data["take"].toString();
                if (strState.indexOf("决策") < 0)
                {
                    if (this.info.take == "无")
                    {
                        this.ShowCmdPad(false, 0);
                    }
                    else
                    {
                        if(strEvent.indexOf("全量") >= 0)
                        {
                            this.ShowCmdPad(true, 3,false);
                        }
                        else
                        {
                            
                            this.scheduleOnce(()=>{
                                if (this.info.strServerState.indexOf("决策") < 0)
                                {
                                    if (this.info.take == "无")
                                    {
                                        this.ShowCmdPad(false, 0);
                                    }
                                    else
                                    {
                                        this.ShowCmdPad(true, 3, true);
                                    }
                                }
                            },0.5);                       
                        }
                        
                    }
                }

                if(strState.indexOf("决策")>=0 && this.info.role == "" && this.info.take == "无")
                {
                    this.ShowCmdPad(false, 0);
                }


            }


            if (data.hasOwnProperty("is_proxy"))
            {
                this.info.is_proxy = data["is_proxy"].toString();

            }
            //本局自己是否切牌
            if(data.hasOwnProperty("is_qiepai"))
            {
                this.info.is_qiepai = data["is_qiepai"].toString();
                

                let strUserID = GameDataManager.getAccount().guuid;
                if (this.playerPos == PlayerPos.self)
                {
                    if(this.info.strUserID == strUserID)
                    {
                        Tool.GetChild(this.gameLogic.node,"RoomFrame/切牌").active = true;
                        
                        if (this.info.is_qiepai == "True")
                        {
                            Tool.GetChild(this.gameLogic.node,"RoomFrame/切牌").getComponent(cc.Button).interactable = false;                            
                        }
                        else
                        {
                            Tool.GetChild(this.gameLogic.node,"RoomFrame/切牌").getComponent(cc.Button).interactable = true;                            
                        }
                    }
                    else
                    {
                        Tool.GetChild(this.gameLogic.node,"RoomFrame/切牌").active = false;                        
                    }

                }
            }

        }
        else if(strMsg == "玩家_切牌_消息")
        {
            //本局自己是否切牌
            if (data.hasOwnProperty("is_qiepai"))
            {
                this.info.is_qiepai = data["is_qiepai"].toString();
                if (this.playerPos == PlayerPos.self)
                {
                    if (this.info.is_qiepai == "True")
                    {
                        Tool.GetChild(this.gameLogic.node,"RoomFrame/切牌").getComponent(cc.Button).interactable = false;
                        
                    }
                    else
                    {
                        Tool.GetChild(this.gameLogic.node,"RoomFrame/切牌").getComponent(cc.Button).interactable = true;
                        
                    }
                }
            }
        }

        else if(strMsg == "发牌_结束_消息")
        {             
            if(data.hasOwnProperty("qiepai_status")) //本局切牌状态
            {
                this.info.qiepai_status = data["qiepai_status"].toString();
            }


            if(data.hasOwnProperty("is_qiang_over"))
            {
                // let strUserID = GameDataManager.getAccount().guuid;
                // if (this.playerPos == PlayerPos.self && strUserID != this.info.strUserID) //观战玩家不搓牌
                // {

                // }
                // else
                // {
                    
                this.info.is_qiang_over = data["is_qiang_over"].toString();
                // }
            }
            if(data.hasOwnProperty("all_start_player_name"))
            {
                if(data["all_start_player_name"].length>0)
                    this.info.all_start_player_name = JSON.stringify(data["all_start_player_name"]);
            }

            if(data.hasOwnProperty("pai_number"))
            {
                //Debug.Error("发牌结束隐藏！");
                //Tool.GetChild(this.node,"PlayerInfo/小结分").active = false;
                this.transOverCount.active = false;
                let jList = data["pai_number"];
                let arrayGet = new Array<number>();
                for(let i=0;i<jList.length;i++)
                {
                    arrayGet.push(Number(jList[i].toString()));
                }
                if(arrayGet[0] == 0)
                {
                    //检测是否有人切牌， 如果有则先动画
                    if(this.info.qiepai_status == "self" || this.info.qiepai_status == "other")
                        //    StartCoroutine(DelayThrowFirstCard(arrayGet,true));
                        this.DelayThrowFirstCard(arrayGet,true);
                    else
                        //StartCoroutine(DelayThrowFirstCard(arrayGet, false));
                        this.DelayThrowFirstCard(arrayGet,false);
                }
                else
                {
                    this.gameLogic.ThrowCard2Player(this, arrayGet);
                }
                
            }
        }
   }
   

   public DeelState(strState:string, data:any)
   {
       let strEvent = data["event"].toString();
       if(strState.indexOf("带分_状态")>=0 || strState.indexOf("等待_结算") >= 0)
       {
           //带分需要隐藏手牌
           this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
           let strUserID = GameDataManager.getAccount().guuid;
           if (this.playerPos == PlayerPos.self && strEvent != "玩家_流局_事件" && this.info.strUserID == strUserID)
               this.transHand.opacity = 0;
       }
   }

   public ModifyNotifyTxt(strState:string,strEvent:string = "",strMsg:string = "")
    {
        if (strState.indexOf("弃牌") >= 0)
        {
            this.ModifyNodeOp(170);
            if (this.playerPos != PlayerPos.self)
            {
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
                this.transHand.opacity = 0;
                
            }
        }
        else
        {
            this.ModifyNodeOp(255);
        }
        
        this.UpdateDiuLeftCard(strMsg);

        if (strState.indexOf("看牌") < 0 && strState.indexOf("结算") < 0)
        {
            this.ShowHideHandshow(false);
            this.ShowCardType(0, null, false);
            this.ShowCardType(1, null, false);
        }

        this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
        this.transHand.position = cc.Vec2.ZERO;
    }




    //更新用户信息
    UpdateUserInfo()
    {
        if(this.info.strUserID == "init")
        {
            this.SetWinnerFire(false);
            this.node.active = false;
            return;
        }
        else
        {
            this.node.active = true;
            Tool.GetChild(this.node,"PlayerInfo/name").getComponent(cc.Label).string = this.info.strUserName;
            Tool.GetChild(this.node,"PlayerInfo/score").getComponent(cc.Label).string = this.info.nGoldNum.toString();
            //显示留坐
            if (this.info.site_countdown != "0" && this.info.site_countdown != "")
            {
                Tool.GetChild(this.node,"handstop/丢牌余牌").active = false;
                Tool.GetChild(this.node,"PlayerInfo/Head/留坐").active = true;
                //启动留坐倒计时定时器
                this.unschedule(this.showLiuZuoCount);
                this.schedule(this.showLiuZuoCount,1,cc.macro.REPEAT_FOREVER,0.1);

                this.ShowCmdPad(false, 0);
                let strUserID = GameDataManager.getAccount().guuid;
                //每次刷新都重新计算，避免0号显示槽重绑到其他留座玩家后残留本人的回坐按钮。
                if(this.playerPos == PlayerPos.self)
                {
                    let transReturnSeat = Tool.GetChild(this.node,"PlayerInfo/回坐");
                    if(transReturnSeat != null)
                        transReturnSeat.active = this.info.strUserID == strUserID;
                }
                this.node.getChildByName("展示牌").active = false;
                if(this.arrayShow === null)
                {
                    this.arrayShow = this.node.getChildByName("展示牌").getComponentsInChildren(PKCardInfoScript);
                }
                this.arrayShow.forEach((item,idx,array)=>{
                    if(item.node.active)
                        item.node.active = false;
                },this);
                this.info.round_score = " , , , , ";
                this.UpdateRoundScore(false);
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
                this.transHand.opacity = 0;
                this.ShowHideHandshow(false);
                Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;
                this.SetWinnerFire(false);
                this.ModifyNodeOp(255);
                

                this.ClearCoin(true);

                if (this.info.emState == PlayerState.offline)
                    this.ShowHideOffline(true);
                else
                    this.ShowHideOffline(false);

                
                this.ShowHideZhuang(false);
                Tool.GetChild(this.node,"PlayerInfo/扩展状态").active = false;
                Tool.GetChild(this.node,"PlayerInfo/animateOut").opacity = 0;
                //Tool.GetChild(this.node,"PlayerInfo/小结分").active = false;           
                this.transOverCount.active = false;

                this.node.getChildByName("三花").active = false;
                this.bSeatSitOut = true;
                return;
            }
            else
            {
                this.unschedule(this.showLiuZuoCount);

                //留座回到座位：服务端把 site_countdown 置 0 后不会重推行动状态，
                //必须在刷新里主动把打牌倒计时重新挂上，否则倒计时停在上次留座的位置。
                if (this.bSeatSitOut)
                {
                    this.bSeatSitOut = false;
                    this.ResumeActionTimerAfterSitOut();
                }

                Tool.GetChild(this.node,"PlayerInfo/Head/留坐").active = false;
                if(this.playerPos === PlayerPos.self)
                {
                    let transReturnSeat = Tool.GetChild(this.node,"PlayerInfo/回坐");
                    if(transReturnSeat != null)
                        transReturnSeat.active = false;
                }
            }

            if(this.info.strServerState.indexOf("看牌")<0&&this.info.strServerState.indexOf("结算")<0)
            {
                this.ShowHideHandshow(false);
                this.ShowCardType(0, null, false);
                this.ShowCardType(1, null, false);
            }

            if (this.gameLogic.strGameState == "init")
            {

                this.ShowHideZhuang(false);
                this.UpdateDiFenShow(false);
                this.UpdateRoundScore(false);
                Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;                
                this.SetWinnerFire(false);
            }
            else if(this.gameLogic.strGameState == "ready")
            {

                this.info.round_score = " , , , , ";
                this.UpdateDiFenShow(false);
                this.UpdateRoundScore(false);
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
                this.transHand.opacity = 0;
                this.ShowHideHandshow(false);
                Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;
                this.SetWinnerFire(false);
                Tool.GetChild(this.node,"handstop/丢牌余牌").active = false;
            }


            if(this.gameLogic.strGameState == "running")
            {
                //Debug.Error("关闭小机房！！！");
                //Tool.GetChild(this.node,"PlayerInfo/小结分").active = false;
                this.transOverCount.active = false;
                Tool.GetChild(this.node,"三花").active = false;

                Tool.GetChild(this.gameLogic.node,"cmd6").active = false;
                
                if (this.arrayShow == null)
                   this.arrayShow = this.node.getChildByName("展示牌").getComponentsInChildren(PKCardInfoScript);
                


                this.node.getChildByName("展示牌").active = false;
                this.arrayShow.forEach((one,idx,array)=>{
                    if(one.node.active)
                        one.node.active = false;
                },this);



                if (this.info.emState == PlayerState.leave)
                {
                    this.ModifyNodeOp(255);
                    Tool.GetChild(this.node,"PlayerInfo/扩展状态").active = true;
                    Tool.LoadImg(Tool.GetChild(this.node,"PlayerInfo/扩展状态").getComponent(cc.Sprite),"other/观众");
                    Tool.GetChild(this.node,"PlayerInfo/animateOut").opacity = 0;

                    this.ShowHideZhuang(false,true);

                    Tool.GetChild(this.node,"handstop/丢牌余牌").active = false;
                }
                else if (this.info.emState == PlayerState.init)
                {
                    this.ModifyNodeOp(255);
                    Tool.GetChild(this.node,"PlayerInfo/扩展状态").active = true;
                    Tool.LoadImg(Tool.GetChild(this.node,"PlayerInfo/扩展状态").getComponent(cc.Sprite),"other/观战");
                    Tool.GetChild(this.node,"PlayerInfo/animateOut").opacity = 0;

                    this.ShowHideZhuang(false);
                    Tool.GetChild(this.node,"handstop/丢牌余牌").active = false;
                }
                else
                {
                    Tool.GetChild(this.node,"PlayerInfo/扩展状态").active = false;
                }
            }
            else
            {
                Tool.GetChild(this.node,"PlayerInfo/扩展状态").active = false;                
            }



            if (this.info.emState == PlayerState.leave)
            {
                this.ShowCmdPad(false, 0);
                this.info.beicount = "";
                
                this.ClearCoin(true);
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist"); 
                this.transHand.opacity = 0;

                this.ShowHideZhuang(false,true);
                this.ShowHidePrepare();
                this.ShowHideHandshow(false);
                this.ShowCardType(0, null, false);
                this.ShowCardType(1, null, false);
                //Tool.GetChild(this.node,"PlayerInfo/小结分").active = false;             
                this.transOverCount.active = false;
                Tool.GetChild(this.node,"三花").active = false;
                Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;
                this.SetWinnerFire(false);
                return;
            }



            if (this.info.emState == PlayerState.init)
            {                
                this.ShowCmdPad(false, 0);
                this.info.beicount = "";
                
                this.ClearCoin();

                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");

                if(this.gameLogic.round_count == "0")
                {
                    this.transHand.opacity = 0;
                    this.ShowHideHandshow(false);
                    this.ShowCardType(0, null, false);
                    this.ShowCardType(1, null, false);
                }


                if (this.gameLogic.strGameState == "running")
                {
                    this.ShowHideHandshow(false);
                    this.ShowCardType(0, null, false);
                    this.ShowCardType(1, null, false);
                    //
                }
                
            }
            else
            {
                
            }
            if (this.info.emState == PlayerState.ready)
            {

                this.ShowHideZhuang(false);
                this.info.beicount = "";
                
                this.ClearCoin();                
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
                if (this.gameLogic.round_count == "0")
                {
                    this.transHand.opacity = 0;
                    this.ShowHideHandshow(false);
                }
                this.ShowCardType(0, null, false);
                this.ShowCardType(1, null, false);
            }

            //显示隐藏准备
            this.ShowHidePrepare();

            if (this.info.emState == PlayerState.offline)
                this.ShowHideOffline(true);
            else
            {
                if (this.info.strDeadState == "True")
                    this.ShowHideOffline(true);
                else
                    this.ShowHideOffline(false);

            }


            if ((this.info.bClone && this.info.emState == PlayerState.init) || (this.info.bClone && this.info.emState == PlayerState.ready)) //下一局的等待准备状态不用刷新之前内容
            {
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
                if (this.gameLogic.round_count == "0")
                    this.transHand.opacity = 0;
                this.ShowCmdPad(false, 0);

                this.ModifyNodeOp(255);               
                return;
            }



            if (this.info.emState == PlayerState.ready || this.info.emState == PlayerState.init)
            {
                this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
                this.transHand.opacity = 0;
                //所有手牌显示背面
                this.ResetHandCard();
            }
        }
    }
    showLiuZuoCount()
    {
        this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
        if(this.transHandEnd === null)
            this.transHandEnd = Tool.GetChild(this.node,"handstop/handshow");

        let nCount = Number(this.info.site_countdown);
        if(nCount>=0)
        {
            Tool.GetChild(this.node,"PlayerInfo/Head/留坐/time").getComponent(cc.Label).string = nCount.toString();
            if (this.info.emState == PlayerState.init || this.info.emState == PlayerState.leave || this.info.emState == PlayerState.ready || this.info.site_countdown != "0")
            {
                if(this.transHand.opacity = 255)
                    this.transHand.opacity = 0;
                if(this.transHandEnd.active)
                    this.transHandEnd.active = false;


                this.ShowHideZhuang(false,true);
            }
            this.info.site_countdown = (Number(this.info.site_countdown)-1).toString();
        }
        else
        {
            Tool.GetChild(this.node,"PlayerInfo/Head/留坐").active = false;
            if(this.playerPos === PlayerPos.self)
            {
                Tool.GetChild(this.node,"PlayerInfo/回坐").active = false;
                // 留座时间走完座位就被服务端收回，通知面板把带入窗口关掉，没座位了点了也没用。
                if(this.info.strUserID == GameDataManager.getAccount().guuid)
                    KBEngine.Event.fire("SelfSeatTimeout");
            }
            //停止任务
            this.unschedule(this.showLiuZuoCount);
        }
    }
    ShowHideZhuang(bShow:boolean = true,bFouce:boolean = false)
    {
        if (bShow == false && this.info.bBanker && !bFouce && (this.info.strServerState.indexOf("带分_状态") >= 0 || this.info.strServerState.indexOf("押牌_状态") >= 0 || this.info.strServerState.indexOf("下注_状态") >= 0))
        {
            return;
        }

        if (bShow == false)
        {
            if (bShow == false && this.info.bBanker && !bFouce)
            {
                return;
            }
        }
        if (this.transZhuang == null)
            this.transZhuang = Tool.GetChild(this.node,"PlayerInfo/zhuang");
        this.transZhuang.active = bShow;
    }

    ShowCmdPad(bShow:boolean, nType:number, bAnimate:boolean = true)
    {
        let strUserID:string = GameDataManager.getAccount().guuid;

        if(this.info.bBanker)
        {            
            this.gameLogic.node.getChildByName("cmd6").active = false;
        }

        if (this.playerPos != PlayerPos.self && this.info.strUserID != strUserID)
            return;

        if (this.info.strUserID != strUserID)
            return;
        
        
       // this.node.getChildByName("下一张牌").active = false;
        
        let transCmd1 = this.gameLogic.node.getChildByName("cmd1");     //下注
        let transCmd2 = this.gameLogic.node.getChildByName("cmd2");     //扯牌
        let transCmd3 = this.gameLogic.node.getChildByName("cmd3");     //自动操作
        
        let transCmd5 = this.gameLogic.node.getChildByName("cmd5");     //积分带入
        let transCmd6 = this.gameLogic.node.getChildByName("cmd6");     
        let transCmdCuo7 = this.gameLogic.node.getChildByName("搓牌窗口");

        // 这次调用会重排甚至收起下注区，「大」按钮一旦失活，上滑拖拽就收不到 TOUCH_END，
        // 全屏「大进度」遮罩会一直挂着把界面挡死（倒计时到点自动下注就是这个时序）。
        // 面板每次切换都先取消拖拽，宁可让玩家重滑，也不能锁死界面或按旧额度误下注。
        let view:any = this.gameLogic.node.getComponent("panelGameView");
        if(view != null && typeof view.CancelDaDrag === "function")
            view.CancelDaDrag();



        if (bShow)
        {
            if(bAnimate)
            {
                for(let one of transCmd1.children)
                {
                    one.stopAllActions();
                }
                for(let one of transCmd3.children)
                {
                    one.stopAllActions();
                }
                for(let one of transCmd5.children)
                {
                    one.stopAllActions();
                }
            }

            //动态调整下调用的type ，如果是搓牌 
            if(this.info.role == "搓牌")
            {
                nType = 7;
            }


            if(nType == 3)
            this.node.getChildByName("延时").active = false;

            if (nType == 1)
            {
                if (this.info.role == "敲牌")
                    return;

                this.PlayAudio(0,"提醒");

                transCmd1.active = true;
                transCmd2.active = false;
                transCmd3.active = false;
                
                transCmd5.active = false;
                transCmd6.active = false;
                transCmdCuo7.active = false;

                if (this.info.role.length>=6)
                {
                    let str1 = this.info.role.substr(0, 1);
                    let str2 = this.info.role.substr(1, 1);
                    let str3 = this.info.role.substr(2, 1);
                    let str4 = this.info.role.substr(3, 1);
                    let str5 = this.info.role.substr(4, 1);
                    let str6 = this.info.role.substr(5, 1);

                    let transDD = transCmd1.getChildByName("丢");
                    let transX = transCmd1.getChildByName("休");
                    let transQ = transCmd1.getChildByName("敲");
                    let transD = transCmd1.getChildByName("大");
                    let transG = transCmd1.getChildByName("跟");

                    this.SetCmdBtnState(transCmd1.getChildByName("丢"), "丢" + str1);
                    this.SetCmdBtnState(transCmd1.getChildByName("休"), "休" + str2);

                    if(str4 == "不" && str3 != "不")
                    {
                        transCmd1.getChildByName("敲").active = true;
                    }
                    else
                    {
                        transCmd1.getChildByName("敲").active = false;
                    }
                    
                    this.SetCmdBtnState(transCmd1.getChildByName("大"), "大" + str4);
                    this.SetCmdBtnState(transCmd1.getChildByName("跟"), "跟" + str5);
                    //this.SetCmdBtnState(transCmd1.getChildByName("滚"), "滚" + str6);

                    //特殊处理跟
                    if (str5 == "跟")
                    {                        
                        Tool.GetChild(transCmd1,"跟/num").getComponent(cc.Label).string = this.CheckSmallPlay(this.info.gen_score);
                    }
                    else
                    {                        
                        Tool.GetChild(transCmd1,"跟/num").getComponent(cc.Label).string = "";
                    }

                    
                   // Tool.GetChild(transCmd1,"敲/num").getComponent(cc.Label).string = this.CheckSmallPlay( this.info.nGoldNum.toString());

                    if (bAnimate)
                    {
                        transDD.position =  cc.Vec2.ZERO;
                        transX.position = cc.Vec2.ZERO;
                        transD.position = cc.Vec2.ZERO;
                        transG.position = cc.Vec2.ZERO;
                        transQ.position = cc.Vec2.ZERO;

                        let actionDD = cc.moveTo(0.2,cc.v2(-131,0));
                        //actionDD.easing(cc.easeElasticOut(3.0));
                        transDD.runAction(actionDD);

                        let actionX = cc.moveTo(0.2,cc.v2(131,0));
                        //actionX.easing(cc.easeElasticOut(3.0));
                        transX.runAction(actionX);

                        let actionD = cc.moveTo(0.2,cc.v2(0,150));
                        //actionD.easing(cc.easeElasticOut(3.0));
                        transD.runAction(actionD);

                        let actionG = cc.moveTo(0.2,cc.v2(131,0));
                        //actionG.easing(cc.easeElasticOut(3.0));
                        transG.runAction(actionG);

                        let actionQ = cc.moveTo(0.2,cc.v2(0,150));
                        //actionQ.easing(cc.easeElasticOut(3.0));
                        transQ.runAction(actionQ);


                    }
                    else
                    {
                        transDD.position = cc.v2(-131,0);
                        transX.position = cc.v2(131,0);
                        transD.position = cc.v2(0,150);
                        transG.position = cc.v2(131,0);
                        transQ.position = cc.v2(0,150);
                    }

                    let allBei = this.info.bei_shu_unit.split(',');

                    //设置快捷下注
                    let nDi = Number(this.info.table_times);
                    let nHalf = nDi / 2;
                    let nBei = nDi * 2;

                    Tool.GetChild(transCmd1,"底池1/num").getComponent(cc.Label).string = this.CheckSmallPlay(allBei[0].trim());
                    Tool.GetChild(transCmd1,"底池2/num").getComponent(cc.Label).string = this.CheckSmallPlay(allBei[1].trim());
                    Tool.GetChild(transCmd1,"底池3/num").getComponent(cc.Label).string = this.CheckSmallPlay(allBei[2].trim());



                    let strSet:string = GameDataManager.getAccount().roomSetting;
                    let nMinLimi = 0;
                    if(strSet.indexOf("滚滚翻")>=0)
                    {
                        nMinLimi = (Number(this.info.beicount) + Number(this.info.gen_score))*2;
                    }


                    //有效性校验
                    if (this.info.nGoldNum < (Number(allBei[0])-Number(this.info.beicount)) || str4 == "不")
                    {
                        transCmd1.getChildByName("底池1").opacity = 100;
                        transCmd1.getChildByName("底池1").getComponent(cc.Button).interactable = false;
                    }
                    else
                    {
                        transCmd1.getChildByName("底池1").opacity = 255;
                        transCmd1.getChildByName("底池1").getComponent(cc.Button).interactable = true;
                    }
                    if (this.info.nGoldNum < (Number(allBei[1]) - Number(this.info.beicount)) || str4 == "不")
                    {
                        transCmd1.getChildByName("底池2").opacity = 100;
                        transCmd1.getChildByName("底池2").getComponent(cc.Button).interactable = false;
                    }
                    else
                    {
                        transCmd1.getChildByName("底池2").opacity = 255;
                        transCmd1.getChildByName("底池2").getComponent(cc.Button).interactable = true;
                    }
                    if (this.info.nGoldNum < (Number(allBei[2]) - Number(this.info.beicount)) || str4 == "不")
                    {
                        transCmd1.getChildByName("底池3").opacity = 100;
                        transCmd1.getChildByName("底池3").getComponent(cc.Button).interactable = false;
                    }
                    else
                    {
                        transCmd1.getChildByName("底池3").opacity = 255;
                        transCmd1.getChildByName("底池3").getComponent(cc.Button).interactable = true;
                    }
                }
                else
                {
                    Debug.Log("角色不全！！！");
                }


            }
            else if (nType == 2)
            {
                transCmd1.active = false;
                transCmd2.active = true;
                transCmd3.active = false;
                
                transCmd5.active = false;
                transCmd6.active = false;
                transCmdCuo7.active = false;

                if(this.info.strServerState == "旁家_等待_结算_状态")
                {
                    transCmd2.active = false;
                    return;
                }
                transCmd2.opacity = 0;
                //设置扯牌数据
                let arrayTar = transCmd2.getChildByName("目标").getComponentsInChildren(PKCardInfoScript);
                let arraySrc = transCmd2.getChildByName("手牌").getComponentsInChildren(PKCardInfoScript);
                arrayTar.forEach((one,idx,array)=>{
                    one.SetCardValue(0, 0, 0, 1);
                    one.node.active = false;
                },this);

                for(let i=0;i<this.info.handCardEx.length;i++)
                {
                    let card  = this.info.handCardEx[i];
                    let one = arraySrc[i];
                    one.SetCardValue(card.nType, card.nNum, 0 , 0);
                }

                transCmd2.getChildByName("牌型1").active = false;
                transCmd2.getChildByName("牌型2").active = false;


                //需要隐藏手牌

                this.scheduleOnce(()=>{
                    this.GetTransHand();
                    this.transHand.opacity = 0;
                    transCmd2.opacity = 255;
                },0.2);
                
            }
            else if(nType == 3)
            {
                transCmd1.active = false;
                transCmd2.active = false;
                transCmd3.active = true;
                
                transCmd5.active = false;
                transCmd6.active = false;
                transCmdCuo7.active = false;

                let trans1 = transCmd3.getChildByName("休或丢");
                let trans2 = transCmd3.getChildByName("自动休");

                if (bAnimate)
                {
                    trans1.position = cc.Vec2.ZERO;
                    trans2.position = cc.Vec2.ZERO;

                    let action1 = cc.moveTo(0.2,cc.v2(-131,0));
                    //action1.easing(cc.easeElasticOut(3.0));
                    trans1.stopAllActions();
                    trans1.runAction(action1);

                    let action2 = cc.moveTo(0.2,cc.v2(131,0));
                    //action2.easing(cc.easeElasticOut(3.0));
                    trans2.stopAllActions();
                    trans2.runAction(action2);

                }  
                else
                {
                    trans1.position = cc.v2(-131,0);
                    trans2.position = cc.v2(131,0);
                }

                if(this.info.take == "关闭")
                {
                    Tool.LoadImg(trans1.getComponent(cc.Sprite),"other/休或丢0");
                    Tool.LoadImg(trans2.getComponent(cc.Sprite),"other/自动休0");

                }
                else if(this.info.take == "休或丢")
                {
                    Tool.LoadImg(trans1.getComponent(cc.Sprite),"other/休或丢1");
                    Tool.LoadImg(trans2.getComponent(cc.Sprite),"other/自动休0");
                }
                else if(this.info.take == "自动休")
                {
                    Tool.LoadImg(trans1.getComponent(cc.Sprite),"other/休或丢0");
                    Tool.LoadImg(trans2.getComponent(cc.Sprite),"other/自动休1");
                }
            }
            else if(nType == 4)
            {
 

            }
            else if (nType == 5)
            {

                transCmd1.active = false;
                transCmd2.active = false;
                transCmd3.active = false;
                
                transCmd5.active = true;
                transCmd6.active = false;
                transCmdCuo7.active = false;

                let transDD = transCmd5.getChildByName("丢");
                let transQ = transCmd5.getChildByName("敲");
                

                // if (bAnimate)
                // {

                //     transDD.position = cc.Vec2.ZERO;
                //     transQ.position = cc.Vec2.ZERO;

                //     transDD.stopAllActions();
                //     let action1 = cc.moveTo(0.5,cc.v2(-105,0));                 
                //     transDD.runAction(action1);

                //     transDD.stopAllActions();
                //     let action2 = cc.moveTo(0.5,cc.v2(105,0));
                //     transQ.runAction(action2);
                // }
                // else
                // {
                    transDD.position = cc.v2(-131,0);
                    transQ.position = cc.v2(131,0);  
                //}
            }
            else if(nType == 7)
            {
                transCmd1.active = false;
                transCmd2.active = false;
                transCmd3.active = false;            
                transCmd5.active = false;
                transCmd6.active = false;
                transCmdCuo7.active = true;
            }

        }
 
        else
        {
            this.node.getChildByName("延时").active = false;
            transCmd1.active = false;
            transCmd2.active = false;
            transCmd3.active = false;            
            transCmd5.active = false;
            transCmd6.active = false;
            transCmdCuo7.active = false;
        }
    }
    public audio:cc.AudioSource = null;
    public PlayAudio(nType:number, strName:string)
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
                if(err||obj==null||obj==undefined)
                {
                    Debug.Error(err.message+err);
                    return null;
                }
                
                //this.audio.stop();
                if(this.audio!=null)
                {
                    this.audio.clip = obj;
                    this.audio.play();
                }

            });
        }
    }
    SetCmdBtnState(transBtn:cc.Node,strName:string)
    {
        if(strName.indexOf("不")>=0)
        {
            transBtn.active = false;
        }
        else
        {
            transBtn.active = true;
        }
    }
    //检测是否小皮玩法,
    CheckSmallPlay(strNum:string):string
    {
        let strSet = GameDataManager.getAccount().roomSetting;
        if(strSet.indexOf("0.1/0.3")>=0 || strSet.indexOf("0.2/0.5") >= 0)
        {
            let fOut =  Number(strNum) / 10;
            return fOut.toString();
        }
        else
        {
            return strNum;
        }
    }
    public UpdateRoundScore(bShow:boolean)
    {
        let transRoundScore =  Tool.GetChild(this.node,"PlayerInfo/小结分"); 
        if(transRoundScore != null)
        {
            transRoundScore.active = bShow;
            if(bShow)
            {
                let arrayScore = this.info.round_score.split(',');
                if(arrayScore[3] == "0" || arrayScore[3] == "" || arrayScore[3].indexOf('-')>=0)
                {
                    transRoundScore.active = false;
                }
                else
                {
                    let txt = transRoundScore.getChildByName("num").getComponent(cc.Label);
                    let temp = this.CheckSmallPlay(arrayScore[3].trim());
                    txt.string = temp.indexOf("-")>=0?temp:("+"+temp);
                }  
                this.scheduleOnce(()=>{
                    transRoundScore.active = false;
                },2);              
            }
        }
    }

    /** 取本局小结分（round_score 第 4 段，正数表示赢分）。 */
    public GetRoundWinScore():number
    {
        if(this.info == null || !this.info.round_score)
            return 0;
        let arrayScore = this.info.round_score.split(',');
        if(arrayScore.length <= 3)
            return 0;
        let nScore = Number(arrayScore[3].trim());
        return isNaN(nScore) ? 0 : nScore;
    }

    /** 当局结算赢家头像火焰环：显示后播放一遍（约 1 秒）自动收起，同时收起敲牌环。 */
    public SetWinnerFire(bShow:boolean)
    {
        if(this.transWinnerFire == null || !cc.isValid(this.transWinnerFire))
            this.transWinnerFire = Tool.GetChild(this.node,"PlayerInfo/Head/赢家火焰");
        if(this.transWinnerFire == null || !cc.isValid(this.transWinnerFire))
            return;
        this.winnerFireSerial++;
        if(!bShow)
        {
            if(this.transWinnerFire.active)
                this.transWinnerFire.active = false;
            return;
        }
        this.transWinnerFire.active = true;
        let transKnock = Tool.GetChild(this.node,"PlayerInfo/Head/敲");
        if(transKnock != null)
            transKnock.active = false;
        if(typeof dragonBones !== "undefined" && dragonBones.ArmatureDisplay != null)
        {
            let display = this.transWinnerFire.getComponent(dragonBones.ArmatureDisplay);
            if(display != null)
                display.playAnimation("play", 1);
        }
        let serial = this.winnerFireSerial;
        this.scheduleOnce(()=>{
            if(serial == this.winnerFireSerial)
                this.SetWinnerFire(false);
        }, 1.05);
    }
    //显示隐藏比牌面板
    public ShowHideHandshow(bShow:boolean)
    {
        //观战用户不能西安
        if (this.transHandEnd == null)
            this.transHandEnd =   Tool.GetChild(this.node,"handstop/handshow");

        if(this.info.strServerState.indexOf("结算")>=0 && this.info.player_over_type == "弃")
        {
            this.transHandEnd.active = false;
            return;
        }

        this.transHandEnd.active = bShow;

        if(bShow) //复位牌
        {
            let arrayAllEnd = this.transHandEnd.getComponentsInChildren(PKCardInfoScript);

            arrayAllEnd.forEach((one,idx,array)=>{
                one.ShowFace(this.info.strServerState.indexOf("等待_结算_状态")>=0&&this.playerPos == PlayerPos.self?0:1);
            },this);
        }
    }
    public ClearCoin(bFouce:boolean = false)
    {
        if(!bFouce &&( this.info.strServerState.indexOf("带分_状态")>=0 || this.info.strServerState.indexOf("押牌_状态") >= 0 || this.info.strServerState.indexOf("下注_状态") >= 0))
        {
            return;
        }

        let transGold = this.node.getChildByName("goldshow");

        transGold.active = false;
        transGold.getChildByName("count").getComponent(cc.Label).string = "0";

        return;

    }
    public ShowHideOffline(bShow:boolean)
    {
        if (this.transOffline == null)
            this.transOffline = Tool.GetChild(this.node,"PlayerInfo/offline");
        this.transOffline.active = bShow;
    }

    public ShowCardType(nPos:number, arrayCard:Array<CardInfo>,bShow:boolean = true, nWin:number = 1,bAnimate:boolean = true)   //nWin 1:赢  2：输
    {

        if (this.transCardUP == null)
            this.transCardUP =  Tool.GetChild(this.node,"handstop/handshow/牌型1/label");
        if (this.transCardDown == null)
            this.transCardDown = Tool.GetChild(this.node,"handstop/handshow/牌型2/label");

        let transTar = nPos == 0 ? this.transCardUP : this.transCardDown;

        if (!bShow || (this.info.strServerState.indexOf("结算")>=0 && this.info.player_over_type == "弃"))
        {
            transTar.parent.active = false;
            return;
        }

        let strCardName = DrhNameManager.getInstance().GetDrhNameByCard(arrayCard);
        if(strCardName != "")
        {
            transTar.getComponent(cc.Label).string = strCardName;
            transTar.parent.active = true;
        }
        else
        {
            Debug.Log("@@@@@@@@@@@@@@没有找到牌对应的名称@@@@@@@@:"+ arrayCard[0].nType+ arrayCard[0].nNum+"   "+ arrayCard[1].nType + arrayCard[1].nNum);
        }
    }
    public UpdateDiFenShow(bShow:boolean)
    {
        // RoomFrame/底分 是牌桌公共的皮池行，只允许选定的公共显示源刷新。
        if(this.gameLogic == null || !this.gameLogic.IsSharedMangDisplaySource(this))
            return;
        let transFen =  Tool.GetChild(this.gameLogic.node,"RoomFrame/底分");
        if(transFen != null)
        {
            //新协议下「皮池」始终独立显示，不能再被 all_bei_shu 的旧底分刷新覆盖。
            if(this.info.mang_show_state != "")
            {
                this.UpdateMangPiShow();
                return;
            }
            //老口径显示的是本座位的个人桌面分 table_times，数据源换人后会显示别人的分，
            //所以老口径仍然只认本人座位（新协议字段才是房间级公共值）。
            if(!this.IsSelfSeat())
                return;
            transFen.active = bShow;
            if(bShow)
            {
                if(this.info.table_times == "" || this.info.table_times == "0")
                {
                    transFen.active = false;
                }
                else
                {
                    transFen.getChildByName("num").getComponent(cc.Label).string = this.CheckSmallPlay( this.info.table_times);
                }
            }
        }
    }
    /** 本组件是不是本地账号坐的那个座位。老口径的个人字段（table_times/mang_pi_times）只能由它来刷。 */
    public IsSelfSeat():boolean
    {
        if(this.info == null)
            return false;
        let account = GameDataManager.getAccount();
        if(account == null || account.guuid == null)
            return false;
        return this.info.strUserID == account.guuid.toString();
    }
    // 显示隐藏准备
    public ShowHidePrepare()
    {

    }
    //复位手牌
    public ResetHandCard()
    {
        // if(this.arrayHand == null)
        //     this.arrayHand =  this.transHand.getComponentsInChildren(PKCardInfoScript);
        this.GetArrayHandList();
        let nIndex = 0;

        this.arrayHand.forEach((one,idx,array)=>{
            one.ShowFace(1);
            if(nIndex++ <this.info.nHandCount)
            {
                one.node.active = true;
            }
            else
            {
                one.node.active = false;
            }
        },this);
    }
    /**
     * 收起桌面上本局残留的牌：手牌区、摊牌区、展示牌、下一张牌、三花。
     * 人数不足、下一局迟迟不开时由 DrhLogicMgr 统一调用，避免上一局的牌一直摊在桌上。
     * 只动容器节点，不逐个改牌节点的 active —— 无动画刷新不会把牌节点重新激活，改了会漏牌。
     */
    public HideRoundCards()
    {
        if (!cc.isValid(this.node))
            return;
        const transHandStop = Tool.GetChild(this.node, "handstop");
        if (cc.isValid(transHandStop) && transHandStop.active)
            transHandStop.active = false;
        const arrayHide = ["展示牌", "下一张牌", "下一张牌1", "三花"];
        for (let strName of arrayHide)
        {
            let transOne = this.node.getChildByName(strName);
            if (cc.isValid(transOne) && transOne.active)
                transOne.active = false;
        }
    }
    /** 恢复手牌区显示；下一局发牌、全量恢复时调用。牌本身由 UpdateHandCard 系列按服务端数据刷新。 */
    public ShowRoundCardsHandArea()
    {
        if (!cc.isValid(this.node))
            return;
        const transHandStop = Tool.GetChild(this.node, "handstop");
        if (cc.isValid(transHandStop) && !transHandStop.active)
            transHandStop.active = true;
    }
    public GetImgCtl():cc.Sprite
    {
        return Tool.GetChild(this.node,"PlayerInfo/Head/img/img").getComponent(cc.Sprite);
    }
    //显示隐藏头像背景亮框
    public ShowHideLightBK(bShow:boolean = true)
    {
        //处理看牌的时候继续显示倒计时
        if(this.info.strServerState.indexOf("等待_结算_状态")>=0 || this.info.strServerState.indexOf("决策_看牌_状态")>=0)
        {
            bShow = true
        }


        if(bShow) //保护
        {
            this.ModifyNodeOp(255);
        }

        if (this.transLightBK == null)
            this.transLightBK = Tool.GetChild(this.node,"PlayerInfo/lightBK"); 

        if(this.transLightBK == null)
        {
            Debug.Log("->>>is null"+this.node.name);
        }

        this.transLightBK.active = bShow;

        if(bShow)
        {
            this.unschedule(this.UpdateActionTimmer);
            this.schedule(this.UpdateActionTimmer,0.1,cc.macro.REPEAT_FOREVER,0.1);

            if (this.transAnimateOut == null)
                this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut"); 
            //搓牌中的时候可以显示状态
            if(this.info.role == '看牌' && this.info.player_setting == "True" && this.info.is_shuffled != "True")
            {

            }
            else
            {
                if(this.info.strServerState.indexOf("等待_结算_状态")<0 && this.info.strServerState.indexOf("决策_看牌_状态")<0)  //结算状态也需要显示倒计时
                {
                    this.transAnimateOut.opacity = 0;
                }
                
            }


            if(this.info.strServerState.indexOf("决策_看牌_状态")>=0 && this.info.role == "看牌" && this.playerPos == PlayerPos.self)
            {
                this.unschedule(this.UpdateCmd2Timmer);
                this.schedule(this.UpdateCmd2Timmer,0.1,cc.macro.REPEAT_FOREVER,0.1);
            }
            

        }
        else
        {
            this.unschedule(this.UpdateActionTimmer);
            Tool.GetChild(this.node,"PlayerInfo/Head/txt").active = false;
            Tool.GetChild(this.node,"PlayerInfo/Head/倒计时").active = false;

            this.unschedule(this.UpdateCmd2Timmer);
            
        }

    }

    
    /**
     * 留座结束回到座位后恢复打牌倒计时。
     * 留座期间 UpdateActionTimmer 只是暂停（不递减），但留座前进度条可能已经走完被 unschedule，
     * 光靠原计时器活着不够，回座时必须主动重挂一次。
     */
    private ResumeActionTimerAfterSitOut()
    {
        if (!cc.isValid(this.node) || !this.node.activeInHierarchy)
            return;
        if (this.info.emState == PlayerState.init || this.info.emState == PlayerState.leave)
            return;
        if (Number(this.info.strCurCountDown) <= 0)
            return;
        this.unschedule(this.UpdateActionTimmer);
        this.schedule(this.UpdateActionTimmer,0.1,cc.macro.REPEAT_FOREVER,0.1);
    }

    UpdateActionTimmer()
    {
        if (this.transLightBKBar == null)
            this.transLightBKBar = Tool.GetChild(this.node,"PlayerInfo/lightBK").getComponent(cc.ProgressBar); 
        if (this.transLigtBKBlackBKBar == null)
            this.transLigtBKBlackBKBar = Tool.GetChild(this.node,"PlayerInfo/Head/倒计时").getComponent(cc.ProgressBar);
        if (this.txtActionTime == null)
            this.txtActionTime = Tool.GetChild(this.node,"PlayerInfo/Head/txt").getComponent(cc.Label);
        
        let nTotle = Number(this.info.strCountDownAll)*10;
        let nCount = Number(this.info.strCurCountDown)*10;
        let nCur = nCount;
        if(nCur>0)
        {
            this.transLigtBKBlackBKBar.node.active = true;
            this.transLigtBKBlackBKBar.node.opacity = 178;
            this.txtActionTime.node.active = true;
            this.txtActionTime.string = parseInt((nCur/10).toString()).toString();
            if (nCount == 5 && this.playerPos == PlayerPos.self)
                this.PlayAudio(0, "时间到");

            if (this.info.emState == PlayerState.init || this.info.emState == PlayerState.leave || this.info.emState == PlayerState.ready || this.info.site_countdown != "0")
            {
                // 留座期间只暂停：藏掉进度条和秒数，但不 unschedule，
                // 否则回座后没有任何地方重新挂计时器，打牌倒计时会停在原地不走。
                // ready（等人开局）也要藏：PlayerList 不刷新 proxy_countdown，
                // 上一局残留的秒数会一直挂在头像上倒数。
                this.transLightBKBar.node.active = false;
                this.transLigtBKBlackBKBar.node.active = false;
                this.txtActionTime.node.active = false;
                return;
            }

            this.TryRecoverMissingSelfActionUI(nTotle, nCur);

            this.transLightBKBar.progress = nCur/nTotle;
            this.transLigtBKBlackBKBar.progress = nCur/nTotle;

            //更新时间
            this.info.strCurCountDown = (--nCur/10).toString(); 
            //Debug.Log("更新倒计时:"+this.info.strCurCountDown);

            if(this.transLightBKBar.progress>0.6)
            {
                this.transLightBK.color = cc.color(51,255,0,255);
            }
            else if(this.transLightBKBar.progress>0.4)
            {
                this.transLightBK.color = cc.color(255,117,9,255);
            }
            else
            {
                this.transLightBK.color = cc.Color.RED;
            }
        }
        else
        {
            this.transLightBKBar.progress =0;
            this.transLigtBKBlackBKBar.progress = 0;
            this.txtActionTime.string = "0";
            this.transLightBKBar.node.active = false;
            this.transLigtBKBlackBKBar.node.active = false;
            this.txtActionTime.node.active = false;
            this.unschedule(this.UpdateActionTimmer);
        }
    }

    private TryRecoverMissingSelfActionUI(nTotle:number, nCur:number)
    {
        // 正常切牌加发牌可能持续数秒，先观察5秒再把“双缺失”判定为异常。
        if(this.bActionUiRecoveryAttempted || this.bActionUiFullStateRequested || nTotle <= 0 || nCur <= 0 || nTotle - nCur < 50)
            return;
        // 断线重连期间 KBEngine.app.reset() 会清空实体（entity_id=0、entities={}），
        // 此时 getAccount() 返回 undefined，直接取 .guuid 会每个计时器周期抛异常。
        let accountSelf = GameDataManager.getAccount();
        if(this.playerPos != PlayerPos.self || accountSelf == null || this.info.strUserID != accountSelf.guuid || this.info.is_action != "True")
            return;
        if(this.gameLogic == null || !cc.isValid(this.gameLogic.node) || this.gameLogic.IsLeavingRoom() || this.gameLogic.strGameState != "running")
            return;
        if(this.info.emState != PlayerState.running || this.info.site_countdown != "0")
            return;

        let strState = this.info.strServerState == null ? "" : this.info.strServerState;
        if(strState.indexOf("决策") < 0 || (strState.indexOf("下注") < 0 && strState.indexOf("押牌") < 0) || strState.indexOf("看牌") >= 0)
            return;

        let nCmdType = 0;
        let transCmd:cc.Node = null;
        if(this.info.role == "敲牌")
        {
            nCmdType = 5;
            transCmd = this.gameLogic.node.getChildByName("cmd5");
        }
        else if(this.info.role != null && this.info.role.length == 6)
        {
            nCmdType = 1;
            transCmd = this.gameLogic.node.getChildByName("cmd1");
        }
        else
        {
            return;
        }

        let transHand = this.GetTransHand();
        let arrayHand = this.GetArrayHandList();
        let bHandVisible = cc.isValid(transHand) && transHand.activeInHierarchy && transHand.opacity > 0 && arrayHand.some((one)=>{
            if(one == null || !cc.isValid(one.node) || !one.node.activeInHierarchy || one.node.opacity <= 0)
                return false;
            let transFace = one.node.getChildByName("BK0");
            let transBack = one.node.getChildByName("BK1");
            if(transBack == null)
                transBack = one.node.getChildByName("ZBK1");
            return (cc.isValid(transFace) && transFace.activeInHierarchy && transFace.opacity > 0)
                || (cc.isValid(transBack) && transBack.activeInHierarchy && transBack.opacity > 0);
        });
        let bCmdVisible = cc.isValid(transCmd) && transCmd.activeInHierarchy;

        // 正常流程只要手牌或操作区任一已经出现便不介入；仅修复录屏中的“双缺失”。
        if(bHandVisible || bCmdVisible)
            return;

        let bHandReady = this.info.handCardEx != null && this.info.handCardEx.length > 0 && arrayHand.length >= this.info.handCardEx.length;
        let bCmdReady = nCmdType != 1 || (this.info.bei_shu_unit != null && this.info.bei_shu_unit.split(',').length >= 3);
        if(!bHandReady || !bCmdReady)
        {
            // 沿用断线恢复已经使用的全量状态接口，每个操作回合最多请求一次。
            this.bActionUiFullStateRequested = true;
            GameDataManager.getAccount().reqGetFullMessage();
            Debug.Log("检测到本人倒计时中手牌和操作区均缺失，已请求一次全量状态");
            return;
        }

        this.bActionUiRecoveryAttempted = true;
        this.UpdateHandCard(false, false, 0);
        if(this.info.is_action == "True")
            this.ShowCmdPad(true, nCmdType, false);
        Debug.Log("检测到本人倒计时中手牌和操作区均缺失，已按现有状态无动画恢复");
    }

    UpdateCmd2Timmer()
    {
        if (this.transCheTimeBar == null)
            this.transCheTimeBar = Tool.GetChild(this.gameLogic.node,"cmd2/扯牌进度/进度").getComponent(cc.ProgressBar);
        if (this.txtCheTime == null)
            this.txtCheTime = Tool.GetChild(this.gameLogic.node,"cmd2/扯牌进度/txt").getComponent(cc.Label);
        
        let nTotle = Number(this.info.strCountDownAll);
        let nCount = Number(this.info.strCurCountDown);

        if(nCount>0)
        {
            this.txtCheTime.string = ""+ parseInt(nCount.toString()) + "s";
            this.transCheTimeBar.progress = nCount/nTotle;
        }
        else
        {
            this.txtCheTime.string = "0";
            this.transCheTimeBar.progress = 0;
        }
    }

    public UpdateDiuLeftCard(strMsg:string)
    {
        let transRoot = Tool.GetChild(this.node,"handstop/丢牌余牌");
        let arrayTemp = transRoot.getComponentsInChildren(PKCardInfoScript);
        if(this.info.handCardEx.length == 3 && this.info.strServerState.indexOf("弃牌")>=0 && this.playerPos != PlayerPos.self)
        {
            transRoot.active = true;
            //Debug.Log("count:"+ arrayTemp.Length+"    array:"+info.handCardEx.len);
            arrayTemp[0].SetCardValue(this.info.handCardEx[2].nType, this.info.handCardEx[2].nNum, 0);
            arrayTemp[1].node.active = false;
        }
        else if(this.info.handCardEx.length == 4 && this.info.strServerState.indexOf("弃牌") >= 0 && this.playerPos != PlayerPos.self)
        {
            transRoot.active = true;
            //Debug.Log("count:" + arrayTemp.Length + "    array:" + info.handCardEx.len);
            arrayTemp[0].SetCardValue(this.info.handCardEx[2].nType, this.info.handCardEx[2].nNum, 0);
            arrayTemp[1].SetCardValue(this.info.handCardEx[3].nType, this.info.handCardEx[3].nNum, 0);
        }
        else
        {
            transRoot.active = false;
        }
    }
    public ShowDaiRu(bShow:boolean = true, bAnimate:boolean = true)
    {

    }
    //更新个人分数动画
    public UpdateFenAnimate(bShow:boolean, strBei:string, bAnimate:boolean = true, bNew:boolean = true,nDelay:number = 0)
    {
        let transGold = this.node.getChildByName("goldshow");
        let transBei = Tool.GetChild(this.node,"goldshow/count");

        if (bShow)
        {
            transGold.active = true;
            Tool.GetChild(this.node,"goldshow/coin").active = true;
        }
        else
        {
            transGold.active = false;
            return;
        }

        if (strBei == "0" || strBei == "")
        {
            //投芒动画还在下注位停留时，状态消息里的 0 不能提前把临时芒数收掉。
            //但只在动画窗口内有效：动画被切后台/离座/重连打断后标记可能一直为 true，
            //此时必须放行，否则下注位会永久停在「芒N」，真实下注额永远刷不出来。
            if(this.bMangPayShowing && Date.now() < this.nMangPayShowExpire)
            {
                transGold.active = true;
                let transCoin = Tool.GetChild(this.node,"goldshow/coin");
                if(transCoin != null)
                    transCoin.active = true;
                return;
            }
            //窗口已过：动画要么已收尾、要么被打断，复位标记后继续按真实下注额刷新
            this.bMangPayShowing = false;

            //本手已经显示过筹码（芒数或下注额）时，发牌/看牌阶段后续消息会把 bei_shu 带成 0，
            //这里把原来的数字留着，否则下注位会突然空掉（结算、新一局会清掉）。
            if (this.strKeepCoin != "" && this.CanKeepBetShow())
            {
                transGold.active = true;
                let transKeepCoin = Tool.GetChild(this.node,"goldshow/coin");
                if (transKeepCoin != null)
                    transKeepCoin.active = true;
                if (transBei != null)
                    transBei.getComponent(cc.Label).string = this.strKeepCoin;
                return;
            }

            transGold.active = false;
            return;
        }

        let strOldBei = "0";

        if (transBei != null)
        {
            strOldBei = transBei.getComponent(cc.Label).string;
            transBei.getComponent(cc.Label).string = this.CheckSmallPlay(strBei);
        }

        //记下下注位当前显示的文本，供发牌后保持显示
        if (Number(strBei) > 0)
            this.strKeepCoin = this.CheckSmallPlay(strBei);

        if(bNew)
        {
             if (this.info.bei_shu_type == "-5")
                return;

            this.ThrowCoinAnimate("", bAnimate,nDelay);
        }
    }

    /** 本手下注额可以在结算前一直显示的阶段（发牌、决策、看牌都算）。 */
    private CanKeepBetShow():boolean
    {
        if(this.info == null)
            return false;
        let strState = this.info.strServerState == null ? "" : this.info.strServerState;
        if(strState.indexOf("结算") >= 0 || strState.indexOf("准备") >= 0)
            return false;
        if(this.info.emState != null && this.info.emState != PlayerState.running)
            return false;
        return true;
    }

    /** 新手牌开始时清掉下注位的显示缓存。 */
    public ResetKeepBet():void
    {
        this.strKeepCoin = "";
        this.bMangPayShowing = false;
        this.nMangPayShowExpire = 0;
    }
    public ThrowCoinAnimate(strPath:string,bAnimate:boolean = true,nDelay:number=0)
    {
        if (!bAnimate)
        {
            return;
        }

        strPath = "Prefabs/drh/coin";

        let trasnTemp = this.node.getChildByName("goldshow");
        let trasnCoinTar = Tool.GetChild(this.node,"goldshow/coin");
        let transHead = this.node.getChildByName("PlayerInfo");

        //敲/大/跟使用各自阶段的专门音效，不再叠播通用下注声
        let bPlayAudio = this.info.bei_shu_type != "-3" && this.info.bei_shu_type != "0" && this.info.bei_shu_type != "-1";

        cc.loader.loadRes(strPath,(err,obj)=>{
            if(err||obj==null||obj==undefined)
            {
                cc.error(err.message || err);
                return null;
            }
            if(this.node == null)
                return
            let add:cc.Node = cc.instantiate(obj);
            add.parent = trasnCoinTar;
            add.position = trasnCoinTar.convertToNodeSpaceAR(transHead.convertToWorldSpaceAR(cc.v2(0,0)));
            let delay = cc.delayTime(nDelay);
            let move = cc.moveTo(0.2,cc.Vec2.ZERO);
            let end = cc.callFunc(()=>{
                add.destroy();
                this.PlayBeiCountPopAnimate();
            },this);
            let action = cc.sequence(delay,move,end);
            add.runAction(action);
            if(bPlayAudio)
                this.PlayAudio(0,"下注");
        });
    
    }
    //筹码落入下注区后，下注数字快速放大再缩回
    private PlayBeiCountPopAnimate()
    {
        if(!this.CanRunRoomAnimation())
            return;

        let transBei = Tool.GetChild(this.node,"goldshow/count");
        if(transBei == null || !cc.isValid(transBei))
            return;

        transBei.stopAllActions();
        transBei.scale = 1;
        transBei.runAction(cc.sequence(
            cc.scaleTo(0.08, 1.35).easing(cc.easeBackOut()),
            cc.scaleTo(0.12, 1).easing(cc.easeSineOut())
        ));
    }
    // ===== 状态图标(PlayerInfo/animateOut)的位置动画 =====
    // Creator 默认开启 cc.macro.ENABLE_STACKABLE_ACTIONS，MoveTo 在飞行期间若被外部
    // 直接改坐标，引擎会把这段位移累加进动作起点，结束时就会比目标位置多跑一截。
    // 点“延时”时服务器会补推当前玩家消息，非动画分支在弹跳途中把坐标写回 (0,84)，
    // “分牌中”图标因此被顶到上家的牌上。故所有入口统一：先停动作，再改坐标。
    private StopAnimateOutAction():void
    {
        if(this.transAnimateOut == null || !cc.isValid(this.transAnimateOut))
            return;
        this.transAnimateOut.stopAllActions();
        this.moveActionTar = null;
    }

    //无动画定位：必须先停掉正在飞的动作，否则位移会被叠加
    private SetAnimateOutPos(vcPos:cc.Vec2):void
    {
        if(this.transAnimateOut == null || !cc.isValid(this.transAnimateOut))
            return;
        this.StopAnimateOutAction();
        this.transAnimateOut.position = vcPos;
    }

    //提示保持原始尺寸，在头像正上方小幅上移，紧贴头像显示。
    //每次新建动作实例，避免共用同一个 action 重复 runAction
    private PlayAnimateOutUp():void
    {
        if(this.transAnimateOut == null || !cc.isValid(this.transAnimateOut))
            return;
        this.StopAnimateOutAction();
        this.transAnimateOut.position = cc.Vec2.ZERO;
        this.moveAction = cc.moveTo(0.3,cc.v2(0,84)).easing(cc.easeBounceOut());
        this.moveActionTar = this.transAnimateOut.runAction(this.moveAction);
    }

    public ShowCurState(bShow:boolean = true,bAnimate:boolean = true)       
    {
        if (this.transAnimateOut == null)
            this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut");

        if(!bShow)
        {
            //搓牌中的时候可以显示状态
            if(this.info.role == '看牌' && this.info.player_setting == "True" && this.info.is_shuffled != "True")
            {

            }
            else
            {
                if(this.info.strServerState.indexOf("等待_结算_状态")>=0 || this.info.strServerState.indexOf("决策_看牌_状态")>=0)
                {
                    
                }
                else
                {
                    this.transAnimateOut.opacity = 0
                }
                
            }
            if(this.playerPos == PlayerPos.self)
            {
                //丢牌之后显示眼睛
               // arrayHand[0].transform.Find("秀牌").gameObject.SetActive(false);
              //  arrayHand[1].transform.Find("秀牌").gameObject.SetActive(false);
            }

            return;
        }

        this.transAnimateOut.active = true;
        this.transAnimateOut.opacity = 255;
        
        let strName = "";
        if (this.info.bei_shu_type == "0")
            strName = "大";
        else if (this.info.bei_shu_type == "-1")
            strName = "跟";
        else if (this.info.bei_shu_type == "-3")
        {
            strName = "敲";
        }
        else if (this.info.bei_shu_type == "-5")
            strName = "休";
        else if (this.info.bei_shu_type == "-6")
            strName = "滚";
        else if (this.info.bei_shu_type == "-7")
        {
            strName = "丢";
            if (this.playerPos == PlayerPos.self &&( this.info.turn_pai == "00" || this.info.turn_pai == "" || this.info.turn_pai == "0"))
            {
                //丢牌之后显示眼睛
                //arrayHand[0].transform.Find("秀牌").gameObject.SetActive(true);
                //arrayHand[1].transform.Find("秀牌").gameObject.SetActive(true);
            }
        }
        else if (this.info.bei_shu_type == "-999") //初始
        {
            this.transAnimateOut.opacity = 0;
            return;
        }

        if(strName == "敲")
        {
            Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = true;
        }
        else
        {
            Tool.GetChild(this.node,"PlayerInfo/Head/敲").active = false;
        }

        let strImgPath = "other/drh/"+strName;

        let img = this.transAnimateOut.getComponent(cc.Sprite);
        Tool.LoadImg(img,strImgPath);       
        

        if(bAnimate)
        {
            this.PlayAnimateOutUp();

            if(this.info.bei_shu_type == "-7")
            {
                this.PlayAudio(0, "丢");

                //丢牌动画
                let transEnd = this.gameLogic.node.getChildByName("发牌点");
                let transSrc = this.node.getChildByName("PlayerInfo");

                cc.loader.loadRes("Prefabs/丢牌对象",(err,obj)=>{
                    if(err||obj==null||obj==undefined)
                    {
                        cc.error(err.message || err);
                        return null;
                    }
                    if(this.node == null)
                        return
                    let add:cc.Node = cc.instantiate(obj);
                    add.parent = transSrc;
                    add.position = cc.Vec2.ZERO;
                    let strName = Tool.GetCardBackIndex();
                    for(let one of add.children)
                    {
                        let img = one.getChildByName("BK1").getComponent(cc.Sprite);
                        Tool.LoadImg(img,"zuotype/牌背"+strName);
                    }

                    //let move = cc.moveTo(0.3,transSrc.convertToNodeSpaceAR(transEnd.convertToWorldSpaceAR(cc.v2(0,0))));
                    //let rotate = cc.rotateBy(0.3,180);
                    // let end = cc.callFunc(()=>{
                    //     add.destroy();
                    // },this);

                    // let dismiss = 

                    // let spawn = cc.spawn(move);
                    // let action = cc.sequence(spawn,end);
                    // add.runAction(action);
                    //飞向中间：位置 0.3s 到位；旋转放慢，飞行段、淡出段各转半圈，全程正好一整圈
                    cc.tween(add)
                    .to(0.3,{position:transSrc.convertToNodeSpaceAR(transEnd.convertToWorldSpaceAR(cc.v2(0,0))),angle:180})
                    .to(0.3,{opacity:0,angle:360})
                    .call(()=>{
                        add.destroy();
                    })
                    .start();
                });

            }
            else if(this.info.bei_shu_type == "-3")
            {
                this.PlayAudio(0,"敲");
            }
            else if(this.info.bei_shu_type == "-5")
            {
                this.PlayAudio(0, "休");
            }
            else if(this.info.bei_shu_type == "0")
            {
                this.PlayAudio(0, "大");
            }
            else if(this.info.bei_shu_type == "-1")
            {
                this.PlayAudio(0, "跟");
            }
        }
        else
        {
            this.SetAnimateOutPos(cc.v2(0,84));
        }
    }
    public SetOneCardInfo(nPos:number)
    {
        //添加到手牌缓存
        if (nPos >= this.info.handCardEx.length)
        {
            this.info.handCardEx.push(new CardInfo(this.info.huoCard.nType, this.info.huoCard.nNum));  
        }
        else
        {
            this.info.handCardEx[nPos] = new CardInfo(this.info.huoCard.nType, this.info.huoCard.nNum);
        }
    }
    //刷新扯牌结果
    public UpdateChePaiHand(nType:number = 0,bAnimate:boolean = true) //nType: 0:所有   1:上2张   2:下2张
    {
        
        if (this.transHandEnd == null)
            this.transHandEnd = Tool.GetChild(this.node,"handstop/handshow");

        if (this.info.player_over_type == "弃" && this.info.strServerState.indexOf("结算")>=0)
        {
            this.transHandEnd.active  = false;
            return;
        }



        this.transHandEnd.active = true;

        if (this.transHand.opacity = 255)
            this.transHand.opacity = 0;

        let nStart = 0;
        let nLen = 0;
        if(nType == 0)
        {
            nStart = 0;
            nLen = 4;
        }
        else if(nType == 1)
        {
            nStart = 0;
            nLen = 2;
        }
        else if(nType == 2)
        {
            nStart = 2;
            nLen = 2;
        }


        let arrayAllEnd = this.transHandEnd.getComponentsInChildren(PKCardInfoScript);
        for(let i=nStart;i< nStart+nLen; i++)
        {
            let one = arrayAllEnd[i];

            //如没有这张牌则隐藏
            if(i>=this.info.nHandCount)
            {
                one.node.active = false;
                continue;
            }
            else
            {
                one.node.active = true;
            }

            one.SetCardValue(this.info.handCardEx[i].nType, this.info.handCardEx[i].nNum,0, bAnimate?1:0);
            if(bAnimate)
                one.PlayCoverAnimate();
        }

    }
    public ShowYiKanPai(bShow:boolean = true,bAnimate:boolean = true)
    {
        if (this.transAnimateOut == null)
            this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut");
        if (!bShow)
        {
            this.transAnimateOut.opacity = 0;
            return;
        }
        this.transAnimateOut.active = true;
        this.transAnimateOut.opacity = 255;
        let strImgPath = "other/drh/分";
        Tool.LoadImg(this.transAnimateOut.getComponent(cc.Sprite),strImgPath);

        if (bAnimate)
        {

            this.PlayAnimateOutUp();
            this.PlayAudio(0, "扯牌");
        }
        else
        {
            this.SetAnimateOutPos(cc.v2(0,84));
        }
    }
    public ShowKanPaiZhong(bShow:boolean = true,bAnimate:boolean = true)
    {
        if (this.transAnimateOut == null)
            this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut");
        if (!bShow)
        {
            this.transAnimateOut.opacity = 0;
            return;
        }
        this.transAnimateOut.active = true;
        this.transAnimateOut.opacity = 255;
        let strImgPath = "other/drh/分";
        Tool.LoadImg(this.transAnimateOut.getComponent(cc.Sprite),strImgPath);

        if (bAnimate)
        {

            this.PlayAnimateOutUp();
            this.PlayAudio(0, "扯牌");
        }
        else
        {
            this.SetAnimateOutPos(cc.v2(0,84));
        }


        //看牌中显示倒计时
        this.ShowHideLightBK(true)
    }


    public ShowCuoPaiZhong(bShow:boolean = true,bAnimate:boolean = true)
    {
        if (this.transAnimateOut == null)
            this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut");
        if (!bShow)
        {

            if(this.info.strServerState.indexOf("等待_结算_状态")>=0 || this.info.strServerState.indexOf("决策_看牌_状态")>=0)
            {
                
            }
            else
            {
                this.transAnimateOut.opacity = 0;
            }
            
            return;
        }
        this.transAnimateOut.active = true;
        this.transAnimateOut.opacity = 255;
        let strImgPath = "other/drh/搓牌中";
        Tool.LoadImg(this.transAnimateOut.getComponent(cc.Sprite),strImgPath);

        if (bAnimate)
        {
            this.PlayAnimateOutUp();
            this.PlayAudio(0, "扯牌");
        }
        else
        {
            this.SetAnimateOutPos(cc.v2(0,84));
        }
    }

    //更新手牌
    public UpdateHandCard(bAnimateMove:boolean = true, bAnimateCover:boolean = true, nShowFace:number = 0)
    {
        this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
        //this.arrayHand = this.transHand.getComponentsInChildren(PKCardInfoScript);
        this.GetArrayHandList();
        //this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");


        if (this.vcStopPos == cc.Vec2.ZERO)
        {
            this.vcStopPos = this.transHand.position;
        }
        else
        {
            this.transHand.position = this.vcStopPos;
        }
        if (bAnimateMove)
        {
            return;              
        }
        else
        {
            if (!bAnimateCover)
                this.UpdateHandNoAnimate(nShowFace);
            else
                this.UpdateHandAnimate(nShowFace);
        }

        if(this.playerPos == PlayerPos.self && this.info.is_shuffled == "True")
        {
            Tool.GetChild(this.gameLogic.node,"搓牌窗口").active = false;
        }
    }
    public UpdateHandAnimate(nShowFace:number = 0)
    {
        this.ResetHandCard();

        for (let i = 0; i < this.info.handCardEx.length; i++)
        {
            let card = this.info.handCardEx[i];
            let one = this.arrayHand[i];
            one.SetCardValue(card.nType, card.nNum, this.playerPos == PlayerPos.self ? 0 : 1, 1);
        }


        
        let arrayTemp = new Array<cc.ActionInstant>();
        arrayTemp.push(cc.delayTime(0.5));

        for (let i = 0; i < this.info.handCardEx.length; i++)
        {
            if(this.info.handCardEx[i].nNum != 0)
            {
                arrayTemp.push(cc.callFunc(()=>{
                    this.arrayHand[i].PlayCoverAnimate();
                }));                
            }
            arrayTemp.push(cc.delayTime(0.1));            
        }
        arrayTemp.push(cc.callFunc(()=>{
            //如果当前状态为决策
            if(this.info.strServerState.indexOf("决策")>=0 && this.info.strServerState.indexOf("下注")>=0)
            {
                this.ShowCmdPad(true, 1);
            }
        }));        

        let seq = cc.sequence(arrayTemp);
        this.node.runAction(seq);

        if(this.info.role != "看牌")
        this.transHand.opacity = 255;
    }
    //无动画刷牌用于全量
    public UpdateHandNoAnimate(nShowFace:number = 0)
    {
        //Debug.Error('进入刷新');
        // if(this.arrayHand == null)
        //     this.arrayHand = this.transHand.getComponentsInChildren(PKCardInfoScript);
        this.GetArrayHandList();
        let nHandIndex = 0; //手牌指针索引

        for (let i = 0; i < this.info.handCardEx.length; i++)
        {
            let card = this.info.handCardEx[i];
            let one = this.arrayHand[i];

            let nShowCover = 0;
            if (i == 3 /*&& this.info.is_qiang_over == "True"*/ && this.info.is_shuffled != "True" && this.info.player_setting == "True")
                nShowCover = 1;

            if(this.info.handCardEx.length == 2 && this.info.is_show_tou_pai != "True" && i<2 && this.playerPos == PlayerPos.self) //前2张牌只有庄家和下家能看牌
            {
                nShowCover = 1;
            }

            one.SetCardValue(card.nType, card.nNum, this.playerPos == PlayerPos.self ? 0 : 1, nShowCover);
        }


        if (this.info.handCardEx.length == 0 && nShowFace == 0)
        {
            this.transHand.opacity = 0;
            return;
        }

        //其他人没有手牌需要设置为背面
        if(this.info.handCardEx.length == 0 && this.info.nHandCount >0)
        {
            for (let i = 0; i < this.info.nHandCount; i++)
            {
                let one = this.arrayHand[nHandIndex];
                one.SetCardValue(0, 0, 0, 1);

                //3-4张牌不可能看不到如果出现则隐藏
                if(i>=2)
                {
                    one.node.active = false;
                }
            }
        }


        //剩余的牌显示背面
        nHandIndex = this.info.nHandCount;
        for (; nHandIndex < 4; nHandIndex++)
        {
            let one = this.arrayHand[nHandIndex];
            if (one != null)
            {
                one.SetCardValue(0, 0, 0, 1);//显示背面
                one.node.active = false;
            }
        }
        if(this.info.role != "看牌")
            this.transHand.opacity = 255;
    }
    //显示最后一张牌
    public UpdateLastCard(bAnimate:boolean = true)
    {
        let card = this.arrayHand[4];
        if (card != null)
        {
            card.SetCardValue(this.info.huoCard.nType, this.info.huoCard.nNum, this.playerPos == PlayerPos.self ? 0 : 1, 0);

            if (bAnimate)
                card.PlayCoverAnimate();

        }
        this.ShowCmdPad(true, 1);
    }
    public Fly2MainAnimate()
    {
        let transTar = Tool.GetChild(this.gameLogic.node,"RoomFrame/底分标记");
        let trasnSrc = Tool.GetChild(this.node,"goldshow/coin");
        transTar.active = false;
        trasnSrc.active = false;

        cc.loader.loadRes("Prefabs/drh/coin",(err,obj)=>{
            if(err||obj==null||obj==undefined)
            {
                cc.error(err.message || err);
                return null;
            }
            if(this.node == null)
                return
            let add:cc.Node = cc.instantiate(obj);
            add.parent = this.node;
            add.position = this.node.convertToNodeSpaceAR(trasnSrc.convertToWorldSpaceAR(cc.v2(0,0)));
            let move = cc.moveTo(0.3,this.node.convertToNodeSpaceAR(transTar.convertToWorldSpaceAR(cc.v2(0,0))));
            let end = cc.callFunc(()=>{
                add.destroy();
                transTar.active = true;
            },this);
            let action = cc.sequence(move,end);
            add.runAction(action);
        });
    }
    public GetCardEndWinType(nType:number):number //nType 0:第一组  1：第二组
    {
        let strWin = this.info.is_poker_win.substr(nType, 1);
        return strWin == "大" ? 1 : 2;
    }
    public UpdateUserBaseInfo()
    {
        if (this.transName == null)
            this.transName = Tool.GetChild(this.node,"PlayerInfo/name");
        if (this.transScore == null)
            this.transScore = Tool.GetChild(this.node,"PlayerInfo/score");

        this.transName.getComponent(cc.Label).string = this.info.strUserName;
        this.transScore.getComponent(cc.Label).string =  this.CheckSmallPlay(this.info.nGoldNum.toString());
    }
    public UpdateMangpiXiumang()
    {
        // ExShow/芒池 是牌桌公共的分类行，不能由每个座位的玩家消息轮流覆盖。
        if(this.gameLogic == null || !this.gameLogic.IsSharedMangDisplaySource(this))
            return;
        let strSet:string = GameDataManager.getAccount().roomSetting;
        let transMang = Tool.GetChild(this.gameLogic.node,"ExShow/芒池");
        if (transMang == null)
            return;

        //新协议是单状态显示：0 圈芒，1 休芒，2 揍芒。不要按三个 count 猜测状态。
        if(this.info.mang_show_state != "")
        {
            let nState = Number(this.info.mang_show_state);
            if(isNaN(nState) || nState < 0 || nState > 2)
                nState = 0;

            let strRes = "V7/游戏内/圈芒_100x60";
            let strCount = "1";
            // 最新协议三种分类统一显示当前真实芒果池，不再分别读取旧的 amount/total 字段。
            let strAmount = this.info.mang_show_pool_amount;
            if(nState == 1)
            {
                strRes = "V7/游戏内/休芒_100x60";
                strCount = this.GetMangShowNumber(this.info.mang_show_xiu_count).toString();
            }
            else if(nState == 2)
            {
                strRes = "V7/游戏内/揍芒_100x60";
                strCount = this.GetMangShowNumber(this.info.mang_show_zou_count).toString();
            }

            let transName = Tool.GetChild(transMang,"名称");
            let transJi = Tool.GetChild(transMang,"几芒");
            let transNum = Tool.GetChild(transMang,"num");
            this.SetMangNameRes(transName, strRes);
            if(transJi != null && transJi.getComponent(cc.Label) != null)
                transJi.getComponent(cc.Label).string = "x" + strCount;
            if(transNum != null && transNum.getComponent(cc.Label) != null)
                transNum.getComponent(cc.Label).string = this.CheckSmallPlay(this.GetMangShowNumber(strAmount).toString());

            //状态决定当前唯一的芒果分类行；即使 count/amount 缺失，也显示 x0/0，不留空白。
            transMang.active = true;
            this.UpdateMangPiShow();
            return;
        }

        //房间规则里同时关掉休芒和芒皮：整行不显示
        if (strSet.indexOf("没有休芒")>=0 && strSet.indexOf("没有芒皮")>=0)
        {
            transMang.active = false;
            return;
        }

        let transName = Tool.GetChild(transMang,"名称");
        let transJi = Tool.GetChild(transMang,"几芒");
        let transNum = Tool.GetChild(transMang,"num");

        //老服务端：保持原「芒果」合并口径（芒皮 + 休芒）
        //这里读的 mang_pi_times / xiu_mang_times 是个人累计值，换数据源会显示别人的数字，
        //所以老口径仍只认本人座位；新协议字段是房间级公共值，观战/观众照常刷新。
        if(!this.IsSelfSeat())
            return;
        this.SetMangNameRes(transName, "V7/游戏内/芒果_100x60");

        let nMangPi = Number(this.info.mang_pi_times);
        let nXiuMang = Number(this.info.xiu_mang_times);
        if (nMangPi == -1)
            nMangPi = 0;
        if (nXiuMang == -1)
            nXiuMang = 0;
        if (transNum != null)
            transNum.getComponent(cc.Label).string = this.CheckSmallPlay((nMangPi + nXiuMang).toString());

        if (transJi != null)
        {
            let nCount = Number(this.info.xiu_mang_count);
            transJi.getComponent(cc.Label).string = (isNaN(nCount) || nCount <= 0) ? "" : ("x" + nCount);
        }

        transMang.active = (nMangPi + nXiuMang) > 0;
    }
    private GetMangShowNumber(strValue:string):number
    {
        let nValue = Number(strValue);
        if(isNaN(nValue) || nValue < 0)
            return 0;
        return nValue;
    }
    /** 解析当前玩家消息的单状态芒果字段；缺字段时清空新协议并回退旧口径。 */
    private ParseMangShowFields(data:any):boolean
    {
        let bHasMangShowState = data != null && data.hasOwnProperty("mang_show_state");
        if(!bHasMangShowState)
        {
            this.info.mang_show_state = "";
            this.info.mang_show_pool_amount = "";
            this.info.mang_show_xiu_count = "";
            this.info.mang_show_xiu_amount = "";
            this.info.mang_show_quan_count = "";
            this.info.mang_show_zou_count = "";
            this.info.mang_show_zou_amount = "";
            this.info.mang_pi_hand_amount = "";
            return false;
        }
        this.info.mang_show_state = data["mang_show_state"] == null ? "0" : data["mang_show_state"].toString();
        this.info.mang_show_pool_amount = data.hasOwnProperty("mang_show_pool_amount") && data["mang_show_pool_amount"] != null ? data["mang_show_pool_amount"].toString() : "0";
        this.info.mang_show_xiu_count = data.hasOwnProperty("mang_show_xiu_count") && data["mang_show_xiu_count"] != null ? data["mang_show_xiu_count"].toString() : "0";
        this.info.mang_show_xiu_amount = data.hasOwnProperty("mang_show_xiu_amount") && data["mang_show_xiu_amount"] != null ? data["mang_show_xiu_amount"].toString() : "0";
        this.info.mang_show_quan_count = data.hasOwnProperty("mang_show_quan_count") && data["mang_show_quan_count"] != null ? data["mang_show_quan_count"].toString() : "0";
        this.info.mang_show_zou_count = data.hasOwnProperty("mang_show_zou_count") && data["mang_show_zou_count"] != null ? data["mang_show_zou_count"].toString() : "0";
        this.info.mang_show_zou_amount = data.hasOwnProperty("mang_show_zou_amount") && data["mang_show_zou_amount"] != null ? data["mang_show_zou_amount"].toString() : "0";
        // 皮池行只显示每手值；缺失按 0，不能回退到实际累计池 mang_pi_times。
        this.info.mang_pi_hand_amount = data.hasOwnProperty("mang_pi_hand_amount") && data["mang_pi_hand_amount"] != null ? data["mang_pi_hand_amount"].toString() : "0";
        return true;
    }
    /** 新协议下皮池独立显示，始终保留该行，不参与分类行显隐。 */
    private UpdateMangPiShow()
    {
        let transFen = Tool.GetChild(this.gameLogic.node,"RoomFrame/底分");
        if(transFen == null)
            return;
        let transNum = transFen.getChildByName("num");
        if(transNum != null && transNum.getComponent(cc.Label) != null)
        {
            // 皮池行只显示「每手皮池」mang_pi_hand_amount（底注 di_times × 在座人数），不吃累计池 mang_pi_times。
            let strPi = this.info.mang_pi_hand_amount == null ? "" : this.info.mang_pi_hand_amount.toString().trim();
            transNum.getComponent(cc.Label).string = this.CheckSmallPlay(this.GetMangShowNumber(strPi).toString());
        }
        transFen.active = true;
    }
    /** 切换芒果行左侧名称美术字；同一资源不重复加载 */
    private SetMangNameRes(transName:cc.Node, strRes:string)
    {
        if (transName == null || this.strMangNameRes == strRes)
            return;
        let spr = transName.getComponent(cc.Sprite);
        if (spr == null)
            return;
        this.strMangNameRes = strRes;
        let directFrame = this.GetMangNameFrame(strRes);
        if(directFrame != null)
        {
            spr.spriteFrame = directFrame;
            return;
        }
        cc.loader.loadRes(strRes, cc.SpriteFrame, (err, frame:cc.SpriteFrame)=>{
            if (err == null && frame != null && cc.isValid(transName) && this.strMangNameRes == strRes)
                spr.spriteFrame = frame;
        });
    }
    private GetMangNameFrame(strRes:string):cc.SpriteFrame
    {
        if(strRes.indexOf("圈芒_") >= 0)
            return this.mangCircleFrame;
        if(strRes.indexOf("休芒_") >= 0)
            return this.mangXiuFrame;
        if(strRes.indexOf("揍芒_") >= 0)
            return this.mangZouFrame;
        return null;
    }
    //搓牌窗口的牌面：搓开前用没点图，揭开后切回有点图
    private GetCuoCardResPath(nPos:number, bRealFace:boolean):string
    {
        if(this.info == null || !Array.isArray(this.info.handCardEx) || nPos < 0 || nPos >= this.info.handCardEx.length)
            return "";
        let card = this.info.handCardEx[nPos];
        if(card == null)
            return "";
        return (bRealFace ? "pk2/" : "pk2np/") + card.nType + "_" + card.nNum + "d";
    }

    private PrepareCuoCardFace(nPos:number, onReady:Function)
    {
        let transCard = Tool.GetChild(this.gameLogic.node,"搓牌窗口/牌");
        let img = transCard == null ? null : transCard.getComponent(cc.Sprite);
        let strNoPoint = this.GetCuoCardResPath(nPos, false);
        let strReal = this.GetCuoCardResPath(nPos, true);
        if(strNoPoint == "" || img == null)
        {
            onReady();
            return;
        }
        //提前缓存有点牌面，拖过一半时立即切换，不再等松手
        if(strReal != "")
            cc.loader.loadRes(strReal,cc.SpriteFrame,()=>{});
        cc.loader.loadRes(strNoPoint,cc.SpriteFrame,(err,obj)=>{
            if(err == null && obj != null && cc.isValid(img.node))
                img.spriteFrame = obj;
            onReady();
        });
    }

    public ShowCuoRealFace()
    {
        let strReal = this.GetCuoCardResPath(3, true);
        if(strReal == "")
            return;
        let transCard = Tool.GetChild(this.gameLogic.node,"搓牌窗口/牌");
        let img = transCard == null ? null : transCard.getComponent(cc.Sprite);
        if(img == null)
            return;
        Tool.LoadImg(img,strReal);
    }

    //延迟显示搓牌
    public DelayShowCuo(nTime:number)
    {


        let strUserID = GameDataManager.getAccount().guuid;
        if (this.playerPos != PlayerPos.self || this.info.strUserID != strUserID)
            return;

        //Debug.Error("进入延迟现实搓牌:"+nTime);

        this.scheduleOnce(()=>{

            if(this.info.handCardEx.length<4 || this.info.handCardEx[3] == undefined)
            {
                //GameDataManager.getAccount().reqGetFullMessage();
                return;
            }

            //Debug.Error("开始加载图片");
            this.PrepareCuoCardFace(3,()=>{
                //Debug.Error("加载完成");
                Tool.GetChild(this.gameLogic.node,"搓牌窗口/遮罩").position = cc.Vec2.ZERO;
                Tool.GetChild(this.gameLogic.node,"搓牌窗口/遮罩").active = true;
                Tool.GetChild(this.gameLogic.node,"搓牌窗口").active = true;
                Tool.GetChild(this.gameLogic.node,"搓牌窗口/牌/手1").active = true;
                Tool.GetChild(this.gameLogic.node,"搓牌窗口/牌/手2").active = true;
            });



        },nTime);
        
    }
    public UpdatePlayerTotleFen()
    {
        let transAddTotle = Tool.GetChild(this.node,"PlayerInfo/bei");
        
        if (transAddTotle != null)
        {
            transAddTotle.active =true;
            transAddTotle.getComponent(cc.Label).string = this.info.beicount;
        }
    }
    //第一二张牌延迟发出
    public DelayThrowFirstCard(arrayGet:Array<number>,bQiePai:boolean)
    {
        this.scheduleOnce(()=>{
            if(!this.CanRunRoomAnimation())
                return;
            if(bQiePai)
            {
                let strName = Tool.GetCardBackIndex();
                if(strName == "0")
                {
                    this.gameLogic.playingView.displayQP1.node.active = true;
                    this.gameLogic.playingView.displayQP2.node.active = false;
                    this.gameLogic.playingView.displayQP3.node.active = false;
                    this.gameLogic.playingView.displayQP1.playAnimation("pai3",1);
                }
                else if(strName == "1")
                {
                    this.gameLogic.playingView.displayQP1.node.active = false;
                    this.gameLogic.playingView.displayQP2.node.active = true;
                    this.gameLogic.playingView.displayQP3.node.active = false;
                    this.gameLogic.playingView.displayQP2.playAnimation("pai1",1);
                }
                else if(strName == "2")
                {
                    this.gameLogic.playingView.displayQP1.node.active = false;
                    this.gameLogic.playingView.displayQP2.node.active = false;
                    this.gameLogic.playingView.displayQP3.node.active = true;
                    this.gameLogic.playingView.displayQP3.playAnimation("pai2",1);
                }

                this.gameLogic.PlayAudio("切牌");
                this.scheduleOnce(()=>{
                    if(!this.CanRunRoomAnimation())
                        return;
                    this.gameLogic.ThrowCard2Player(this, arrayGet);
                },2.5);

                return;
            }     
    
            
    
            this.gameLogic.ThrowCard2Player(this, arrayGet);
        },1.05);

    }
    public AnimateMoveOneCard(nPos:number)
    {
        if(!this.CanRunRoomAnimation() || nPos < 0 || this.info == null || !Array.isArray(this.info.handCardEx) || nPos >= this.info.handCardEx.length)
            return;

        const arrayHand = this.GetArrayHandList();
        if(nPos >= arrayHand.length)
            return;
        const card = arrayHand[nPos];
        if(card == null || !cc.isValid(card.node))
            return;

        card.SetCardValue(this.info.handCardEx[nPos].nType, this.info.handCardEx[nPos].nNum, this.playerPos == PlayerPos.self ? 0 : 1, 1);

        //找到初始位置
        let transStartPos = this.gameLogic.node.getChildByName("发牌点");
        if(!cc.isValid(transStartPos))
            return;
        let vcSrc = transStartPos.convertToWorldSpaceAR(cc.v2(0,0));

        this.PlayAudio(0, "发牌");

        for(let i=nPos+1;i<this.arrayHand.length;i++)
        {
            this.arrayHand[i].node.active = false;
            this.arrayHand[i].ShowHideBK(false);
        }

        let bPlayCover = (nPos <= 1 && this.playerPos != PlayerPos.self) ? false : true;

        if (/*this.info.is_qiang_over == "True" && */nPos == 3 && this.info.role != "敲牌" && this.info.player_setting == "True") //最后一张牌如果是敲牌则不自动翻牌
        {            
            bPlayCover = false;
            if(this.playerPos == PlayerPos.self  && this.info.strUserID == GameDataManager.getAccount().guuid)
            {
                //设置最后一张牌到搓牌界面
                this.PrepareCuoCardFace(nPos,()=>{
                    if(!this.CanRunRoomAnimation())
                        return;
                    const transMask = Tool.GetChild(this.gameLogic.node,"搓牌窗口/遮罩");
                    const transWindow = Tool.GetChild(this.gameLogic.node,"搓牌窗口");
                    const transHand1 = Tool.GetChild(this.gameLogic.node,"搓牌窗口/牌/手1");
                    const transHand2 = Tool.GetChild(this.gameLogic.node,"搓牌窗口/牌/手2");
                    if(!cc.isValid(transMask) || !cc.isValid(transWindow) || !cc.isValid(transHand1) || !cc.isValid(transHand2))
                        return;
                    transMask.position = cc.Vec2.ZERO;
                    transMask.active = true;
                    transWindow.active = true;
                    transHand1.active = true;
                    transHand2.active = true;
                });
            }
            
            //显示搓牌中
            this.ShowCuoPaiZhong(true,true);
            //没有敲的时候如果开了开关，也需要搓牌
            // if(this.info.is_qiang_over != "True" && this.playerPos == PlayerPos.self) 
            // {
            //     this.DelayShowCuo(1);
            // }
        }
        else    
        {
            if (this.transAnimateOut == null)
                this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut");
            if(this.info.strServerState.indexOf("决策_看牌_状态")<0)
                this.transAnimateOut.opacity = 0;
        }

        if (this.info.handCardEx[nPos].nType == 0 && this.info.handCardEx[nPos].nNum == 0)
            bPlayCover = false;

        if(nPos == 3 && this.playerPos == PlayerPos.self)
        {
            //Debug.Error("最后张牌开放"+bPlayCover);
        }

        //第一二张牌需要单独处理，只有庄家的下家能看到
        if(nPos<2 && this.playerPos == PlayerPos.self)
        {
            if(this.info.is_show_tou_pai == "True")
            {
                bPlayCover = true;
            }
            else
            {
                bPlayCover = false;
            }
        }

        card.AnimateMove(vcSrc,this.DelayShowCmd2,bPlayCover,nPos,this);


        //隐藏type
        if (this.transAnimateOut == null)
            this.transAnimateOut = Tool.GetChild(this.node,"PlayerInfo/animateOut");
        
    }
    public DelayShowCmd(nCmdType:number)
    {
        this.scheduleOnce(()=>{

            this.ShowCmdPad(true,nCmdType);

            // if(nCmdType === 2)
            // {
            //     //更新手牌控件
            //     let strUserID = GameDataManager.getAccount().guuid;
            //     if (this.playerPos == PlayerPos.self &&  this.info.strUserID == strUserID)
            //         this.transHand.opacity = 0;
            // }
        },0.6);

    }
    public DelayShowCmd2(nPos:number,src:DrhPlayerLogic = null)
    {
        if(src == null || !src.CanRunRoomAnimation())
            return;
        if (src.info.is_action == "True" && src.info.strServerState.indexOf("看牌") < 0)
        {
            if (src.info.role == "敲牌")
                src.ShowCmdPad(true, 5);
            else
            {
                if(nPos != 1)
                    src.ShowCmdPad(true, 1);
            }
        }
    }
    public reqRaise(strBei:string)
    {
       
        if (this.playerPos != PlayerPos.self)
            return;

        GameDataManager.getAccount().reqRaise(strBei.indexOf("-")>=0?strBei:this.CheckReturn2Big(strBei), this.nCaptureID.toString());
    }
 
    public reqPass()
    {
        if (this.playerPos != PlayerPos.self)
            return;
        GameDataManager.getAccount().reqPass(this.nCaptureID.toString());
    }
    
    public reqSetBeginScore(strScroe:string)
    {
        if (this.playerPos != PlayerPos.self)
            return;
        GameDataManager.getAccount().reqGameCommand("{\"header\":\"玩家_带分_事件\",\"score\":\"" + strScroe + "\"}", "玩家_带分_事件");
    }

    public reqShow(arrayCard:Array<CardInfo>)
    {
        if (this.playerPos != PlayerPos.self)
            return;
        let strMsg = "{\"showlist\": [";
        for(let i=0;i<arrayCard.length;i++)
        {
            if (i > 0)
                strMsg += ",";
            let one = arrayCard[i];
            strMsg += "["+ one.nType+","+one.nNum+"]";
        }
        strMsg += "]}";

        

        GameDataManager.getAccount().reqShow(strMsg, "");
    }

    //检测小皮玩法还原服务器数据
    public CheckReturn2Big(strNum:string)
    {
        let strSet:string = GameDataManager.getAccount().roomSetting;
        if (strSet.indexOf("0.1/0.3") >= 0 || strSet.indexOf("0.2/0.5") >= 0)
        {
            let nOut = Number(Number(strNum) * 10);
            return nOut.toString();
        }
        else
        {
            return strNum;
        }
    }
    public PlayCoverOneCard(nPos:number)
    {
        let card =  this.arrayHand[nPos];
        card.SetCardValue(this.info.handCardEx[3].nType, this.info.handCardEx[3].nNum, 0, 1);
        card.PlayCoverAnimate((this.playerPos == PlayerPos.self&&card.node.parent.name!="handcardlist2")?1:0.8);
    }

    public OnChartMsg(strMsg:string)
    {
        let strRealTalk:string = strMsg;
        //检测是否有常用语
        if (strMsg.indexOf("@YY") >= 0) //发现常用语
        {


        }
        else if (strMsg.indexOf("@BQ") >= 0) //发送表情
        {
            Debug.Log("收到表情:"+strMsg);
            // Tool.GetChild(this.node,"TalkPad").active = true;
            // Tool.GetChild(this.node,"TalkPad/BQ").active = true;
            // Tool.GetChild(this.node,"TalkPad/KJ").active = false;
            
            // let strTemp = "表情" + strMsg.substring(3);
            // let animate = Tool.GetChild(this.node,"TalkPad/BQ").getComponent(cc.Animation);
            // animate.play(strTemp);

            //删除之前的表情
            let old = this.node.getChildByName("表情");
            if(old != undefined)
            {
                old.destroy();
            }

            let strTemp = "表情2/" + strMsg.substring(3);
            Debug.Log(strTemp);
            cc.loader.loadRes(strTemp,(err,obj)=>{
                if(err)
                {
                    cc.error(err.message || err);
                    return null;
                }
                if(this.node == null)
                    return
                let node = cc.instantiate(obj);
                node.name = "表情";
                node.parent = this.node;

                //按动画自身时长播放完整一轮（新表情动画时长 1.5s~3.7s 不等）
                let animate = node.getComponent(cc.Animation);
                let fDelay = 2;
                if (animate != null && animate.defaultClip != null && animate.defaultClip.duration > 0)
                {
                    fDelay = animate.defaultClip.duration;
                }

                this.scheduleOnce(()=>{
                    node.destroy()
                },fDelay)
                // let animate = node.getComponent(dragonBones.ArmatureDisplay);
                // animate.addEventListener(dragonBones.EventObject.COMPLETE,()=>{
                //     node.destroy();
                // },this);
                // animate.playAnimation("newAnimation",1);
                // //播放表情声音
                // let nEff =  Tool.GetConfigNumber("AudioEff",100);
                // if (nEff > 0)
                // {
                //     if(this.node == undefined || this.node == node)
                //         return
  
                //     let audio = this.node.addComponent(cc.AudioSource);       
                //     audio.playOnLoad = false;             
                        
                    
                //     let strAuPath = "表情声音/"+strMsg.substring(3);
                //     audio.volume = nEff / 100;
        
                //     cc.loader.loadRes(strAuPath,cc.AudioClip,(err,obj:cc.AudioClip)=>{
                //         if(err||obj==null||obj==undefined)
                //         {
                //             Debug.Error(err.message+err);
                //             return null;
                //         }
                //         if(audio!=null)
                //         {
                //             audio.clip = obj;
                //             audio.play();
                //         }
        
                //     });



            });
        }
        else if (strMsg.indexOf("@@语音@@") >= 0) //语音
        {
            //如果禁用语音则跳过
            let nEffGCloud = Tool.GetConfigNumber("AudioGCloud",1);
            if(nEffGCloud<=0)
            {
                KBEngine.Event.fire("OnPlayNextAudio", "");
                return;
            }

            //校验当前用户是否背屏蔽语音
            if(this.gameLogic.CheckNoAudio(this.info.strUserID))
            {
                KBEngine.Event.fire("OnPlayNextAudio", "");
                return;
            }


            let strPlayPath = strMsg.substr(6);

            
            MobileManager.getInstance().DownLoadRecord(strPlayPath);
            
            Tool.GetChild(this.node,"TalkPad").active = true;
            Tool.GetChild(this.node,"TalkPad/BQ").active = false;
            Tool.GetChild(this.node,"TalkPad/KJ").active = true; 
        }
        else if (strMsg.indexOf("@@道具@@") >= 0) //使用道具
        {
           this.UseDaoju(strMsg.substr(6));
           return;
        }
        else 
        {

        }
        this.unschedule(this.callbackStopTalk);
        this.scheduleOnce(this.callbackStopTalk,strMsg.indexOf("@@语音@@")<0?2:10);

    }

    public UseDaoju(strInfo:string)
    {
        let nPos = strInfo.indexOf("@");
        let strTool = strInfo.substr(0,nPos);
        let  strTarID = strInfo.substr(nPos + 1);

        let desV = this.gameLogic.GetPlayerHeadPosG(strTarID);
        let srcV = this.gameLogic.GetPlayerHeadPosG(this.info.strUserID);

        DaojuManager.getInstance().UserDaoju(strTool,srcV,desV);
    }


    public callbackStopTalk()
    {
        this.node.getChildByName("TalkPad").active = false;
    }
    
    //强制看这人的牌
    public FourceLook()
    {
        let strUserID = GameDataManager.getAccount().guuid;
        if ((this.playerPos == PlayerPos.self && strUserID == this.info.strUserID) || this.info.strUserID == "init" || this.info.handSave.length <= 0 || (this.info.player_over_type == "正"&&this.info.game_over_type == "正") || Tool.GetChild(this.node,'PlayerInfo/扩展状态').active || this.info.site_countdown != "0")
            return;
        this.node.getChildByName("展示牌").active = true;

        this.arrayShow[0].SetCardValue(this.info.handSave[0].nType, this.info.handSave[0].nNum, 1, 1);
        this.arrayShow[1].SetCardValue(this.info.handSave[1].nType, this.info.handSave[1].nNum, 1, 1);
        this.arrayShow[0].node.active = true;
        this.arrayShow[1].node.active = true;
        this.arrayShow[0].PlayCoverAnimate(); 
        this.arrayShow[1].PlayCoverAnimate();

        this.arrayHand[0].node.active = false;
        this.arrayHand[1].node.active = false;
    }

    //开下一张牌
    public LookNextCard():boolean
    {
        if (this.info.strUserID == "init" || this.info.handSave.length <= 0 || this.playerPos != PlayerPos.self || Tool.GetChild(this.node,"PlayerInfo/扩展状态").active || this.info.site_countdown!="0")
            return false;
        //let nPos = this.info.handCardEx.length;

        let arrayTemp = this.node.getChildByName("下一张牌").getComponentsInChildren(PKCardInfoScript);
        // if (nPos >= 4)
        //     return false;


        // if(nPos == 2)
        // {
        //     this.node.getChildByName("下一张牌").active = true;
        //     arrayTemp[0].node.active = true;
        //     arrayTemp[1].node.active = true;
        //     arrayTemp[0].SetCardValue(this.info.handSave[nPos].nType, this.info.handSave[nPos].nNum, 1, 1);
        //     arrayTemp[0].PlayCoverAnimate();
        //     arrayTemp[1].SetCardValue(this.info.handSave[nPos+1].nType, this.info.handSave[nPos+1].nNum, 1, 1);
        //     arrayTemp[1].PlayCoverAnimate();
        // }
        // else if(nPos == 3)
        // {
        //     this.node.getChildByName("下一张牌").active = true;
        //     arrayTemp[0].node.active = true;
        //     arrayTemp[0].SetCardValue(this.info.handSave[nPos].nType, this.info.handSave[nPos].nNum, 1, 1);
        //     arrayTemp[0].PlayCoverAnimate();
        //     arrayTemp[1].node.active = false;
        // }

        //直接显示下2张牌
        this.node.getChildByName("下一张牌").active = true;
        if(this.info.no_used_pai.length == 0)
        {
            arrayTemp[0].node.active = false;
            arrayTemp[1].node.active = false;
        }
        else if(this.info.no_used_pai.length == 1)
        {
            arrayTemp[0].node.active = true;
            arrayTemp[0].SetCardValue(this.info.no_used_pai[0][0], this.info.no_used_pai[0][1], 1, 1);
            arrayTemp[0].PlayCoverAnimate();
            arrayTemp[1].node.active = false;
        }
        else if(this.info.no_used_pai.length == 2)
        {
            arrayTemp[0].node.active = true;
            arrayTemp[0].SetCardValue(this.info.no_used_pai[0][0], this.info.no_used_pai[0][1], 1, 1);
            arrayTemp[0].PlayCoverAnimate();
            arrayTemp[1].node.active = true; 
            arrayTemp[1].SetCardValue(this.info.no_used_pai[1][0], this.info.no_used_pai[1][1], 1, 1);
            arrayTemp[1].PlayCoverAnimate();
        }



        this.scheduleOnce(()=>{
            this.node.getChildByName("下一张牌").active = false;
        },2);
        return true;
    }



    public TestMove(nPos:number)
    {
        this.GetTransHand();//Tool.GetChild(this.node,"handstop/handcardlist");
        this.transHand.opacity = 55;


        // if(this.arrayHand == null)
        //     this.arrayHand = this.transHand.getComponentsInChildren(PKCardInfoScript);
        this.GetArrayHandList();

        let card = this.arrayHand[nPos];

        card.ShowFace(1);
        card.PlayCoverAnimate();
    }

    public ModifyNodeOp(op:number)
    {
        //修改透明度

        //如果是丢牌则修改颜色
        if(op == 170)
        {
            this.node.getChildByName("handstop").opacity = 255;
            let arrayAll = Tool.GetChild(this.node,"handstop/丢牌余牌").getComponentsInChildren(PKCardInfoScript);
            for(let one of arrayAll)
            {
                one.node.getChildByName("BK0").color = cc.color(111,111,111,255);
            }
        }
        else
        {
            let arrayAll = Tool.GetChild(this.node,"handstop/丢牌余牌").getComponentsInChildren(PKCardInfoScript);
            for(let one of arrayAll)
            {
                one.node.getChildByName("BK0").color = cc.color(255,255,125511,255);
            }
            this.node.getChildByName("handstop").opacity = op;
        }

        
        let arrayAll =  Tool.GetChild(this.node,"PlayerInfo").children;
        for(let one of arrayAll)
        {
            if(one.name == "animateOut")
            {
                continue;
            }
            one.opacity = op;
        }
    }
    //获取手牌控件根
    public GetTransHand():cc.Node
    {
        if(!cc.isValid(this.node))
        {
            this.transHand = null;
            return null;
        }

        let transFind:cc.Node = null;
        //根据观战或打牌切换手牌
        if(this.playerPos == PlayerPos.self)
        {
            //自己需要知道是在观战还是打牌
            const accountUserID = this.gameLogic == null ? "" : this.gameLogic.strAccountUserID;
            if(this.info.strUserID == accountUserID) //自己打牌
            {
                transFind = Tool.GetChild(this.node,"handstop/handcardlist");
                const transWatchHand = Tool.GetChild(this.node,"handstop/handcardlist2");
                if(cc.isValid(transFind))
                    transFind.active = true;
                if(cc.isValid(transWatchHand))
                    transWatchHand.active = false;
            }
            else //自己观战
            {
                transFind = Tool.GetChild(this.node,"handstop/handcardlist2");
                const transPlayHand = Tool.GetChild(this.node,"handstop/handcardlist");
                if(cc.isValid(transFind))
                    transFind.active = true;
                if(cc.isValid(transPlayHand))
                    transPlayHand.active = false;
            }
        }
        else
            transFind = Tool.GetChild(this.node,"handstop/handcardlist");

        if(!cc.isValid(transFind))
        {
            this.transHand = null;
            this.arrayHand = [];
            return null;
        }
        this.transHand = transFind;
        return this.transHand;
    }
    //获取手牌组件列表
    public GetArrayHandList():PKCardInfoScript[]
    {
        const transHand = this.GetTransHand();
        if(!cc.isValid(transHand))
        {
            this.arrayHand = [];
            return this.arrayHand;
        }

        const cachedHandValid = this.arrayHand != null && this.arrayHand.length > 0
            && this.arrayHand[0] != null && cc.isValid(this.arrayHand[0].node)
            && this.arrayHand[0].node.parent === transHand;
        if(!cachedHandValid)
            this.arrayHand = transHand.getComponentsInChildren(PKCardInfoScript);
        return this.arrayHand || [];
    }

    public PrepareLeaveRoom()
    {
        this.bMangAnimationRunning = false;
        this.nMangAnimationSerial++;
        this.unscheduleAllCallbacks();
        this.StopNodeActions(this.node);
        //投芒动画被停掉时不会执行收尾回调，这里把临时芒数撤掉，避免留坐/重连回来后下注位一直显示「芒N」
        this.HideMangPayCount();
    }

    private StopNodeActions(root:cc.Node)
    {
        if(!cc.isValid(root))
            return;
        root.stopAllActions();
        for(const child of root.children)
            this.StopNodeActions(child);
    }

    private CanRunRoomAnimation():boolean
    {
        if(!cc.isValid(this.node) || this.gameLogic == null || !cc.isValid(this.gameLogic.node))
            return false;
        if(this.gameLogic.IsLeavingRoom())
            return false;
        return true;
    }
    /** 开局投芒动画每个玩家本手要投的芒数：服务端 当前_玩家_消息 的 mang_xiu_current
     *  （原来是 mang_pi_current，已按新口径切到 mang_xiu_current；这是皮数不是分数，
     *  不能走 0.1/0.3 房 ÷10 的折算）。
     *  取不到返回空串，调用方保持原来“不显示”的行为。 */
    private GetMangCurrent():string
    {
        if(this.info == null)
            return "";
        let strPi = this.info.mang_xiu_current == null ? "" : this.info.mang_xiu_current.toString().trim();
        if(strPi.length > 0 && Number(strPi) > 0)
            return strPi;
        return "";
    }

    /** 圈芒：把本手要投的芒皮数显示在各自下注位（“芒5”）。
     *  皮数直接显示，不走 CheckSmallPlay 的 0.1/0.3 房折算。 */
    public ShowMangPayCount(strNum:string, bPop:boolean = true, bKeepWhenNoBet:boolean = false):void
    {
        if(!this.CanRunRoomAnimation())
            return;

        let transGold = this.node.getChildByName("goldshow");
        let transBei = Tool.GetChild(this.node,"goldshow/count");
        if(transGold == null || transBei == null)
            return;
        let label = transBei.getComponent(cc.Label);
        if(label == null)
            return;

        transGold.active = true;
        let transCoin = Tool.GetChild(this.node,"goldshow/coin");
        if(transCoin != null)
            transCoin.active = true;
        label.string = "芒" + strNum;
        if(bKeepWhenNoBet)
        {
            //庄家本手没有下注额时，芒数是下注位的有效占位，后续 bei_shu=0 仍需保留。
            this.strKeepCoin = label.string;
            this.bMangPayShowing = false;
            this.nMangPayShowExpire = 0;
        }
        else
        {
            this.bMangPayShowing = true;
            //整段投芒动画 1.04s、兜底 1.5s；留 1.6s 窗口，超时后即使标记没复位也不再阻挡真实下注额刷新
            this.nMangPayShowExpire = Date.now() + 1600;
        }
        if(bPop)
            this.PlayBeiCountPopAnimate();
    }

    /** 筹码从下注区起飞去桌面芒池时，把下注区的筹码和芒数一起收掉（马上要飞出去了，不留在原地）。 */
    private HideMangPayCount():void
    {
        //标记必须无条件复位：节点取不到时也不能让「芒数停留」守卫永久挡住下注额刷新
        this.bMangPayShowing = false;
        this.nMangPayShowExpire = 0;
        if(!cc.isValid(this.node))
            return;

        let transGold = this.node.getChildByName("goldshow");
        let transBei = Tool.GetChild(this.node,"goldshow/count");
        if(transGold == null || transBei == null)
            return;
        let label = transBei.getComponent(cc.Label);
        if(this.strKeepCoin.indexOf("芒") == 0)
            this.strKeepCoin = "";
        if(label == null || label.string.indexOf("芒") != 0)
            return;

        label.string = "0";
        let transCoin = Tool.GetChild(this.node,"goldshow/coin");
        if(transCoin != null)
            transCoin.active = false;
        transGold.active = false;
    }

    /** 圈芒筹码飞回下注区后，按当前真实下注额刷新下注位。没有下注额时隐藏临时芒数。 */
    private RefreshCoinAreaAfterMang():void
    {
        //收尾前必须先撤掉临时芒数：否则 UpdateFenAnimate 里的「芒数停留」守卫会把
        //这一手 beicount 为 0/空的刷新直接挡回去，下注位就永久停在「芒N」。
        this.HideMangPayCount();
        let strBet = this.info.beicount == null ? "" : this.info.beicount.toString().trim();
        if((strBet == "" || strBet == "0") && this.info.bBanker)
        {
            let strMang = this.GetMangCurrent();
            if(strMang != "")
            {
                this.ShowMangPayCount(strMang, false, true);
                return;
            }
        }
        this.UpdateFenAnimate(true, this.info.beicount, false);
    }

    /** 保护性修复：把下注位的显示对齐到 info 里的真实下注额。
     *  调用时机：发牌落到该座位、以及每条状态消息之后（见 DrhLogicMgr.RepairBetShowGuards）。
     *  覆盖三类脏显示：
     *  ① 残留「芒N」——芒数只允许活到投芒动画窗口结束，窗口外一律撤掉（连 strKeepCoin 一起清），
     *    否则后续 bei_shu=0 的消息还会把它从缓存里复活；
     *  ② 下注位没显示 / 显示 0，但 beicount 已有值；
     *  ③ 显示的还是上一手/上一步的旧数字。
     *  没有真实下注额、也没有芒数时不动，避免把正常留空的下注位点亮。 */
    public RepairBetShowAfterDeal():void
    {
        if(this.info == null || !this.CanRunRoomAnimation() || !this.CanKeepBetShow())
            return;

        let transGold = this.node.getChildByName("goldshow");
        let transBei = Tool.GetChild(this.node,"goldshow/count");
        if(transGold == null || transBei == null)
            return;
        let label = transBei.getComponent(cc.Label);
        if(label == null)
            return;

        let strShow = label.string == null ? "" : label.string.trim();
        let strBet = this.info.beicount == null ? "" : this.info.beicount.toString().trim();
        let bHasBet = strBet != "" && Number(strBet) > 0;

        let bShowMang = strShow.indexOf("芒") == 0;
        //投芒动画窗口内的芒数是正常过渡，让动画自己收尾
        if(bShowMang && this.bMangPayShowing && Date.now() < this.nMangPayShowExpire)
            return;

        if(bShowMang)
        {
            //窗口外的芒数属于脏显示：标记、缓存、文本一起撤掉
            this.bMangPayShowing = false;
            this.nMangPayShowExpire = 0;
            if(this.strKeepCoin.indexOf("芒") == 0)
                this.strKeepCoin = "";
            if(!bHasBet)
            {
                label.string = "0";
                transGold.active = false;
                let transCoinHide = Tool.GetChild(this.node,"goldshow/coin");
                if(transCoinHide != null)
                    transCoinHide.active = false;
                return;
            }
        }
        else if(!bHasBet)
        {
            //没有下注额也没有芒数：保持原样
            return;
        }

        let strExpect = this.CheckSmallPlay(strBet);
        let bStale = !transGold.active || strShow == "" || strShow == "0" || strShow != strExpect;
        if(!bStale)
            return;

        //直接写真实下注额，不走 UpdateFenAnimate：这里不需要飞币动作，也不触发 bei_shu_type 判断
        this.strKeepCoin = strExpect;
        transGold.active = true;
        let transCoin = Tool.GetChild(this.node,"goldshow/coin");
        if(transCoin != null)
            transCoin.active = true;
        label.string = strExpect;
    }

    //投钱入芒池动画：头像 -> 下注区(显示芒X) -> 桌面中心芒池(起飞时收起) -> 下注区(真实下注额或隐藏)
    public ThrowGold2Mang()
    {
        //服务端补推同一条开局消息时，不能在同一座位叠加两套投芒动作。
        if(this.bMangAnimationRunning)
            return;
        this.bMangAnimationRunning = true;
        const nAnimationSerial = ++this.nMangAnimationSerial;

        let trasnCoinTar = Tool.GetChild(this.node,"goldshow/coin");
        let transHead = this.node.getChildByName("PlayerInfo");
        let transTar = Tool.GetChild(this.gameLogic.node,"ExShow/芒果标记");
        cc.loader.loadRes("Prefabs/drh/coin",(err,obj)=>{
            if(err)
            {
                this.bMangAnimationRunning = false;
                cc.error(err.message || err);
                return null;
            }
            if(this.node == null || nAnimationSerial != this.nMangAnimationSerial)
            {
                this.bMangAnimationRunning = false;
                return
            }

            let call = cc.callFunc(()=>{
                this.PlayAudio(0,"下注");
            });
            //筹码从头像飞向下注区的同一时刻，显示本手要投的芒皮数
            let showMang = cc.callFunc(()=>{
                let strMang = this.GetMangCurrent();
                if(strMang != "")
                    this.ShowMangPayCount(strMang);
                else
                    Debug.Log("[MANG] 投芒取不到芒数 " + this.info.strUserName + " mang_xiu_current=" + this.info.mang_xiu_current
                        + " mang_pi_current=" + this.info.mang_pi_current
                        + " paid=" + this.info.mang_paid + " required=" + this.info.mang_required
                        + " need=" + this.info.mang_need + " state=" + this.info.strServerState);
            },this);
            // 筹码从下注区飞向桌面芒池：起飞就把下注区的筹码和芒数收掉
            let hideMang = cc.callFunc(()=>{
                this.HideMangPayCount();
            },this);
            //现在头像->金币池-桌面->金币池
            let add:cc.Node = cc.instantiate(obj);
            add.parent = this.node;
            add.position = this.node.convertToNodeSpaceAR(transHead.convertToWorldSpaceAR(cc.v2(0,0)));
            // 同一个 Action 实例不能在同一个 Sequence 中重复使用，否则第二段可能沿用第一段的内部状态。
            let move2Coin = cc.moveTo(0.26,this.node.convertToNodeSpaceAR(trasnCoinTar.convertToWorldSpaceAR(cc.v2(0,0))))
            let move2CoinBack = cc.moveTo(0.26,this.node.convertToNodeSpaceAR(trasnCoinTar.convertToWorldSpaceAR(cc.v2(0,0))))

            let move2Desk = cc.moveTo(0.26,this.node.convertToNodeSpaceAR(transTar.convertToWorldSpaceAR(cc.v2(0,0))));
            let end2Desk = cc.callFunc(()=>{
                add.position = this.node.convertToNodeSpaceAR(transHead.convertToWorldSpaceAR(cc.v2(0,0)));
            });

            let end = cc.callFunc(()=>{
                add.destroy();
                if(nAnimationSerial != this.nMangAnimationSerial)
                    return;
                transTar.active = true;
                //筹码飞回下注区：有真实下注额就显示，没有下注额就隐藏临时芒数
                this.RefreshCoinAreaAfterMang();
            },this);
            //整段走完：显示芒数 -> 飞下注区 -> 飞桌面 -> 飞回下注区，共 1.04s（原来 1.26s），给发牌留时间
            let action = cc.sequence(call,showMang,move2Coin,cc.delayTime(0.26),hideMang,move2Desk,end2Desk,call,move2CoinBack,end);
            add.runAction(action);
        });

        this.scheduleOnce(()=>{
            if(nAnimationSerial != this.nMangAnimationSerial)
                return;
            //兜底：动画被切后台、丢帧或状态刷新打断时，按最新下注额收尾，不能遗留芒数。
            // 延迟重复的开局推送也在这个冷却窗口内忽略。
            this.bMangAnimationRunning = false;
            this.HideMangPayCount();
            this.RefreshCoinAreaAfterMang();
            //Debug.Error("显示金币");
        },1.5);
    }
}
