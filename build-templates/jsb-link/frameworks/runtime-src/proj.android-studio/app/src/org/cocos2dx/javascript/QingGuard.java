package org.cocos2dx.javascript;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.hardware.Sensor;
import android.hardware.SensorManager;
import android.os.Build;
import android.os.Debug;
import android.provider.Settings;
import android.util.Base64;
import android.util.DisplayMetrics;

import java.io.BufferedReader;
import java.io.FileReader;
import java.security.MessageDigest;
import java.util.List;

/**
 * 客户端环境自检与完整性材料。
 *
 * 定位：改包必然重签，签名证书摘要必然变化，因此「签名摘要 + 服务端白名单比对」
 * 是能真正挡住改包注入的硬约束；自检结果只是提高分析成本，不作为唯一依据。
 */
public final class QingGuard {
    // TEMP TEST ONLY: 关闭官方签名门禁以便测试测试签名 APK 的 KBE 登录；测试后改回 false。
    private static final boolean OFFICIAL_SIGNATURE_GATE_DISABLED = false;
    /**
     * 官方发布证书指纹（大写无冒号），支持多把：
     *   1) qing.keystore / alias qing （RSA 1024，旧）
     *   2) qing2.keystore / alias qing2 （RSA 2048，新）
     * 更换签名时新旧都要保留，否则旧包会直接停在官方客户端校验，连热更都不检查。
     */
    private static final String[] OFFICIAL_SIGNATURE_SHA256 = {
            "3362FB284319A3D59681D9C54A230498BAF899B3D3236AD3E597B02AA046BCBE",
            "BBAAA7F2BEB1B94297E0A5B4C7DFD3F83E8E6C1731CA5F10148CEF3B0DF0D196"
    };
    private static Context applicationContext;

    private QingGuard() {
    }

    public static synchronized void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    /**
     * 当前安装包是否由官方证书签名。测试签名、改包重签名都会返回 false。
     * 仅用于客户端本地门禁（热更/登录展示拦截）；服务端仍以 Key Attestation 为准。
     */
    public static boolean isOfficialSignature() {
        if (OFFICIAL_SIGNATURE_GATE_DISABLED) { return true; }
        String actual = signatureSha256();
        if (actual == null || actual.isEmpty()) {
            return false;
        }
        for (String allowed : OFFICIAL_SIGNATURE_SHA256) {
            if (actual.equalsIgnoreCase(allowed)) {
                return true;
            }
        }
        return false;
    }

