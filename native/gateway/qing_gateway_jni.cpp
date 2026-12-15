// 安全网关 JNI：把协议表、公钥与 Noise 会话暴露给 Java。
//
// 注意：会话用 int 槽位（0=loginapp, 1=baseapp），不用 64 位句柄——
// Cocos 2.4 的 callStaticMethod 会截断 long，导致真机 SIGSEGV。
// 二进制数据一律走 hex 字符串。
#include <jni.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "qing_gateway_bridge.h"

// qing_random_bytes 在 Android 上通过 JNI 调 QingDeviceBridge.RandomHex，
// 依赖 regcore 的全局 JavaVM。注册通道会在自己的 JNI 里初始化它，
// 但直接登录（未走注册）时 gateway 若不初始化，随机数就会失败，
// 表现为「握手记录为空」。这里统一兜住。
extern JavaVM *g_qing_reg_jvm;

namespace {
void ensure_jvm(JNIEnv *env) {
    if (!g_qing_reg_jvm && env) {
        env->GetJavaVM(&g_qing_reg_jvm);
    }
}
}


namespace {

std::string to_string(JNIEnv *env, jstring value) {
    if (!value) return std::string();
    const char *chars = env->GetStringUTFChars(value, nullptr);
    std::string out = chars ? chars : "";
    if (chars) env->ReleaseStringUTFChars(value, chars);
    return out;
}

jstring take_string(JNIEnv *env, char *value) {
    if (!value) return env->NewStringUTF("");
    jstring out = env->NewStringUTF(value);
    qing_gw_free(value);
    return out;
}

}  // namespace

extern "C" {

static jstring n_table(JNIEnv *env, jclass) {
    char *table = nullptr;
    if (qing_gw_get_table(&table) != 0 || !table) return env->NewStringUTF("");
    jstring out = env->NewStringUTF(table);
    qing_gw_free(table);
    return out;
}

static jboolean n_table_ready(JNIEnv *, jclass) {
    return qing_gw_table_ready() ? JNI_TRUE : JNI_FALSE;
}

static jstring n_pubkey(JNIEnv *env, jclass) {
    char pub[80];
    if (qing_gw_get_pubkey(pub, sizeof(pub)) != 0) return env->NewStringUTF("");
    return env->NewStringUTF(pub);
}

static jint n_session_open(JNIEnv *env, jclass, jint component, jstring environment) {
    ensure_jvm(env);
    std::string env_name = to_string(env, environment);
    return qing_gw_session_open(component, env_name.c_str());
}

static void n_session_close(JNIEnv *, jclass, jint slot) {
    qing_gw_session_close(slot);
}

static jstring n_handshake_record(JNIEnv *env, jclass, jint slot) {
    char *out = nullptr;
    if (qing_gw_session_handshake_record_hex(slot, &out) != 0) return env->NewStringUTF("");
    return take_string(env, out);
}

static jint n_read_handshake(JNIEnv *env, jclass, jint slot, jstring hex) {
    std::string text = to_string(env, hex);
    return qing_gw_session_read_handshake_hex(slot, text.c_str());
}

static jboolean n_session_ready(JNIEnv *, jclass, jint slot) {
    return qing_gw_session_ready(slot) ? JNI_TRUE : JNI_FALSE;
}

static jstring n_seal(JNIEnv *env, jclass, jint slot, jstring plain_hex) {
    std::string text = to_string(env, plain_hex);
    char *out = nullptr;
    if (qing_gw_session_seal_hex(slot, text.c_str(), &out) != 0) return env->NewStringUTF("");
    return take_string(env, out);
}

static jstring n_unseal(JNIEnv *env, jclass, jint slot, jstring body_hex) {
    std::string text = to_string(env, body_hex);
    char *out = nullptr;
    if (qing_gw_session_unseal_hex(slot, text.c_str(), &out) != 0) return env->NewStringUTF("");
    if (!out) return env->NewStringUTF("");
    return take_string(env, out);
}

// 注意：Cocos 2.4 的 callStaticMethod **不支持数组参数**（[I / [B 等）。
// signature 里的 [I 会让 CallInfo 的 argSize 与实际参数不匹配，
// 析构时 DeleteLocalRef 越界，表现为 CallInfo::~CallInfo() 段错误。
// 因此这里改成返回 "type,bodyLen" 字符串，由 JS 解析。
static jstring n_parse_header(JNIEnv *env, jclass, jstring hex) {
    std::string text = to_string(env, hex);
    int body_len = 0;
    int type = qing_gw_parse_header_hex(text.c_str(), &body_len);
    if (type < 0) return env->NewStringUTF("");
    {
        char buf[48];
        snprintf(buf, sizeof(buf), "%d,%d", type, body_len);
        return env->NewStringUTF(buf);
    }
}

}  // extern "C"

namespace {

const JNINativeMethod kGatewayMethods[] = {
    {"nativeTable", "()Ljava/lang/String;", (void *)n_table},
    {"nativeTableReady", "()Z", (void *)n_table_ready},
    {"nativePubkey", "()Ljava/lang/String;", (void *)n_pubkey},
    {"nativeSessionOpen", "(ILjava/lang/String;)I", (void *)n_session_open},
    {"nativeSessionClose", "(I)V", (void *)n_session_close},
    {"nativeHandshakeRecord", "(I)Ljava/lang/String;", (void *)n_handshake_record},
    {"nativeReadHandshake", "(ILjava/lang/String;)I", (void *)n_read_handshake},
    {"nativeSessionReady", "(I)Z", (void *)n_session_ready},
    {"nativeSeal", "(ILjava/lang/String;)Ljava/lang/String;", (void *)n_seal},
    {"nativeUnseal", "(ILjava/lang/String;)Ljava/lang/String;", (void *)n_unseal},
    {"nativeParseHeader", "(Ljava/lang/String;)Ljava/lang/String;", (void *)n_parse_header},
};

}  // namespace

extern "C" JNIEXPORT void JNICALL
Java_org_cocos2dx_javascript_QingGatewayBridge_nativeRegister(JNIEnv *env, jclass) {
    ensure_jvm(env);
    jclass target = env->FindClass("org/cocos2dx/javascript/QingGatewayBridge");
    if (!target) return;
    env->RegisterNatives(target, kGatewayMethods,
                         sizeof(kGatewayMethods) / sizeof(kGatewayMethods[0]));
}
