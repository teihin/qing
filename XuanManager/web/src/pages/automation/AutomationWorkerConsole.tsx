import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "../../api";
import { EmptyState, LoadingBlock } from "../../components/ui";
import { ErrorBanner, timeText } from "./shared";
import { AccountCardsPanel } from "./AutomationAccountCards";

type WorkerLogAccount = {
  account: string;
  robotId?: number;
  nickname?: string;
  terminalNo?: string;
  status?: string;
  lines: number;
  lastAt?: string;
  lastLine?: string;
};

type WorkerLogAccountsResponse = {
  available: boolean;
  path: string;
  size: number;
  updatedAt: string | null;
  accounts: WorkerLogAccount[];
  message?: string;
};

type WorkerAccountLogResponse = {
  available: boolean;
  path: string;
  account: string;
  lines: string[];
  total: number;
  truncated: boolean;
  size: number;
  updatedAt: string | null;
  message?: string;
};

function escapeRegExp(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// 把一行里命中的关键字包成 <mark>，不拼 HTML，避免日志里的尖括号被当成标签。
function highlighted(line: string, query: string) {
  if (!query) return line;
  const pattern = new RegExp(`(${escapeRegExp(query)})`, "gi");
  return line.split(pattern).map((part, index) => index % 2 === 1
    ? <mark key={index} className="automation-console__hit">{part}</mark>
    : part);
}

// 节点控制台日志：把 xuanagent 控制台里「账号 时:分:秒: 内容」的行按账号切出来。
// 内容与运维 ssh 上去 tail 到的一样，只是不混着别的账号；默认 3 秒刷新。
// 搜索完全在浏览器里做：命中行整行标亮、关键字黄底，可上一个/下一个跳，也可只看命中行。
export function WorkerAccountConsole({ workerId, accounts: robots, defaultAccount, onlyAccounts }: {
  workerId: number;
  accounts: { account: string; terminalNo: string; nickname: string; status: string }[];
  defaultAccount?: string;
  onlyAccounts?: string[];
}) {
  const [file, setFile] = useState<WorkerLogAccountsResponse | null>(null);
  const [fileError, setFileError] = useState("");
  const [account, setAccount] = useState(defaultAccount ?? "");
  const [log, setLog] = useState<WorkerAccountLogResponse | null>(null);
  const [logError, setLogError] = useState("");
  const [tail, setTail] = useState(500);
  const [query, setQuery] = useState("");
  const [onlyHits, setOnlyHits] = useState(false);
  const [hitCursor, setHitCursor] = useState(0);
  const [auto, setAuto] = useState(true);
  const [loading, setLoading] = useState(false);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const stickToBottom = useRef(true);
  // 搜索时冻结日志窗口：定时刷新不再覆盖数据，否则尾部窗口一滑动，命中行和滚动位置都会跑掉。
  const needleRef = useRef("");
  const activeTextRef = useRef("");

  const loadAccounts = useCallback(async (quiet = false) => {
    try {
      const response = await api<WorkerLogAccountsResponse>(`/api/automation/workers/${workerId}/log-accounts`);
      setFile(response);
      setFileError("");
      setAccount((current) => {
        const allowed = onlyAccounts && onlyAccounts.length > 0
          ? response.accounts.filter((item) => onlyAccounts.includes(item.account))
          : response.accounts;
        if (current && allowed.some((item) => item.account === current)) return current;
        if (defaultAccount && allowed.some((item) => item.account === defaultAccount)) return defaultAccount;
        const preferred = allowed.find((item) => item.lines > 0) ?? allowed[0];
        return preferred?.account ?? defaultAccount ?? "";
      });
    } catch (reason) {
      if (!quiet) setFileError(reason instanceof ApiError ? reason.message : "节点日志列表加载失败");
    }
  }, [workerId]);

  useEffect(() => { void loadAccounts(); }, [loadAccounts]);

  // quiet=true 是定时轮询：搜索中直接跳过，保证用户看到的命中集和位置不动。
  // 手动「刷新」传 force，按最新窗口重新查一次，并尽量把当前命中行锚回原来的位置。
  const loadLog = useCallback(async (quiet = false, force = false) => {
    if (!account) { setLog(null); return; }
    if (quiet && !force && needleRef.current) return;
    if (!quiet) setLoading(true);
    try {
      const params = new URLSearchParams({ account, lines: String(tail) });
      const response = await api<WorkerAccountLogResponse>(`/api/automation/workers/${workerId}/account-log?${params.toString()}`);
      setLog(response);
      setLogError("");
      const anchor = activeTextRef.current;
      const needle = needleRef.current;
      if (force && anchor && needle) {
        const lineIndex = response.lines.lastIndexOf(anchor);
        if (lineIndex >= 0) {
          const before = response.lines.slice(0, lineIndex + 1)
            .filter((line) => line.toLowerCase().includes(needle)).length;
          setHitCursor(Math.max(0, before - 1));
        }
      }
    } catch (reason) {
      if (!quiet) setLogError(reason instanceof ApiError ? reason.message : "账号日志加载失败");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, [workerId, account, tail]);

  useEffect(() => { void loadLog(); }, [loadLog]);

  useEffect(() => {
    if (!auto) return;
    const timer = window.setInterval(() => { void loadLog(true); }, 3000);
    return () => window.clearInterval(timer);
  }, [auto, loadLog]);

  // 账号列表只用来更新行数/最后一行，10 秒一轮就够，顺便少读一次 4MB 日志窗口。
  useEffect(() => {
    const timer = window.setInterval(() => { void loadAccounts(true); }, 10000);
    return () => window.clearInterval(timer);
  }, [loadAccounts]);

  const lines = useMemo(() => log?.lines ?? [], [log]);
  const needle = query.trim().toLowerCase();
  useEffect(() => { needleRef.current = needle; }, [needle]);

  const hitLines = useMemo(() => {
    if (!needle) return [];
    const list: number[] = [];
    lines.forEach((line, index) => { if (line.toLowerCase().includes(needle)) list.push(index); });
    return list;
  }, [lines, needle]);
  const hitSet = useMemo(() => new Set(hitLines), [hitLines]);

  useEffect(() => { setHitCursor(0); }, [needle]);
  useEffect(() => {
    if (hitLines.length > 0 && hitCursor > hitLines.length - 1) setHitCursor(hitLines.length - 1);
  }, [hitCursor, hitLines.length]);

  const activeLine = hitLines.length > 0 ? hitLines[Math.min(hitCursor, hitLines.length - 1)] : -1;
  // 记下当前命中行的原文，手动刷新后按内容把它锚回新窗口里的同一行。
  useEffect(() => { activeTextRef.current = activeLine >= 0 ? lines[activeLine] ?? "" : ""; }, [activeLine, lines]);

  // 只有原本就贴在底部、且没在搜索时才自动跟到最新；用户往上翻或搜关键字时不打断。
  useEffect(() => {
    const node = bodyRef.current;
    if (!node || !auto || needle || !stickToBottom.current) return;
    node.scrollTop = node.scrollHeight;
  }, [lines, auto, needle]);

  // 跳到当前命中行：滚到窗口中间，方便看上下文。
  useEffect(() => {
    if (!needle || activeLine < 0) return;
    const node = bodyRef.current?.querySelector(`[data-line="${activeLine}"]`);
    (node as HTMLElement | null)?.scrollIntoView({ block: "center" });
  }, [needle, activeLine, onlyHits]);

  const onScroll = () => {
    const node = bodyRef.current;
    if (!node) return;
    stickToBottom.current = node.scrollHeight - node.scrollTop - node.clientHeight < 40;
  };

  const move = (delta: number) => {
    if (hitLines.length === 0) return;
    const next = (Math.min(hitCursor, hitLines.length - 1) + delta + hitLines.length) % hitLines.length;
    setHitCursor(next);
  };

  const accountItems = useMemo(() => {
    const merged = new Map<string, WorkerLogAccount>();
    for (const robot of robots) {
      if (!robot.account) continue;
      merged.set(robot.account, { account: robot.account, terminalNo: robot.terminalNo, nickname: robot.nickname, status: robot.status, lines: 0 });
    }
    for (const item of file?.accounts ?? []) {
      const current = merged.get(item.account);
      merged.set(item.account, { ...current, ...item, lines: item.lines, lastAt: item.lastAt, lastLine: item.lastLine });
    }
    const items = [...merged.values()].sort((left, right) => (left.terminalNo || "zz").localeCompare(right.terminalNo || "zz") || left.account.localeCompare(right.account));
    // 只给单台机器人用的场景（机器人详情）：只保留这一台，不要把同节点其它账号也列出来。
    return onlyAccounts && onlyAccounts.length > 0
      ? items.filter((item) => onlyAccounts.includes(item.account))
      : items;
  }, [robots, file, onlyAccounts]);

  if (fileError) return <ErrorBanner message={fileError} />;
  if (!file) return <LoadingBlock label="正在读取节点日志" />;
  if (!file.available) return <EmptyState title="这个节点没有本机控制台日志" description={file.message || "节点不在后台服务器上运行，或还没启动过。"} />;
  if (accountItems.length === 0) return <EmptyState title="这个节点上没有账号" description="先去「投放」页把机器人分配到本节点，日志会按账号出现在这里。" />;

  const currentRobotId = accountItems.find((item) => item.account === account)?.robotId ?? 0;

  const visible = needle && onlyHits
    ? lines.map((line, index) => ({ line, index })).filter((item) => hitSet.has(item.index))
    : lines.map((line, index) => ({ line, index }));

  return <div className="automation-console-wrap">
    <aside className="automation-console-accounts">
      <header>
        <strong>账号</strong>
        <small>{accountItems.filter((item) => item.lines > 0).length} 个有日志</small>
      </header>
      <div className="automation-console-accounts__list">
        {accountItems.map((item) => <button
          key={item.account}
          type="button"
          className={`automation-console-account${item.account === account ? " is-active" : ""}`}
          onClick={() => { stickToBottom.current = true; setHitCursor(0); setAccount(item.account); }}
        >
          <span>
            <strong>{item.nickname || item.account}</strong>
            <small>{item.terminalNo || "—"} · {item.account}{item.robotId ? "" : " · 仅历史日志"}</small>
          </span>
          <span className="automation-console-account__meta">
            {item.lines > 0 ? <em>{item.lines}</em> : <em className="is-empty">0</em>}
            {item.lastAt && <small>{item.lastAt}</small>}
          </span>
          {item.lastLine && <small className="automation-console-account__preview">{item.lastLine}</small>}
        </button>)}
      </div>
    </aside>

    <section className="automation-console">
      <header className="automation-console__head">
        <div>
          <strong>{account}</strong>
          <small title={file.path}>{file.path}</small>
        </div>
        <div className="automation-console__tools">
          <input
            className="automation-console__search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") { event.preventDefault(); move(event.shiftKey ? -1 : 1); }
            }}
            placeholder="搜索日志：Enter 下一个，Shift+Enter 上一个"
          />
          {needle && <span className="automation-console__counter">{hitLines.length ? `${Math.min(hitCursor, hitLines.length - 1) + 1}/${hitLines.length} 行` : "0 行"}</span>}
          {needle && <button type="button" className="automation-console__nav" onClick={() => move(-1)} disabled={hitLines.length === 0} title="上一个命中（Shift+Enter）">↑ 上一个</button>}
          {needle && <button type="button" className="automation-console__nav" onClick={() => move(1)} disabled={hitLines.length === 0} title="下一个命中（Enter）">↓ 下一个</button>}
          {needle && <label className="automation-console__check"><input type="checkbox" checked={onlyHits} onChange={(event) => setOnlyHits(event.target.checked)} />只看命中</label>}
          <label>行数
            <select value={tail} onChange={(event) => setTail(Number(event.target.value))}>
              <option value={200}>200</option>
              <option value={500}>500</option>
              <option value={1000}>1000</option>
              <option value={2000}>2000</option>
            </select>
          </label>
          <button type="button" onClick={() => setAuto((value) => !value)}>{auto ? "暂停刷新" : "继续刷新"}</button>
          <button type="button" onClick={() => { if (!needle) stickToBottom.current = true; void loadLog(false, true); void loadAccounts(true); }} disabled={loading}>{loading ? "读取中…" : "刷新"}</button>
          <button type="button" onClick={() => { if (lines.length) void navigator.clipboard?.writeText(lines.join("\n")); }}>复制</button>
        </div>
      </header>

      <ErrorBanner message={logError} />
      {!log ? <LoadingBlock label="正在读取账号日志" /> : <>
        <div className="automation-console__body" ref={bodyRef} onScroll={onScroll}>
          {visible.length === 0
            ? <p className="automation-console__empty">{needle ? `这个账号最近的日志里没有包含「${query.trim()}」的行` : "这个账号在最近的日志窗口里还没有输出"}</p>
            : visible.map(({ line, index }) => <div
              key={index}
              data-line={index}
              className={`automation-console__line${/\s(ERROR|WARN)\s/.test(line) ? " is-warn" : ""}${index === activeLine ? " is-hit-current" : ""}`}
            >{highlighted(line, query.trim())}</div>)}
        </div>
        <footer className="automation-console__foot">
          <span>
            显示最近 {lines.length} 行{log.truncated ? `（共匹配 ${log.total} 行，已截断）` : ""}
            {needle ? ` · 命中 ${hitLines.length} 行` : ""}
          </span>
          <span>
            {needle ? "搜索中：已冻结日志，点「刷新」看最新" : (auto ? "每 3 秒自动刷新" : "已暂停刷新")}
            {" · 文件更新于 "}{log.updatedAt ? timeText(log.updatedAt) : "—"}
          </span>
        </footer>
      </>}
    </section>

    <AccountCardsPanel robotId={currentRobotId} account={account} />
  </div>;
}
