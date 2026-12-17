// 本地调试专用：KBE 登录票据签发用的 debugProof HMAC 密钥。
//
// 与 RegDebugSecret 同一套保护：
//   1. 运行时守卫：RegSecure 只在 localhost / 127.0.0.1 / file: 时调用；
//   2. 构建清理：tools/strip_web_gateway.py 移除 WEB_ONLY 段；
//      tools/strip_build_output.py 把编译产物里的 64 位 hex 密钥清空；
//   3. 函数壳保留，发布包里返回空串，登录票据照常走真实证明。
// 发布产物不得包含此密钥（生成/上传前会复检）。
export function getLoginTicketDebugKey(): string {
    //<WEB_ONLY_BEGIN>
    return "37bd4a9c1aa3b0f96ed38c48ae2646bcb476dcd8b3b79c3bcde08b68c6caa245";
    //<WEB_ONLY_END>
    return "";
}
