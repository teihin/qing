package org.cocos2dx.javascript;

import android.content.Context;
import android.os.Build;
import android.provider.Settings;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyPairGenerator;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.cert.Certificate;
import java.security.spec.ECGenParameterSpec;

/** Stable device identity used by the anti-theft login protocol. */
public final class QingDeviceBridge {
    private static Context applicationContext;
    private static final SecureRandom RNG = new SecureRandom();

    private QingDeviceBridge() {
    }

    public static synchronized void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public static synchronized void clear() {
        applicationContext = null;
    }

    public static String GetDeviceId() {
        Context context = applicationContext;
        if (context == null) {
            return "";
        }
        String value = Settings.Secure.getString(
                context.getContentResolver(), Settings.Secure.ANDROID_ID);
        if (value == null || value.length() < 8 || value.length() > 255
                || "9774d56d682e549c".equalsIgnoreCase(value)) {
            return "";
        }
        return value;
    }

    /** 注册安全通道用：返回 byteCount 字节的十六进制随机串（SecureRandom）。 */
    public static String RandomHex(int byteCount) {
        if (byteCount <= 0 || byteCount > 256) {
            return "";
        }
        byte[] buffer = new byte[byteCount];
        RNG.nextBytes(buffer);
        StringBuilder builder = new StringBuilder(byteCount * 2);
        for (byte value : buffer) {
            builder.append(String.format("%02x", value & 0xFF));
        }
        return builder.toString();
    }

    /**
     * 注册 L2：生成带 attestationChallenge 的硬件密钥，返回证书链 JSON。
     * 返回格式：{"platform":"android","chain":["base64 der", ...]}；失败返回空串。
     */
    public static String GenerateAttestation(String challengeHex) {
        if (Build.VERSION.SDK_INT < 23 || challengeHex == null || challengeHex.length() == 0
                || challengeHex.length() % 2 != 0) {
            return "";
        }
        byte[] challenge = new byte[challengeHex.length() / 2];
        try {
            for (int i = 0; i < challenge.length; i++) {
                challenge[i] = (byte) Integer.parseInt(challengeHex.substring(i * 2, i * 2 + 2), 16);
            }
        } catch (NumberFormatException error) {
            return "";
        }
        String alias = "qing_reg_attest_" + System.currentTimeMillis();
        try {
            KeyStore keyStore = KeyStore.getInstance("AndroidKeyStore");
            keyStore.load(null);
            KeyPairGenerator generator = KeyPairGenerator.getInstance(
                    KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore");
            KeyGenParameterSpec spec = new KeyGenParameterSpec.Builder(
                    alias, KeyProperties.PURPOSE_SIGN)
                    .setAlgorithmParameterSpec(new ECGenParameterSpec("secp256r1"))
                    .setDigests(KeyProperties.DIGEST_SHA256)
                    .setAttestationChallenge(challenge)
                    .build();
            generator.initialize(spec);
            generator.generateKeyPair();

            Certificate[] chain = keyStore.getCertificateChain(alias);
            if (chain == null || chain.length == 0) {
                return "";
            }
            StringBuilder out = new StringBuilder("{\"platform\":\"android\",\"chain\":[");
            for (int i = 0; i < chain.length; i++) {
                if (i > 0) {
                    out.append(',');
                }
                out.append('"').append(Base64.encodeToString(chain[i].getEncoded(), Base64.NO_WRAP)).append('"');
            }
            out.append("]}");
            return out.toString();
        } catch (Exception error) {
            return "";
        } finally {
            try {
                KeyStore keyStore = KeyStore.getInstance("AndroidKeyStore");
                keyStore.load(null);
                keyStore.deleteEntry(alias);
            } catch (Exception ignored) {
                // 删除失败只影响本地残留，不影响本次证明。
            }
        }
    }
}
