# Prometheus Makefile
# Build all native components

.PHONY: all native editor web test clean install

all: native editor

# === C 原生层编译 ===
native:
	@echo "=== Building native C components ==="
	$(MAKE) -C native

# === C# 编辑器生成器编译 ===
editor:
	@echo "=== Building C# editor generator ==="
	cd editor_gen && dotnet build -c Release

# === Python 安装 ===
install:
	@echo "=== Installing Python dependencies ==="
	pip install -r requirements.txt
	pip install -e .

# === Web Dashboard (无需编译, just verify) ===
web:
	@echo "=== Verifying web dashboard files ==="
	@test -f dashboard/index.html && echo "✓ index.html" || echo "✗ index.html missing"
	@test -f dashboard/css/style.css && echo "✓ style.css" || echo "✗ style.css missing"
	@test -f dashboard/js/app.js && echo "✓ app.js" || echo "✗ app.js missing"

# === 测试 ===
test:
	@echo "=== Running Python tests ==="
	python -m pytest tests/ -v --tb=short --cov=core --cov=agents --cov-report=term-missing

test-native:
	@echo "=== Testing native C components ==="
	$(MAKE) -C native test

# === 代码质量 ===
lint:
	black --check core/ agents/ api/ cli.py
	mypy core/ agents/

format:
	black core/ agents/ api/ cli.py

# === 清理 ===
clean:
	@echo "=== Cleaning build artifacts ==="
	$(MAKE) -C native clean
	cd editor_gen && dotnet clean
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.so" -delete 2>/dev/null || true
	find . -type f -name "*.o" -delete 2>/dev/null || true

# === 完整构建 ===
full: clean native editor install test
	@echo "=== Prometheus build complete ==="
