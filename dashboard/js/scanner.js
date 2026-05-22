/* ============================================================
   Prometheus Dashboard — 存档扫描模块
   scanner.js — 目录选择、批量扫描、进度追踪、结果过滤
   ============================================================ */

const Scanner = (() => {
    // --- 私有状态 ---
    let scanResults = [];
    let isScanning = false;
    let scanFiles = [];

    // --- 模拟数据生成 ---
    const sampleFiles = [
        { name: 'savegame_001.sav', path: '/games/eldenring/saves/', engine: 'Unreal Engine', type: 'save', size: '2.4 MB', modified: '2026-05-22 14:30', encrypted: true },
        { name: 'player_profile.dat', path: '/games/cyberpunk2077/saves/', engine: 'REDengine', type: 'save', size: '8.1 MB', modified: '2026-05-22 13:15', encrypted: true },
        { name: 'autosave.sav', path: '/games/skyrim/saves/', engine: 'Creation Engine', type: 'save', size: '5.2 MB', modified: '2026-05-21 22:00', encrypted: false },
        { name: 'config.ini', path: '/games/residentevil4/', engine: 'RE Engine', type: 'config', size: '12 KB', modified: '2026-05-20 09:45', encrypted: false },
        { name: 'slot_01.bin', path: '/games/baldursgate3/saves/', engine: 'Custom', type: 'save', size: '15.7 MB', modified: '2026-05-22 10:20', encrypted: true },
        { name: 'userdata.json', path: '/games/stardewvalley/saves/', engine: 'Unity', type: 'data', size: '340 KB', modified: '2026-05-21 18:30', encrypted: false },
        { name: 'checkpoint.sav', path: '/games/witcher3/saves/', engine: 'REDengine', type: 'save', size: '6.3 MB', modified: '2026-05-22 08:45', encrypted: true },
        { name: 'settings.dat', path: '/games/doometernal/', engine: 'idTech', type: 'config', size: '8 KB', modified: '2026-05-19 14:00', encrypted: false },
    ];

    // --- 开始扫描 ---
    async function startScan() {
        if (isScanning) {
            App.toast('扫描已在运行中', 'warning');
            return;
        }

        const pathInput = document.getElementById('scanPath');
        const fileInput = document.getElementById('fileInput');

        // 检查是否有文件通过拖放添加
        if (scanFiles.length === 0 && !pathInput?.value.trim()) {
            // 使用模拟数据演示
        }

        isScanning = true;
        const btn = document.getElementById('btnStartScan');
        if (btn) {
            btn.disabled = true;
            btn.textContent = '⏳ 扫描中...';
        }

        // 显示进度面板
        const progressPanel = document.getElementById('scanProgressPanel');
        if (progressPanel) progressPanel.style.display = '';

        // 模拟扫描过程
        const totalSteps = 8;
        for (let i = 1; i <= totalSteps; i++) {
            updateProgress((i / totalSteps) * 100, `正在扫描... (${i}/${totalSteps})`);
            await sleep(400 + Math.random() * 300);
        }

        // 加载结果
        scanResults = [...sampleFiles];
        if (scanFiles.length > 0) {
            scanResults = scanFiles.map(f => ({
                name: f.name,
                path: f.webkitRelativePath || f.name,
                engine: detectEngine(f.name),
                type: detectType(f.name),
                size: formatSize(f.size),
                modified: new Date(f.lastModified).toLocaleString('zh-CN'),
                encrypted: Math.random() > 0.5,
            }));
        }

        updateProgress(100, '扫描完成！');
        await sleep(500);

        // 隐藏进度
        if (progressPanel) progressPanel.style.display = 'none';

        // 渲染结果
        renderResults();

        // 重置按钮
        if (btn) {
            btn.disabled = false;
            btn.textContent = '▶ 开始扫描';
        }
        isScanning = false;

        App.toast(`扫描完成，发现 ${scanResults.length} 个文件`, 'success');
    }

    function detectEngine(filename) {
        const lower = filename.toLowerCase();
        if (lower.includes('unreal') || lower.includes('.uasset')) return 'Unreal Engine';
        if (lower.includes('unity') || lower.includes('.assets')) return 'Unity';
        if (lower.includes('source') || lower.includes('.vpk')) return 'Source Engine';
        if (lower.includes('creation') || lower.includes('.ess')) return 'Creation Engine';
        if (lower.includes('red') || lower.includes('witcher')) return 'REDengine';
        if (lower.includes('idtech') || lower.includes('doom')) return 'idTech';
        if (lower.includes('re_') || lower.includes('resident')) return 'RE Engine';
        if (lower.includes('bg3') || lower.includes('baldur')) return 'Custom';
        return 'Custom';
    }

    function detectType(filename) {
        const lower = filename.toLowerCase();
        if (lower.includes('config') || lower.includes('setting') || lower.includes('.ini')) return 'config';
        if (lower.includes('data') || lower.includes('.json')) return 'data';
        return 'save';
    }

    function formatSize(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    }

    function updateProgress(percent, message) {
        const fill = document.getElementById('scanProgressFill');
        const text = document.getElementById('scanProgressText');
        const percentEl = document.getElementById('scanProgressPercent');
        if (fill) fill.style.width = percent + '%';
        if (text) text.textContent = message;
        if (percentEl) percentEl.textContent = Math.round(percent) + '%';
    }

    // --- 渲染结果 ---
    function renderResults(results = scanResults) {
        const panel = document.getElementById('scanResultsPanel');
        const tbody = document.getElementById('scanResultsBody');
        if (!panel || !tbody) return;

        panel.style.display = '';

        if (results.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:24px;color:var(--text-muted);">未发现存档文件</td></tr>`;
            return;
        }

        tbody.innerHTML = results.map((f, idx) => `
            <tr onclick="Scanner.selectFile(${idx})" class="${idx === 0 ? 'selected' : ''}">
                <td>${escapeHtml(f.name)}</td>
                <td style="font-size:11px;color:var(--text-muted);">${escapeHtml(f.path)}</td>
                <td><span class="badge-engine">${escapeHtml(f.engine)}</span></td>
                <td><span class="badge-type badge-type-${f.type}">${typeLabel(f.type)}</span></td>
                <td>${f.size}</td>
                <td style="font-size:11px;">${f.modified}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="event.stopPropagation(); Scanner.analyzeFile(${idx})">🔬 分析</button>
                </td>
            </tr>
        `).join('');
    }

    function typeLabel(type) {
        const labels = { save: '存档', config: '配置', data: '数据' };
        return labels[type] || type;
    }

    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    // --- 过滤 ---
    function applyFilter() {
        const engineFilter = document.getElementById('filterEngine')?.value || 'all';
        const typeFilter = document.getElementById('filterType')?.value || 'all';

        let filtered = scanResults;
        if (engineFilter !== 'all') {
            filtered = filtered.filter(f => f.engine.toLowerCase().includes(engineFilter));
        }
        if (typeFilter !== 'all') {
            filtered = filtered.filter(f => f.type === typeFilter);
        }
        renderResults(filtered);
    }

    // --- 选择文件 ---
    function selectFile(index) {
        const tbody = document.getElementById('scanResultsBody');
        if (!tbody) return;
        const rows = tbody.querySelectorAll('tr');
        rows.forEach((row, i) => {
            row.classList.toggle('selected', i === index);
        });
    }

    // --- 分析文件 ---
    function analyzeFile(index) {
        const file = scanResults[index];
        if (!file) return;
        App.toast(`正在加载文件进行分析: ${file.name}`, 'info');
        App.navigateTo('analyzer');
        if (typeof Analyzer !== 'undefined' && Analyzer.loadFile) {
            Analyzer.loadFile(file);
        }
    }

    // --- 清除结果 ---
    function clearResults() {
        scanResults = [];
        scanFiles = [];
        const panel = document.getElementById('scanResultsPanel');
        const tbody = document.getElementById('scanResultsBody');
        const fileInput = document.getElementById('fileInput');
        const pathInput = document.getElementById('scanPath');
        if (panel) panel.style.display = 'none';
        if (tbody) tbody.innerHTML = '';
        if (fileInput) fileInput.value = '';
        if (pathInput) pathInput.value = '';
        App.toast('扫描结果已清除', 'info');
    }

    // --- 浏览路径 ---
    function browsePath() {
        const fileInput = document.getElementById('fileInput');
        if (fileInput) fileInput.click();
    }

    // --- 拖放处理 ---
    function initDragDrop() {
        const dropZone = document.getElementById('dropZone');
        const fileInput = document.getElementById('fileInput');
        if (!dropZone || !fileInput) return;

        dropZone.addEventListener('click', () => fileInput.click());

        dropZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropZone.classList.add('drag-over');
        });

        dropZone.addEventListener('dragleave', () => {
            dropZone.classList.remove('drag-over');
        });

        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.classList.remove('drag-over');
            const files = Array.from(e.dataTransfer.files);
            if (files.length > 0) {
                scanFiles = files;
                const pathInput = document.getElementById('scanPath');
                if (pathInput && files[0].webkitRelativePath) {
                    pathInput.value = files[0].webkitRelativePath.split('/')[0];
                } else if (pathInput) {
                    pathInput.value = files.map(f => f.name).join(', ');
                }
                App.toast(`已添加 ${files.length} 个文件`, 'success');
            }
        });

        fileInput.addEventListener('change', () => {
            const files = Array.from(fileInput.files);
            if (files.length > 0) {
                scanFiles = files;
                const pathInput = document.getElementById('scanPath');
                if (pathInput && files[0].webkitRelativePath) {
                    pathInput.value = files[0].webkitRelativePath.split('/')[0];
                }
                App.toast(`已添加 ${files.length} 个文件`, 'success');
            }
        });
    }

    // --- 进入视图时 ---
    function onViewEnter() {
        initDragDrop();
        if (scanResults.length > 0) {
            renderResults();
        }
    }

    // --- WebSocket 回调 ---
    function onScanComplete(results) {
        scanResults = results || [];
        updateProgress(100, '扫描完成！');
        renderResults();
        isScanning = false;
        const btn = document.getElementById('btnStartScan');
        if (btn) {
            btn.disabled = false;
            btn.textContent = '▶ 开始扫描';
        }
    }

    function sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // --- 公开 API ---
    return {
        startScan,
        clearResults,
        browsePath,
        applyFilter,
        selectFile,
        analyzeFile,
        updateProgress,
        onScanComplete,
        onViewEnter,
    };
})();
