import ScrollItemBase from "./ScrollItemBase";
import ImageManager from "../logic/ImageManager";

const { ccclass, property } = cc._decorator;

@ccclass
export default class PaiHangScrollItem  extends ScrollItemBase {
    public static number(value:any, signed:boolean = false):string {
        if (value === null || value === undefined || value === "") return "—";
        let text = String(value).replace(/,/g, "");
        if (!/^[+-]?\d+(\.\d+)?$/.test(text)) return "—";
        if (signed && Number(text) > 0 && text.charAt(0) !== "+") text = "+" + text;
        // 排行榜数字直接显示原值，不加千分位逗号。
        return text;
    }

    public Refresh(jRoom:any, signed:boolean = false){
        this.node.active = true;
        const rank = Number(jRoom.user_no);
        const medal = rank >= 1 && rank <= 3 && Math.floor(rank) === rank;
        const normalBg = this.node.getComponent(cc.Sprite);
        if (normalBg) normalBg.enabled = !medal;
        for (let n = 1; n <= 3; n++) {
            const bg = this.node.getChildByName("底" + ["", "金", "银", "铜"][n]);
            if (bg) bg.active = medal && rank === n;
        }
        const idx = this.node.getChildByName("idx");
        idx.active = !medal;
        idx.getComponent(cc.Label).string = PaiHangScrollItem.number(jRoom.user_no);
        for (let n = 1; n <= 3; n++) this.node.getChildByName("V8皇冠" + n).active = medal && rank === n;
        this.node.getChildByName("name").getComponent(cc.Label).string = String(jRoom.user_name || "—");
        const id = jRoom.user_guuid != null ? jRoom.user_guuid : jRoom.proxy_guuid;
        this.node.getChildByName("V8玩家ID").getComponent(cc.Label).string = "ID:" + (id == null || id === "" ? "—" : id);
        const avatar = this.node.getChildByName("头像");
        const avatarMask = avatar && avatar.getChildByName("mask");
        const avatarImage = avatarMask && avatarMask.getChildByName("img");
        const avatarSprite = avatarImage && avatarImage.getComponent(cc.Sprite);
        // 排行榜整页几十上百行，逐行单查会把请求打爆，这里走批量头像接口。
        if (avatarSprite && id != null && String(id) !== "")
            ImageManager.getInstance().BindBatchListAvatar(String(id), avatarSprite);
        this.node.getChildByName("played_count").getComponent(cc.Label).string = PaiHangScrollItem.number(jRoom.activity_num, signed);
        this.node.getChildByName("user_reward").getComponent(cc.Label).string = PaiHangScrollItem.number(jRoom.user_reward);
        this.node.getChildByName("proxy_guuid").active = false;
        this.node.getChildByName("proxy_reward").active = false;
    }
}
