# -*- coding: utf-8 -*-
"""牌局设置 V10 轻量版 1:1 落地：patch drh8.fire 与 panelGameView.prefab 的「系统设置」子树。
只改外观/布局/切图，保留节点名、Toggle/Button/脚本组件与层级路径。"""
import os, json

ROOT = "/Volumes/SSD/qing"
HERE = os.path.join(ROOT, "design-previews/效果图V10-new/_source/15-牌局设置")
IDS = json.load(open(os.path.join(HERE, "settings_ids_light.json"), encoding="utf-8"))
OLD_IDS = json.load(open(os.path.join(HERE, "settings_ids.json"), encoding="utf-8"))
ALL_IDS = dict(OLD_IDS)
ALL_IDS.update(IDS)


def read_sf(meta_path):
    m = json.load(open(meta_path, encoding="utf-8"))
    return list(m["subMetas"].values())[0]["uuid"]


GG = os.path.join(ROOT, "assets/V10/11-游戏设置/settings")
TOGGLE_OFF_SF = read_sf(os.path.join(GG, "toggle_off.png.meta"))
TOGGLE_ON_SF = read_sf(os.path.join(GG, "toggle_on.png.meta"))
CLOSE_SF = read_sf(os.path.join(ROOT, "assets/V10/07-弹窗/popup_close.png.meta"))
IDLE_WHITE = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}


def sf(name): return ALL_IDS[name]["sf"]


def find_root(d):
    for i, o in enumerate(d):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == "系统设置":
            return i
    raise RuntimeError("系统设置 not found")


def child(d, idx, name):
    for c in d[idx].get("_children", []) or []:
        if d[c["__id__"]]["_name"] == name:
            return c["__id__"]
    raise RuntimeError("missing child %s under %s" % (name, d[idx].get("_name")))


