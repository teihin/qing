// 自动生成，勿手改。生成命令：python3 tools/extract_reg_secret.py --write
//
// 用途：网页版（localhost）调试时生成 hello.proof。
// 浏览器没有原生桥，拿不到构建密钥，服务端 v3 会直接拒绝。
//
// 结构说明：密钥值包在 WEB_ONLY 段里，函数壳在外层。
// 这样 strip 之后文件仍可被静态 import（返回空串），
// 不会因为模块消失导致构建失败。
//
// 三重保护：
//   1. 运行时守卫：RegSecure 只在 localhost / 127.0.0.1 时调用；
//   2. 构建清理：tools/strip_web_gateway.py 移除密钥值；
//   3. 版本控制：私人仓库，文件随仓库跟踪（未忽略）。

export function getDebugBuildSecret(): string {
    //<WEB_ONLY_BEGIN>
    return "98d1722acb27058657c8e126c91c58e4b40b9892e7b85fcd5d17f4df589167f6";
    //<WEB_ONLY_END>
    return "";
}
