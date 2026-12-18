import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { Button, LoadingBlock, PageHeader } from "../components/ui";

type SecuritySettings = {
  captchaEnabled: boolean;
  registrationDailyLimit: number;
  registrationTodayCount: number;
  registrationDeviceLimit: number;
  registrationDeviceWindowHours: number;
  registrationStableDeviceLimit: number;
  registrationStableDeviceWindowHours: number;
  registrationFingerprintLimit: number;
  registrationFingerprintWindowHours: number;
  attestMode: string;
  attestPlatforms: string[];
  attestFallback: string;
  attestRollout: number;
  attestVerifierReady: boolean;
  hardenedDeviceLimit: number;
  hardenedDeviceWindowHours: number;
  hardenedFingerprintLimit: number;
  iosReceiptBundles: string;
  iosReceiptEnforce: boolean;
  androidPackageNames: string;
  androidSignatureSha256: string;
  clientSecrets: string;
  androidRequireTrustedChain: boolean;
  androidMinTrust: number;
  clientSecretsConfigured: boolean;
  clientSecretCount: number;
  hotupdateBandwidthMb: number;
  hotupdateBigFileKb: number;
  hotupdateMaxGlobal: number;
  hotupdateMaxConn: number;
};

const minDailyLimit = 1;
const maxDailyLimit = 100000;

/**
 * 注册防护设置。
 *
 * 两个开关都存在 mgr_platform_setting，改完立即生效，不需要重启任何服务：
 * - 滑动验证：注册前必须先领一次性验证码并完成拖动校验；
 * - 全服日注册上限：当天成功注册数达到上限后，注册接口统一返回「注册异常，请联系管理员」。
 *
 * 日上限是唯一不依赖客户端上报字段的硬闸门（IP 在高防后面不可用、设备号可伪造），
 * 所以进度条要能让运营一眼看到今天还剩多少。
 */
