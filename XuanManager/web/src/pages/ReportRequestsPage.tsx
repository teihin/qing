import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "../api";
import { EmptyState, LoadingBlock, PageHeader } from "../components/ui";
import { formatBeijingDateTime } from "../time";
import type {
  ReportRequestDetail,
  ReportRequestListItem,
  ReportRequestListResponse,
  RoomRecordCard,
  RoomRecordRoundPlayer,
} from "../types";

const scoreFormatter = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 });

export default function ReportRequestsPage({ notify }: { notify: (message: string, kind?: "success" | "error") => void }) {
  const [view, setView] = useState<"list" | "detail">("list");
  const [list, setList] = useState<ReportRequestListResponse | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [draftFilters, setDraftFilters] = useState({ keyword: "", dateFrom: "", dateTo: "" });
  const [filters, setFilters] = useState({ keyword: "", dateFrom: "", dateTo: "" });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ReportRequestDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadList = useCallback(async () => {
    setListLoading(true);
    const params = new URLSearchParams({ page: String(page), pageSize: "20" });
    if (filters.keyword) params.set("keyword", filters.keyword);
    if (filters.dateFrom) params.set("dateFrom", filters.dateFrom);
    if (filters.dateTo) params.set("dateTo", filters.dateTo);
    try {
      setList(await api<ReportRequestListResponse>(`/api/game/report-requests?${params.toString()}`));
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "举报申请列表加载失败", "error");
    } finally {
      setListLoading(false);
    }
  }, [filters, notify, page]);

  useEffect(() => { void loadList(); }, [loadList]);

  const openDetail = useCallback(async (id: number) => {
    setSelectedId(id);
    setDetail(null);
    setDetailLoading(true);
    setView("detail");
    window.scrollTo({ top: 0, behavior: "smooth" });
    try {
      setDetail(await api<ReportRequestDetail>(`/api/game/report-requests/${id}`));
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "举报申请详情加载失败", "error");
      setView("list");
      setSelectedId(null);
    } finally {
      setDetailLoading(false);
    }
  }, [notify]);

  const backToList = useCallback(() => {
    setView("list");
    setSelectedId(null);
    setDetail(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  const submitFilters = () => {
    setPage(1);
    setFilters({
      keyword: draftFilters.keyword.trim(),
      dateFrom: draftFilters.dateFrom,
      dateTo: draftFilters.dateTo,
    });
  };
  const resetFilters = () => {
    const empty = { keyword: "", dateFrom: "", dateTo: "" };
    setDraftFilters(empty);
    setFilters(empty);
    setPage(1);
  };

  if (view === "detail") {
    return (
      <div className="page-stack">
        <PageHeader
          eyebrow="REPORT REQUESTS / DETAIL"
          title={selectedId != null ? `举报申请 #${selectedId}` : "举报申请详情"}
          description="查看被举报玩家、这一局所有玩家的手牌、开牌/弃牌状态与文字牌谱，核对是否存在伙牌行为。"
          actions={<div className="room-record-header-actions"><button type="button" onClick={backToList}>← 返回举报申请</button><span className="readonly-badge"><i />举报只读</span></div>}
        />
        {detailLoading && <section className="panel"><LoadingBlock label="正在读取举报详情与牌谱" /></section>}
        {detail && <ReportDetail detail={detail} notify={notify} />}
      </div>
    );
  }

  const totalPages = Math.max(1, Math.ceil((list?.total ?? 0) / (list?.pageSize ?? 20)));
  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="REPORT REQUESTS"
        title="举报申请"
        description="查看所有用户提交的伙牌举报，点击任意记录查看房间号、当局所有玩家、被举报玩家、手牌与文字牌谱。"
        actions={<span className="readonly-badge"><i />举报只读</span>}
      />
      <section className="panel room-list-filter">
        <div className="room-list-filter__copy"><span>REPORT DIRECTORY</span><strong>筛选举报记录</strong><p>支持举报人/被举报人的玩家 ID 或昵称、房间号、举报描述，以及提交日期范围。</p></div>
        <form onSubmit={(event) => { event.preventDefault(); submitFilters(); }}>
          <label className="room-list-keyword"><span>玩家 / 房间号 / 描述</span><input value={draftFilters.keyword} onChange={(event) => setDraftFilters((value) => ({ ...value, keyword: event.target.value }))} placeholder="玩家ID、昵称、房间号或举报内容" autoComplete="off" /></label>
          <label><span>开始日期</span><input type="date" value={draftFilters.dateFrom} onChange={(event) => setDraftFilters((value) => ({ ...value, dateFrom: event.target.value }))} /></label>
          <label><span>结束日期</span><input type="date" value={draftFilters.dateTo} onChange={(event) => setDraftFilters((value) => ({ ...value, dateTo: event.target.value }))} /></label>
          <div className="room-list-filter__actions"><button type="button" onClick={resetFilters}>重置</button><button type="submit">查询举报</button></div>
        </form>
      </section>
      <section className="panel room-list-panel">
        <div className="toolbar"><div><strong>举报记录列表</strong><span>按提交时间倒序排列，点击任意一条查看本局详细牌面与牌谱</span></div><span className="toolbar__count">共 {list?.total ?? 0} 条举报</span></div>
        {listLoading ? <LoadingBlock label="正在读取举报申请列表" /> : !list || list.items.length === 0 ? <EmptyState title="没有找到举报记录" description="请调整玩家、房间号或日期条件后重新查询。" /> : <ReportRequestTable items={list.items} onOpen={(id) => void openDetail(id)} />}
        <footer className="table-pagination"><span>第 {page} / {totalPages} 页，每页最多 20 条举报</span><div><button type="button" disabled={page <= 1 || listLoading} onClick={() => setPage((value) => value - 1)}>上一页</button><strong>{page} / {totalPages}</strong><button type="button" disabled={page >= totalPages || listLoading} onClick={() => setPage((value) => value + 1)}>下一页</button></div></footer>
      </section>
    </div>
  );
}

function ReportRequestTable({ items, onOpen }: { items: ReportRequestListItem[]; onOpen: (id: number) => void }) {
  return (
    <div className="table-wrap">
      <table className="room-record-list-table report-request-table">
        <thead>
          <tr><th>提交时间</th><th>房间 / 局数</th><th>举报人</th><th>被举报玩家</th><th>举报描述</th><th>操作</th></tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id} className="room-record-list-row" tabIndex={0} onClick={() => onOpen(item.id)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onOpen(item.id); } }} aria-label={`查看举报申请 ${item.id}`}>
              <td><strong>#{item.id}</strong><small className="cell-subtitle">{formatBeijingDateTime(item.createdAt)}</small></td>
              <td><strong className="room-list-id">{item.roomId || "未记录"}</strong><small className="cell-subtitle">第 {item.round} 局</small></td>
              <td><strong>{item.reporterName || "未设置昵称"}</strong><small className="cell-subtitle">ID {item.reporterId || "—"}</small></td>
              <td>{item.reportedPlayers.length === 0 ? <span className="room-club-missing">未记录</span> : <div className="report-name-chips">{item.reportedPlayers.map((player) => <span key={player.playerId} className="report-name-chip" title={`ID ${player.playerId}`}>{player.playerName || player.playerId}</span>)}</div>}</td>
              <td><p className="report-description-cell">{item.description || "（空）"}</p></td>
              <td><button type="button" onClick={(event) => { event.stopPropagation(); onOpen(item.id); }}>查看详情</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ReportDetail({ detail, notify }: { detail: ReportRequestDetail; notify: (message: string, kind?: "success" | "error") => void }) {
  const report = detail.report;
  const reportedIds = useMemo(() => new Set(report.reportedPlayerIds), [report.reportedPlayerIds]);
  const textLog = useMemo(() => detail.textLog.join("\n"), [detail.textLog]);

  const copyLog = async () => {
    if (!textLog) return;
    try {
      await navigator.clipboard.writeText(textLog);
      notify("文字牌谱已复制", "success");
    } catch {
      notify("复制失败，请手动选择牌谱文本复制", "error");
    }
  };

  return (
    <>
      <section className="panel report-detail-summary">
        <div className="toolbar">
          <div><strong>举报信息</strong><span>用户提交的伙牌举报内容与玩家信息</span></div>
          <span className="toolbar__count">#{report.id}</span>
        </div>
        <div className="report-detail-grid">
          <div><span>提交时间（北京时间）</span><strong>{formatBeijingDateTime(report.createdAt) || "—"}</strong></div>
          <div><span>举报人</span><strong>{report.reporterName || "未设置昵称"}</strong><small>ID {report.reporterId || "—"}</small></div>
          <div><span>房间号</span><strong>{report.roomId || "—"}</strong>{report.roomId && <button type="button" className="report-link-button" onClick={() => { window.location.hash = `#/game/room-records?roomId=${encodeURIComponent(report.roomId)}`; }}>查看房间战绩 →</button>}</div>
          <div><span>局数</span><strong>第 {report.round} 局</strong><small>{detail.roomName || detail.room?.roomName || "未记录房间名"}</small></div>
          <div><span>被举报玩家（{report.reportedPlayerIds.length} 人）</span><div className="report-name-chips">{report.reportedPlayers.length === 0 ? <span className="room-club-missing">未记录</span> : report.reportedPlayers.map((player) => <span key={player.playerId} className="report-name-chip report-name-chip--reported" title={`ID ${player.playerId}`}>{player.playerName || player.playerId}</span>)}</div></div>
          <div className="report-detail-description"><span>举报描述</span><p>{report.description || "（空）"}</p></div>
        </div>
      </section>

      <section className="panel room-round-panel">
        <div className="toolbar">
          <div><strong>本局所有玩家手牌</strong><span>共 {detail.players.length} 人；牌下黄线为起手牌、红线为最后一张补牌，口径与客户端牌局回顾一致</span></div>
          <span className="toolbar__count">{report.reportedPlayerIds.length} 人被举报</span>
        </div>
        {detail.players.length === 0 ? <EmptyState title="没有找到这一局的手牌记录" description="该局可能已超过战绩保存期限，或房间战绩记录不存在。" /> : (
          <div className="room-round-player-grid report-player-grid">
            {detail.players.map((player) => (
              <ReportPlayerCard key={player.id} player={player} reported={reportedIds.has(player.playerId)} />
            ))}
          </div>
        )}
      </section>

      <section className="panel report-log-panel">
        <div className="toolbar">
          <div><strong>文字牌谱</strong><span>按服务器记录的操作轮次、时间顺序生成，可直接复制给其他管理员核对</span></div>
          <div className="report-log-actions"><span className="toolbar__count">{detail.actions.length} 次操作</span><button type="button" disabled={!textLog} onClick={() => void copyLog()}>复制牌谱</button></div>
        </div>
        {textLog ? <pre className="report-text-log">{textLog}</pre> : <EmptyState title="本局没有文字牌谱" description="服务器没有保存这一局的下注操作日志。" />}
      </section>
    </>
  );
}

