import panelMain from "../UI/panelMain";
import UIPanelViewBase from "./UIPanelViewBase";
import ScrollItemBase from "./ScrollItemBase";
import Tool from "./Tool";
import ImageManager from "../logic/ImageManager";

const { ccclass, property } = cc._decorator;

@ccclass
export default class ScrollItem extends ScrollItemBase {
    /** 房间卡片上的玩家槽位数量（玩家1～玩家8，左右各 4）。 */
    private static readonly PLAYER_SLOT_COUNT:number = 8;

    /**
     * 卡片槽位（0 = 玩家1 … 7 = 玩家8）对应的座位号。
     * 左列自上而下 4、5、6、7；右列自上而下 3、2、1、0（右下角为 0 号位，逆时针）。
     */
    private static readonly SEAT_BY_SLOT:number[] = [4,5,6,7,3,2,1,0];

    /** 文档 §4.5：[12] 为对象数组；旧服务端缺省或给字符串时统一按数组处理。 */
    private static ParseSeatedPlayers(value:any):any[]
    {
        if(Array.isArray(value))
            return value;
        if(typeof value === "string" && value.trim() !== "")
        {
            try
            {
                const parsed = JSON.parse(value);
                if(Array.isArray(parsed))
                    return parsed;
            }
            catch(error)
            {
            }
        }
        return [];
    }

    /** 名字节点宽 78，按中文 2、半角 1 估算宽度截断，避免 SHRINK 缩到看不清。 */
    private static FormatPlayerName(value:any):string
    {
        const raw = value == null ? "" : value.toString().replace(/\s+/g," ").trim();
        if(raw === "")
            return "";
        const maxWidth = 9;
        let width = 0;
        let text = "";
        for(let index = 0; index < raw.length; index++)
        {
            const charWidth = raw.charCodeAt(index) > 0x2E80 ? 2 : 1;
            if(width + charWidth > maxWidth)
                return text + "…";
            width += charWidth;
            text += raw.charAt(index);
        }
        return text;
    }

