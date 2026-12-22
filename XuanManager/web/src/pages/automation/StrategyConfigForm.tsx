import { Field } from "../../components/ui";
import { ROBOT_PERSONALITIES, type AutomationStrategyConfig, type AutomationStrategyTier } from "./shared";

/** 策略参数的默认值：新建策略、单机自定义都以它为底。 */
export const emptyStrategyConfig: AutomationStrategyConfig = {
  // 跑法节奏
  buyinMultiple: 1,
  stayBuyinTimes: 2,
  roomAvoidMs: 600000,
  sitTimeoutMs: 12000,
  reinstateDelayMs: 3000,
  roomRetryMs: 15000,
  // 默认只进已经开局的房间：等待/准备中的房不进（进去也是空等）
  allowWaitingRoom: false,
  // 同桌机器人上限：一桌坐满这么多机器人就不再坐，换房
  maxRobotsPerRoom: 5,
  humanSeatReserve: 2,
  emptySeedMaxRobots: 0,
  // 出牌决策方式：默认调用外部决策服务；可一键切回本地旧流程
  decisionMode: "remote",
  // 策略默认性格（机器人未单独设置时使用）
  personality: "",
  // 出牌节奏
  actionDelayMinMs: 1200,
  actionDelayMaxMs: 2500,
  decideTimeoutMs: 6000,
  // 三档安全线
  tiers: {
    "1": { minG: 8, safeGen: 50, noAddGenMin: 3 },
    "2": { minG: 15, safeGen: 100, noAddGenMin: 5 },
    "5": { minG: 22, safeGen: 150, noAddGenMin: 10 },
  },
  // 牌力
  bigPairFen: 9,
  weakLowFen: 7,
  protectPairFen: 10,
  protectBothFen: 8,
  weakBetMinFen: 7,
  // 配牌：按意图自动（争赢 1 / 争输 2）
  autoPair: true,
  pairClickWin: 0,
  pairClickLose: 0,
  // 休芒保护 / 赢家留房
  xiuMangProtectEnabled: true,
  xiuMangCountMin: 5,
  xiuMangPairFenMin: 9,
  stayWhenLastWinner: true,
  // 输赢控制
  winStreakPause: 3,
  deadbandRatio: 0.2,
  addMoreChance: 0.34,
};

const tierFieldLabels: Array<{ field: keyof AutomationStrategyTier; text: string }> = [
  { field: "minG", text: "最低跟注线" },
  { field: "safeGen", text: "安全线" },
  { field: "noAddGenMin", text: "便宜跟注线" },
];

const tierLabels: Array<{ key: string; label: string }> = [
  { key: "1", label: "底皮 1/3" },
  { key: "2", label: "底皮 2/5" },
  { key: "5", label: "底皮 5/10" },
];

/** 补全缺省字段（老策略可能没有新加的项，比如 allowWaitingRoom）。 */
export function normalizeStrategyConfig(input?: Partial<AutomationStrategyConfig> | null): AutomationStrategyConfig {
  if (!input) return emptyStrategyConfig;
  const tiers = (input.tiers ?? {}) as Record<string, Partial<AutomationStrategyTier>>;
  return {
    ...emptyStrategyConfig,
    ...input,
    tiers: {
      "1": { ...emptyStrategyConfig.tiers["1"], ...(tiers["1"] ?? {}) },
      "2": { ...emptyStrategyConfig.tiers["2"], ...(tiers["2"] ?? {}) },
      "5": { ...emptyStrategyConfig.tiers["5"], ...(tiers["5"] ?? {}) },
    },
  };
}

/**
 * 策略参数表单：策略编辑页和「机器人投放配置 → 自定义」共用同一套字段，
 * 保证能自定义的项与策略里能改的项完全一致。
 */
