"""导出 V10「回座」按钮贴图到游戏资源。

保持原 296×114 画布与原 SpriteFrame 裁剪框 (9,11)-(287,95) 不变，
把 194×64 逻辑尺寸渲染结果铺入原裁剪框，游戏内按 194×64 显示时与效果图 1:1 一致。
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_btn_render import render_button  # noqa: E402

ROOT = Path("/Volumes/SSD/qing")
OUT = ROOT / "assets/ImagesLuck/游戏内/回座.png"


def main():
    # 296×114 原画布，原 meta 裁剪区域 x=9,y=11,w=278,h=84
    canvas = Image.new("RGBA", (296, 114), (0, 0, 0, 0))
    hi = render_button(194, 64, ss=6)
    face = hi.resize((278, 84), Image.LANCZOS)
    canvas.paste(face, (9, 11))
    canvas.save(OUT, "PNG", optimize=True)
    print(OUT, canvas.size, canvas.getbbox())


if __name__ == "__main__":
    main()