export default function SecurityConfigurationPage({ can, notify }: {
  can: (permission: string) => boolean;
  notify: (message: string, kind?: "success" | "error") => void;
}) {
  const [original, setOriginal] = useState<SecuritySettings | null>(null);
  const [draft, setDraft] = useState<SecuritySettings>({
    captchaEnabled: false,
    registrationDailyLimit: 300,
    registrationTodayCount: 0,
    registrationDeviceLimit: 2,
    registrationDeviceWindowHours: 1,
    registrationStableDeviceLimit: 2,
    registrationStableDeviceWindowHours: 1,
    registrationFingerprintLimit: 0,
    registrationFingerprintWindowHours: 24,
    attestMode: "off",
    attestPlatforms: ["android"],
    attestFallback: "restricted",
    attestRollout: 100,
    attestVerifierReady: false,
    hardenedDeviceLimit: 0,
    hardenedDeviceWindowHours: 24,
    hardenedFingerprintLimit: 0,
    iosReceiptBundles: "",
    iosReceiptEnforce: false,
    androidPackageNames: "",
    androidSignatureSha256: "",
    clientSecrets: "",
    androidRequireTrustedChain: true,
    androidMinTrust: 2,
    clientSecretsConfigured: false,
    clientSecretCount: 0,
    hotupdateBandwidthMb: 4,
    hotupdateBigFileKb: 512,
    hotupdateMaxGlobal: 24,
    hotupdateMaxConn: 256,
  });
  const [limitInput, setLimitInput] = useState("300");
  const [stableLimitInput, setStableLimitInput] = useState("2");
  const [stableWindowInput, setStableWindowInput] = useState("1");
  const [fpLimitInput, setFpLimitInput] = useState("0");
  const [fpWindowInput, setFpWindowInput] = useState("24");
  const [clientSecretsInput, setClientSecretsInput] = useState("");
  const [hotBwInput, setHotBwInput] = useState("4");
  const [hotBigFileInput, setHotBigFileInput] = useState("512");
  const [hotGlobalInput, setHotGlobalInput] = useState("24");
  const [hotConnInput, setHotConnInput] = useState("256");
  const [attestMode, setAttestMode] = useState("off");
  const [attestPlatforms, setAttestPlatforms] = useState<string[]>(["android"]);
  const [attestFallback, setAttestFallback] = useState("restricted");
  const [attestRolloutInput, setAttestRolloutInput] = useState("100");
  const [androidPackageInput, setAndroidPackageInput] = useState("");
  const [androidSignatureInput, setAndroidSignatureInput] = useState("");
  const [androidRequireChain, setAndroidRequireChain] = useState(true);
  const [androidMinTrust, setAndroidMinTrust] = useState(2);
  const [hardenedDeviceInput, setHardenedDeviceInput] = useState("0");
  const [hardenedWindowInput, setHardenedWindowInput] = useState("24");
  const [hardenedFpInput, setHardenedFpInput] = useState("0");
  const [iosBundlesInput, setIosBundlesInput] = useState("");
  const [iosEnforce, setIosEnforce] = useState(false);
  const [busy, setBusy] = useState(false);

  const applyResult = useCallback((result: SecuritySettings) => {
    setOriginal(result);
    setDraft(result);
    setLimitInput(String(result.registrationDailyLimit));
    setStableLimitInput(String(result.registrationStableDeviceLimit));
    setStableWindowInput(String(result.registrationStableDeviceWindowHours));
    setFpLimitInput(String(result.registrationFingerprintLimit));
    setFpWindowInput(String(result.registrationFingerprintWindowHours));
    // 密钥不回显：留空表示不修改。
    setClientSecretsInput("");
    setHotBwInput(String(result.hotupdateBandwidthMb));
    setHotBigFileInput(String(result.hotupdateBigFileKb));
    setHotGlobalInput(String(result.hotupdateMaxGlobal));
    setHotConnInput(String(result.hotupdateMaxConn));
    setAttestMode(result.attestMode);
    setAttestPlatforms(result.attestPlatforms);
    setAttestFallback(result.attestFallback);
    setAttestRolloutInput(String(result.attestRollout));
    setAndroidPackageInput(result.androidPackageNames || "");
    setAndroidSignatureInput(result.androidSignatureSha256 || "");
    setClientSecretsInput(result.clientSecrets || "");
    setAndroidRequireChain(result.androidRequireTrustedChain !== false);
    setAndroidMinTrust(typeof result.androidMinTrust === "number" ? result.androidMinTrust : 2);
    setHardenedDeviceInput(String(result.hardenedDeviceLimit ?? 0));
    setHardenedWindowInput(String(result.hardenedDeviceWindowHours ?? 24));
    setHardenedFpInput(String(result.hardenedFingerprintLimit ?? 0));
    setIosBundlesInput(result.iosReceiptBundles || "");
    setIosEnforce(Boolean(result.iosReceiptEnforce));
  }, []);

  const load = useCallback(async () => {
    try {
      const result = await api<SecuritySettings>("/api/configuration/security");
      applyResult(result);
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "读取注册防护设置失败", "error");
    }
  }, [applyResult, notify]);

  useEffect(() => { void load(); }, [load]);

  const parsedLimit = Number(limitInput);
  const limitValid = Number.isInteger(parsedLimit) && parsedLimit >= minDailyLimit && parsedLimit <= maxDailyLimit;
  const parsedStableLimit = Number(stableLimitInput);
  const stableLimitValid = Number.isInteger(parsedStableLimit) && parsedStableLimit >= 1 && parsedStableLimit <= 1000;
  const parsedStableWindow = Number(stableWindowInput);
  const stableWindowValid = Number.isInteger(parsedStableWindow) && parsedStableWindow >= 1 && parsedStableWindow <= 168;
  const parsedFpLimit = Number(fpLimitInput);
  const fpLimitValid = Number.isInteger(parsedFpLimit) && parsedFpLimit >= 0 && parsedFpLimit <= 1000;
  const parsedFpWindow = Number(fpWindowInput);
  const fpWindowValid = Number.isInteger(parsedFpWindow) && parsedFpWindow >= 1 && parsedFpWindow <= 168;
  const clientSecretList = clientSecretsInput.split(",").map((value) => value.trim()).filter((value) => value !== "");
  const clientSecretsValid = clientSecretList.every((value) => /^[0-9a-fA-F]{64}$/.test(value));
  const parsedHotBw = Number(hotBwInput);
  const hotBwValid = Number.isInteger(parsedHotBw) && parsedHotBw >= 0 && parsedHotBw <= 200;
  const parsedHotBigFile = Number(hotBigFileInput);
  const hotBigFileValid = Number.isInteger(parsedHotBigFile) && parsedHotBigFile >= 0 && parsedHotBigFile <= 102400;
  const parsedHotGlobal = Number(hotGlobalInput);
  const hotGlobalValid = Number.isInteger(parsedHotGlobal) && parsedHotGlobal >= 0 && parsedHotGlobal <= 2000;
  const parsedHotConn = Number(hotConnInput);
  const hotConnValid = Number.isInteger(parsedHotConn) && parsedHotConn >= 0 && parsedHotConn <= 20000;
  const parsedAttestRollout = Number(attestRolloutInput);
  const attestRolloutValid = Number.isInteger(parsedAttestRollout) && parsedAttestRollout >= 0 && parsedAttestRollout <= 100;
  const androidPackageList = androidPackageInput.split(",").map((value) => value.trim()).filter((value) => value !== "");
  const androidPackagesValid = androidPackageList.length > 0 &&
    androidPackageList.every((value) => /^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$/.test(value));
  const androidSignatureList = androidSignatureInput.split(",").map((value) => value.trim()).filter((value) => value !== "");
  const androidSignaturesValid = androidSignatureList.length > 0 &&
    androidSignatureList.every((value) => /^[0-9a-fA-F]{64}$/.test(value));
  const androidCredentialsValid = androidPackagesValid && androidSignaturesValid;
  const parsedHardenedDevice = Number(hardenedDeviceInput);
  const hardenedDeviceValid = Number.isInteger(parsedHardenedDevice) && parsedHardenedDevice >= 0 && parsedHardenedDevice <= 1000;
  const parsedHardenedWindow = Number(hardenedWindowInput);
  const hardenedWindowValid = Number.isInteger(parsedHardenedWindow) && parsedHardenedWindow >= 1 && parsedHardenedWindow <= 168;
  const parsedHardenedFp = Number(hardenedFpInput);
  const hardenedFpValid = Number.isInteger(parsedHardenedFp) && parsedHardenedFp >= 0 && parsedHardenedFp <= 1000;
  const iosBundlesValid = iosBundlesInput.split(",").map((value) => value.trim()).filter((value) => value !== "")
    .every((value) => /^[A-Za-z0-9._-]+\*?$/.test(value));
  const verifierReady = draft.attestVerifierReady || androidCredentialsValid;
  const dirty = original !== null && (
    original.captchaEnabled !== draft.captchaEnabled ||
    String(original.registrationDailyLimit) !== limitInput.trim() ||
    String(original.registrationStableDeviceLimit) !== stableLimitInput.trim() ||
    String(original.registrationStableDeviceWindowHours) !== stableWindowInput.trim() ||
    String(original.registrationFingerprintLimit) !== fpLimitInput.trim() ||
    String(original.registrationFingerprintWindowHours) !== fpWindowInput.trim() ||
    clientSecretsInput.trim() !== "" ||
    String(original.hotupdateBandwidthMb) !== hotBwInput.trim() ||
    String(original.hotupdateBigFileKb) !== hotBigFileInput.trim() ||
    String(original.hotupdateMaxGlobal) !== hotGlobalInput.trim() ||
    String(original.hotupdateMaxConn) !== hotConnInput.trim() ||
    original.attestMode !== attestMode ||
    original.attestPlatforms.join(",") !== attestPlatforms.join(",") ||
    original.attestFallback !== attestFallback ||
    String(original.attestRollout) !== attestRolloutInput.trim() ||
    original.androidPackageNames !== androidPackageInput.trim() ||
    original.androidSignatureSha256 !== androidSignatureInput.trim() ||
    original.androidRequireTrustedChain !== androidRequireChain ||
    original.androidMinTrust !== androidMinTrust ||
    String(original.hardenedDeviceLimit) !== hardenedDeviceInput.trim() ||
    String(original.hardenedDeviceWindowHours) !== hardenedWindowInput.trim() ||
    String(original.hardenedFingerprintLimit) !== hardenedFpInput.trim()
    || original.iosReceiptBundles !== iosBundlesInput.trim()
    || original.iosReceiptEnforce !== iosEnforce
  );

  const save = async () => {
    if (busy) return;
    if (!limitValid) {
      notify(`日注册上限必须是 ${minDailyLimit} 到 ${maxDailyLimit} 之间的整数`, "error");
      return;
    }
    if (!stableLimitValid) {
      notify("单设备注册数必须是 1 到 1000 之间的整数", "error");
      return;
    }
    if (!stableWindowValid) {
      notify("单设备统计窗口必须是 1 到 168 小时之间的整数", "error");
      return;
    }
    if (!fpLimitValid) {
      notify("指纹聚合上限必须是 0 到 1000 之间的整数（0 表示关闭）", "error");
      return;
    }
    if (!fpWindowValid) {
      notify("指纹统计窗口必须是 1 到 168 小时之间的整数", "error");
      return;
    }
    if (!clientSecretsValid) {
      notify("构建密钥必须是 64 位十六进制，多个用英文逗号分隔", "error");
      return;
    }
    if (!hotBwValid) { notify("热更带宽上限必须是 0 到 200 之间的整数", "error"); return; }
    if (!hotBigFileValid) { notify("大文件阈值必须是 0 到 102400 之间的整数", "error"); return; }
    if (!hotGlobalValid) { notify("全局并发必须是 0 到 2000 之间的整数", "error"); return; }
    if (!hotConnValid) { notify("连接数上限必须是 0 到 20000 之间的整数", "error"); return; }
    if (attestPlatforms.length === 0) {
      notify("设备证明至少选择一个生效端", "error");
      return;
    }
    if (!attestRolloutValid) {
      notify("灰度比例必须是 0 到 100 之间的整数", "error");
      return;
    }
    if ((attestMode === "enforce" || attestMode === "high_risk") && !verifierReady) {
      notify("请先填写有效的安卓包名和签名证书，再选择强制", "error");
      return;
    }
    if ((androidPackageInput.trim() !== "" || androidSignatureInput.trim() !== "") && !androidCredentialsValid) {
      notify("安卓包名或签名证书格式不正确", "error");
      return;
    }
    if (!hardenedDeviceValid) {
      notify("无证明平台单设备注册数必须是 0 到 1000 之间的整数（0 表示不额外收紧）", "error");
      return;
    }
    if (!hardenedWindowValid) {
      notify("无证明平台统计窗口必须是 1 到 168 小时之间的整数", "error");
      return;
    }
    if (!hardenedFpValid) {
      notify("无证明平台指纹上限必须是 0 到 1000 之间的整数（0 表示不额外收紧）", "error");
      return;
    }
    if (!iosBundlesValid) {
      notify("iOS 收据 bundle id 只能包含字母、数字、点、横线、下划线，结尾可用 * 通配", "error");
      return;
    }
    setBusy(true);
    try {
      const result = await api<SecuritySettings>("/api/configuration/security", {
        method: "PUT",
        body: JSON.stringify({
          captchaEnabled: draft.captchaEnabled,
          registrationDailyLimit: parsedLimit,
          registrationStableDeviceLimit: parsedStableLimit,
          registrationStableDeviceWindowHours: parsedStableWindow,
          registrationFingerprintLimit: parsedFpLimit,
          registrationFingerprintWindowHours: parsedFpWindow,
          ...(clientSecretsInput.trim() !== "" ? { clientSecrets: clientSecretsInput.trim() } : {}),
          hotupdateBandwidthMb: parsedHotBw,
          hotupdateBigFileKb: parsedHotBigFile,
          hotupdateMaxGlobal: parsedHotGlobal,
          hotupdateMaxConn: parsedHotConn,
          attestMode,
          attestPlatforms,
          attestFallback,
          attestRollout: parsedAttestRollout,
          androidPackageNames: androidPackageInput.trim(),
          androidSignatureSha256: androidSignatureInput.trim(),
          androidRequireTrustedChain: androidRequireChain,
          androidMinTrust,
          hardenedDeviceLimit: parsedHardenedDevice,
          hardenedDeviceWindowHours: parsedHardenedWindow,
          hardenedFingerprintLimit: parsedHardenedFp,
          iosReceiptBundles: iosBundlesInput.trim(),
          iosReceiptEnforce: iosEnforce,
        }),
      });
      applyResult(result);
      // 保存后再拉一次权威值：即使某个接口将来漏返回字段，界面也不会显示成 0。
      await load();
      notify("注册防护设置已保存，立即生效", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "保存失败", "error");
    } finally {
      setBusy(false);
    }
  };

  if (original === null) {
    return <LoadingBlock label="正在读取注册防护设置…" />;
  }

  const todayCount = draft.registrationTodayCount;
  const progressBase = limitValid ? parsedLimit : original.registrationDailyLimit;
  const percent = progressBase > 0 ? Math.min(100, Math.round((todayCount / progressBase) * 100)) : 0;
  const reached = todayCount >= progressBase;
  const remaining = Math.max(0, progressBase - todayCount);

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="安全"
        title="注册防护"
        description="控制滑动验证、全服每日上限、单设备频率，以及设备证明（硬件级）。保存后立即生效。"
      />

      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">注册防护</span>
            <h2>注册滑动验证</h2>
            <p>
              开启后，注册接口会要求客户端先领取一次性验证码并完成拖动校验；
              关闭则完全不校验，保持现有注册流程。
            </p>
          </div>
          <label className="switch-control switch-control--large">
            <input
              type="checkbox"
              checked={draft.captchaEnabled}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setDraft({ ...draft, captchaEnabled: event.target.checked })}
            />
            <span />
            <strong>{draft.captchaEnabled ? "已开启" : "已关闭"}</strong>
          </label>
        </header>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>当前状态说明</h3>
              <p>
                {draft.captchaEnabled
                  ? "注册必须通过滑动验证。验证码一次有效、2 分钟过期，未通过验证的请求不会占用注册配额。"
                  : "注册不需要验证，任何符合参数规则的请求都会被受理。建议在被批量刷号时再开启。"}
              </p>
            </div>
          </header>
        </div>
      </section>

      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">全服每日上限</span>
            <h2>全服日注册上限</h2>
            <p>
              当天成功注册的账号数达到上限后，注册接口一律返回「注册异常，请联系管理员」。
              上限按自然日统计（北京时间 0 点清零），不依赖网络地址或设备号，脚本也绕不过。
            </p>
          </div>
          <div className="registration-quota__input">
            <input
              type="number"
              min={minDailyLimit}
              max={maxDailyLimit}
              step={1}
              value={limitInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setLimitInput(event.target.value)}
            />
            <span>个 / 天</span>
          </div>
        </header>

        <div className={`registration-quota ${reached ? "is-reached" : ""}`}>
          <div className="registration-quota__headline">
            <strong>今日已注册 {todayCount.toLocaleString("zh-CN")} 个</strong>
            <span>上限 {progressBase.toLocaleString("zh-CN")} 个 · {reached ? "已达上限，注册已关闭" : `剩余 ${remaining.toLocaleString("zh-CN")} 个`}</span>
          </div>
          <div className="registration-quota__bar" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
            <i style={{ width: `${percent}%` }} />
          </div>
          <small className="registration-quota__hint">
            {limitValid
              ? `当前设置每自然日最多 ${parsedLimit.toLocaleString("zh-CN")} 个；进度实时对应「注册事件」里今天成功的记录。`
              : `输入无效：请填 ${minDailyLimit} 到 ${maxDailyLimit} 之间的整数，保存后才会生效。`}
          </small>
        </div>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>超过上限会怎样</h3>
              <p>
                客户端会收到「注册异常，请联系管理员」，玩家端不展示具体配额细节。
                需要临时放宽时把数字改大并保存即可，无需重启服务；新玩家多的日子建议提前上调。
              </p>
            </div>
          </header>
        </div>
      </section>

      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">设备频率</span>
            <h2>单设备注册频率</h2>
            <p>
              同一台手机在统计窗口内最多成功注册多少个账号。这个维度用系统级设备标识：
              苹果是钥匙串里的设备编号，安卓是系统设备编号，卸载重装通常不会变。
            </p>
          </div>
          <div className="registration-quota__input">
            <input
              type="number"
              min={1}
              max={1000}
              step={1}
              value={stableLimitInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setStableLimitInput(event.target.value)}
            />
            <span>个 /</span>
            <input
              type="number"
              min={1}
              max={168}
              step={1}
              value={stableWindowInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setStableWindowInput(event.target.value)}
            />
            <span>小时</span>
          </div>
        </header>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>统计口径</h3>
              <p>
                按系统级设备编号统计最近 X 小时内成功注册的数量，卸载重装通常不会重置。
                极少数拿不到设备编号的客户端，会退回按设备密钥统计，仍然使用这里的窗口和上限。
                网页端清站点数据会变，属于已知弱项。
              </p>
            </div>
          </header>
        </div>
      </section>

      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">指纹聚合</span>
            <h2>多因子设备指纹</h2>
            <p>
              按手机硬件特征（机型、屏幕、传感器等）识别「同一台机器换密钥反复注册」。
              设备密钥每次注册都会变，稳定设备号可能被改机工具伪造，这一层是独立补充。
            </p>
          </div>
          <div className="registration-quota__input">
            <input type="number" min={0} max={1000} step={1} value={fpLimitInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setFpLimitInput(event.target.value)} />
            <span>个 /</span>
            <input type="number" min={1} max={168} step={1} value={fpWindowInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setFpWindowInput(event.target.value)} />
            <span>小时</span>
          </div>
        </header>
        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>怎么填</h3>
              <p>
                {parsedFpLimit === 0
                  ? "当前为 0：不限制。建议先填 5 个 / 24 小时观察一段时间，再按实际注册量收紧。"
                  : `当前为 ${parsedFpLimit} 个 / ${parsedFpWindow} 小时：同一指纹超过这个数量会被拒绝，提示「当前设备注册过于频繁」。`}
              </p>
            </div>
          </header>
        </div>
      </section>
      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">设备证明</span>
            <h2>设备证明（硬件级）</h2>
            <p>
              要求注册请求来自“官方客户端 + 真机硬件”。校验器尚未接入时只能选择关闭或观察，
              选择强制会被拒绝，避免把全服注册关掉。
            </p>
          </div>
          <select
            value={attestMode}
            disabled={!can("configuration.security.update") || busy}
            onChange={(event) => setAttestMode(event.target.value)}
            style={{ padding: "10px 12px", borderRadius: 10, border: "1px solid #cfe0e2", fontSize: 15 }}
          >
            <option value="off">关闭</option>
            <option value="observe">观察（只记录，不拦截）</option>
            <option value="enforce" disabled={!verifierReady}>强制（需校验器就绪）</option>
            <option value="high_risk" disabled={!verifierReady}>只拦高风险</option>
          </select>
        </header>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>生效端</h3>
              <p>网页端没有硬件证明，默认不勾选；苹果和安卓默认勾选。</p>
            </div>
          </header>
        </div>
        <div style={{ display: "flex", gap: 18, flexWrap: "wrap", marginBottom: 12 }}>
          {[
            { key: "android", label: "安卓" },
            { key: "ios", label: "苹果" },
            { key: "web", label: "网页" },
          ].map((item) => (
            <label key={item.key} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input
                type="checkbox"
                checked={attestPlatforms.indexOf(item.key) >= 0}
                disabled={!can("configuration.security.update") || busy}
                onChange={(event) => {
                  const next = event.target.checked
                    ? Array.from(new Set([...attestPlatforms, item.key]))
                    : attestPlatforms.filter((value) => value !== item.key);
                  setAttestPlatforms(next);
                }}
              />
              <span>{item.label}</span>
            </label>
          ))}
        </div>

        <div style={{ display: "grid", gap: 10, marginBottom: 14 }}>
          <label style={{ display: "grid", gap: 6 }}>
            <span>安卓包名（逗号分隔）</span>
            <input
              type="text"
              value={androidPackageInput}
              disabled={!can("configuration.security.update") || busy}
              placeholder="com.fireball.qing,com.fireball.qing2"
              onChange={(event) => setAndroidPackageInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2" }}
            />
          </label>
          <label style={{ display: "grid", gap: 6 }}>
            <span>安卓签名证书 SHA-256（逗号分隔）</span>
            <textarea
              rows={2}
              value={androidSignatureInput}
              disabled={!can("configuration.security.update") || busy}
              placeholder="3362fb…（64 位十六进制，多个用逗号分隔）"
              onChange={(event) => setAndroidSignatureInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2", resize: "vertical" }}
            />
          </label>
          <small style={{ color: "#70868c" }}>
            换包名或换签名证书时在这里追加；保存后立即生效。旧值可以保留一个版本周期，确认新包稳定后再删。
          </small>
        </div>

        <div className="activity-step" style={{ marginTop: 4 }}>
          <header>
            <span>i</span>
            <div>
              <h3>安卓证明策略（兼容国产机型）</h3>
              <p>
                国产 ROM 多数拿不到 Google 签发的硬件证明，只能给出 AOSP 软件证明链（其中间证书已于 2026-01 过期）。
                保持默认时这些机型会一直提示「环境异常」；把下面两项放开即可让它们登录，但软件证明可被伪造，安全性明显下降。
              </p>
            </div>
          </header>
          <label className="switch-row">
            <div>
              <strong>要求证书链落在 Google 硬件根</strong>
              <small>关闭后才能接受国产 ROM 的软件证明链；开启时只认 Google 认证机型的 TEE 链。</small>
            </div>
            <input
              type="checkbox"
              checked={androidRequireChain}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setAndroidRequireChain(event.target.checked)}
            />
          </label>
          <label className="field" style={{ marginTop: 12 }}>
            <span className="field__label">最低信任等级</span>
            <select
              value={androidMinTrust}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setAndroidMinTrust(Number(event.target.value))}
            >
              <option value={1}>1 · 接受软件证明（国产机型可登录，可被伪造）</option>
              <option value={2}>2 · 只接受 TEE 硬件证明（默认）</option>
              <option value={3}>3 · 只接受 StrongBox</option>
            </select>
            <small className="field__hint">
              想让多数国产机型能登录：选 1，并关闭上面的「要求证书链落在 Google 硬件根」。
            </small>
          </label>
          {(!androidRequireChain || androidMinTrust === 1) ? (
            <p className="field__hint is-error" style={{ marginTop: 10 }}>
              当前为宽松模式：软件证明可被模拟器和改机工具伪造。建议把这类账号标记受限，禁止提现与大额赠送。
            </p>
          ) : null}
        </div>

        <div style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "center" }}>
          <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span>证明失败时：</span>
            <select
              value={attestFallback}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setAttestFallback(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2" }}
            >
              <option value="reject">拒绝注册</option>
              <option value="restricted">允许注册但受限（不能提现/大额赠送）</option>
              <option value="harden">放行但硬化（更高 PoW + 每设备 1 个/24 小时）</option>
            </select>
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span>灰度比例：</span>
            <input
              type="number"
              min={0}
              max={100}
              step={1}
              value={attestRolloutInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setAttestRolloutInput(event.target.value)}
              style={{ width: 90, padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2", textAlign: "right" }}
            />
            <span>%</span>
          </label>
        </div>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>无证明平台硬化配额（iOS / 公网网页）</h3>
              <p>
                苹果和公网网页拿不到硬件证明，服务端无法判断客户端真假。选择「放行但硬化」后，
                这里限制的是这些平台的注册频率：填 0 表示不额外收紧、沿用上面的普通配额（开服期建议留 0）；
                出现批量注册时再收紧，例如设备 1 个 / 24 小时、指纹 3 个。
                安卓有 Key Attestation 硬证明，不受这三项影响。
              </p>
            </div>
          </header>
          <div className="two-column-fields" style={{ marginTop: 0 }}>
            <label className="field">
              <span className="field__label">同一设备最多（个）</span>
              <input
                type="number"
                min={0}
                max={1000}
                step={1}
                value={hardenedDeviceInput}
                disabled={!can("configuration.security.update") || busy}
                onChange={(event) => setHardenedDeviceInput(event.target.value)}
              />
              <small className="field__hint">0 表示不额外收紧，沿用上面的普通配额。</small>
            </label>
            <label className="field">
              <span className="field__label">统计窗口（小时）</span>
              <input
                type="number"
                min={1}
                max={168}
                step={1}
                value={hardenedWindowInput}
                disabled={!can("configuration.security.update") || busy}
                onChange={(event) => setHardenedWindowInput(event.target.value)}
              />
              <small className="field__hint">建议 24 小时。</small>
            </label>
            <label className="field">
              <span className="field__label">同一指纹最多（个 / 24 小时）</span>
              <input
                type="number"
                min={0}
                max={1000}
                step={1}
                value={hardenedFpInput}
                disabled={!can("configuration.security.update") || busy}
                onChange={(event) => setHardenedFpInput(event.target.value)}
              />
              <small className="field__hint">0 表示不额外收紧；仅安卓上报指纹，iOS 不参与。</small>
            </label>
          </div>
        </div>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>iOS 收据 bundle id（App Store / TestFlight）</h3>
              <p>
                填这里之后，iOS 注册会先验 App Store / TestFlight 收据：验过按正常账号处理；
                没收到或验不过就按上面的硬化策略放行（不挡人）。第三方签名会改包名，
                支持在结尾写 <code>*</code> 做前缀通配，例如 <code>WoodGrainCarver.com.app.*</code>。
                留空表示完全不校验收据。
              </p>
            </div>
          </header>
          <label className="field">
            <span className="field__label">允许的 bundle id（逗号分隔，结尾 * 表示前缀通配）</span>
            <textarea
              rows={2}
              value={iosBundlesInput}
              disabled={!can("configuration.security.update") || busy}
              placeholder="com.fireball.qing,WoodGrainCarver.com.app.*"
              onChange={(event) => setIosBundlesInput(event.target.value)}
            />
            <small className="field__hint">能写死就写死具体的 bundle id；通配会把同一签名商账号下任意 App 的收据都算数。</small>
          </label>
          <label className="switch-row">
            <div>
              <strong>强制认证</strong>
              <small>打开后，iOS 没有有效收据就拒绝注册和登录；关闭时维持「验不过就按硬化策略放行」。</small>
            </div>
            <input
              type="checkbox"
              checked={iosEnforce}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setIosEnforce(event.target.checked)}
            />
          </label>
          {iosEnforce ? (
            <p className="field__hint is-error" style={{ marginTop: 10 }}>
              已开启强制：企业签名包、自签包、模拟器都没有收据，这些渠道的 iOS 用户将无法注册和登录，请确认线上只走 TestFlight / App Store。
            </p>
          ) : null}
        </div>

        <div className="activity-step" style={{ marginTop: 12 }}>
          <header>
            <span>i</span>
            <div>
              <h3>当前状态</h3>
              <p>
                {verifierReady
                  ? "校验器已就绪，可以切到强制或只拦高风险。"
                  : "校验器尚未接入：只能关闭或观察。强制/只拦高风险已禁用，后端也会拒绝保存。"}
              </p>
            </div>
          </header>
        </div>
      </section>

      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">构建密钥</span>
            <h2>客户端构建密钥</h2>
            <p>
              打客户端时嵌进安装包的密钥，用来证明「这是官方打包的版本」，普通脚本复刻不出来。
              每次发版应当轮换：客户端写入新密钥的同时在这里追加一把，旧值保留一个版本周期再删。
            </p>
          </div>
          <strong style={{ color: draft.clientSecretsConfigured ? "#1a7f5a" : "#a33" }}>
            {draft.clientSecretsConfigured ? `已配置 ${draft.clientSecretCount} 把` : "尚未配置"}
          </strong>
        </header>

        <label style={{ display: "grid", gap: 6, marginBottom: 12 }}>
            <span>构建密钥（64 位十六进制，多个用英文逗号分隔）</span>
            <textarea
              rows={3}
              value={clientSecretsInput}
              disabled={!can("configuration.security.update") || busy}
              placeholder="留空表示不修改；保存后会显示已配置的全部密钥"
              onChange={(event) => setClientSecretsInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2", resize: "vertical", fontFamily: "monospace", fontSize: 12 }}
            />
            <small style={{ color: "#70868c" }}>
              这里显示当前已配置的全部密钥（逗号分隔），修改后保存立即生效；保存空值不会删除已有密钥。
            </small>
            {draft.clientSecretCount > 0 ? (
              <div style={{ display: "grid", gap: 6, marginTop: 4 }}>
                <span style={{ fontSize: 12, color: "#70868c" }}>已配置 {draft.clientSecretCount} 把：</span>
                {(draft.clientSecrets || "").split(",").filter((value) => value.trim() !== "").map((value, index) => (
                  <code
                    key={value}
                    style={{
                      display: "block",
                      padding: "6px 8px",
                      borderRadius: 8,
                      background: "#f3f7f8",
                      border: "1px solid #e2ebed",
                      fontSize: 12,
                      wordBreak: "break-all",
                    }}
                  >
                    {index + 1}. {value.trim()}
                  </code>
                ))}
              </div>
            ) : null}
        </label>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>什么时候会用到它</h3>
              <p>
                只有「设备证明」选到「强制」或「只拦高风险」时，服务端才强制要求这把密钥的证明；
                选「观察」时只记录不拦。切换强制之前，请先确认线上包已经带上了这里配置的密钥。
              </p>
            </div>
          </header>
        </div>
      </section>

      <section className="panel">
        <header className="configuration-card-heading">
          <div>
            <span className="eyebrow">热更限速</span>
            <h2>热更资源限速网关</h2>
            <p>
              热更走独立端口 28804，经过限速网关后回源。这里的参数改完保存，
              网关会在 10 秒内自动拉取并生效，不需要重启服务，也不用登录服务器。
              填 0 表示不限制。
            </p>
          </div>
          <strong style={{ color: "#1a7f5a" }}>
            {draft.hotupdateBandwidthMb > 0
              ? `上限 ${draft.hotupdateBandwidthMb} MB/s`
              : "当前不限速"}
          </strong>
        </header>

        <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))" }}>
          <label style={{ display: "grid", gap: 6 }}>
            <span>全局带宽上限（MB/s）</span>
            <input
              type="number"
              min={0}
              max={200}
              value={hotBwInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setHotBwInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2" }}
            />
            <small style={{ color: "#70868c" }}>
              所有热更下载共享这个总量。50Mbps 出口建议 4，留出余量给游戏长连接。
            </small>
          </label>

          <label style={{ display: "grid", gap: 6 }}>
            <span>大文件阈值（KB）</span>
            <input
              type="number"
              min={0}
              max={102400}
              value={hotBigFileInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setHotBigFileInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2" }}
            />
            <small style={{ color: "#70868c" }}>
              小于此值的文件不限速。设 512 可让增量热更完全无感，只有大图和大字体受限制。
            </small>
          </label>

          <label style={{ display: "grid", gap: 6 }}>
            <span>全局并发上限</span>
            <input
              type="number"
              min={0}
              max={2000}
              value={hotGlobalInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setHotGlobalInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2" }}
            />
            <small style={{ color: "#70868c" }}>
              同时正在进行的下载连接数。过低会拖慢并发下载，过高会占用文件描述符。
            </small>
          </label>

          <label style={{ display: "grid", gap: 6 }}>
            <span>连接数硬上限</span>
            <input
              type="number"
              min={0}
              max={20000}
              value={hotConnInput}
              disabled={!can("configuration.security.update") || busy}
              onChange={(event) => setHotConnInput(event.target.value)}
              style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid #cfe0e2" }}
            />
            <small style={{ color: "#70868c" }}>
              超过这个连接数直接在 TCP 层拒绝，是抗连接洪水的兜底。
            </small>
          </label>
        </div>

        <div className="activity-step">
          <header>
            <span>i</span>
            <div>
              <h3>参数怎么定</h3>
              <p>
                全局带宽 ≈ 出口带宽(Mbps) ÷ 8 × 0.7。例如 50Mbps 出口取 4（约 32Mbps），
                留 18Mbps 给游戏，单人首次热更 134MB 约需 33 秒；
                被批量下载时总量被这个值封住，站点不会被打挂。
              </p>
            </div>
          </header>
        </div>
      </section>

      <section className="configuration-savebar">
        <div>
          <strong>{dirty ? "注册防护设置有未保存的改动" : "当前设置已生效"}</strong>
          <p>保存后立即生效，不需要重启服务；进度条为读取时的今日注册数，点「刷新进度」可重新拉取。</p>
        </div>
        <Button variant="secondary" disabled={busy} onClick={() => void load()}>
          刷新进度
        </Button>
        <Button
          variant="secondary"
          disabled={!dirty || busy}
          onClick={() => {
            setDraft(original);
            setLimitInput(String(original.registrationDailyLimit));
            setStableLimitInput(String(original.registrationStableDeviceLimit));
            setStableWindowInput(String(original.registrationStableDeviceWindowHours));
            setAttestMode(original.attestMode);
            setAttestPlatforms(original.attestPlatforms);
            setAttestFallback(original.attestFallback);
            setAttestRolloutInput(String(original.attestRollout));
            setAndroidPackageInput(original.androidPackageNames || "");
            setAndroidSignatureInput(original.androidSignatureSha256 || "");
            setAndroidRequireChain(original.androidRequireTrustedChain !== false);
            setAndroidMinTrust(typeof original.androidMinTrust === "number" ? original.androidMinTrust : 2);
            setHardenedDeviceInput(String(original.hardenedDeviceLimit ?? 0));
            setHardenedWindowInput(String(original.hardenedDeviceWindowHours ?? 24));
            setHardenedFpInput(String(original.hardenedFingerprintLimit ?? 0));
            setIosBundlesInput(original.iosReceiptBundles || "");
            setIosEnforce(Boolean(original.iosReceiptEnforce));
          }}
        >
          放弃修改
        </Button>
        <Button
          disabled={!dirty || busy || !can("configuration.security.update")}
          onClick={() => void save()}
        >
          {busy ? "正在保存…" : "保存设置"}
        </Button>
      </section>
    </div>
  );
}
