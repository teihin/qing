import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, jsonBody } from "../api";
import { Button, EmptyState, LoadingBlock, Modal } from "./ui";
import type {
  ClubMemberCleanupItem,
  ClubMemberCleanupKickResponse,
  ClubMemberCleanupKickResult,
  ClubMemberCleanupResponse,
  ClubMemberCleanupSearchResponse,
} from "../types";

const roleLabels: Record<string, string> = { owner: "群主", agent: "代理", member: "成员" };
const integerFormatter = new Intl.NumberFormat("zh-CN");
/** 单次请求后端最多处理 30 人；前端按俱乐部每批 30 人依次提交，避免 30 秒写超时。 */
const KICK_BATCH_SIZE = 30;

function errorMessage(reason: unknown, fallback: string): string {
  return reason instanceof ApiError ? reason.message : fallback;
}

function fenText(fen: number): string {
  return `${(fen / 100).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} 元`;
}

function itemKey(item: { clubId: string; playerId: string }): string {
  return `${item.clubId}:${item.playerId}`;
}

function inactiveText(item: ClubMemberCleanupItem): string {
  if (item.neverLoggedIn) return "从未登录";
  if (item.inactiveDays === null || item.inactiveDays === undefined) return "—";
  return `${item.inactiveDays} 天`;
}

/** 踢出该成员时会被清空的资产（用于勾选确认弹窗）。 */
function assetWarnings(item: ClubMemberCleanupItem): string[] {
  const parts: string[] = [];
  if (item.clubGold !== 0) parts.push(`俱乐部积分 ${integerFormatter.format(item.clubGold)}（将清空）`);
  if (item.quotaFen > 0) parts.push(`额度 ${fenText(item.quotaFen)}（将清空，退回上级）`);
  if (item.stone > 0) parts.push(`钻石 ${integerFormatter.format(item.stone)} 颗（将清空）`);
  return parts;
}

function hasAssets(item: ClubMemberCleanupItem): boolean {
  return item.clubGold !== 0 || item.quotaFen > 0 || item.stone > 0;
}