    /** APK 签名证书的 SHA-256，大写无冒号十六进制；供 hello.sig 上报给服务端比对。 */
    public static String signatureSha256() {
        Context context = applicationContext;
        if (context == null) {
            return "";
        }
        try {
            PackageManager manager = context.getPackageManager();
            String packageName = context.getPackageName();
            Signature[] signatures;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                PackageInfo info = manager.getPackageInfo(packageName, PackageManager.GET_SIGNING_CERTIFICATES);
                signatures = info.signingInfo == null ? null
                        : (info.signingInfo.hasMultipleSigners()
                        ? info.signingInfo.getApkContentsSigners()
                        : info.signingInfo.getSigningCertificateHistory());
            } else {
                PackageInfo info = manager.getPackageInfo(packageName, PackageManager.GET_SIGNATURES);
                signatures = info.signatures;
            }
            if (signatures == null || signatures.length == 0) {
                return "";
            }
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(signatures[0].toByteArray());
            StringBuilder builder = new StringBuilder(hash.length * 2);
            for (byte value : hash) {
                builder.append(String.format("%02X", value & 0xFF));
            }
            return builder.toString();
        } catch (Throwable error) {
            return "";
        }
    }

    /** 包名，随签名一起上报，服务端可交叉校验。 */
    public static String packageName() {
        Context context = applicationContext;
        return context == null ? "" : context.getPackageName();
    }

    /** 包名 + 版本等基本信息，便于服务端区分构建。 */
    public static String buildTag() {
        Context context = applicationContext;
        if (context == null) {
            return "";
        }
        try {
            PackageInfo info = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
            return info.versionName == null ? "" : info.versionName;
        } catch (Throwable error) {
            return "";
        }
    }

    /**
     * 运行环境自检：返回空串表示正常，否则返回检测到的风险标记。
     * 只在注册前调用，异常时由调用方决定是否继续。
     */
    public static String runtimeCheck() {
        if (Debug.isDebuggerConnected() || Debug.waitingForDebugger()) {
            return "debugger";
        }
        String status = readText("/proc/self/status");
        if (status != null) {
            for (String line : status.split("\n")) {
                if (line.startsWith("TracerPid:")) {
                    String value = line.substring("TracerPid:".length()).trim();
                    if (!"0".equals(value)) {
                        return "tracer";
                    }
                }
            }
        }
        String maps = readText("/proc/self/maps");
        if (maps != null) {
            String lower = maps.toLowerCase();
            if (lower.contains("frida") || lower.contains("gum-js-loop") || lower.contains("gadget")) {
                return "hook";
            }
            if (lower.contains("xposed") || lower.contains("edxposed") || lower.contains("lsposed")) {
                return "hook";
            }
        }
        return "";
    }

    private static String readText(String path) {
        BufferedReader reader = null;
        try {
            reader = new BufferedReader(new FileReader(path));
            StringBuilder builder = new StringBuilder();
            String line;
            int lines = 0;
            while ((line = reader.readLine()) != null) {
                builder.append(line).append('\n');
                if (++lines > 4096) {
                    break;
                }
            }
            return builder.toString();
        } catch (Throwable error) {
            return null;
        } finally {
            if (reader != null) {
                try {
                    reader.close();
                } catch (Throwable ignored) {
                }
            }
        }
    }

    /** 保留：便于将来对本地配置做签名绑定。 */
    public static String base64Sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return Base64.encodeToString(digest.digest(value.getBytes("UTF-8")), Base64.NO_WRAP);
        } catch (Throwable error) {
            return "";
        }
    }

    public static String hardwareFingerprint() {
        Context context = applicationContext;
        if (context == null) {
            return "";
        }
        try {
            StringBuilder builder = new StringBuilder(256);
            builder.append("b=").append(Build.BOARD)
                    .append("|br=").append(Build.BRAND)
                    .append("|d=").append(Build.DEVICE)
                    .append("|m=").append(Build.MANUFACTURER)
                    .append("|mo=").append(Build.MODEL)
                    .append("|p=").append(Build.PRODUCT)
                    .append("|hw=").append(Build.HARDWARE)
                    .append("|cpu=").append(Runtime.getRuntime().availableProcessors());
            if (Build.SUPPORTED_ABIS != null && Build.SUPPORTED_ABIS.length > 0) {
                builder.append("|abi=").append(Build.SUPPORTED_ABIS[0]);
            }
            DisplayMetrics metrics = context.getResources().getDisplayMetrics();
            builder.append("|s=").append(metrics.widthPixels).append("x").append(metrics.heightPixels)
                    .append("@").append(metrics.densityDpi);
            SensorManager sensorManager = (SensorManager) context.getSystemService(Context.SENSOR_SERVICE);
            if (sensorManager != null) {
                List<Sensor> sensors = sensorManager.getSensorList(Sensor.TYPE_ALL);
                builder.append("|sn=").append(sensors == null ? 0 : sensors.size());
            }
            builder.append("|aid=").append(Settings.Secure.getString(
                    context.getContentResolver(), Settings.Secure.ANDROID_ID));
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(builder.toString().getBytes("UTF-8"));
            StringBuilder out = new StringBuilder(hash.length * 2);
            for (byte value : hash) {
                out.append(String.format("%02X", value & 0xFF));
            }
            return out.toString();
        } catch (Throwable error) {
            return "";
        }
    }
}
