// JNI 包装：把 qing_reg_bridge 的动作暴露给 Java。
#include <jni.h>
#include <cstdlib>
#include <cstring>
#include <string>

#include "qing_reg_bridge.h"

JavaVM *g_qing_reg_jvm = nullptr;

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

JNIEXPORT jstring JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeHello(JNIEnv *env, jclass, jstring serverPub,
                                                      jstring deviceId, jstring devicePub,
                                                      jstring platform, jstring build) {
    return to_jstring(env, qing_bridge_hello(to_string(env, serverPub).c_str(),
                                             to_string(env, deviceId).c_str(),
                                             to_string(env, devicePub).c_str(),
                                             to_string(env, platform).c_str(),
                                             to_string(env, build).c_str()));
}

JNIEXPORT jstring JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeAck(JNIEnv *env, jclass, jstring ack) {
    char error[128] = {0};
    return to_jstring(env, qing_bridge_ack(to_string(env, ack).c_str(), error, sizeof(error)));
}

JNIEXPORT jstring JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeSeal(JNIEnv *env, jclass, jstring plain) {
    return to_jstring(env, qing_bridge_seal(to_string(env, plain).c_str()));
}

JNIEXPORT jstring JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeOpen(JNIEnv *env, jclass, jstring frame) {
    return to_jstring(env, qing_bridge_open(to_string(env, frame).c_str()));
}

JNIEXPORT void JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeReset(JNIEnv *, jclass) {
    qing_bridge_reset();
}

JNIEXPORT jboolean JNICALL
Java_org_cocos2dx_javascript_QingRegBridge_nativeReady(JNIEnv *, jclass) {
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

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *) {
    g_qing_reg_jvm = vm;
    return JNI_VERSION_1_6;
}

}  // extern "C"
