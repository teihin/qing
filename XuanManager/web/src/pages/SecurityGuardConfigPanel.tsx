import { useCallback, useEffect, useState } from "react";
import { api, ApiError, jsonBody } from "../api";
import { Button, LoadingBlock } from "../components/ui";

type SecurityGuardEntry = {
  name: string;
  playerId: string;
  reason: string;
  days: number;
};

type SecurityGuardConfig = {
  banCount30d: number;
  banCount3d: number;
  entries: SecurityGuardEntry[];
};

type DraftEntry = {
  name: string;
  playerId: string;
  reason: string;
  days: string;
};

type DraftConfig = {
  banCount30d: string;
  banCount3d: string;
  entries: DraftEntry[];
};

function toDraft(config: SecurityGuardConfig): DraftConfig {
  return {
    banCount30d: String(config.banCount30d ?? 0),
    banCount3d: String(config.banCount3d ?? 0),
    entries: (config.entries ?? []).map((item) => ({
      name: item.name ?? "",
      playerId: item.playerId ?? "",
      reason: item.reason ?? "",
      days: String(item.days ?? 30),
    })),
  };
}

function errorMessage(cause: unknown, fallback: string) {
  return cause instanceof ApiError ? cause.message : fallback;
}

function parseCount(value: string): number | null {
  const text = value.trim();
  if (!/^\d+$/.test(text)) {
    return null;
  }
  const count = Number(text);
  if (!Number.isSafeInteger(count) || count < 0 || count > 99999999) {
    return null;
  }
  return count;
}

