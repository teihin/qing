import { useCallback, useEffect, useState } from "react";
import { api, ApiError, jsonBody } from "../api";
import { Button, EmptyState, LoadingBlock, Modal } from "../components/ui";
import { formatBeijingDateTime } from "../time";

type RateLimitItem = {
  limiter: "account" | "device";
  key: string;
  scope: string;
  subject: string;
  failures: number;
  maxFailures: number;
  windowSeconds: number;
  lockDurationSeconds: number;
  startedAt: string;
  lockedAt: string;
  lockedUntil: string;
  remainingSeconds: number;
};

type RateLimitResponse = {
  items: RateLimitItem[];
  total: number;
  serverTime: string;
};

function errorMessage(cause: unknown, fallback: string) {
  return cause instanceof ApiError ? cause.message : fallback;
}

function formatRemaining(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return minutes > 0 ? minutes + "分" + String(rest).padStart(2, "0") + "秒" : rest + "秒";
}

function displaySubject(item: RateLimitItem): string {
  if (item.limiter === "device" && item.subject.length > 24) {
    return item.subject.slice(0, 20) + "…";
  }
  return item.subject || "—";
}

/** 后台查看进程内的密码/取票失败限流封禁：显示封禁时间、到期时间和实时剩余时间，支持手动解除。 */
export default function LoginRateLimitsPanel({ can, notify }: {
  can: (permission: string) => boolean;
  notify: (message: string, kind?: "success" | "error") => void;
}) {
  const [data, setData] = useState<RateLimitResponse | null>(null);
  const [fetchedAt, setFetchedAt] = useState(0);
  const [nowTick, setNowTick] = useState(Date.now());
  const [loading, setLoading] = useState(false);
  const [target, setTarget] = useState<RateLimitItem | null>(null);
  const [busy, setBusy] = useState(false);
  const canUnlock = can("game.ban.remove");

  const load = useCallback(async (showLoading = true) => {
    if (showLoading) setLoading(true);
    try {
      const result = await api<RateLimitResponse>("/api/game/bans/rate-limits");
      setData(result);
      setFetchedAt(Date.now());
      setNowTick(Date.now());
    } catch (cause) {
      notify(errorMessage(cause, "限流封禁列表加载失败"), "error");
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    void load();
    const refreshTimer = window.setInterval(() => { void load(false); }, 15000);
    const tickTimer = window.setInterval(() => setNowTick(Date.now()), 1000);
    return () => {
      window.clearInterval(refreshTimer);
      window.clearInterval(tickTimer);
    };
  }, [load]);

  const elapsed = fetchedAt > 0 ? Math.max(0, Math.floor((nowTick - fetchedAt) / 1000)) : 0;
  const rows = (data?.items ?? []).map((item) => ({
    item,
    remaining: Math.max(0, item.remainingSeconds - elapsed),
  }));

  const unlock = async () => {
    if (!target || busy) return;
    setBusy(true);
    try {
      const result = await api<{ message: string }>("/api/game/bans/rate-limits/unlock", {
        method: "POST",
        ...jsonBody({ limiter: target.limiter, key: target.key, confirm: true }),
      });
      notify(result.message);
      setTarget(null);
      await load();
    } catch (cause) {
      notify(errorMessage(cause, "解除限流封禁失败"), "error");
      await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel ban-list-panel">
      <header className="ban-list-toolbar">
        <div>
          <span>LOGIN RATE LIMITS</span>
          <h2>临时限流封禁</h2>
          <p>登录取票、改密、客服票据连续失败触发；封禁记录在 XuanManager 内存中，到期自动解除，服务重启也会清空。此列表不包含游戏账号永久封禁。</p>
        </div>
        <Button type="button" variant="secondary" disabled={loading} onClick={() => { void load(); }}>{loading ? "刷新中…" : "刷新列表"}</Button>
      </header>
      {loading && !data ? <LoadingBlock label="正在读取限流封禁列表" /> : rows.length === 0 ? (
        <EmptyState title="当前没有限流封禁" description="只有连续输错密码或触发失败限流的账号、设备才会出现在这里。" />
      ) : (
        <div className={"table-wrap " + (loading ? "is-loading" : "")}>
          <table className="ban-table">
            <thead>
              <tr>
                <th>限流类型</th>
                <th>来源</th>
                <th>账号 / 设备</th>
                <th>失败次数</th>
                <th>封禁时间（北京时间）</th>
                <th>预计解除</th>
                <th>剩余时间</th>
                <th className="align-right">操作</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ item, remaining }) => (
                <tr key={item.limiter + ":" + item.key}>
                  <td><strong>{item.limiter === "account" ? "账号限流" : "设备限流"}</strong></td>
                  <td>{item.scope}</td>
                  <td><code title={item.subject}>{displaySubject(item)}</code></td>
                  <td>{item.failures} / {item.maxFailures}</td>
                  <td>{formatBeijingDateTime(item.lockedAt)}</td>
                  <td>{formatBeijingDateTime(item.lockedUntil)}</td>
                  <td><strong>{remaining > 0 ? formatRemaining(remaining) : "即将解除"}</strong></td>
                  <td>
                    <div className="row-actions row-actions--right">
                      {canUnlock ? (
                        <button className="ban-unban-button" type="button" onClick={() => setTarget(item)}>手动解除</button>
                      ) : <span className="readonly-badge"><i />仅查看</span>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {target && (
        <Modal eyebrow="UNLOCK RATE LIMIT" title="确认手动解除限流封禁" onClose={busy ? () => undefined : () => setTarget(null)}>
          <div className="unban-summary">
            <span>解</span>
            <div>
              <strong>{target.scope} · {target.limiter === "account" ? "账号" : "设备"} {displaySubject(target)}</strong>
              <small>当前失败次数：{target.failures} / {target.maxFailures}，预计解除时间：{formatBeijingDateTime(target.lockedUntil)}</small>
            </div>
          </div>
          <p className="unban-notice">解除后会立即清空该条限流记录，玩家可马上重新尝试登录或取票；不会解除游戏账号封禁，也不会修改账号密码。</p>
          <div className="form-actions">
            <Button type="button" variant="secondary" disabled={busy} onClick={() => setTarget(null)}>取消</Button>
            <Button type="button" disabled={busy} onClick={() => { void unlock(); }}>{busy ? "正在解除…" : "确认解除"}</Button>
          </div>
        </Modal>
      )}
    </section>
  );
}
