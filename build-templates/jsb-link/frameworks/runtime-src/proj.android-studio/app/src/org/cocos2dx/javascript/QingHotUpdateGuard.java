package org.cocos2dx.javascript;

import android.content.Context;
import android.util.Base64;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;

/**
 * 热更新离线签名校验（Android 原生可信根）。
 *
 * - generate_hot_update.py 用本地私钥为 project.manifest / version.manifest 各生成同名 .sig
 *   （ECDSA P-256 + SHA-256，签名内容为 canonicalManifestBytes 生成的规范化摘要，不是 JSON 原始排版）。
 * - 规范化摘要只包含 version/packageUrl/remoteManifestUrl/remoteVersionUrl/searchPaths/assets 的
 *   size/md5/compressed，忽略 Cocos 写回的 updating/download_state，因此引擎重写清单后仍可验签。
 * - 启动时 main.js 调用 verifyInstalled()：验清单签名并校验清单内脚本/配置的 MD5，失败则删除 Remote 缓存。
 * - AssetsManager 下载校验回调通过 verifyFileMd5() 按已签名清单校验每个新下载的资源。
 */
public final class QingHotUpdateGuard {
    private static final String TAG = "QingHotUpdateGuard";

    /** 热更新清单验签公钥：SPKI DER 的 Base64（对应本地 .hot-update-signing-key.pem）。 */
    private static final String HOT_UPDATE_PUBLIC_KEY_DER_BASE64 =
            "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEDzPUziV+P+/WpKaMPIiSiPgLHb4fnZSD0pK6Y8aOSRwNWHFkANJw/tzOrLNjUbFu09/xXQPubmWkf0YggOw2/A==";

    private static Context applicationContext;

    private QingHotUpdateGuard() {
    }

    public static synchronized void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    /**
     * 启动时校验已安装的热更新缓存：清单签名 + 清单内脚本/配置类文件（.jsc/.js/.json）的 MD5。
     * 校验失败会删除 Remote 缓存并返回 false，让 main.js 清除搜索路径、回退 APK 内置资源。
     */
    public static boolean verifyInstalled() {
        try {
            Context context = applicationContext;
            if (context == null) {
                return false;
            }
            File remoteDir = new File(context.getFilesDir(), "Remote");
            File manifest = new File(remoteDir, "project.manifest");
            File signature = new File(remoteDir, "project.manifest.sig");
            if (!manifest.isFile() || !signature.isFile()) {
                // 旧版未签名缓存或残缺缓存：整目录清掉，回退 APK 内置资源。
                cleanupQuietly(remoteDir);
                return false;
            }
            String signatureText = readSmallText(signature, 4096).trim();
            JSONObject root = new JSONObject(readSmallText(manifest, 16 * 1024 * 1024));
            byte[] canonical = canonicalManifestBytes(root);
            if (canonical == null || !verifyDerSignature(canonical, signatureText)) {
                Log.w(TAG, "hot-update manifest signature rejected");
                cleanupQuietly(remoteDir);
                return false;
            }
            JSONObject assets = root.optJSONObject("assets");
            if (assets == null) {
                cleanupQuietly(remoteDir);
                return false;
            }
            String canonicalRoot = remoteDir.getCanonicalPath();
            String prefix = canonicalRoot + File.separator;
            Iterator<String> keys = assets.keys();
            int verified = 0;
            while (keys.hasNext()) {
                String relative = keys.next();
                if (!shouldVerifyAtBoot(relative)) {
                    continue;
                }
                File target = new File(remoteDir, relative);
                String canonicalTarget = target.getCanonicalPath();
                if (!canonicalTarget.startsWith(prefix) || !target.isFile()) {
                    Log.w(TAG, "hot-update script missing/unsafe path: " + relative);
                    cleanupQuietly(remoteDir);
                    return false;
                }
                JSONObject asset = assets.optJSONObject(relative);
                if (asset == null) {
                    cleanupQuietly(remoteDir);
                    return false;
                }
                String expectedMd5 = asset.optString("md5", "").toLowerCase(Locale.US);
                if (expectedMd5.length() != 32) {
                    cleanupQuietly(remoteDir);
                    return false;
                }
                long expectedSize = asset.optLong("size", -1L);
                boolean compressed = asset.optBoolean("compressed", false);
                if (!compressed && expectedSize >= 0 && target.length() != expectedSize) {
                    Log.w(TAG, "hot-update script size mismatch: " + relative);
                    cleanupQuietly(remoteDir);
                    return false;
                }
                if (!md5Matches(target, expectedMd5)) {
                    Log.w(TAG, "hot-update script md5 mismatch: " + relative);
                    cleanupQuietly(remoteDir);
                    return false;
                }
                verified++;
            }
            if (verified == 0) {
                Log.w(TAG, "hot-update manifest has no verifiable script entries");
                cleanupQuietly(remoteDir);
                return false;
            }
            Log.i(TAG, "hot-update cache verified, scripts=" + verified);
            return true;
        } catch (Throwable error) {
            Log.w(TAG, "hot-update verifyInstalled failed", error);
            try {
                if (applicationContext != null) {
                    cleanupQuietly(new File(applicationContext.getFilesDir(), "Remote"));
                }
            } catch (Throwable ignored) {
            }
            return false;
        }
    }

