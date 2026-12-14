// JNI 包装：把 qing_reg_bridge 的动作暴露给 Java。
#include <jni.h>
#include <cstdlib>
#include <cstring>
#include <string>

#include "qing_reg_bridge.h"

JavaVM *g_qing_reg_jvm = nullptr;


namespace {
JavaVM *ensure_jvm(JNIEnv *env) {
    if (!g_qing_reg_jvm && env) {
        env->GetJavaVM(&g_qing_reg_jvm);
    }
    return g_qing_reg_jvm;
}
}  // namespace

namespace {

std::string to_string(JNIEnv *env, jstring value) {
    if (!value) return std::string();
    const char *chars = env->GetStringUTFChars(value, nullptr);
    std::string out = chars ? chars : "";
    if (chars) env->ReleaseStringUTFChars(value, chars);
    return out;
}

jstring to_jstring(JNIEnv *env, char *value) {
    if (!value) return env->NewStringUTF("");
    jstring out = env->NewStringUTF(value);
    qing_bridge_free(value);
    return out;
}

char *call_static_string(JNIEnv *env, const char *method, const char *input) {
    jclass clazz = env->FindClass("org/cocos2dx/javascript/QingRegBridge");
    if (!clazz) return nullptr;
    jmethodID id = env->GetStaticMethodID(clazz, method, "(Ljava/lang/String;)Ljava/lang/String;");
    if (!id) return nullptr;
    jstring arg = env->NewStringUTF(input);
    jstring result = (jstring)env->CallStaticObjectMethod(clazz, id, arg);
    env->DeleteLocalRef(arg);
    if (!result) return nullptr;
    const char *chars = env->GetStringUTFChars(result, nullptr);
    char *out = nullptr;
    if (chars) {
        size_t len = std::strlen(chars);
        out = static_cast<char *>(std::malloc(len + 1));
        if (out) std::memcpy(out, chars, len + 1);
        env->ReleaseStringUTFChars(result, chars);
    }
    env->DeleteLocalRef(result);
    return out;
}

}  // namespace

extern "C" {

static jstring n_hello(JNIEnv *env, jclass, jstring serverPub,
                                                      jstring deviceId, jstring devicePub,
                                                      jstring platform, jstring build) {
    ensure_jvm(env);
    return to_jstring(env, qing_bridge_hello(to_string(env, serverPub).c_str(),
                                             to_string(env, deviceId).c_str(),
                                             to_string(env, devicePub).c_str(),
                                             to_string(env, platform).c_str(),
                                             to_string(env, build).c_str()));
}

static jstring n_ack(JNIEnv *env, jclass, jstring ack, jstring account) {
    ensure_jvm(env);
    char error[128] = {0};
    return to_jstring(env, qing_bridge_ack(to_string(env, ack).c_str(), to_string(env, account).c_str(), error, sizeof(error)));
}

static jstring n_seal(JNIEnv *env, jclass, jstring plain) {
    ensure_jvm(env);
    return to_jstring(env, qing_bridge_seal(to_string(env, plain).c_str()));
}

static jstring n_open(JNIEnv *env, jclass, jstring frame) {
    ensure_jvm(env);
    return to_jstring(env, qing_bridge_open(to_string(env, frame).c_str()));
}

static void n_reset(JNIEnv *, jclass) {
    qing_bridge_reset();
}

// JS 路径生成 v3 客户端证明：构建密钥只在原生，脚本里没有 secret。
static jstring n_proof(JNIEnv *env, jclass, jstring salt, jstring build, jstring platform,
                       jstring deviceId, jstring devicePub, jstring cnonce, jstring cpub) {
    ensure_jvm(env);
    return to_jstring(env, qing_bridge_proof(
        to_string(env, salt).c_str(),
        to_string(env, build).c_str(),
        to_string(env, platform).c_str(),
        to_string(env, deviceId).c_str(),
        to_string(env, devicePub).c_str(),
        to_string(env, cnonce).c_str(),
        to_string(env, cpub).c_str()));
}

static jboolean n_ready(JNIEnv *, jclass) {
    return qing_bridge_ready() ? JNI_TRUE : JNI_FALSE;
}

char *qing_platform_sign_hex(const char *message) {
    JNIEnv *env = nullptr;
    if (!g_qing_reg_jvm) return nullptr;
    if (g_qing_reg_jvm->GetEnv(reinterpret_cast<void **>(&env), JNI_VERSION_1_6) != JNI_OK) return nullptr;
    return call_static_string(env, "SignHex", message);
}

char *qing_platform_attest(const char *challenge) {
    JNIEnv *env = nullptr;
    if (!g_qing_reg_jvm) return nullptr;
    if (g_qing_reg_jvm->GetEnv(reinterpret_cast<void **>(&env), JNI_VERSION_1_6) != JNI_OK) return nullptr;
    return call_static_string(env, "AttestJson", challenge);
}



}  // extern "C"


namespace {
const JNINativeMethod kMethods[] = {
    {"nativeHello", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", (void *)n_hello},
    {"nativeAck", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", (void *)n_ack},
    {"nativeSeal", "(Ljava/lang/String;)Ljava/lang/String;", (void *)n_seal},
    {"nativeOpen", "(Ljava/lang/String;)Ljava/lang/String;", (void *)n_open},
    {"nativeReset", "()V", (void *)n_reset},
    {"nativeReady", "()Z", (void *)n_ready},
    {"nativeProof", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", (void *)n_proof},
};

// 唯一按名字导出的 JNI 入口：只负责把其余方法注册进 JVM。
extern "C" JNIEXPORT void JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeRegister(JNIEnv *env, jclass clazz) {
    jclass target = env->FindClass("org/cocos2dx/javascript/QingRegBridge");
    if (!target) return;
    env->RegisterNatives(target, kMethods, sizeof(kMethods) / sizeof(kMethods[0]));
    (void)clazz;
}


// 备用入口：RegisterNatives 失败时 JVM 会按名字回退到这里。
extern "C" JNIEXPORT jstring JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeProof(
        JNIEnv *env, jclass clazz, jstring salt, jstring build, jstring platform,
        jstring deviceId, jstring devicePub, jstring cnonce, jstring cpub) {
    return n_proof(env, clazz, salt, build, platform, deviceId, devicePub, cnonce, cpub);
}
}  // namespace

// 由主库 JNI_OnLoad 调用；不导出符号名，逆向看不到 Java_... 入口。

