#!/bin/bash
# Prometheus 基准测试脚本
# 测试不同大小存档的分析性能

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

echo "========================================="
echo "  Prometheus 性能基准测试"
echo "========================================="
echo ""

# 生成测试数据
echo "[1/3] 生成测试数据..."
python3 -c "
import struct, os
sizes = [1024, 10240, 102400, 1048576]  # 1KB, 10KB, 100KB, 1MB
for size in sizes:
    data = b'GVAS' + struct.pack('<I', 1)
    data += struct.pack('<i', 100) * (size // 4)
    os.makedirs('output/bench', exist_ok=True)
    with open(f'output/bench/save_{size}.sav', 'wb') as f:
        f.write(data)
    print(f'  生成 save_{size}.sav ({len(data):,} bytes)')
"

echo ""
echo "[2/3] 运行 CLI 扫描..."
time python3 cli.py scan output/bench/ 2>&1 | tail -5

echo ""
echo "[3/3] 运行 CLI 分析 (10KB样本)..."
time python3 cli.py analyze output/bench/save_10240.sav 2>&1 | tail -10

echo ""
echo "========================================="
echo "  基准测试完成!"
echo "========================================="