export function StrategyConfigForm({ config, onChange, disabled = false }: {
  config: AutomationStrategyConfig;
  onChange: (next: AutomationStrategyConfig) => void;
  disabled?: boolean;
}) {
  const patch = (next: Partial<AutomationStrategyConfig>) => onChange({ ...config, ...next });
  const patchTier = (key: string, field: keyof AutomationStrategyTier, value: number) => onChange({
    ...config,
    tiers: { ...config.tiers, [key]: { ...config.tiers[key], [field]: value } },
  });
  const numberInput = (value: number, onChangeValue: (next: number) => void, extra: { min?: number; max?: number; step?: number } = {}) =>
    <input type="number" disabled={disabled} min={extra.min} max={extra.max} step={extra.step} value={value}
      onChange={(event) => onChangeValue(Number(event.target.value) || 0)} />;

  return <>
    <div className="automation-form-note automation-form-note--wide">出牌决策 · 默认调用外部出牌决策服务；出问题可一键切回本地旧流程</div>
    <Field label="策略默认性格" hint="投放的机器人没有单独设置性格时默认使用这里的性格；机器人可在投放管理里单独修改或改为跟随策略">
      <select disabled={disabled} value={config.personality ?? ""} onChange={(event) => patch({ personality: event.target.value })}>
        <option value="">未设置（沿用旧逻辑/随机兜底）</option>
        {ROBOT_PERSONALITIES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
      </select>
    </Field>
    <Field label="出牌决策方式" hint="默认远程：统一调用外部出牌决策接口（POST /v1/decide，locator.v1）；选本地则完全走原来的 strategy/policy 流程">
      <select disabled={disabled} value={config.decisionMode ?? "remote"} onChange={(event) => patch({ decisionMode: event.target.value === "local" ? "local" : "remote" })}>
        <option value="remote">远程决策（默认，外部决策服务）</option>
        <option value="local">本地决策（原有策略流程）</option>
      </select>
    </Field>

    <div className="automation-form-note automation-form-note--wide">跑法 · 0 或留空表示沿用机器人自身配置</div>
    <Field label="带入倍数" hint="1–10 倍最小带入">{numberInput(config.buyinMultiple, (value) => patch({ buyinMultiple: value }), { min: 0, max: 10 })}</Field>
    <Field label="原房连续带入次数" hint="超目标时留在原房继续输几次，0 表示结算就走">{numberInput(config.stayBuyinTimes, (value) => patch({ stayBuyinTimes: value }), { min: 0, max: 20 })}</Field>
    <Field label="进等待中的房间" hint="关闭时只进已经开局的房间；开启才允许进等待/准备中的房间">
      <label className="confirm-check">
        <input type="checkbox" disabled={disabled} checked={config.allowWaitingRoom ?? false} onChange={(event) => patch({ allowWaitingRoom: event.target.checked })} />
        <span>允许进入等待中 / 准备中的房间</span>
      </label>
    </Field>
    <Field label="同桌机器人上限" hint="同一房间机器人绝对上限，默认 5；实际目标还会受下面「每桌预留空位」约束">{numberInput(config.maxRobotsPerRoom, (value) => patch({ maxRobotsPerRoom: value }), { min: 1, max: 20 })}</Field>
    <Field label="每桌预留空位" hint="每桌给真人留的空位（默认 2）：位置多机器人多补，位置少自动少补；不够时输钱的机器人逐个让座">{numberInput(config.humanSeatReserve ?? 2, (value) => patch({ humanSeatReserve: value }), { min: 0, max: 8 })}</Field>
    <Field label="空桌机器人种子数" hint="0=不单独限制，按每桌预留空位公式补到目标（推荐）；填 >0 才限制无真人空桌最多先放几台">{numberInput(config.emptySeedMaxRobots ?? 0, (value) => patch({ emptySeedMaxRobots: value }), { min: 0, max: 20 })}</Field>
    <Field label="换房避让（分钟）" hint="离开的房间这段时间内不再进">{numberInput(Math.round(config.roomAvoidMs / 60000), (value) => patch({ roomAvoidMs: value * 60000 }), { min: 0, max: 1440 })}</Field>
    <Field label="找房间隔（毫秒）" hint="1,000–600,000">{numberInput(config.roomRetryMs, (value) => patch({ roomRetryMs: value }), { min: 0, step: 1000 })}</Field>
    <Field label="带入确认超时（毫秒）" hint="发出带入后等这么久还没坐上，就重新找座">{numberInput(config.sitTimeoutMs, (value) => patch({ sitTimeoutMs: value }), { min: 0, step: 1000 })}</Field>
    <Field label="丢座后重坐延迟（毫秒）" hint="座位被收回后等这么久再抢座，避开座位表刷新">{numberInput(config.reinstateDelayMs, (value) => patch({ reinstateDelayMs: value }), { min: 0, step: 1000 })}</Field>

    <div className="automation-form-note automation-form-note--wide">出牌节奏 · 替代客户端里写死的 1200–2500ms 与 6 秒</div>
    <Field label="最短间隔（毫秒）" hint="500–10,000">{numberInput(config.actionDelayMinMs, (value) => patch({ actionDelayMinMs: value }), { min: 0, step: 100 })}</Field>
    <Field label="最长间隔（毫秒）" hint="500–10,000">{numberInput(config.actionDelayMaxMs, (value) => patch({ actionDelayMaxMs: value }), { min: 0, step: 100 })}</Field>
    <Field label="决策超时（毫秒）" hint="超过这个时间没出牌就放弃本轮">{numberInput(config.decideTimeoutMs, (value) => patch({ decideTimeoutMs: value }), { min: 0, step: 500 })}</Field>

    <div className="automation-form-note automation-form-note--wide">
      风控安全线 · 只在「本轮该输」时生效：桌面余额低于最低跟注线就敲出局；这一手要跟的注差超过安全线就丢；
      跟注不超过便宜跟注线算便宜，可以跟或休
    </div>
    {tierLabels.map(({ key, label }) => <Field key={key} label={label} hint="最低跟注线 / 安全线 / 便宜跟注线">
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
        {tierFieldLabels.map(({ field, text }) => <label key={field} style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
          <span>{text}</span>
          <input type="number" min={0} disabled={disabled} value={config.tiers[key]?.[field] ?? 0} onChange={(event) => patchTier(key, field, Number(event.target.value) || 0)} />
        </label>)}
      </div>
    </Field>)}

    <div className="automation-form-note automation-form-note--wide">牌力判断</div>
    <Field label="大牌线" hint="牌型分 ≥ 该值算够大，1–21">{numberInput(config.bigPairFen, (value) => patch({ bigPairFen: value }), { min: 1, max: 21 })}</Field>
    <Field label="小门改扯线" hint="小门 ≤ 该值时改扯大大，1–21">{numberInput(config.weakLowFen, (value) => patch({ weakLowFen: value }), { min: 1, max: 21 })}</Field>
    <Field label="单门保护线" hint="最后一圈任一门达标就不硬丢">{numberInput(config.protectPairFen, (value) => patch({ protectPairFen: value }), { min: 1, max: 21 })}</Field>
    <Field label="双门保护线" hint="两门都达标也不硬丢">{numberInput(config.protectBothFen, (value) => patch({ protectBothFen: value }), { min: 1, max: 21 })}</Field>
    <Field label="弱牌下注门槛" hint="牌型分 ≤ 该值、无对子且不含 2/8/Q 时不主动下注；0 表示关闭，默认 7">{numberInput(config.weakBetMinFen ?? 7, (value) => patch({ weakBetMinFen: value }), { min: 0, max: 21 })}</Field>

    <div className="automation-form-note automation-form-note--wide">配牌（按本局意图自动申请）</div>
    <Field label="自动配牌" hint="按下一局预判自动登记：争赢要第 1 好、争输要第 2 好（牌看着能下注但打不过第 1，输得自然）；原始牌已经符合意图就不申请">
      <label className="automation-switch"><input type="checkbox" checked={config.autoPair !== false} onChange={(event) => patch({ autoPair: event.target.checked })} /> 开启</label>
    </Field>
    <Field label="争赢 click（可选）" hint="0 = 自动（软模式第 1 好，被占会自动往更差退）；11~18 是按发牌顺序的第 N 组，跟牌力无关，慎填">
      {numberInput(config.pairClickWin ?? 0, (value) => patch({ pairClickWin: value }), { min: 0, max: 99 })}
    </Field>
    <Field label="争输 click（可选）" hint="0 = 自动（软模式第 2 好）；填 8 = 要最差的一手，多人抢只有第一个成功">
      {numberInput(config.pairClickLose ?? 0, (value) => patch({ pairClickLose: value }), { min: 0, max: 99 })}
    </Field>

    <div className="automation-form-note automation-form-note--wide">休芒保护 / 留房</div>
    <Field label="强牌不休" hint="休芒次数够多时，手上有强牌就别跟着休（改最低注或跟）">
      <label className="automation-switch"><input type="checkbox" checked={config.xiuMangProtectEnabled !== false} onChange={(event) => patch({ xiuMangProtectEnabled: event.target.checked })} /> 开启</label>
    </Field>
    <Field label="休芒次数阈值" hint="当局休芒次数 ≥ 该值时触发，默认 5（即超过 4 次）">{numberInput(config.xiuMangCountMin ?? 5, (value) => patch({ xiuMangCountMin: value }), { min: 1, max: 50 })}</Field>
    <Field label="强牌牌型线" hint="两张牌牌型分 ≥ 该值也算强牌，默认 9">{numberInput(config.xiuMangPairFenMin ?? 9, (value) => patch({ xiuMangPairFenMin: value }), { min: 0, max: 21 })}</Field>
    <Field label="赢家等人走" hint="本局赢且房里只剩自己：不续入不换桌，等房间解散">
      <label className="automation-switch"><input type="checkbox" checked={config.stayWhenLastWinner !== false} onChange={(event) => patch({ stayWhenLastWinner: event.target.checked })} /> 开启</label>
    </Field>

    <div className="automation-form-note automation-form-note--wide">输赢控制</div>
    <Field label="连赢降级局数" hint="连赢这么多局后本局不主动争赢">{numberInput(config.winStreakPause, (value) => patch({ winStreakPause: value }), { min: 0, max: 20 })}</Field>
    <Field label="目标死区比例" hint="0–1，例如 0.2 表示目标上下 20% 内算达标">{numberInput(config.deadbandRatio, (value) => patch({ deadbandRatio: value }), { min: 0, max: 1, step: 0.05 })}</Field>
    <Field label="超目标加注概率" hint="0–1，超目标时主动加注加快回落">{numberInput(config.addMoreChance, (value) => patch({ addMoreChance: value }), { min: 0, max: 1, step: 0.01 })}</Field>
  </>;
}