function ReportPlayerCard({ player, reported }: { player: RoomRecordRoundPlayer; reported: boolean }) {
  const arranged = player.cards.length > 0 ? player.cards : player.dealtCards;
  const underlines = cardUnderlines(player, arranged);
  const dealtDiffers = player.dealtCards.length > 0 && cardKey(player.dealtCards) !== cardKey(arranged);
  return (
    <article className={`round-player-card round-player-card--${player.result} ${reported ? "report-player-card--reported" : ""}`}>
      <header>
        <div>
          <span className="round-player-seat">{player.seat + 1} 号位</span>
          <strong>{player.playerName || "未设置昵称"} {reported && <em className="report-flag">被举报</em>}</strong>
          <small>ID {player.playerId}</small>
        </div>
        <div>
          <span className="round-player-role">{player.role || "未记录身份"}</span>
          <strong className={`room-score room-score--${player.result}`}>{formatScore(player.score)}</strong>
        </div>
      </header>
      <div className="round-player-state">
        <span>{player.state || "未记录结果"}</span>
        <span>下注 {scoreFormatter.format(player.betScore)}</span>
        <span>芒果 {formatScore(player.mangoScore)}</span>
        {player.mangoNet !== 0 && <span>芒果净 {formatScore(player.mangoNet)}</span>}
        {player.remainingMango !== 0 && <span>剩余芒果 {player.remainingMango}</span>}
        <span className={`room-score room-score--${scoreTone(player.poolScore)}`}>奖池 {formatScore(player.poolScore)}</span>
      </div>
      <ReportCardGroups cards={arranged} underlines={underlines} label={arranged.length === 4 ? "结算牌组" : "已记录牌面"} />
      {dealtDiffers && <ReportCardGroups cards={player.dealtCards} label="完整发牌" compact />}
    </article>
  );
}

