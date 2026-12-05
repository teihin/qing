import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "../../api";
import { EmptyState, LoadingBlock } from "../../components/ui";
import { ErrorBanner, timeText } from "./shared";
import type { AutomationTable, AutomationTableCard } from "./AutomationRobotTable";
import { rankHands, type RankedHand } from "./handRank";

type PairPlan = { click: number; appliedRound: number; accepted: boolean };
type RoundRecord = { round: number; delta: number; net: number; intent: string; reason?: string; at?: string };

type TableResponse = {
  table: (AutomationTable & { nextOrder?: AutomationTableCard[]; banker?: string; pair?: PairPlan | null }) | null;
  rounds?: RoundRecord[];
  receivedAt: string | null;
};

const PHASE_LABELS: Record<string, string> = { waiting: "等待开局", playing: "对局中", settled: "本局已结算" };
const INTENT_LABELS: Record<string, string> = { win: "争赢", lose: "争输", neutral: "常规" };

// click 语义（文档 §2.3）：1~8 软模式第 N 好；11~18 严格第 N 组（按发牌顺序）；98/99 大牌/小牌最多。
function pairText(click: number): string {
  if (click >= 98) return click === 98 ? "大牌最多" : "小牌最多";
  if (click >= 11) return `严格第 ${click - 10} 组`;
  if (click === 8) return "最差（软）";
  return `第 ${click} 好（软）`;
}

const cardKey = (card: AutomationTableCard | undefined) => (Array.isArray(card) ? `${card[0]}-${card[1]}` : "");
const isRealCard = (card: AutomationTableCard | undefined) => Array.isArray(card) && card.length === 2 && !(card[0] === 0 && card[1] === 0);

// 牌面直接用客户端同一套美术（assets/resources/pk2）。
// 走 Vite 资源管线（import.meta.glob）而不是 public/：正式服只代理 /assets，裸 /cards 会被 SPA 兜底成 index.html。
const CARD_URLS: Record<string, string> = Object.fromEntries(
  Object.entries(import.meta.glob("../../assets/cards/*.png", { eager: true, query: "?url", import: "default" }) as Record<string, string>)
    .map(([path, url]) => [path.split("/").pop()!.replace(/\.png$/, ""), url]),
);

function CardFace({ card, dim = false }: { card?: AutomationTableCard; dim?: boolean }) {
  const face = isRealCard(card);
  const src = (face ? CARD_URLS[`${card![0]}_${card![1]}`] : CARD_URLS.back0) ?? CARD_URLS.back0;
  return <img
    className={`automation-card-face${dim || !face ? " is-back" : ""}`}
    src={src}
    alt={face ? `${card![0]}-${card![1]}` : "牌背"}
    loading="lazy"
    draggable={false}
  />;
}

function CardRow({ cards, hint, dim }: { cards: AutomationTableCard[]; hint: string; dim?: boolean }) {
  if (cards.length === 0) return <small className="automation-cards-hint">{hint}</small>;
  return <div className="automation-cards-row">
    {cards.map((card, index) => <CardFace key={`${cardKey(card)}-${index}`} card={card} dim={dim} />)}
  </div>;
}

// 下一局发牌顺序（已用连续对局实测）：从庄家本人开始、按座位号升序绕圈，每人每轮 1 张、共 4 轮。
// 即玩家 i 的第 k 张 = deck[k*N + i]。这里只是「没人配牌」时的原始发牌。
function nextHands(deck: AutomationTableCard[], seats: AutomationTable["seats"]): Map<string, AutomationTableCard[]> {
  const result = new Map<string, AutomationTableCard[]>();
  const order = seats.slice().sort((left, right) => (left.seat || 0) - (right.seat || 0));
  const n = order.length;
  if (n === 0 || deck.length < n * 4) return result;
  const start = Math.max(0, order.findIndex((seat) => seat.isZhuang));
  const lined = order.slice(start).concat(order.slice(0, start));
  lined.forEach((seat, index) => {
    const hand: AutomationTableCard[] = [];
    for (let round = 0; round < 4; round += 1) {
      const card = deck[round * n + index];
      if (card) hand.push(card);
    }
    if (hand.length > 0) result.set(seat.guuid || `${seat.seat}`, hand);
  });
  return result;
}

// 名次口径：1 = 最大，末位 = 最小；只排手牌已齐（4 张）的人。
const rankLabel = (ranked: RankedHand) => `第${ranked.rank}名`;

