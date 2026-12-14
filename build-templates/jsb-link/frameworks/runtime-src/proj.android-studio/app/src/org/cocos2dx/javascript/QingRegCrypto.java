package org.cocos2dx.javascript;

import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.X509EncodedKeySpec;
import javax.crypto.KeyAgreement;

/**
 * 原生注册核心的平台后端：只提供 ECDH 原语。
 * 私有 KDF / 帧格式 / 协议组合全部在 C++（qing_reg_core.cpp），这里不实现。
 */
public final class QingRegCrypto {
    private static KeyPair pending;

    private QingRegCrypto() {
    }

    /** 生成 P-256 临时密钥对，返回未压缩点 hex（65 字节）。 */
    public static synchronized String GenerateEphemeral() {
        try {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
            generator.initialize(new ECGenParameterSpec("secp256r1"));
            pending = generator.generateKeyPair();
            byte[] encoded = pending.getPublic().getEncoded();
            return toUncompressedHex(encoded);
        } catch (Exception error) {
            return "";
        }
    }

    /** 用临时私钥与对端未压缩点做 ECDH，返回共享密钥 hex。 */
    public static synchronized String SharedSecret(String peerUncompressedHex) {
        if (pending == null || peerUncompressedHex == null) {
            return "";
        }
        try {
            byte[] encoded = wrapUncompressed(peerUncompressedHex);
            PublicKey peer = KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(encoded));
            KeyAgreement agreement = KeyAgreement.getInstance("ECDH");
            agreement.init(pending.getPrivate());
            agreement.doPhase(peer, true);
            byte[] secret = agreement.generateSecret();
            return toHex(secret);
        } catch (Exception error) {
            return "";
        }
    }

    public static synchronized void Reset() {
        pending = null;
    }

    private static String toHex(byte[] data) {
        StringBuilder builder = new StringBuilder(data.length * 2);
        for (byte value : data) {
            builder.append(String.format("%02x", value & 0xFF));
        }
        return builder.toString();
    }

    /** 从 X.509 SubjectPublicKeyInfo 里取出 04||X||Y。 */
    private static String toUncompressedHex(byte[] encoded) {
        if (encoded.length < 65) {
            return "";
        }
        byte[] point = new byte[65];
        System.arraycopy(encoded, encoded.length - 65, point, 0, 65);
        return toHex(point);
    }

    /** 把 04||X||Y 包装成 X.509 SubjectPublicKeyInfo。 */
    private static byte[] wrapUncompressed(String hex) {
        byte[] point = new byte[65];
        for (int i = 0; i < 65; i++) {
            point[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
        }
        byte[] prefix = new byte[]{
                0x30, 0x59, 0x30, 0x13, 0x06, 0x07, 0x2A, (byte) 0x86, 0x48, (byte) 0xCE,
                0x3D, 0x02, 0x01, 0x06, 0x08, 0x2A, (byte) 0x86, 0x48, (byte) 0xCE, 0x3D,
                0x03, 0x01, 0x07, 0x03, 0x42, 0x00
        };
        byte[] out = new byte[prefix.length + 65];
        System.arraycopy(prefix, 0, out, 0, prefix.length);
        System.arraycopy(point, 0, out, prefix.length, 65);
        return out;
    }
}