function ReportCardGroups({ cards, underlines = [], label, compact = false }: { cards: RoomRecordCard[]; underlines?: Array<"yellow" | "red" | null>; label: string; compact?: boolean }) {
  if (cards.length === 0) return <div className="room-card-empty">没有保存牌面</div>;
  const groups = cards.length === 4 ? [cards.slice(0, 2), cards.slice(2, 4)] : [cards];
  let flatIndex = 0;
  return (
    <div className={`room-card-groups report-card-groups ${compact ? "is-compact" : ""}`}>
      <small>{label}</small>
      <div>
        {groups.map((group, index) => (
          <div className="room-card-pair" key={index}>
            {group.map((card, cardIndex) => {
              const underline = underlines[flatIndex] ?? null;
              flatIndex += 1;
              return (
                <span className="report-card-cell" key={`${card.suit}-${card.rank}-${cardIndex}`}>
                  <PlayingCard card={card} />
                  {underline === "yellow" && <i className="report-card-line report-card-line--yellow" title="起手牌" />}
                  {underline === "red" && <i className="report-card-line report-card-line--red" title="最后一张补牌" />}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

function PlayingCard({ card }: { card: RoomRecordCard }) {
  const suits = [
    { symbol: "♦", name: "方块", red: true }, { symbol: "♣", name: "梅花", red: false },
    { symbol: "♥", name: "红桃", red: true }, { symbol: "♠", name: "黑桃", red: false },
    { symbol: "★", name: "大王", red: true },
  ];
  const suit = suits[card.suit] ?? { symbol: "?", name: "未知", red: false };
  const rank = card.suit === 4 ? "王" : card.rank === 1 ? "A" : card.rank === 11 ? "J" : card.rank === 12 ? "Q" : card.rank === 13 ? "K" : String(card.rank);
  return <span className={`playing-card ${suit.red ? "is-red" : ""}`} title={`${suit.name}${rank}`}><strong>{rank}</strong><b>{suit.symbol}</b></span>;
}

function cardUnderlines(player: RoomRecordRoundPlayer, arranged: RoomRecordCard[]): Array<"yellow" | "red" | null> {
  if (arranged.length < 4 || isClosedState(player.state)) return [];
  const firstTwo = player.dealtCards.slice(0, 2);
  const lastCard = player.dealtCards.length === 4 ? player.dealtCards[3] : null;
  return arranged.map((card) => {
    if (lastCard && cardKey([lastCard]) === cardKey([card])) return "red";
    if (firstTwo.some((one) => cardKey([one]) === cardKey([card]))) return "yellow";
    return null;
  });
}

function isClosedState(state: string) {
  return state === "弃牌" || state === "关牌" || state === "休牌";
}

function cardKey(cards: RoomRecordCard[]) { return cards.map((card) => `${card.suit}-${card.rank}`).join("|"); }
function scoreTone(value: number) { return value > 0 ? "win" : value < 0 ? "loss" : "draw"; }
function formatScore(value: number) {
  if (value > 0) return `+${scoreFormatter.format(value)}`;
  if (value < 0) return `−${scoreFormatter.format(Math.abs(value))}`;
  return "0";
}