    public Refresh(jRoom:any){
        if(!Array.isArray(jRoom))
        {
            this.node.active = false;
            return;
        }

        this.node.active = true;
        const room_id = jRoom[0] == null ? "" : jRoom[0].toString();
        const room_status = jRoom[1] == null ? "" : jRoom[1].toString();
        const remark = jRoom[2] == null ? "" : jRoom[2].toString();
        const plays = Math.max(0, Number(jRoom[3]) || 0);
        const max_plays = Math.max(0, Number(jRoom[4]) || 0);
        const game_pi = jRoom[5] == null ? "" : jRoom[5].toString();
        const game_time = jRoom[6] == null ? "" : jRoom[6].toString();
        const room_name = jRoom[7] == null ? "" : jRoom[7].toString();

        this.node.name = room_id;

        if(room_id == '-999')
        {
            this.node.opacity = 0;
        }
        else
        {
            this.node.opacity = 255
        }

        const rawRoomName = room_name === "" ? room_id : room_name;
        const isPrivate = rawRoomName.indexOf("私密房") >= 0;
        const isDiJiuWang = String(jRoom[8] == null ? "" : jRoom[8]).trim() !== "" &&
            String(jRoom[8]).trim() !== "0" && String(jRoom[8]).trim().toLowerCase() !== "false";

        const setText = (name:string,text:string)=>{
            const n = this.node.getChildByName(name);
            if(n == null) return;
            const label = n.getComponent(cc.Label);
            if(label != null) label.string = text;
        };

        // 房间号只显示 room_id；服务端 room_name 的俱乐部/底皮前缀留给后台核对。
        setText("房间号",room_id);
        // 中间胶囊只显示“1皮 / 2皮”这类皮数，不显示“1/3”比例。
        const rawPi = String(game_pi == null ? "" : game_pi).replace("底皮","").replace("局数","").trim();
        const piPart = rawPi.split("/")[0].trim();
        setText("底皮",piPart === "" ? "--" : (piPart.charAt(piPart.length - 1) === "皮" ? piPart : piPart + "皮"));
        // V10-new 大厅卡片：时长与人数分两行显示（30分钟 / 3/8人）。
        setText("时长人数",(game_time || "--") + "\n" + plays + "/" + max_plays + "人");
        setText("玩法",isDiJiuWang ? "标准局\n可休\n地九王" : "标准局\n可休");
        // V10-new 三行玩法：字号 22 / 行高 24，三行居中 y=-54.7，两行居中 y=-40（整体下移，填满卡片下半部）。
        const playNode = this.node.getChildByName("玩法");
        const playLabel = playNode == null ? null : playNode.getComponent(cc.Label);
        if(playLabel != null)
        {
            playLabel.fontSize = 22;
            playLabel.lineHeight = 24;
        }
        if(playNode != null) playNode.setPosition(0,isDiJiuWang ? -54.7 : -40);
        // 房间卡不再显示「剩余 X 分钟」。
        const remainNode = this.node.getChildByName("剩余");
        if(remainNode != null)
        {
            remainNode.active = false;
            setText("剩余","");
        }

        const privateNode = this.node.getChildByName("私密");
        if(privateNode != null) privateNode.active = isPrivate;

        // 状态：旧服务端给“准备/游戏中/参与过”，新稿统一成赌场状态词。
        let statusText = "进行中";
        let statusKey = "进行中";
        if(room_status === "等待中" || room_status === "准备") statusText = "等待中";
        else if(room_status === "关闭") statusText = "已关闭";
        else if(max_plays > 0 && plays >= max_plays) statusText = "已满";
        if(statusText === "等待中") statusKey = "等待中";
        else if(statusText === "已满" || statusText === "已关闭") statusKey = "已满";
        for(const key of ["进行中","等待中","已满"])
        {
            const bg = this.node.getChildByName("状态_" + key);
            if(bg != null) bg.active = key === statusKey;
        }
        const statusLabelNode = this.node.getChildByName("状态文字");
        if(statusLabelNode != null)
        {
            const label = statusLabelNode.getComponent(cc.Label);
            if(label != null) label.string = statusText;
            statusLabelNode.color = statusKey === "进行中" ? cc.color(255,255,255)
                : (statusKey === "等待中" ? cc.color(255,228,180) : cc.color(180,186,196));
        }

        // 文档 §4.5：第 13 位是服务端下发的占座玩家数组（seat/photo/name）。
        // 座位号按「左列 4~7、右列 3~0（右上→右下）」落到卡片槽位；9 人桌第 9 座没有槽位，不显示。
        const playerBySeat:{[seat:number]:any} = {};
        for(const player of ScrollItem.ParseSeatedPlayers(jRoom[12]))
        {
            if(player == null) continue;
            const seat = Math.floor(Number(player.seat));
            if(!isFinite(seat) || seat < 0 || seat >= ScrollItem.PLAYER_SLOT_COUNT) continue;
            if(playerBySeat[seat] != null) continue;
            playerBySeat[seat] = player;
        }
        for(let slot = 0; slot < ScrollItem.PLAYER_SLOT_COUNT; slot++)
        {
            const slotNode = this.node.getChildByName("玩家" + (slot + 1));
            if(slotNode == null) continue;
            const player = playerBySeat[ScrollItem.SEAT_BY_SLOT[slot]];
            // 空位也保留槽位：显示空位占位图标，有人时再切回头像环 + 头像 + 名字。
            slotNode.active = true;
            const maskNode = slotNode.getChildByName("mask");
            const ringNode = slotNode.getChildByName("头像环");
            const emptyNode = slotNode.getChildByName("空位图标");
            const nameNode = slotNode.getChildByName("名字");
            if(player == null)
            {
                if(maskNode != null) maskNode.active = false;
                if(ringNode != null) ringNode.active = false;
                if(emptyNode != null) emptyNode.active = true;
                if(nameNode != null)
                {
                    const label = nameNode.getComponent(cc.Label);
                    if(label != null) label.string = "";
                    nameNode.active = false;
                }
                continue;
            }
            if(maskNode != null) maskNode.active = true;
            if(ringNode != null) ringNode.active = true;
            if(emptyNode != null) emptyNode.active = false;
            if(nameNode != null) nameNode.active = true;

            const imgNode = Tool.GetChild(slotNode,"mask/img");
            const img = imgNode == null ? null : imgNode.getComponent(cc.Sprite);
            if(img != null)
            {
                const photo = player.photo == null ? "" : player.photo.toString().trim();
                // 文档：photo 为空串时回退默认头像。
                ImageManager.getInstance().SetLocalAvatar(img,photo === "" ? "1" : photo);
            }
            if(nameNode != null)
            {
                const label = nameNode.getComponent(cc.Label);
                if(label != null) label.string = ScrollItem.FormatPlayerName(player.name);
            }
        }

        let btn = this.node.getComponent(cc.Button);
        if(btn != null)
        {
            btn.interactable = room_id != '-999';
            btn.node.targetOff(this);
            btn.node.on("click",()=>{
                this.main.onButtonClick(btn);
            },this);
        }

        // 房间卡片顶部「!」区域：仅当前俱乐部管理员显示可点热区，打开解散房间弹窗。
        // 管理员点这里时不能穿透到整张卡片的进房按钮，panelMain 会用短时标记拦下根按钮。
        const dissolveEntry = this.node.getChildByName("解散房间入口");
        if(dissolveEntry != null)
        {
            const mainAny:any = this.main as any;
            const canManage = room_id != '-999' && room_status !== "关闭" && mainAny != null &&
                typeof mainAny.CanDissolveCurrentClubRoom === "function" &&
                !!mainAny.CanDissolveCurrentClubRoom(room_id);
            dissolveEntry.active = canManage;
            dissolveEntry.targetOff(this);
            if(canManage)
            {
                dissolveEntry.on("click",(event:any)=>{
                    if(event != null && typeof event.stopPropagation === "function")
                        event.stopPropagation();
                    if(mainAny != null && typeof mainAny.OnRoomDissolveEntryClick === "function")
                        mainAny.OnRoomDissolveEntryClick(room_id);
                },this);
            }
        }
    }

    public Refresh2(jRoom: any) {        

        //this.node.getChildByName('index').getComponent(cc.Label).string = data;
        let room_id = jRoom.room_id;
        let creater_guuid = jRoom.creater_guuid;
        let room_status = jRoom.room_status;
        let remark = jRoom.remark;
        let is_sitedowned = jRoom.is_sitedowned;
        let inhold_count = jRoom.inhold_count;
        let play_mode = jRoom.play_mode;

        let node = this.node;
        
        node.name = room_id.toString();


        if(room_id == '-999')
        {
            node.opacity = 0;
        }
        else
        {
            node.opacity = 255
        }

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
            this.main.onButtonClick(btn);
        },this);
    }
}
