
// 安卓平台后端：ECDH 用 Conscrypt(P-256)，随机数用 SecureRandom。
// 私钥只存在 AndroidKeyStore/Java 侧，不进入 JS。
#include "qing_reg_crypto.h"

#include <jni.h>
#include <android/log.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

extern JavaVM *g_qing_reg_jvm;

namespace {

JNIEnv *env() {
    JNIEnv *value = nullptr;
    if (!g_qing_reg_jvm) return nullptr;
    if (g_qing_reg_jvm->GetEnv(reinterpret_cast<void **>(&value), JNI_VERSION_1_6) != JNI_OK) {
        return nullptr;
    }
    return value;
}

// 调静态方法 (String)->String
std::string call_string(JNIEnv *e, const char *cls, const char *method, const char *arg) {
    jclass clazz = e->FindClass(cls);
    if (!clazz) return std::string();
    jmethodID id = e->GetStaticMethodID(clazz, method, "(Ljava/lang/String;)Ljava/lang/String;");
    if (!id) return std::string();
    jstring input = e->NewStringUTF(arg);
    jstring result = (jstring)e->CallStaticObjectMethod(clazz, id, input);
    e->DeleteLocalRef(input);
    if (!result) return std::string();
    const char *chars = e->GetStringUTFChars(result, nullptr);
    std::string out = chars ? chars : "";
    if (chars) e->ReleaseStringUTFChars(result, chars);
    e->DeleteLocalRef(result);
    return out;
}

std::string call_string_noarg(JNIEnv *e, const char *cls, const char *method) {
    jclass clazz = e->FindClass(cls);
    if (!clazz) return std::string();
    jmethodID id = e->GetStaticMethodID(clazz, method, "()Ljava/lang/String;");
    if (!id) return std::string();
    jstring result = (jstring)e->CallStaticObjectMethod(clazz, id);
    if (!result) return std::string();
    const char *chars = e->GetStringUTFChars(result, nullptr);
    std::string out = chars ? chars : "";
    if (chars) e->ReleaseStringUTFChars(result, chars);
    e->DeleteLocalRef(result);
    return out;
}

std::vector<uint8_t> from_hex(const std::string &hex) {
    std::vector<uint8_t> out;
    if (hex.size() % 2 != 0) return out;
    out.resize(hex.size() / 2);
    for (size_t i = 0; i < out.size(); ++i) {
        int hi = hex[i * 2], lo = hex[i * 2 + 1];
        auto val = [](int c) -> int {
            if (c >= 48 && c <= 57) return c - 48;
            if (c >= 97 && c <= 102) return c - 87;
            if (c >= 65 && c <= 70) return c - 55;
            return -1;
        };
        int a = val(hi), b = val(lo);
        if (a < 0 || b < 0) return {};
        out[i] = uint8_t((a << 4) | b);
    }
    return out;
}

std::string to_hex(const std::vector<uint8_t> &data) {
    static const char *digits = "0123456789abcdef";
    std::string out;
    out.resize(data.size() * 2);
    for (size_t i = 0; i < data.size(); ++i) {
        out[i * 2] = digits[data[i] >> 4];
        out[i * 2 + 1] = digits[data[i] & 0x0F];
    }
    return out;
}

}  // namespace

int qing_ecdh_generate(std::vector<uint8_t> *priv, std::vector<uint8_t> *pub) {
    JNIEnv *e = env();
    if (!e) return -1;
    std::string hex = call_string_noarg(e, "org/cocos2dx/javascript/QingRegCrypto", "GenerateEphemeral");
    std::vector<uint8_t> point = from_hex(hex);
    if (point.size() != 65) return -2;
    pub->assign(point.begin(), point.end());
    priv->assign(1, 0);
    return 0;
}

void qing_ecdh_keep(const std::vector<uint8_t> &) {
    // 私钥保存在 Java 侧（QingRegCrypto.pending）。
}

int qing_ecdh_shared_take(const std::vector<uint8_t> &peer_pub, std::vector<uint8_t> *out) {
    JNIEnv *e = env();
    if (!e || peer_pub.size() != 65) return -1;
    std::string hex = call_string(e, "org/cocos2dx/javascript/QingRegCrypto", "SharedSecret", to_hex(peer_pub).c_str());
    std::vector<uint8_t> shared = from_hex(hex);
    if (shared.empty()) return -2;
    out->assign(shared.begin(), shared.end());
    return 0;
}

int qing_random_bytes(uint8_t *out, size_t len) {
    JNIEnv *e;
    if (!out || len == 0) return -1;

    // 优先读 /dev/urandom：不依赖 JavaVM 初始化顺序，
    // gateway 与 regcore 谁先调用都能拿到随机数。
    {
        FILE *fp = fopen("/dev/urandom", "rb");
        if (fp) {
            size_t got = fread(out, 1, len, fp);
            fclose(fp);
            if (got == len) return 0;
        }
    }

    e = env();
    if (!e) return -1;
    jclass clazz = e->FindClass("org/cocos2dx/javascript/QingDeviceBridge");
    if (!clazz) return -2;
    jmethodID id = e->GetStaticMethodID(clazz, "RandomHex", "(I)Ljava/lang/String;");
    if (!id) return -3;
    jstring result = (jstring)e->CallStaticObjectMethod(clazz, id, (jint)len);
    if (!result) return -4;
    const char *chars = e->GetStringUTFChars(result, nullptr);
    std::string hex = chars ? chars : "";
    if (chars) e->ReleaseStringUTFChars(result, chars);
    e->DeleteLocalRef(result);
    std::vector<uint8_t> bytes = from_hex(hex);
    if (bytes.size() != len) return -5;
    std::memcpy(out, bytes.data(), len);
    return 0;
}

void qing_debug_log(const char *tag, const char *message) {
    __android_log_print(ANDROID_LOG_INFO, tag ? tag : "QingReg", "%s", message ? message : "");
}