/** 封号管理内配置游戏「安全卫士」弹窗展示内容：仅展示，不改变真实封号状态。 */
export default function SecurityGuardConfigPanel({ can, notify }: {
  can: (permission: string) => boolean;
  notify: (message: string, kind?: "success" | "error") => void;
}) {
  const [draft, setDraft] = useState<DraftConfig | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const canEdit = can("game.ban.create");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await api<SecurityGuardConfig>("/api/game/bans/public-config");
      setDraft(toDraft(result));
    } catch (cause) {
      notify(errorMessage(cause, "安全卫士展示配置加载失败"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => { void load(); }, [load]);

  const updateEntry = (index: number, patch: Partial<DraftEntry>) => {
    setDraft((current) => {
      if (!current) return current;
      const entries = current.entries.map((item, i) => (i === index ? { ...item, ...patch } : item));
      return { ...current, entries };
    });
  };

  const addEntry = () => {
    setDraft((current) => {
      if (!current || current.entries.length >= 100) return current;
      return { ...current, entries: [...current.entries, { name: "", playerId: "", reason: "作弊工具检测", days: "30" }] };
    });
  };

  const removeEntry = (index: number) => {
    setDraft((current) => {
      if (!current) return current;
      return { ...current, entries: current.entries.filter((_, i) => i !== index) };
    });
  };

  const save = async () => {
    if (!draft || !canEdit) return;
    const banCount30d = parseCount(draft.banCount30d);
    const banCount3d = parseCount(draft.banCount3d);
    if (banCount30d === null) { notify("近 30 天封禁人数需为 0 到 99999999 的整数", "error"); return; }
    if (banCount3d === null) { notify("近 3 天封禁人数需为 0 到 99999999 的整数", "error"); return; }
    const entries: SecurityGuardEntry[] = [];
    for (let i = 0; i < draft.entries.length; i += 1) {
      const row = draft.entries[i];
      const line = i + 1;
      const name = row.name.trim();
      const playerId = row.playerId.trim();
      const reason = row.reason.trim();
      if (!name) { notify(`第 ${line} 行缺少展示昵称`, "error"); return; }
      if (Array.from(name).length > 24) { notify(`第 ${line} 行展示昵称不能超过 24 个字符`, "error"); return; }
      if (Array.from(playerId).length > 24) { notify(`第 ${line} 行展示 ID 不能超过 24 个字符`, "error"); return; }
      if (!reason) { notify(`第 ${line} 行缺少违规原因`, "error"); return; }
      if (Array.from(reason).length > 24) { notify(`第 ${line} 行违规原因不能超过 24 个字符`, "error"); return; }
      if (!/^\d+$/.test(row.days.trim())) { notify(`第 ${line} 行封禁天数需为 1 到 365 的整数`, "error"); return; }
      const days = Number(row.days);
      if (!Number.isInteger(days) || days < 1 || days > 365) {
        notify(`第 ${line} 行封禁天数需为 1 到 365 的整数`, "error");
        return;
      }
      entries.push({ name, playerId, reason, days });
    }
    setSaving(true);
    try {
      const result = await api<SecurityGuardConfig>("/api/game/bans/public-config", {
        method: "PUT",
        ...jsonBody({ banCount30d, banCount3d, entries }),
      });
      setDraft(toDraft(result));
      notify("安全卫士展示配置已保存");
    } catch (cause) {
      notify(errorMessage(cause, "安全卫士展示配置保存失败"), "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="panel sg-config-panel">
      <header className="ban-history-header">
        <div>
          <span>SECURITY GUARD DISPLAY</span>
          <h2>安全卫士公开展示</h2>
          <p>配置游戏牌桌「安全卫士」弹窗展示的近 30 天 / 近 3 天封禁人数和封禁名单；仅用于游戏内展示，不会执行封号或解封。</p>
        </div>
        <span className="configuration-status is-live"><i />游戏内实时展示</span>
      </header>
      {loading && !draft ? <LoadingBlock label="正在读取安全卫士展示配置" /> : !draft ? (
        <div className="sg-config-actions"><Button type="button" variant="secondary" onClick={() => { void load(); }}>重新加载</Button></div>
      ) : (
        <form className="sg-config-form" onSubmit={(event) => { event.preventDefault(); void save(); }}>
          <div className="sg-config-counts">
            <label className="sg-config-field">
              <span>近 30 天封禁人数</span>
              <input inputMode="numeric" maxLength={8} value={draft.banCount30d} disabled={!canEdit || saving}
                onChange={(event) => setDraft({ ...draft, banCount30d: event.target.value.replace(/\D/g, "").slice(0, 8) })} />
            </label>
            <label className="sg-config-field">
              <span>近 3 天封禁人数</span>
              <input inputMode="numeric" maxLength={8} value={draft.banCount3d} disabled={!canEdit || saving}
                onChange={(event) => setDraft({ ...draft, banCount3d: event.target.value.replace(/\D/g, "").slice(0, 8) })} />
            </label>
          </div>
          <div className="sg-config-list-head">
            <div><strong>封禁名单</strong><small>共 {draft.entries.length} 条，按此处顺序在游戏内展示（最多 100 条）。</small></div>
            <Button type="button" variant="secondary" disabled={!canEdit || saving || draft.entries.length >= 100} onClick={addEntry}>新增名单</Button>
          </div>
          {draft.entries.length === 0 ? (
            <p className="sg-config-empty">暂未配置封禁名单，游戏内将显示「暂无封禁记录」。</p>
          ) : (
            <div className="sg-config-rows">
              <div className="sg-config-row sg-config-row--head">
                <span>展示昵称</span><span>展示 ID</span><span>违规原因</span><span>封禁天数</span><span>操作</span>
              </div>
              {draft.entries.map((row, index) => (
                <div className="sg-config-row" key={index}>
                  <input maxLength={24} value={row.name} disabled={!canEdit || saving} placeholder="如：玩家***01"
                    onChange={(event) => updateEntry(index, { name: event.target.value })} />
                  <input maxLength={24} value={row.playerId} disabled={!canEdit || saving} placeholder="如：ID: 184***21"
                    onChange={(event) => updateEntry(index, { playerId: event.target.value })} />
                  <input maxLength={24} value={row.reason} disabled={!canEdit || saving} placeholder="如：作弊工具检测"
                    onChange={(event) => updateEntry(index, { reason: event.target.value })} />
                  <select value={row.days} disabled={!canEdit || saving}
                    onChange={(event) => updateEntry(index, { days: event.target.value })}>
                    <option value="3">3 天</option>
                    <option value="30">30 天</option>
                    {!["3", "30"].includes(row.days) && <option value={row.days}>{row.days} 天</option>}
                  </select>
                  <Button type="button" variant="secondary" disabled={!canEdit || saving} onClick={() => removeEntry(index)}>删除</Button>
                </div>
              ))}
            </div>
          )}
          <div className="ban-create-actions">
            <p>{canEdit ? "保存后游戏端下次打开弹窗即读取最新展示内容。" : "当前角色只有查看安全卫士展示配置的权限。"}</p>
            {canEdit && <Button type="submit" disabled={saving}>{saving ? "正在保存…" : "保存展示配置"}</Button>}
          </div>
        </form>
      )}
    </section>
  );
}