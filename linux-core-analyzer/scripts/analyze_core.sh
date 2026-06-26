#!/bin/bash
###############################################################################
# analyze_core.sh - Linux Core Dump 远程分析脚本
#
# 功能：通过 SSH 连接远程 Linux 主机，上传并执行 GDB 分析，将结果下载到本地
#
# 用法：
#   bash analyze_core.sh --host <IP> --user <用户> --password <密码> \
#                        --exe <远程可执行文件路径> --core <远程core文件路径> \
#                        --output <本地输出目录> \
#                        [--port <SSH端口>] [--timeout <超时秒>] [--mode <模式>]
#
# 参数：
#   --host      远程主机 IP 地址（必填）
#   --port      SSH 端口（默认 22）
#   --user      SSH 用户名（必填）
#   --password  SSH 密码（必填）
#   --exe       远程可执行文件路径（必填）
#   --core      远程 core 文件路径（必填）
#   --output    本地输出目录（必填）
#   --timeout   GDB 命令超时秒数（默认 300）
#   --mode      分析模式：all|backtrace|registers|libs|threads（默认 all）
#
# 输出文件（保存到 --output 目录）：
#   gdb_env.txt     环境信息（GDB 版本、文件大小、file 命令输出）
#   gdb_bt.txt      线程信息、所有线程回溯、完整回溯（含局部变量）
#   gdb_regs.txt    寄存器、栈帧、函数参数、局部变量
#   gdb_libs.txt    共享库列表、信号信息
#   gdb_src.txt     崩溃帧源码上下文
#
# 依赖：Python 3 + paramiko（pip install paramiko）
###############################################################################
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY_SCRIPT="$SCRIPT_DIR/run_gdb_analysis.py"

# 默认参数
PORT=22
TIMEOUT=300
MODE="all"

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case "$1" in
        --host)    HOST="$2"; shift 2 ;;
        --port)    PORT="$2"; shift 2 ;;
        --user)    USER="$2"; shift 2 ;;
        --password) PASSWORD="$2"; shift 2 ;;
        --exe)     EXE="$2"; shift 2 ;;
        --core)    CORE="$2"; shift 2 ;;
        --output)  OUTPUT="$2"; shift 2 ;;
        --timeout) TIMEOUT="$2"; shift 2 ;;
        --mode)    MODE="$2"; shift 2 ;;
        -h|--help)
            head -25 "$0" | tail -23
            exit 0
            ;;
        *)
            echo "未知参数: $1"
            echo "使用 --help 查看用法"
            exit 1
            ;;
    esac
done

# 校验必填参数
MISSING=""
[[ -z "${HOST:-}" ]] && MISSING="$MISSING --host"
[[ -z "${USER:-}" ]] && MISSING="$MISSING --user"
[[ -z "${PASSWORD:-}" ]] && MISSING="$MISSING --password"
[[ -z "${EXE:-}" ]] && MISSING="$MISSING --exe"
[[ -z "${CORE:-}" ]] && MISSING="$MISSING --core"
[[ -z "${OUTPUT:-}" ]] && MISSING="$MISSING --output"
if [[ -n "$MISSING" ]]; then
    echo "错误: 缺少必填参数:$MISSING"
    echo "使用 --help 查看用法"
    exit 1
fi

echo "============================================"
echo "  Linux Core Dump 远程分析"
echo "============================================"
echo "  主机:   $HOST:$PORT"
echo "  用户:   $USER"
echo "  可执行: $EXE"
echo "  Core:   $CORE"
echo "  输出:   $OUTPUT"
echo "  模式:   $MODE"
echo "  超时:   ${TIMEOUT}s"
echo "============================================"
echo ""

# 调用 Python 脚本执行完整分析流程
python "$PY_SCRIPT" \
    --host "$HOST" \
    --port "$PORT" \
    --user "$USER" \
    --password "$PASSWORD" \
    --exe "$EXE" \
    --core "$CORE" \
    --output "$OUTPUT" \
    --timeout "$TIMEOUT" \
    --mode "$MODE"

echo ""
echo "============================================"
echo "  分析完成！输出文件位于: $OUTPUT"
echo "============================================"
