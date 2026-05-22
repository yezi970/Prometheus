#!/bin/bash
# Prometheus 原生层编译设置脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "设置 Prometheus 原生层..."

# 检测编译器
if command -v gcc &> /dev/null; then
    CC=gcc
    echo "  C编译器: gcc $(gcc --version | head -1)"
elif command -v clang &> /dev/null; then
    CC=clang
    echo "  C编译器: clang $(clang --version | head -1)"
else
    echo "错误: 未找到C编译器 (需要gcc或clang)"
    exit 1
fi

# 编译原生库
cd "$PROJECT_DIR/native"
echo "  编译原生库..."
make clean 2>/dev/null || true
make

echo ""
echo "原生层设置完成!"
echo "  库文件: native/libprometheus.so"
ls -la libprometheus.so 2>/dev/null || echo "  (在Linux上编译)"
