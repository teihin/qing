package org.cocos2dx.javascript;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.KeyStore;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;

/**
 * JS 只调这里：hello / ack / seal / open 四个动作。
 * 协议、KDF、帧格式、client_secret 全在原生 C++（qing_reg_core.cpp）。
 */
public final class QingRegBridge {
    private static final String KEY_ALIAS = "qing_reg_device_v1";
    private static Context applicationContext;

    private QingRegBridge() {
    }

    private static boolean libraryLoaded = false;

    static {
        try {
            nativeRegister();
            // 只有真正能调到原生实现，才算加载成功；并入主库后仍可能因裁剪丢符号。
            libraryLoaded = nativeReady();
            android.util.Log.i("QingRegBridge", "native ready=" + libraryLoaded);
        } catch (Throwable error) {
            libraryLoaded = false;
            android.util.Log.e("QingRegBridge", "native init failed", error);
        }
    }

    public static synchronized void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    // ---- JNI ----
    private static native void nativeRegister();

    private static native String nativeHello(String serverPub, String deviceId, String devicePub, String platform, String build);
    private static native String nativeAck(String ackJson, String account);
    private static native String nativeSeal(String plainJson);
    private static native String nativeOpen(String frameHex);
    private static native void nativeReset();
    private static native boolean nativeReady();
    private static native String nativeProof(String salt, String build, String platform, String deviceId,
                                             String devicePub, String cnonce, String cpub);

    /**
     * JS 路径生成 hello.proof：构建密钥只在原生，脚本里没有密钥。
     * 原文与服务端 CanonicalClientProof 一致：build|platform|deviceId|devicePub|cnonce|cpub。
     */
    public static String Proof(String salt, String build, String platform, String deviceId,
                               String devicePub, String cnonce, String cpub) {
        if (!libraryLoaded) return "";
        try {
            String value = nativeProof(salt, build, platform, deviceId, devicePub, cnonce, cpub);
            return value == null ? "" : value;
        } catch (Throwable error) {
            android.util.Log.e("QingRegBridge", "proof failed", error);
            return "";
        }
    }

    private static final String PREF = "qing_reg_sw";
    private static final String PREF_KEY = "device_key_pkcs8";

    /** Keystore 不可用时的软件密钥（仍不可导出到 JS，只在本进程内签名）。 */
    private static java.security.PrivateKey softwareKey() {
        try {
            android.content.SharedPreferences sp = applicationContext.getSharedPreferences(PREF, 0);
            String stored = sp.getString(PREF_KEY, "");
            java.security.KeyFactory factory = java.security.KeyFactory.getInstance("EC");
            if (stored != null && !stored.isEmpty()) {
                byte[] der = Base64.decode(stored, Base64.NO_WRAP);
                return factory.generatePrivate(new java.security.spec.PKCS8EncodedKeySpec(der));
            }
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
            generator.initialize(new ECGenParameterSpec("secp256r1"));
            KeyPair pair = generator.generateKeyPair();
            sp.edit().putString(PREF_KEY, Base64.encodeToString(pair.getPrivate().getEncoded(), Base64.NO_WRAP)).apply();
            return pair.getPrivate();
        } catch (Exception error) {
            android.util.Log.e("QingRegBridge", "softwareKey failed", error);
            return null;
        }
    }

    private static String signWith(java.security.PrivateKey key, String message) {
        try {
            Signature signature = Signature.getInstance("SHA256withECDSA");
            signature.initSign(key);
            signature.update(message.getBytes("UTF-8"));
            return Base64.encodeToString(signature.sign(), Base64.NO_WRAP);
        } catch (Exception error) {
            android.util.Log.e("QingRegBridge", "sign failed", error);
            return "";
        }
    }

    /** 平台回调：C++ 调回来取设备签名（私钥在 Keystore）。 */
    public static String SignHex(String message) {
        try {
            KeyStore store = KeyStore.getInstance("AndroidKeyStore");
            store.load(null);
            java.security.PrivateKey key = (java.security.PrivateKey) store.getKey(KEY_ALIAS, null);
            if (key == null) {
                return "";
            }
            String hardware = signWith(key, message);
            if (!hardware.isEmpty()) {
                return hardware;
            }
        } catch (Exception error) {
            android.util.Log.e("QingRegBridge", "keystore sign failed, fallback", error);
        }
        java.security.PrivateKey fallback = softwareKey();
        return fallback == null ? "" : signWith(fallback, message);
    }

    /** 平台回调：安卓 Key Attestation。 */
    public static String AttestJson(String challengeHex) {
        return QingDeviceBridge.GenerateAttestation(challengeHex);
    }

    /** 确保设备密钥存在，返回未压缩公钥 base64。 */
    public static String EnsureDeviceKey() {
        try {
            KeyStore store = KeyStore.getInstance("AndroidKeyStore");
            store.load(null);
            if (!store.containsAlias(KEY_ALIAS)) {
                KeyPairGenerator generator = KeyPairGenerator.getInstance(
                        KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore");
                generator.initialize(new KeyGenParameterSpec.Builder(
                        KEY_ALIAS, KeyProperties.PURPOSE_SIGN)
                        .setAlgorithmParameterSpec(new ECGenParameterSpec("secp256r1"))
                        .setDigests(KeyProperties.DIGEST_SHA256)
                        .build());
                generator.generateKeyPair();
            }
            java.security.cert.Certificate certificate = store.getCertificate(KEY_ALIAS);
            if (certificate == null) {
                return "";
            }
            byte[] encoded = certificate.getPublicKey().getEncoded();
            if (encoded.length < 65) {
                return "";
            }
            byte[] point = new byte[65];
            System.arraycopy(encoded, encoded.length - 65, point, 0, 65);
            return Base64.encodeToString(point, Base64.NO_WRAP);
        } catch (Exception error) {
            return "";
        }
    }

    // ---- JS 入口 ----
    public static String Hello(String serverPub, String deviceId, String platform, String build) {
        String devicePub = EnsureDeviceKey();
        if (devicePub == null || devicePub.isEmpty()) {
            return "";
        }
        return nativeHello(serverPub, deviceId, devicePub, platform, build);
    }

    public static String Ack(String ackJson, String account) { return nativeAck(ackJson, account); }
    public static String Seal(String plainJson) { return nativeSeal(plainJson); }
    public static String Open(String frameHex) { return nativeOpen(frameHex); }
    public static void Reset() { nativeReset(); }
    public static boolean Ready() { return libraryLoaded && nativeReady(); }
}