    /** 只校验会被执行/解析的脚本与配置，避免每次启动对全部图片做 IO。 */
    private static boolean shouldVerifyAtBoot(String relative) {
        String lower = relative.toLowerCase(Locale.US);
        return lower.endsWith(".jsc") || lower.endsWith(".js") || lower.endsWith(".json");
    }

    /**
     * 校验下载/缓存的清单：对规范化内容验 ECDSA 签名（不依赖 JSON 排版，兼容 Cocos 回写）。
     */
    public static boolean verifyManifestSignature(String manifestPath, String signatureBase64) {
        try {
            if (manifestPath == null || signatureBase64 == null || signatureBase64.trim().isEmpty()) {
                return false;
            }
            File manifest = new File(manifestPath);
            if (!manifest.isFile()) {
                return false;
            }
            JSONObject root = new JSONObject(readSmallText(manifest, 16 * 1024 * 1024));
            byte[] canonical = canonicalManifestBytes(root);
            return canonical != null && verifyDerSignature(canonical, signatureBase64.trim());
        } catch (Throwable error) {
            Log.w(TAG, "verifyManifestSignature failed", error);
            return false;
        }
    }

    /** AssetsManager 下载校验回调：确认下载到磁盘的文件与已签名清单中的 MD5 一致。 */
    public static boolean verifyFileMd5(String filePath, String expectedMd5) {
        try {
            if (filePath == null || expectedMd5 == null) {
                return false;
            }
            String normalized = expectedMd5.trim().toLowerCase(Locale.US);
            if (normalized.length() != 32) {
                return false;
            }
            File file = new File(filePath);
            if (!file.isFile()) {
                return false;
            }
            return md5Matches(file, normalized);
        } catch (Throwable error) {
            Log.w(TAG, "verifyFileMd5 failed", error);
            return false;
        }
    }

    /**
     * 规范化摘要，必须与 tools/hot_update_signing.py 的 canonical_manifest_bytes 逐字节一致：
     * 第一行固定头，随后 version/packageUrl/remoteManifestUrl/remoteVersionUrl/searchPaths/assets 数，
     * 再按资产 key 字典序每行 key\tsize\tmd5小写\tcompressed(0/1)；换行统一 LF，UTF-8。
     */
    private static boolean isAllowedRootKey(String key) {
        return "version".equals(key) || "packageUrl".equals(key)
                || "remoteManifestUrl".equals(key) || "remoteVersionUrl".equals(key)
                || "searchPaths".equals(key) || "assets".equals(key) || "updating".equals(key);
    }