function rankText(ranked: RankedHand | undefined, prefix: string): string {
  if (!ranked) return prefix ? `${prefix}：—` : "";
  const head = prefix ? `${prefix}：` : "";
  return `${head}${ranked.strength.name} · 第${ranked.rank}名（共${ranked.total}人，1 最大）`;
}

// 账号日志右侧的全桌牌窗：上「当局」下「下一局（预测）」，牌面用图，方便一眼看出配牌有没有换到好牌。
export function AccountCardsPanel({ robotId, account }: { robotId: number; account: string }) {
  const [table, setTable] = useState<TableResponse["table"]>(null);
  const [rounds, setRounds] = useState<RoundRecord[]>([]);
  const [receivedAt, setReceivedAt] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async (quiet = false) => {
    if (!robotId) return;
    if (!quiet) setError("");
    try {
      const response = await api<TableResponse>(`/api/automation/robots/${robotId}/table`);
      setTable(response.table ?? null);
      setRounds(response.rounds ?? []);
      setReceivedAt(response.receivedAt ?? null);
      setError("");
    } catch (reason) {
      if (!quiet) setError(reason instanceof ApiError ? reason.message : "牌桌快照加载失败");
    } finally {
      setLoaded(true);
    }
  }, [robotId]);

  useEffect(() => {
    setLoaded(false);
    setTable(null);
    setRounds([]);
    setReceivedAt(null);
    if (!robotId) return;
    void load();
    const timer = window.setInterval(() => { void load(true); }, 4000);
    return () => window.clearInterval(timer);
  }, [load, robotId]);

  const seats = useMemo(() => (table?.seats ?? []).slice().sort((left, right) => (left.seat || 0) - (right.seat || 0)), [table]);
  const deck = table?.nextOrder ?? [];
  const next = useMemo(() => nextHands(deck, seats), [deck, seats]);
  // next_order 是在本局中途拉的「下一局」顺序；下一局真正发牌后它还留着上一份。
  // 如果按它算出来的每家手牌与本局完全一致，说明这副牌已经用掉了，等下一次房间信息刷新。
  const deckSpent = seats.length > 0 && deck.length > 0 && seats.every((seat) => {
    const predicted = next.get(seat.guuid || `${seat.seat}`) ?? [];
    const current = seat.hand.filter(isRealCard);
    if (predicted.length === 0 || current.length === 0) return false;
    return predicted.map(cardKey).sort().join() === current.map(cardKey).sort().join();
  });

  const nowRank = useMemo(() => rankHands(seats.map((seat) => ({ seatKey: seat.guuid || `${seat.seat}`, cards: seat.hand.filter(isRealCard) }))), [seats]);
  const nextRank = useMemo(() => rankHands(seats.map((seat) => ({ seatKey: seat.guuid || `${seat.seat}`, cards: next.get(seat.guuid || `${seat.seat}`) ?? [] }))), [seats, next]);
  const mySeat = seats.find((seat) => seat.isSelf);
  const myKey = mySeat ? mySeat.guuid || `${mySeat.seat}` : "";
  const intent = table?.intent ?? "";
  // 只认「上一局结束时报的、作用到本局」的那一条；更早的都视为过期不显示。
  const rawPair = table?.pair ?? null;
  const pair = rawPair && (table?.round ?? 0) - rawPair.appliedRound === 1 ? rawPair : null;

  if (!robotId) return <aside className="automation-cards"><EmptyState title="这个账号没有绑定机器人" description="日志来自本机历史文件，没有对应机器人就没有牌桌快照。" /></aside>;
  if (!loaded) return <aside className="automation-cards"><LoadingBlock label="正在读取牌桌" /></aside>;

  const phase = table?.phase ?? "waiting";
  return <aside className="automation-cards">
    <header className="automation-cards__head">
      <div>
        <strong>全桌牌</strong>
        <small>
          {account}{table?.round ? ` · 第 ${table.round} 局` : ""} · {PHASE_LABELS[phase] ?? phase}
          {table?.inRound === false && <em className="automation-cards__intent is-neutral" title="留座/观战时全桌牌不是当前局的，已隐藏">未参局</em>}
          {intent && <em className={`automation-cards__intent is-${intent}`} title={table?.intentReason || "本局打法意图，不代表已经拿到好牌"}>{INTENT_LABELS[intent] ?? intent}</em>}
          {pair && pair.appliedRound < (table?.round ?? 0) && <em className={`automation-cards__intent${pair.accepted ? " is-pair" : " is-pair-wait"}`} title="本局生效的配牌档位">{`配牌 ${pairText(pair.click)}`}</em>}
        </small>
      </div>
      <small>{receivedAt ? timeText(receivedAt) : "每 4 秒刷新"}</small>
    </header>

    <ErrorBanner message={error} />

    {!table || seats.length === 0
      ? <div className="automation-cards__empty"><EmptyState title="还没有牌桌快照" description="机器人进房并发牌后，这里会显示全桌手牌。" /></div>
      : <div className="automation-cards__body">
        {table.inRound === false
          ? <p className="automation-cards__note">本局未参局（留座/观战），全桌牌不是当前局的，已隐藏；最近 10 局仍是自己的结算记录。</p>
          : <>
            <section>
              <h4>当局<span className="automation-cards__tip">{rankText(nowRank.get(myKey), "本局手牌") || "名次 1 = 最大，末位 = 最小"}</span></h4>
              {mySeat && (mySeat.hand.filter(isRealCard).length > 0 && mySeat.hand.filter(isRealCard).length < 4) && <p className="automation-cards__note">自己只有 {mySeat.hand.filter(isRealCard).length} 张（还没搓牌），4 张齐了才参与排名。</p>}
              {seats.map((seat) => <div key={`now-${seat.seat}-${seat.guuid}`} className={`automation-cards__seat${seat.isSelf ? " is-self" : ""}`}>
                <div className="automation-cards__who">
                  <span className="automation-cards__seatno">{Number.isFinite(seat.seat) ? seat.seat : "—"}</span>
                  <small title={seat.guuid}>{seat.name || seat.guuid || "未知"}</small>
                  {seat.isZhuang && <em className="is-zhuang">庄</em>}
                  {seat.isSelf && <em className="is-self">我</em>}
                  {nowRank.has(seat.guuid || `${seat.seat}`) && <em className="is-rank">{rankLabel(nowRank.get(seat.guuid || `${seat.seat}`)!)}</em>}
                </div>
                <CardRow cards={seat.hand.filter(isRealCard)} hint={phase === "waiting" ? "等待发牌" : "手牌未下发"} />
              </div>)}
            </section>

            <section>
              <h4>下一局<span className="automation-cards__tip">{nextRank.size > 0 ? rankText(nextRank.get(myKey), "原始发牌") : "原始发牌 · 庄家起每人 4 张（有人配牌/换人会变）"}</span></h4>
              {pair && pair.appliedRound >= (table?.round ?? 0) && <p className="automation-cards__note">下一局配牌：{pairText(pair.click)} · {pair.accepted ? "已受理，实际手牌会按配牌变化" : "等待受理"}；下面显示的是配牌前的原始发牌。</p>}
              {deck.length === 0 || deckSpent
                ? <p className="automation-cards__note">{deck.length === 0 ? "这个账号还没上报下一局的牌。" : "下一局的牌还没下发（当前这副已在本局用掉），等开局后自动刷新。"}</p>
                : seats.map((seat) => {
                  const hand = next.get(seat.guuid || `${seat.seat}`) ?? [];
                  return <div key={`next-${seat.seat}-${seat.guuid}`} className={`automation-cards__seat${seat.isSelf ? " is-self" : ""}`}>
                    <div className="automation-cards__who">
                      <span className="automation-cards__seatno">{Number.isFinite(seat.seat) ? seat.seat : "—"}</span>
                      <small title={seat.guuid}>{seat.name || seat.guuid || "未知"}</small>
                      {seat.isZhuang && <em className="is-zhuang">庄</em>}
                      {seat.isSelf && <em className="is-self">我</em>}
                      {nextRank.has(seat.guuid || `${seat.seat}`) && <em className="is-rank">{rankLabel(nextRank.get(seat.guuid || `${seat.seat}`)!)}</em>}
                    </div>
                    <CardRow cards={hand} hint="未预测到" />
                  </div>;
                })}
            </section>
          </>}

        <section>
          <h4>最近 10 局<span className="automation-cards__tip">自己 · 输赢 / 当局意图</span></h4>
          {rounds.length === 0
            ? <p className="automation-cards__note">还没有结算记录。</p>
            : <div className="automation-cards__rounds">
              {rounds.map((item) => <div className="automation-cards__round" key={`${item.round}-${item.at || ""}`}>
                <span className="automation-cards__roundno">第 {item.round || "—"} 局</span>
                <em className={`automation-cards__intent is-${item.intent || "neutral"}`}>{INTENT_LABELS[item.intent] ?? "常规"}</em>
                <b className={item.delta > 0 ? "is-plus" : item.delta < 0 ? "is-minus" : ""}>
                  {item.delta > 0 ? "+" : ""}{item.delta}
                </b>
              </div>)}
            </div>}
        </section>
      </div>}
  </aside>;
}