export default function ClubMemberCleanupModal({
  scopeType,
  targetId,
  targetName,
  can,
  notify,
  onClose,
  onChanged,
}: {
  scopeType: "club" | "union";
  targetId: string;
  targetName?: string;
  can: (permission: string) => boolean;
  notify: (message: string, kind?: "success" | "error") => void;
  onClose: () => void;
  onChanged?: () => void;
}) {
  const canKick = can("game.club.member_kick");
  const canLoad = can(scopeType === "club" ? "game.club.view" : "game.union.view");
  const [daysInput, setDaysInput] = useState("3");
  const [loadedDays, setLoadedDays] = useState(3);
  const [data, setData] = useState<ClubMemberCleanupResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [clubFilter, setClubFilter] = useState("");
  const [pending, setPending] = useState<{ items: ClubMemberCleanupItem[]; label: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [results, setResults] = useState<ClubMemberCleanupKickResult[]>([]);
  const [searchKeyword, setSearchKeyword] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchData, setSearchData] = useState<ClubMemberCleanupSearchResponse | null>(null);
  const [searchError, setSearchError] = useState("");

  const load = useCallback(async (forDays: number) => {
    if (!canLoad) {
      setLoadError("当前角色没有查看成员清理的权限");
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError("");
    try {
      const path = scopeType === "club"
        ? `/api/game/clubs/${encodeURIComponent(targetId)}/member-cleanup?days=${forDays}`
        : `/api/game/unions/${encodeURIComponent(targetId)}/member-cleanup?days=${forDays}`;
      const result = await api<ClubMemberCleanupResponse>(path);
      setData(result);
      setLoadedDays(result.days);
      setDaysInput(String(result.days));
      setSelected(new Set());
      setPending(null);
      setClubFilter("");
    } catch (reason) {
      setLoadError(errorMessage(reason, "俱乐部成员清理数据加载失败"));
    } finally {
      setLoading(false);
    }
  }, [canLoad, scopeType, targetId]);

  useEffect(() => {
    void load(3);
  }, [load]);

  const applyDays = () => {
    const value = Number(daysInput);
    if (!Number.isInteger(value) || value < 1 || value > 3650) {
      notify("未登录天数必须是 1 到 3650 之间的整数", "error");
      return;
    }
    void load(value);
  };

  const allItems = useMemo(() => {
    if (!data) return [];
    return [...data.category1, ...data.category2];
  }, [data]);

  const visibleCategory1 = useMemo(() => {
    if (!data) return [];
    return clubFilter === "" ? data.category1 : data.category1.filter((item) => item.clubId === clubFilter);
  }, [data, clubFilter]);
  const visibleCategory2 = useMemo(() => {
    if (!data) return [];
    return clubFilter === "" ? data.category2 : data.category2.filter((item) => item.clubId === clubFilter);
  }, [data, clubFilter]);

  const cat1Kickable = useMemo(() => visibleCategory1.filter((item) => item.kickable), [visibleCategory1]);
  const selectedItems = useMemo(() => {
    const wanted = new Set(selected);
    return allItems.filter((item) => wanted.has(itemKey(item)));
  }, [allItems, selected]);

  const toggleItem = (item: ClubMemberCleanupItem) => {
    if (!item.kickable) return;
    setSelected((prev) => {
      const next = new Set(prev);
      const key = itemKey(item);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const toggleGroup = (items: ClubMemberCleanupItem[], checked: boolean) => {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const item of items) {
        if (!item.kickable) continue;
        if (checked) next.add(itemKey(item));
        else next.delete(itemKey(item));
      }
      return next;
    });
  };

  const requestKick = (items: ClubMemberCleanupItem[], label: string) => {
    if (!canKick) {
      notify("当前角色没有踢出俱乐部成员的权限", "error");
      return;
    }
    const targets = items.filter((item) => item.kickable);
    if (targets.length === 0) {
      notify("没有可踢出的成员", "error");
      return;
    }
    setResults([]);
    setPending({ items: targets, label });
  };

  const confirmKick = async () => {
    if (!pending || busy) return;
    const targets = pending.items;
    const total = targets.length;
    setBusy(true);
    setProgress(`准备踢出 0/${total}…`);
    const collected: ClubMemberCleanupKickResult[] = [];
    let done = 0;
    try {
      // 按俱乐部归组，每批最多 KICK_BATCH_SIZE 人依次提交；任何一批失败都记为失败行，不影响其它批。
      const groups = new Map<string, ClubMemberCleanupItem[]>();
      for (const item of targets) {
        const group = groups.get(item.clubId) ?? [];
        group.push(item);
        groups.set(item.clubId, group);
      }
      for (const [clubId, groupItems] of groups) {
        for (let start = 0; start < groupItems.length; start += KICK_BATCH_SIZE) {
          const chunk = groupItems.slice(start, start + KICK_BATCH_SIZE);
          setProgress(`正在踢出 ${done}/${total}…`);
          try {
            const response = await api<ClubMemberCleanupKickResponse>(
              `/api/game/clubs/${encodeURIComponent(clubId)}/member-cleanup/kick`,
              {
                method: "POST",
                ...jsonBody({ userIds: chunk.map((item) => item.playerId), mode: "selected", confirm: true }),
              },
            );
            collected.push(...response.results);
            const returned = new Set(response.results.map((row) => row.userId));
            for (const item of chunk) {
              if (!returned.has(item.playerId)) {
                collected.push({ userId: item.playerId, name: item.name, ok: false, message: "游戏服未返回该成员结果", pointsCleared: 0, stoneCleared: 0, quotaFen: item.quotaFen });
              }
            }
          } catch (reason) {
            const message = errorMessage(reason, "踢出请求失败");
            for (const item of chunk) {
              collected.push({ userId: item.playerId, name: item.name, ok: false, message, pointsCleared: 0, stoneCleared: 0, quotaFen: item.quotaFen });
            }
          }
          done += chunk.length;
          setProgress(`正在踢出 ${done}/${total}…`);
        }
      }
    } finally {
      setBusy(false);
      setProgress("");
      setPending(null);
      setResults(collected);
      const succeeded = collected.filter((row) => row.ok).length;
      const failed = collected.length - succeeded;
      notify(failed > 0 ? `已踢出 ${succeeded} 人，失败 ${failed} 人` : `已踢出 ${succeeded} 人`, failed > 0 ? "error" : "success");
      await load(loadedDays);
      onChanged?.();
    }
  };

  const searchClubId = scopeType === "club" ? targetId : clubFilter;

  const changeClubFilter = (next: string) => {
    setClubFilter(next);
    setSelected(new Set());
    setSearchKeyword("");
    setSearchData(null);
    setSearchError("");
  };

  const doSearch = async () => {
    const keyword = searchKeyword.trim();
    if (keyword === "" || searching || searchClubId === "") return;
    setSearching(true);
    setSearchError("");
    setSearchData(null);
    try {
      const result = await api<ClubMemberCleanupSearchResponse>(
        `/api/game/clubs/${encodeURIComponent(searchClubId)}/member-cleanup/search?keyword=${encodeURIComponent(keyword)}`,
      );
      setSearchData(result);
    } catch (reason) {
      setSearchError(errorMessage(reason, "搜索账号失败"));
    } finally {
      setSearching(false);
    }
  };

  const title = `${targetName || targetId} · 成员清理`;
  const loadErrorMessage = !canLoad ? "当前角色没有查看成员清理的权限" : loadError;
  const summary = data?.summary;
  const showClubColumn = scopeType === "union" && (data?.clubs.length ?? 0) > 1 && clubFilter === "";

  const renderItemCells = (item: ClubMemberCleanupItem) => (
    <>
      <td>
        <strong>{item.name || item.playerId}</strong>
        <small className="club-cleanup__sub">ID {item.playerId}{item.accountName && item.accountName !== item.playerId ? ` · 账号 ${item.accountName}` : ""}</small>
      </td>
      {showClubColumn ? <td>{item.clubName || item.clubId}</td> : null}
      <td>{roleLabels[item.role] ?? item.role}</td>
      <td>
        {item.neverLoggedIn ? <span className="club-cleanup__warn">从未登录</span> : (item.lastLoginAt || "—")}
      </td>
      <td>{item.neverLoggedIn ? "—" : inactiveText(item)}</td>
      <td>{item.hasGameRecord ? `${integerFormatter.format(item.gameRecordCount)} 条` : "无"}</td>
      <td>{integerFormatter.format(item.clubGold)}</td>
      <td>{item.quotaFen > 0 ? fenText(item.quotaFen) : "—"}</td>
      <td>{item.stone > 0 ? `${integerFormatter.format(item.stone)} 颗` : "—"}</td>
      <td>
        {item.kickable ? (
          hasAssets(item) ? <span className="club-cleanup__assets">踢出将清空：{assetWarnings(item).map((text) => text.replace("（将清空）", "").replace("（将清空，退回上级）", "")).join("、")}</span> : <span className="club-cleanup__ok">可清理</span>
        ) : (
          <span className="club-cleanup__blocked">{item.kickBlockedReason || "不可踢出"}</span>
        )}
      </td>
    </>
  );

  return (
    <Modal title={title} eyebrow={scopeType === "club" ? `CLUB ${targetId}` : `UNION ${targetId}`} onClose={onClose} xwide>
      {loading && !data ? (
        <LoadingBlock label="正在读取俱乐部成员清理数据" />
      ) : !data ? (
        <EmptyState title="成员清理数据无法显示" description={loadErrorMessage || "请关闭后重试。"} />
      ) : (
        <div className="club-cleanup">
          <div className="club-cleanup__summary">
            <div><span>总成员</span><strong>{summary?.totalMembers ?? 0}</strong></div>
            <div><span>超过 {loadedDays} 天未登录</span><strong>{summary?.inactiveCount ?? 0}</strong></div>
            <div><span>第一类 · 疑似无效</span><strong>{summary?.category1Count ?? 0}<small>可清理 {summary?.kickableCategory1Count ?? 0}</small></strong></div>
            <div><span>第二类 · 有游戏记录/积分</span><strong>{summary?.category2Count ?? 0}</strong></div>
          </div>

          <div className="club-cleanup__toolbar">
            <label>
              未登录超过
              <input
                type="number"
                min={1}
                max={3650}
                value={daysInput}
                disabled={busy}
                onChange={(event) => setDaysInput(event.target.value)}
                onKeyDown={(event) => { if (event.key === "Enter") applyDays(); }}
              />
              天
            </label>
            <Button type="button" variant="secondary" disabled={loading || busy} onClick={applyDays}>刷新筛选</Button>
            <span className="club-cleanup__meta">数据时间 {data.loadedAt}（北京时间）</span>
            <span className="club-cleanup__spacer" />
            <Button type="button" variant="danger" disabled={!canKick || busy || selectedItems.length === 0} onClick={() => requestKick(selectedItems, "踢出所选")} title={canKick ? "踢出所有已勾选的可清理账号" : "当前角色没有踢出俱乐部成员的权限"}>
              踢出所选（{selectedItems.length}）
            </Button>
          </div>
          {loadErrorMessage && <p className="club-cleanup__error">{loadErrorMessage}</p>}
          {!canKick && <p className="club-cleanup__hint">当前角色只有查看权限；踢出成员需要「踢出俱乐部成员」权限。</p>}
          {progress && <p className="club-cleanup__progress">{progress}</p>}

          {pending && (
            <div className="club-cleanup__confirm" role="alert">
              <strong>{pending.label}：确认踢出 {pending.items.length} 人？</strong>
              <ul>
                {pending.items.map((item) => {
                  const warnings = assetWarnings(item);
                  return (
                    <li key={itemKey(item)}>
                      {scopeType === "union" ? `[${item.clubName || item.clubId}] ` : ""}{item.name || item.playerId}（ID {item.playerId}，{roleLabels[item.role] ?? item.role}）：
                      {warnings.length > 0 ? <b> {warnings.join("、")}</b> : " 无积分、无额度、无钻石"}
                    </li>
                  );
                })}
              </ul>
              <p className="club-cleanup__hint">
                踢出不可撤销：有俱乐部积分或额度的成员会先清空积分（额度退回上级），有钻石的会清空钻石；踢出失败会尝试恢复已清空的积分与钻石。
              </p>
              <div className="club-cleanup__confirm-actions">
                <Button type="button" variant="secondary" disabled={busy} onClick={() => setPending(null)}>取消</Button>
                <Button type="button" variant="danger" disabled={busy} onClick={() => void confirmKick()}>
                  {busy ? "正在踢出…" : `确认踢出 ${pending.items.length} 人`}
                </Button>
              </div>
            </div>
          )}

          {results.length > 0 && (
            <div className="club-cleanup__results">
              <strong>
                上次踢出结果：成功 {results.filter((row) => row.ok).length} 人，失败 {results.filter((row) => !row.ok).length} 人
              </strong>
              <ul>
                {results.map((row) => (
                  <li key={row.userId} className={row.ok ? "is-ok" : "is-fail"}>
                    {row.ok ? "✓" : "✗"} {row.name || row.userId}（ID {row.userId}）：{row.message}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {scopeType === "union" && (data.clubs.length > 1) && (
            <div className="club-cleanup__clubs">
              <button type="button" className={clubFilter === "" ? "is-active" : ""} onClick={() => changeClubFilter("")}>全部俱乐部（{data.clubs.length}）</button>
              {data.clubs.map((club) => (
                <button key={club.clubId} type="button" className={clubFilter === club.clubId ? "is-active" : ""} onClick={() => changeClubFilter(club.clubId)}>
                  {club.name || club.clubId}（{club.inactiveCount}/{club.memberCount}）
                </button>
              ))}
            </div>
          )}

          <section className="club-cleanup__section">
            <header className="club-cleanup__section-head">
              <div>
                <h3>第一类 · 疑似无效账号（{visibleCategory1.length}）</h3>
                <p>同时满足：超过 {loadedDays} 天未登录、没有任何游戏记录、俱乐部积分为 0。默认列出超过 {loadedDays} 天未登录的账号；可勾选后踢出，或一键踢出全部可清理账号。</p>
              </div>
              <Button
                type="button"
                variant="danger"
                disabled={!canKick || busy || cat1Kickable.length === 0}
                onClick={() => requestKick(cat1Kickable, "一键踢出第一类")}
                title={canKick ? "踢出第一类中所有可清理的账号" : "当前角色没有踢出俱乐部成员的权限"}
              >
                一键踢出第一类（{cat1Kickable.length}）
              </Button>
            </header>
            {visibleCategory1.length === 0 ? (
              <EmptyState title="没有第一类疑似无效账号" description={`当前没有同时满足「超过 ${loadedDays} 天未登录、无游戏记录、积分为 0」的成员。`} />
            ) : (
              <div className="table-wrap">
                <table className="club-cleanup__table">
                  <thead>
                    <tr>
                      <th>
                        <input
                          type="checkbox"
                          aria-label="全选第一类可清理账号"
                          checked={cat1Kickable.length > 0 && cat1Kickable.every((item) => selected.has(itemKey(item)))}
                          disabled={!canKick || cat1Kickable.length === 0}
                          onChange={(event) => toggleGroup(visibleCategory1, event.target.checked)}
                        />
                      </th>
                      <th>玩家 / 账号</th>
                      {showClubColumn ? <th>俱乐部</th> : null}
                      <th>角色</th>
                      <th>最后登录</th>
                      <th>未登录</th>
                      <th>游戏记录</th>
                      <th>俱乐部积分</th>
                      <th>额度</th>
                      <th>钻石</th>
                      <th>状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibleCategory1.map((item) => (
                      <tr key={itemKey(item)} className={item.kickable ? "" : "is-blocked"}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`选择 ${item.name || item.playerId}`}
                            checked={selected.has(itemKey(item))}
                            disabled={!canKick || !item.kickable}
                            onChange={() => toggleItem(item)}
                          />
                        </td>
                        {renderItemCells(item)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="club-cleanup__section">
            <header className="club-cleanup__section-head">
              <div>
                <h3>第二类 · 有游戏记录或有积分（{visibleCategory2.length}）</h3>
                <p>超过 {loadedDays} 天未登录，但以前登录过、打过游戏（有游戏记录）或账号还有积分；单独列在后面，供客服逐个排查后再决定是否踢出。</p>
              </div>
            </header>
            {visibleCategory2.length === 0 ? (
              <EmptyState title="没有第二类待排查账号" description="当前没有「超期未登录但有游戏记录或积分」的成员。" />
            ) : (
              <div className="table-wrap">
                <table className="club-cleanup__table">
                  <thead>
                    <tr>
                      <th>
                        <input
                          type="checkbox"
                          aria-label="全选第二类可踢出账号"
                          checked={visibleCategory2.some((item) => item.kickable) && visibleCategory2.filter((item) => item.kickable).every((item) => selected.has(itemKey(item)))}
                          disabled={!canKick || !visibleCategory2.some((item) => item.kickable)}
                          onChange={(event) => toggleGroup(visibleCategory2, event.target.checked)}
                        />
                      </th>
                      <th>玩家 / 账号</th>
                      {showClubColumn ? <th>俱乐部</th> : null}
                      <th>角色</th>
                      <th>最后登录</th>
                      <th>未登录</th>
                      <th>最近游戏</th>
                      <th>游戏记录</th>
                      <th>俱乐部积分</th>
                      <th>额度</th>
                      <th>钻石</th>
                      <th>状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibleCategory2.map((item) => (
                      <tr key={itemKey(item)} className={item.kickable ? "" : "is-blocked"}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`选择 ${item.name || item.playerId}`}
                            checked={selected.has(itemKey(item))}
                            disabled={!canKick || !item.kickable}
                            onChange={() => toggleItem(item)}
                          />
                        </td>
                        <td>
                          <strong>{item.name || item.playerId}</strong>
                          <small className="club-cleanup__sub">ID {item.playerId}{item.accountName && item.accountName !== item.playerId ? ` · 账号 ${item.accountName}` : ""}</small>
                        </td>
                        {showClubColumn ? <td>{item.clubName || item.clubId}</td> : null}
                        <td>{roleLabels[item.role] ?? item.role}</td>
                        <td>{item.neverLoggedIn ? <span className="club-cleanup__warn">从未登录</span> : (item.lastLoginAt || "—")}</td>
                        <td>{item.neverLoggedIn ? "—" : inactiveText(item)}</td>
                        <td>{item.lastGameAt || "—"}</td>
                        <td>{item.hasGameRecord ? `${integerFormatter.format(item.gameRecordCount)} 条` : "无"}</td>
                        <td>{integerFormatter.format(item.clubGold)}</td>
                        <td>{item.quotaFen > 0 ? fenText(item.quotaFen) : "—"}</td>
                        <td>{item.stone > 0 ? `${integerFormatter.format(item.stone)} 颗` : "—"}</td>
                        <td>
                          {item.kickable ? (
                            hasAssets(item) ? <span className="club-cleanup__assets">踢出将清空：{assetWarnings(item).map((text) => text.replace("（将清空）", "").replace("（将清空，退回上级）", "")).join("、")}</span> : <span className="club-cleanup__ok">可清理</span>
                          ) : (
                            <span className="club-cleanup__blocked">{item.kickBlockedReason || "不可踢出"}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {searchClubId !== "" && (
            <section className="club-cleanup__section">
              <header className="club-cleanup__section-head">
                <div>
                  <h3>第三类 · 搜索任意账号踢出俱乐部</h3>
                  <p>按玩家 ID、昵称或登录账号搜索本俱乐部的任意成员（不限于超期未登录）；有积分、额度或钻石的会在踢出前提示清空。{scopeType === "union" ? `当前搜索俱乐部：${(data.clubs.find((club) => club.clubId === searchClubId)?.name) || searchClubId}。` : ""}</p>
                </div>
              </header>
              <div className="club-cleanup__search">
                <input
                  type="text"
                  value={searchKeyword}
                  placeholder="输入玩家 ID、昵称或登录账号"
                  disabled={searching || busy}
                  onChange={(event) => setSearchKeyword(event.target.value)}
                  onKeyDown={(event) => { if (event.key === "Enter") void doSearch(); }}
                />
                <Button type="button" variant="secondary" disabled={searching || busy || searchKeyword.trim() === ""} onClick={() => void doSearch()}>
                  {searching ? "搜索中…" : "搜索"}
                </Button>
              </div>
              {searchError && <p className="club-cleanup__error">{searchError}</p>}
              {searchData && (
                <div className="club-cleanup__search-result">
                  {searchData.members.length === 0 && searchData.others.length === 0 && (
                    <EmptyState title="没有找到匹配的账号" description="请确认玩家 ID、昵称或登录账号是否正确。" />
                  )}
                  {searchData.members.length > 0 && (
                    <div className="table-wrap">
                      <table className="club-cleanup__table">
                        <thead>
                          <tr>
                            <th>玩家 / 账号</th>
                            <th>角色</th>
                            <th>最后登录</th>
                            <th>未登录</th>
                            <th>游戏记录</th>
                            <th>俱乐部积分</th>
                            <th>额度</th>
                            <th>钻石</th>
                            <th>操作</th>
                          </tr>
                        </thead>
                        <tbody>
                          {searchData.members.map((item) => (
                            <tr key={itemKey(item)}>
                              <td>
                                <strong>{item.name || item.playerId}</strong>
                                <small className="club-cleanup__sub">ID {item.playerId}{item.accountName && item.accountName !== item.playerId ? ` · 账号 ${item.accountName}` : ""}</small>
                              </td>
                              <td>{roleLabels[item.role] ?? item.role}</td>
                              <td>{item.neverLoggedIn ? <span className="club-cleanup__warn">从未登录</span> : (item.lastLoginAt || "—")}</td>
                              <td>{item.neverLoggedIn ? "—" : inactiveText(item)}</td>
                              <td>{item.hasGameRecord ? `${integerFormatter.format(item.gameRecordCount)} 条` : "无"}</td>
                              <td>{integerFormatter.format(item.clubGold)}</td>
                              <td>{item.quotaFen > 0 ? fenText(item.quotaFen) : "—"}</td>
                              <td>{item.stone > 0 ? `${integerFormatter.format(item.stone)} 颗` : "—"}</td>
                              <td>
                                <button
                                  type="button"
                                  className="club-cleanup__kick-link"
                                  disabled={!canKick || busy || !item.kickable}
                                  title={!item.kickable ? (item.kickBlockedReason || "不可踢出") : (canKick ? "踢出该成员" : "当前角色没有踢出俱乐部成员的权限")}
                                  onClick={() => requestKick([item], `搜索账号：${item.name || item.playerId}`)}
                                >
                                  踢出俱乐部
                                </button>
                                {!item.kickable && <small className="club-cleanup__blocked">{item.kickBlockedReason}</small>}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  {searchData.others.length > 0 && (
                    <div className="club-cleanup__others">
                      <strong>以下匹配账号不在本俱乐部：</strong>
                      <ul>
                        {searchData.others.map((item) => (
                          <li key={item.playerId}>
                            {item.name || item.playerId}（ID {item.playerId}{item.accountName && item.accountName !== item.playerId ? ` · 账号 ${item.accountName}` : ""}）
                            {item.clubs.length > 0 ? ` · 当前所在俱乐部：${item.clubs.map((club) => `${club.name || club.clubId}(${club.clubId})`).join("、")}` : " · 当前不在任何俱乐部"}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </section>
          )}
        </div>
      )}
    </Modal>
  );
}