def comp(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return o
    raise RuntimeError("missing comp %s on %s" % (typ, d[idx].get("_name")))


def set_pos(d, idx, x, y):
    d[idx]["_trs"]["array"][0] = x
    d[idx]["_trs"]["array"][1] = y


def set_size(d, idx, w, h):
    d[idx]["_contentSize"]["width"] = w
    d[idx]["_contentSize"]["height"] = h


def set_sprite(d, idx, frame_sf, w, h):
    sp = comp(d, idx, "cc.Sprite")
    sp["_enabled"] = True
    sp["_type"] = 0
    sp["_sizeMode"] = 0
    sp["_fillType"] = 0
    sp["_spriteFrame"] = {"__uuid__": frame_sf}
    sp["_color"] = dict(IDLE_WHITE)
    set_size(d, idx, w, h)


def hide(d, idx):
    d[idx]["_active"] = False


def patch_file(path_):
    d = json.load(open(path_, encoding="utf-8"))
    root = find_root(d)

    # ---------- 弹窗底板（标题已烘焙） ----------
    bk = child(d, root, "bk")
    set_pos(d, bk, 0, 0)
    set_sprite(d, bk, sf("settings_panel_light"), 738, 1083)
    hide(d, child(d, bk, "牌局设置"))
    hide(d, child(d, bk, "V8顶牌饰"))

    # 关闭按钮：公告弹窗同款红圈 X，46×46 显示，位置弹窗内 left=610 top=34
    close = child(d, root, "关闭上层")
    set_pos(d, close, 288, 460.5)
    set_size(d, close, 80, 80)
    btn4 = child(d, close, "btn_4")
    set_pos(d, btn4, 0, 0)
    set_sprite(d, btn4, CLOSE_SF, 46, 46)

    # ---------- 设置容器 ----------
    setting = child(d, root, "设置")
    set_pos(d, setting, 0, 0)
    set_size(d, setting, 690, 1035)

    # ---------- 桌面 ----------
    desk = child(d, setting, "桌面")
    set_pos(d, desk, 0, 0)
    set_size(d, desk, 690, 1035)
    hide(d, child(d, desk, "选择桌面"))
    hide(d, child(d, desk, "V8桌面图标"))
    hdr_t = child(d, desk, "V8桌面分隔线")
    set_pos(d, hdr_t, 3, 361.5)
    set_sprite(d, hdr_t, sf("settings_header_table_light"), 520, 44)

    table_keys = ["settings_table_red", "settings_table_blue", "settings_table_green",
                  "settings_table_cyan", "settings_table_purple"]
    for i, key in enumerate(table_keys):
        tg = child(d, desk, "桌面%d" % (i + 1))
        set_pos(d, tg, -210 + 105 * i, 259.5)
        set_size(d, tg, 94, 156)
        bg = child(d, tg, "Background")
        set_pos(d, bg, 0, 0)
        set_sprite(d, bg, sf(key), 94, 156)
        ck = child(d, tg, "checkmark")
        set_pos(d, ck, 0, 0)
        set_sprite(d, ck, sf("settings_table_selected_light"), 104, 166)

    # ---------- 牌背 ----------
    back = child(d, setting, "牌背")
    set_pos(d, back, 0, 0)
    set_size(d, back, 690, 1035)
    hide(d, child(d, back, "选择牌面"))
    hide(d, child(d, back, "V8牌背图标"))
    hdr_b = child(d, back, "V8牌背分隔线")
    set_pos(d, hdr_b, 3, 143.5)
    set_sprite(d, hdr_b, sf("settings_header_back_light"), 520, 44)

    back_items = [("牌背1", "settings_back_red"), ("牌背0", "settings_back_blue"), ("牌背2", "settings_back_green")]
    for i, (tg_name, key) in enumerate(back_items):
        tg = child(d, back, tg_name)
        set_pos(d, tg, -156 + 156 * i, 28.5)
        set_size(d, tg, 132, 182)
        bg = child(d, tg, "Background")
        set_pos(d, bg, 0, 0)
        set_sprite(d, bg, sf(key), 132, 182)
        ck = child(d, tg, "checkmark")
        set_pos(d, ck, 0, 0)
        set_sprite(d, ck, sf("settings_card_selected_light"), 144, 194)

    # ---------- 控制区（底框+图标+文字整图，开关节点在上层） ----------
    ctrl = child(d, setting, "V8控制区底框")
    set_pos(d, ctrl, 0, -233.5)
    set_sprite(d, ctrl, sf("settings_control_box_light"), 514, 290)
    hide(d, child(d, setting, "V8控制区分隔线"))

    kids = d[setting]["_children"]
    ctrl_ref = next(c for c in kids if c["__id__"] == ctrl)
    kids.remove(ctrl_ref)
    kids.insert(0, ctrl_ref)

    sound = child(d, setting, "声音")
    set_pos(d, sound, 0, 0)
    set_size(d, sound, 514, 290)

    def setup_row(container, toggle_name, hide_names, ty):
        set_pos(d, container, 0, 0)
        set_size(d, container, 514, 290)
        for hn in hide_names:
            hide(d, child(d, container, hn))
        tg = child(d, container, toggle_name)
        set_pos(d, tg, 200, ty)
        set_size(d, tg, 70, 35)
        bg = child(d, tg, "Background")
        set_pos(d, bg, 0, 0)
        set_sprite(d, bg, TOGGLE_OFF_SF, 70, 35)
        ck = child(d, tg, "checkmark")
        set_pos(d, ck, 0, 0)
        set_sprite(d, ck, TOGGLE_ON_SF, 70, 35)

    setup_row(child(d, sound, "音效"), "音效开关", ["游戏音效", "V8图标"], -136.5)
    setup_row(child(d, sound, "语音"), "语音开关", ["语音聊天", "V8图标"], -202.5)
    setup_row(child(d, setting, "聚光灯"), "聚光灯开关", ["标题", "说明", "V8图标"], -310.5)
    set_pos(d, child(d, setting, "聚光灯"), 0, 0)
    set_size(d, child(d, setting, "聚光灯"), 514, 290)

    json.dump(d, open(path_, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", path_, len(d))


if __name__ == "__main__":
    patch_file(os.path.join(ROOT, "assets/Scenes/drh8.fire"))
    patch_file(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"))