    private static boolean isAllowedAssetKey(String key) {
        return "size".equals(key) || "md5".equals(key) || "compressed".equals(key)
                || "downloadState".equals(key);
    }

    private static String requireString(JSONObject object, String key) throws Exception {
        if (!object.has(key)) {
            throw new IllegalArgumentException("missing field: " + key);
        }
        Object value = object.get(key);
        if (!(value instanceof String)) {
            throw new IllegalArgumentException("field is not string: " + key);
        }
        return (String) value;
    }

    private static boolean isMd5Hex(String value) {
        if (value == null || value.length() != 32) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            boolean digit = ch >= '0' && ch <= '9';
            boolean lower = ch >= 'a' && ch <= 'f';
            boolean upper = ch >= 'A' && ch <= 'F';
            if (!(digit || lower || upper)) {
                return false;
            }
        }
        return true;
    }

    /**
     * 规范化摘要，必须与 tools/hot_update_signing.py 的 canonical_manifest_bytes 逐字节一致：
     * 第一行固定头，随后 version/packageUrl/remoteManifestUrl/remoteVersionUrl/searchPaths/assets 数，
     * 再按资产 key 字典序（生成器生成的 key 均为百分号编码 ASCII）每行 key\tsize\tmd5小写\tcompressed(0/1)。
     * 安全约束：根字段只允许生成器使用的字段 + 运行时 updating；资产只允许 size/md5/compressed +
     * 运行时 downloadState。出现 path/group 等任何其他字段都拒绝，避免签名未覆盖的可控字段被注入。
     */
    private static byte[] canonicalManifestBytes(JSONObject root) throws Exception {
        if (root == null) {
            return null;
        }
        Iterator<String> rootKeys = root.keys();
        while (rootKeys.hasNext()) {
            String key = rootKeys.next();
            if (!isAllowedRootKey(key)) {
                throw new IllegalArgumentException("unknown manifest field: " + key);
            }
        }
        if (root.has("updating") && !(root.get("updating") instanceof Boolean)) {
            throw new IllegalArgumentException("updating is not boolean");
        }
        StringBuilder out = new StringBuilder();
        out.append("QING-HOT-MANIFEST-V1\n");
        out.append("version=").append(requireString(root, "version")).append('\n');
        out.append("packageUrl=").append(requireString(root, "packageUrl")).append('\n');
        out.append("remoteManifestUrl=").append(requireString(root, "remoteManifestUrl")).append('\n');
        out.append("remoteVersionUrl=").append(requireString(root, "remoteVersionUrl")).append('\n');
        out.append("searchPaths=");
        if (root.has("searchPaths")) {
            Object pathsObject = root.get("searchPaths");
            if (!(pathsObject instanceof JSONArray)) {
                throw new IllegalArgumentException("searchPaths is not array");
            }
            JSONArray searchPaths = (JSONArray) pathsObject;
            for (int i = 0; i < searchPaths.length(); i++) {
                Object item = searchPaths.get(i);
                if (!(item instanceof String)) {
                    throw new IllegalArgumentException("searchPaths item is not string");
                }
                if (i > 0) {
                    out.append('\u001f');
                }
                out.append((String) item);
            }
        }
        out.append('\n');
        JSONObject assets = null;
        if (root.has("assets")) {
            Object assetsObject = root.get("assets");
            if (!(assetsObject instanceof JSONObject)) {
                throw new IllegalArgumentException("assets is not object");
            }
            assets = (JSONObject) assetsObject;
        }
        List<String> keys = new ArrayList<String>();
        if (assets != null) {
            Iterator<String> iterator = assets.keys();
            while (iterator.hasNext()) {
                keys.add(iterator.next());
            }
        }
        Collections.sort(keys);
        out.append("assets=").append(keys.size()).append('\n');
        for (String key : keys) {
            Object entryObject = assets.get(key);
            if (!(entryObject instanceof JSONObject)) {
                throw new IllegalArgumentException("asset entry is not object: " + key);
            }
            JSONObject entry = (JSONObject) entryObject;
            Iterator<String> entryKeys = entry.keys();
            while (entryKeys.hasNext()) {
                String name = entryKeys.next();
                if (!isAllowedAssetKey(name)) {
                    throw new IllegalArgumentException("unknown asset field " + name + ": " + key);
                }
            }
            String md5 = requireString(entry, "md5");
            if (!isMd5Hex(md5)) {
                throw new IllegalArgumentException("invalid asset md5: " + key);
            }
            if (!entry.has("size")) {
                throw new IllegalArgumentException("missing asset size: " + key);
            }
            Object sizeObject = entry.get("size");
            if (!((sizeObject instanceof Integer) || (sizeObject instanceof Long))) {
                throw new IllegalArgumentException("invalid asset size: " + key);
            }
            long size = ((Number) sizeObject).longValue();
            if (size < 0) {
                throw new IllegalArgumentException("negative asset size: " + key);
            }
            boolean compressed = false;
            if (entry.has("compressed")) {
                Object compressedObject = entry.get("compressed");
                if (!(compressedObject instanceof Boolean)) {
                    throw new IllegalArgumentException("invalid asset compressed: " + key);
                }
                compressed = ((Boolean) compressedObject).booleanValue();
            }
            if (entry.has("downloadState")) {
                Object stateObject = entry.get("downloadState");
                if (!((stateObject instanceof Integer) || (stateObject instanceof Long))) {
                    throw new IllegalArgumentException("invalid asset downloadState: " + key);
                }
            }
            out.append(key).append('\t').append(size).append('\t').append(md5.toLowerCase(Locale.US)).append('\t')
                    .append(compressed ? '1' : '0').append('\n');
        }
        return out.toString().getBytes("UTF-8");
    }

    private static boolean verifyDerSignature(byte[] data, String signatureBase64) throws Exception {
        if (data == null || signatureBase64 == null || signatureBase64.isEmpty()) {
            return false;
        }
        byte[] signature = Base64.decode(signatureBase64, Base64.DEFAULT);
        byte[] publicDer = Base64.decode(HOT_UPDATE_PUBLIC_KEY_DER_BASE64, Base64.DEFAULT);
        PublicKey publicKey = KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(publicDer));
        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(publicKey);
        verifier.update(data);
        return verifier.verify(signature);
    }

    private static boolean md5Matches(File file, String expectedLowerHex) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("MD5");
        InputStream input = null;
        try {
            input = new FileInputStream(file);
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) > 0) {
                digest.update(buffer, 0, read);
            }
        } finally {
            if (input != null) {
                try {
                    input.close();
                } catch (Throwable ignored) {
                }
            }
        }
        byte[] hash = digest.digest();
        StringBuilder builder = new StringBuilder(hash.length * 2);
        for (byte value : hash) {
            builder.append(String.format(Locale.US, "%02x", value & 0xFF));
        }
        return builder.toString().equals(expectedLowerHex);
    }

    private static String readSmallText(File file, int maxBytes) throws Exception {
        FileInputStream input = new FileInputStream(file);
        try {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[32 * 1024];
            int total = 0;
            int read;
            while ((read = input.read(buffer)) > 0) {
                total += read;
                if (total > maxBytes) {
                    throw new IllegalStateException("file too large: " + file.getAbsolutePath());
                }
                output.write(buffer, 0, read);
            }
            return new String(output.toByteArray(), "UTF-8");
        } finally {
            try {
                input.close();
            } catch (Throwable ignored) {
            }
        }
    }

    private static void cleanupQuietly(File dir) {
        try {
            deleteRecursively(dir);
        } catch (Throwable ignored) {
        }
    }

    private static void deleteRecursively(File file) {
        if (file == null || !file.exists()) {
            return;
        }
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) {
                deleteRecursively(child);
            }
        }
        //noinspection ResultOfMethodCallIgnored
        file.delete();
    }
}