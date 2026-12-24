# 2026-12-24 俱乐部成员列表头像改走批量查询

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；保留上一轮未提交的 `panelMain.ts` 启动去抖修复，仅新增修改 `ClubManagementView.ts`、`ImageManager.ts` 注释及文档；未提交/未构建/未部署。
- 现象：点击俱乐部成员，列表出现后连续发出多条 `查询_用户_头像` 单查（日志举例 20 个 user_id）。

## 原因与改动

- `ClubManagementView.fillMemberRow`（直属成员列表与下级成员列表共用）仍在逐行调用 `ImageManager.BindPlayerListAvatar(item.id, avatarSprite)` → 旧单查 `查询_用户_头像`。
- `ClubManagementView.render` 的入会申请分支也逐行调用同一单查入口，一并无谓放大请求。
- `assets/scripts/UI/ClubManagementView.ts`：上述两处改为 `ImageManager.BindBatchListAvatar(item.id, avatarSprite)`。
- `assets/scripts/logic/ImageManager.ts`：仅更新批量入口注释（俱乐部成员/下级成员/入会申请列表共用）。
- 复用现有 `BindBatchListAvatar`：50ms 合并去抖、等待/在途 ID 去重、单片最多100个、串行发送 `查询_用户_头像_批量`，回包按 id 写 `mapID2Avatar` 并回填等待中的 Sprite；缓存命中直接本地显示，复用 Sprite 先从旧等待列表摘除。无需新协议。
- 单人头像场景未动：`ClubManagementView` 顶部资料卡俱乐部徽记（line545）与打开单个玩家设置面板头像（line2317）仍走 `BindPlayerListAvatar`。

## 验证

- 两修改脚本 TypeScript `transpileModule` 均 0 错误；`git diff --check` 通过。
- 绑定点复核：`ClubManagementView` 第1943（fillMemberRow 成员/下级）、2250（入会申请列表）均 `BindBatchListAvatar`；第545及2317保留单人单查。
- 未在 Cocos Creator 重新编译、未真机点击俱乐部成员观察请求数量；需构建/热更客户端后验证日志中每批最多100个ID、合并为 `查询_用户_头像_批量`。
