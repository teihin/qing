#!/bin/zsh

# 构建产物脱敏：抹掉协议表 / 网关公钥，关闭远程调试端口。
# 只改构建产物，不动开发源码 —— 因此不需要恢复。
#
# 运行时机：Creator 构建出 jsb-link 之后、Gradle 打包 APK 之前。

SCRIPT_DIR="${0:A:h}"
cd "$SCRIPT_DIR"

echo "=============================================="
echo " 构建产物脱敏"
echo "=============================================="
echo

result_code=0
python3 tools/sanitize_build_output.py --write || result_code=$?

echo
if (( result_code == 0 )); then
    echo "=============================================="
    echo " 通过：产物内无协议表 / 公钥，调试端口已关"
    echo " 现在可以打包 APK / IPA"
    echo "=============================================="
    read "REPLY?按回车键关闭窗口..."
else
    echo "=============================================="
    echo " 校验未通过（退出码 ${result_code}），禁止打包"
    echo "=============================================="
    read "REPLY?按回车键关闭窗口..."
fi

if [[ "$TERM_PROGRAM" == "Apple_Terminal" ]]; then
    (sleep 0.2; osascript -e 'tell application "Terminal" to if (count of windows) > 0 then close front window') >/dev/null 2>&1 &!
fi
exit "$result_code"
