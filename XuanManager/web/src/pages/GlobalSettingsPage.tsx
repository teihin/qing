import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, jsonBody } from "../api";
import { Button, EmptyState, LoadingBlock, PageHeader } from "../components/ui";
import type { GlobalSettingItem, GlobalSettingsState } from "../types";

/**
 * 系统设置 → 全局设置（统一列表）。
 * 后端按登记表返回所有系统全局设置；每项直接读/写 kbedm.usr_hash_info 的 hash_content。
 * 当前支持布尔开关（例如「是否启用俱乐部额度」），今后新增定义会自动出现在这个列表。
 */
export default function GlobalSettingsPage({ can, notify }: { can: (permission: string) => boolean; notify: (message: string, kind?: "success" | "error" | "warning") => void }) {
  const [original, setOriginal] = useState<GlobalSettingsState | null>(null);
  const [draft, setDraft] = useState<Record<string, boolean | string>>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);

  const makeDraft = (state: GlobalSettingsState): Record<string, boolean | string> => {
    const next: Record<string, boolean | string> = {};
    for (const item of state.items) {
      if (item.type === "bool") next[item.id] = item.value === true;
      else if (item.type === "string") next[item.id] = String(item.value ?? "");
    }
    return next;
  };

  const load = useCallback(async (announce = false) => {
    setLoading(true);
    try {
      const result = await api<GlobalSettingsState>("/api/configuration/global-settings");
      setOriginal(result);
      setDraft(makeDraft(result));
      setConfirmed(false);
      if (announce) notify("已重新读取全局设置");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "全局设置加载失败", "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => { void load(); }, [load]);

  const canUpdate = can("configuration.global_settings.update");
  const boolItems = useMemo(() => (original?.items ?? []).filter((item) => item.type === "bool"), [original]);
  const stringItems = useMemo(() => (original?.items ?? []).filter((item) => item.type === "string"), [original]);
  const isDirty = useCallback((item: GlobalSettingItem): boolean => {
    if (item.type === "bool") return (draft[item.id] === true) !== (item.value === true);
    if (item.type === "string") return String(draft[item.id] ?? "") !== String(item.value ?? "");
    return false;
  }, [draft]);
  const dirtyItems = useMemo(() => [...boolItems, ...stringItems].filter(isDirty), [boolItems, stringItems, isDirty]);
  const enabledCount = boolItems.filter((item) => draft[item.id] === true).length;
  const configuredPasswordCount = stringItems.filter((item) => String(draft[item.id] ?? "").trim() !== "").length;

  const updateBool = (id: string, value: boolean) => {
    setDraft((current) => ({ ...current, [id]: value }));
    setConfirmed(false);
  };

  const discard = () => {
    if (!original) return;
    setDraft(makeDraft(original));
    setConfirmed(false);
  };

  const save = async () => {
    if (!original || !canUpdate || dirtyItems.length === 0) return;
    setBusy(true);
    let latest = original;
    let saved = 0;
    try {
      for (const item of dirtyItems) {
        const target = item.type === "string" ? String(draft[item.id] ?? "").trim() : draft[item.id] === true;
        latest = await api<GlobalSettingsState>(`/api/configuration/global-settings/${encodeURIComponent(item.id)}`, {
          method: "PUT",
          ...jsonBody({ value: target, expectedValue: item.type === "string" ? String(item.value ?? "") : item.value === true, confirm: confirmed }),
        });
        saved++;
      }
      setOriginal(latest);
      setDraft(makeDraft(latest));
      setConfirmed(false);
      notify(`已保存 ${saved} 项全局设置，写入 HASH 并回读校验通过`);
    } catch (reason) {
      const message = reason instanceof ApiError ? reason.message : "全局设置保存失败";
      notify(saved > 0 ? `已成功保存 ${saved} 项，后续一项保存失败：${message}` : message, "error");
      try {
        const fresh = await api<GlobalSettingsState>("/api/configuration/global-settings");
        setOriginal(fresh);
        setDraft(makeDraft(fresh));
      } catch {
        /* 保留原页面，管理员可点重新读取 */
      }
      setConfirmed(false);
    } finally {
      setBusy(false);
    }
  };

  if (loading && !original) return <div className="panel"><LoadingBlock label="正在读取全局设置" /></div>;
  if (!original) return <EmptyState title="全局设置暂时无法显示" description="请稍后点击重新读取。" />;

  const boolText = (value: unknown) => value === true ? "启用" : "停用";
  return <div className="page-stack">
    <PageHeader
      eyebrow="GLOBAL SETTINGS"
      title="全局设置"
      description="系统级全局配置统一列表。每项对应游戏端哈希配置 HASH 的一条记录，保存后写入并回读校验；今后新增的全局设置都挂在这里。"
      actions={<Button variant="secondary" onClick={() => void load(true)} disabled={busy}>重新读取</Button>}
    />
    <section className="configuration-summary-strip">
      <div><span>全局设置项</span><strong>{original.items.length}</strong></div>
      <div><span>开关当前启用</span><strong>{enabledCount} / {boolItems.length}</strong></div>
      <div><span>进入密码</span><strong>{configuredPasswordCount} / {stringItems.length}</strong></div>
      <div><span>待保存变更</span><strong>{dirtyItems.length}</strong></div>
      <div><span>存储方式</span><strong>HASH</strong></div>
    </section>
    {!canUpdate && <div className="form-error"><span>i</span>当前角色只有查看权限，无法修改全局设置。</div>}
    <section className="panel">
      <div className="global-settings-list">
        {original.items.length === 0 && <EmptyState title="暂无全局设置" description="后端还没有登记全局设置项。" />}
        {original.items.map((item: GlobalSettingItem) => {
          const isBool = item.type === "bool";
          const isString = item.type === "string";
          const supported = isBool || isString;
          const checked = isBool && draft[item.id] === true;
          const textValue = isString ? String(draft[item.id] ?? "") : "";
          const dirty = supported && isDirty(item);
          const hasValue = textValue.trim() !== "";
          return <article className={`global-setting-item${dirty ? " is-dirty" : ""}`} key={item.id}>
            <div className="global-setting-copy">
              <div className="global-setting-title">
                <h3>{item.name}</h3>
                {isBool && <span className={`global-setting-state ${checked ? "is-on" : "is-off"}`}>{checked ? "已启用" : "已停用"}</span>}
                {isString && <span className={`global-setting-state ${hasValue ? "is-on" : "is-off"}`}>{hasValue ? "已设置" : "未设置"}</span>}
                {dirty && <span className="global-setting-dirty">待保存</span>}
                {!item.configured && <span className="global-setting-default">未写入 · 使用默认值</span>}
              </div>
              <p className="global-setting-desc">{item.description}</p>
              <div className="global-setting-meta">
                <span>HASH 键 <code>{item.hashKey}</code></span>
                <span>类型：{isBool ? "开关（1/0）" : isString ? (item.secret ? "密码文本" : "文本") : item.type}</span>
                {isBool && <span>默认：{boolText(item.defaultValue)}</span>}
                {isString && <span>长度：1~{item.maxLength ?? 32} 个字符</span>}
                <span>HASH 值：<code>{item.secret && item.rawValue !== "" ? "已配置（不回显）" : (item.rawValue !== "" ? item.rawValue : "未写入")}</code></span>
              </div>
              {item.parseError && <div className="form-error global-setting-warning"><span>!</span>HASH 中的值无法识别（{item.parseError}），当前按默认值显示；保存会覆盖成合法值。</div>}
              {item.duplicateRows > 0 && <div className="form-error global-setting-warning"><span>!</span>HASH 表有 {item.rowCount} 条同名记录，保存会把它们统一成同一个值。</div>}
            </div>
            {isBool && <div className="global-setting-control">
              <span>{checked ? "开" : "关"}</span>
              <button
                type="button"
                role="switch"
                aria-checked={checked}
                aria-label={item.name}
                className={`global-setting-switch${checked ? " is-on" : ""}`}
                disabled={!canUpdate || busy}
                onClick={() => updateBool(item.id, !checked)}
              >
                <i />
              </button>
            </div>}
            {isString && <div className="global-setting-control global-setting-text-control">
              <input
                type={item.secret ? "password" : "text"}
                aria-label={item.name}
                value={textValue}
                maxLength={item.maxLength ?? 32}
                placeholder="请输入进入密码"
                disabled={!canUpdate || busy}
                onChange={(event) => {
                  const value = event.target.value;
                  setDraft((current) => ({ ...current, [item.id]: value }));
                  setConfirmed(false);
                }}
              />
            </div>}
          </article>;
        })}
      </div>
    </section>
    <section className={`configuration-savebar${dirtyItems.length > 0 ? " is-dirty" : ""}`}>
      <div>
        <strong>{dirtyItems.length > 0 ? `${dirtyItems.length} 项设置已修改，尚未保存` : "当前内容与 HASH 配置一致"}</strong>
        <p>保存会写入 <code>{original.storage}</code>（hash_key 为设置项对应的 HASH 键）并回读校验；游戏端按自身缓存/读取时机生效。</p>
      </div>
      <label className="confirm-check">
        <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} disabled={dirtyItems.length === 0 || !canUpdate || busy} />
        <span>我已核对以上全局设置变更</span>
      </label>
      <Button variant="secondary" disabled={dirtyItems.length === 0 || busy} onClick={discard}>放弃修改</Button>
      <Button disabled={!canUpdate || dirtyItems.length === 0 || !confirmed || busy} onClick={() => void save()}>
        {busy ? "正在保存并回读…" : "保存全局设置"}
      </Button>
    </section>
  </div>;
}
