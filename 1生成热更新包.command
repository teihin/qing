#!/bin/zsh

# 构建完成后运行：先生成热更新包（内部完成脱敏），再复检并关闭调试端口。
#
# 顺序说明：
#   1. 生成热更新包时同步脱敏 —— 热更新包目录、ZIP、以及 Native 打包读取的
#      build/jsb-link/assets 与 src/ 一次处理干净（与图片批量加密同思路）
#   2. 最后做全局复检，并注释 AppDelegate.cpp 的远程调试端口
#
# 因此 APK / IPA 与热更新包用的都是干净资源。

SCRIPT_DIR="${0:A:h}"
cd "$SCRIPT_DIR"

result_code=0

echo "=============================================="
echo " 1/2 生成热更新包（同步脱敏）"
echo "=============================================="
python3 tools/generate_hot_update.py || result_code=$?

if (( result_code != 0 )); then
    echo
    echo "生成失败（退出码 ${result_code}），已中止。"
    read "REPLY?按回车键关闭窗口..."
    if [[ "$TERM_PROGRAM" == "Apple_Terminal" ]]; then
        (sleep 0.2; osascript -e 'tell application "Terminal" to if (count of windows) > 0 then close front window') >/dev/null 2>&1 &!
    fi
    exit "$result_code"
fi

echo
echo "=============================================="
echo " 2/2 复检与调试端口"
echo "=============================================="
python3 tools/sanitize_build_output.py --write || result_code=$?

echo
if (( result_code == 0 )); then
    echo "=============================================="
    echo " 完成：产物已脱敏，可以打包 APK / IPA"
    echo "=============================================="
    read "REPLY?按回车键关闭窗口..."
else
    echo "=============================================="
    echo " 复检未通过（退出码 ${result_code}），禁止打包"
    echo "=============================================="
    read "REPLY?按回车键关闭窗口..."
fi

if [[ "$TERM_PROGRAM" == "Apple_Terminal" ]]; then
    (sleep 0.2; osascript -e 'tell application "Terminal" to if (count of windows) > 0 then close front window') >/dev/null 2>&1 &!
fi
exit "$result_code"
