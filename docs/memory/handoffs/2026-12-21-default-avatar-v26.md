# 默认头像 V26 替换（2026-12-21）

- 需求：`assets/resources/other/` 下 3 个仍为旧 BF 标识的默认头像改为与新黑金红 UI 一致的 NG 默认头像。
- 设计：深黑蓝玻璃圆盘 + 香槟金双层金属包边 + 立体金色「NG」+ 金色黑桃 + 红色菱形星芒；透明圆角/外缘，256×256 RGBA。
- 替换文件：`assets/resources/other/默认头像.png`、`Default_Man_Head.png`、`head.png`（三者内容一致，md5 5312f993dd8efa14ed78531626f2b277），均保留原 `.meta` / UUID / sprite-frame 引用不变。
- 预览与源图：`design-previews/效果图V10-new/69-默认头像V26/`、`_source/69-默认头像V26/`。
- 仅静态图替换完成，待 Creator 2.4.13 重新导入贴图后实机确认；未提交。
