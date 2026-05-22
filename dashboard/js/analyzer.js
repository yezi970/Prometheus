/* ============================================================
   Prometheus Dashboard — 存档分析模块
   analyzer.js — DAG管道可视化、Agent状态、字段表、Hex查看器、熵值图
   ============================================================ */

const Analyzer = (() => {
    // --- 私有状态 ---
    let currentFile = null;
    let analysisData = null;
    let isAnalyzing = false;

    // --- Agent 定义 ---
    const agents = [
        { id: 'oracle', name: 'Oracle', icon: '🔮', desc: '文件识别与引擎检测', status: 'idle' },
        { id: 'architect', name: 'Architect', icon: '🏗️', desc: '结构分析与Schema推断', status: 'idle' },
        { id: 'cipher', name: 'Cipher', icon: '🔐', desc: '加密检测与解密引擎', status: 'idle' },
        { id: 'mapper', name: 'Mapper', icon: '🗺️', desc: '字段映射与类型推断', status: 'idle' },
        { id: 'hexer', name: 'Hexer', icon: '🔢', desc: 'Hex数据解析与可视化', status: 'idle' },
        { id: 'validator', name: 'Validator', icon: '✅', desc: '数据校验与一致性检查', status: 'idle' },
        { id: 'merger', name: 'Merger', icon: '🔗', desc: '跨存档数据合并与关联', status: 'idle' },
        { id: 'exporter', name: 'Exporter', icon: '📤', desc: '数据导出与格式转换', status: 'idle' },
    ];

    // --- 模拟字段 ---
    const sampleFields = [
        { offset: '0x0000', type: 'uint32', name: 'magic_number', value: '0x53415645', size: '4 bytes', confidence: 99.8 },
        { offset: '0x0004', type: 'uint32', name: 'version', value: '0x00000012', size: '4 bytes', confidence: 98.5 },
        { offset: '0x0008', type: 'uint64', name: 'timestamp', value: '0x6832A1F200000000', size: '8 bytes', confidence: 97.2 },
        { offset: '0x0010', type: 'uint32', name: 'player_level', value: '125', size: '4 bytes', confidence: 95.0 },
        { offset: '0x0014', type: 'float32', name: 'health', value: '800.0', size: '4 bytes', confidence: 96.3 },
        { offset: '0x0018', type: 'float32', name: 'max_health', value: '1000.0', size: '4 bytes', confidence: 95.8 },
        { offset: '0x001C', type: 'float32', name: 'stamina', value: '150.0', size: '4 bytes', confidence: 94.1 },
        { offset: '0x0020', type: 'float32', name: 'mana', value: '320.0', size: '4 bytes', confidence: 93.7 },
        { offset: '0x0024', type: 'uint32', name: 'experience', value: '1572340', size: '4 bytes', confidence: 96.9 },
        { offset: '0x0028', type: 'uint32', name: 'gold', value: '45210', size: '4 bytes', confidence: 97.5 },
        { offset: '0x002C', type: 'float32', name: 'pos_x', value: '1042.56', size: '4 bytes', confidence: 91.2 },
        { offset: '0x0030', type: 'float32', name: 'pos_y', value: '387.21', size: '4 bytes', confidence: 91.2 },
        { offset: '0x0034', type: 'float32', name: 'pos_z', value: '-15.33', size: '4 bytes', confidence: 91.2 },
        { offset: '0x0038', type: 'string', name: 'player_name', value: '"DragonSlayer99"', size: '32 bytes', confidence: 99.1 },
        { offset: '0x0058', type: 'uint16', name: 'quest_flags', value: '0x3F2A', size: '2 bytes', confidence: 88.4 },
        { offset: '0x005A', type: 'uint8', name: 'difficulty', value: '3', size: '1 byte', confidence: 92.0 },
        { offset: '0x005B', type: 'bytes', name: 'padding_1', value: '00 00 00 00 00', size: '5 bytes', confidence: 70.5 },
        { offset: '0x0060', type: 'uint32[8]', name: 'inventory_ids', value: '[103,245,...]', size: '32 bytes', confidence: 85.3 },
        { offset: '0x0080', type: 'checksum', name: 'crc32_checksum', value: '0xA3F210BC', size: '4 bytes', confidence: 98.0 },
    ];

    // --- 加载文件进行分析 ---
    function loadFile(file) {
        currentFile = file;
        const infoPanel = document.getElementById('analysisFileInfo');
        if (infoPanel) infoPanel.style.display = '';

        document.getElementById('analysisFileName').textContent = file.name;
        document.getElementById('analysisFileSize').textContent = file.size;
        document.getElementById('analysisFileEngine').textContent = file.engine;
        document.getElementById('analysisFileEntropy').textContent = '熵值: 计算中...';

        // 重置显示
        document.getElementById('fieldTableBody').innerHTML = '';
        document.getElementById('fieldCount').textContent = '0 个字段';
        document.getElementById('hexContent').textContent = '正在加载Hex数据...';
        document.getElementById('cryptoStatus').textContent = '等待分析...';
        document.getElementById('cryptoAlgorithm').textContent = '—';
        document.getElementById('cryptoKeyType').textContent = '—';
        document.getElementById('cryptoConfidence').textContent = '—';

        initAgentGrid();
        resetDagPipeline();
    }

    // --- 开始分析 ---
    async function startAnalysis() {
        if (isAnalyzing) {
            App.toast('分析已在运行中', 'warning');
            return;
        }

        if (!currentFile) {
            // 创建模拟文件
            currentFile = {
                name: 'savegame_001.sav',
                path: '/games/eldenring/saves/',
                engine: 'Unreal Engine',
                size: '2.4 MB',
                encrypted: true,
            };
            const infoPanel = document.getElementById('analysisFileInfo');
            if (infoPanel) infoPanel.style.display = '';
            document.getElementById('analysisFileName').textContent = currentFile.name;
            document.getElementById('analysisFileSize').textContent = currentFile.size;
            document.getElementById('analysisFileEngine').textContent = currentFile.engine;
            document.getElementById('analysisFileEntropy').textContent = '熵值: 计算中...';
            initAgentGrid();
        }

        isAnalyzing = true;
        const btn = document.getElementById('btnStartAnalysis');
        if (btn) {
            btn.disabled = true;
            btn.textContent = '⏳ 分析中...';
        }

        // 模拟 DAG 管道执行
        const layers = document.querySelectorAll('.dag-node');
        const totalLayers = layers.length;

        for (let i = 0; i < totalLayers; i++) {
            // 激活当前层
            layers[i].classList.add('active');
            const layerLabel = layers[i].querySelector('.dag-node-label')?.textContent;
            updateAgentForLayer(i);

            await sleep(600 + Math.random() * 400);

            // 完成当前层
            layers[i].classList.remove('active');
            layers[i].classList.add('completed');
        }

        // 填充分析结果
        analysisData = { fields: [...sampleFields] };

        // 更新字段表
        renderFieldTable(analysisData.fields);
        document.getElementById('fieldCount').textContent = `${analysisData.fields.length} 个字段`;

        // 更新 Hex 查看器
        renderHexDump();

        // 更新熵值图
        renderEntropyChart();

        // 更新加密检测
        updateCryptoResults();

        // 完成所有 Agent
        agents.forEach(a => a.status = 'completed');
        updateAgentGrid();

        document.getElementById('analysisFileEntropy').textContent = '熵值: 6.2 bits/byte (中熵)';

        if (btn) {
            btn.disabled = false;
            btn.textContent = '▶ 开始分析';
        }
        isAnalyzing = false;

        App.toast('存档分析完成', 'success');
    }

    function updateAgentForLayer(layerIndex) {
        const layerAgentMap = {
            0: ['oracle'],
            1: ['oracle', 'architect'],
            2: ['cipher'],
            3: ['architect', 'mapper'],
            4: ['mapper', 'hexer'],
            5: ['validator', 'merger', 'exporter'],
        };

        const agentIds = layerAgentMap[layerIndex] || [];
        agentIds.forEach(id => {
            const agent = agents.find(a => a.id === id);
            if (agent && agent.status === 'idle') agent.status = 'running';
        });

        // 将之前完成的 Agent 标记为 completed
        agents.forEach(a => {
            if (a.status === 'running' && !agentIds.includes(a.id)) {
                a.status = 'completed';
            }
        });

        updateAgentGrid();
    }

    // --- 重置 DAG 管道 ---
    function resetDagPipeline() {
        document.querySelectorAll('.dag-node').forEach(node => {
            node.classList.remove('active', 'completed');
        });
    }

    // --- 初始化 Agent 网格 ---
    function initAgentGrid() {
        const grid = document.getElementById('agentAnalysisGrid');
        if (!grid) return;

        agents.forEach(a => a.status = 'idle');

        grid.innerHTML = agents.map(a => `
            <div class="agent-analysis-item" data-agent-id="${a.id}">
                <span class="status-icon idle">${a.icon}</span>
                <div style="flex:1;">
                    <div style="font-weight:600;font-size:12px;color:var(--text-bright);">${a.name}</div>
                    <div style="font-size:10px;color:var(--text-muted);">${a.desc}</div>
                </div>
                <span class="agent-status-text" style="font-size:11px;color:var(--text-muted);">待命</span>
            </div>
        `).join('');
    }

    function updateAgentGrid() {
        agents.forEach(a => {
            const item = document.querySelector(`.agent-analysis-item[data-agent-id="${a.id}"]`);
            if (!item) return;
            const icon = item.querySelector('.status-icon');
            const statusText = item.querySelector('.agent-status-text');

            if (icon) {
                icon.className = 'status-icon ' + a.status;
                const statusIcons = { idle: a.icon, running: '⏳', completed: '✅', failed: '❌' };
                icon.textContent = statusIcons[a.status] || a.icon;
            }
            if (statusText) {
                const labels = { idle: '待命', running: '运行中', completed: '已完成', failed: '失败' };
                statusText.textContent = labels[a.status] || a.status;
                const colors = { idle: 'var(--text-muted)', running: 'var(--success)', completed: 'var(--info)', failed: 'var(--error)' };
                statusText.style.color = colors[a.status] || 'var(--text-muted)';
            }
        });
    }

    // --- 渲染字段表 ---
    function renderFieldTable(fields) {
        const tbody = document.getElementById('fieldTableBody');
        if (!tbody) return;

        tbody.innerHTML = fields.map(f => `
            <tr>
                <td style="color:var(--accent-primary);">${f.offset}</td>
                <td><span class="field-type-badge">${f.type}</span></td>
                <td style="color:var(--text-bright);">${f.name}</td>
                <td>${f.value}</td>
                <td>${f.size}</td>
                <td>
                    <div style="display:flex;align-items:center;gap:6px;">
                        <div style="flex:1;height:4px;background:var(--bg-input);border-radius:2px;">
                            <div style="width:${f.confidence}%;height:100%;background:${f.confidence > 90 ? 'var(--success)' : f.confidence > 70 ? 'var(--warning)' : 'var(--error)'};border-radius:2px;"></div>
                        </div>
                        <span style="font-size:11px;">${f.confidence}%</span>
                    </div>
                </td>
            </tr>
        `).join('');
    }

    // --- 渲染 Hex 查看器 ---
    function renderHexDump() {
        const container = document.getElementById('hexContent');
        if (!container) return;

        const hexBytes = [
            '53 41 56 45', '12 00 00 00', '00 00 F2 A1', '32 68 00 00',
            '7D 00 00 00', '00 00 48 44', '00 00 7A 44', '00 00 16 43',
            '00 00 A0 43', 'F4 FF 17 00', 'A2 B0 00 00', '00 00 82 44',
            '00 00 C1 43', '00 00 75 C1', '44 72 61 67', '6F 6E 53 6C',
            '61 79 65 72', '39 39 00 00', '00 00 00 00', '00 00 00 00',
            '2A 3F 03 00', '00 00 00 00', '67 00 F5 00', '00 00 00 00',
        ];

        const offsetBase = 0x0000;
        let hexDump = '';
        for (let i = 0; i < hexBytes.length; i++) {
            const offset = (offsetBase + i * 4).toString(16).toUpperCase().padStart(4, '0');
            hexDump += `<span style="color:var(--text-muted);">0x${offset}</span>  `;
            hexDump += `<span style="color:var(--text-bright);">${hexBytes[i]}</span>`;
            if (i < hexBytes.length - 1) hexDump += '\n';
        }

        container.innerHTML = hexDump;
    }

    // --- 渲染熵值图 ---
    function renderEntropyChart() {
        const canvas = document.getElementById('entropyChart');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const w = canvas.width;
        const h = canvas.height;

        ctx.clearRect(0, 0, w, h);

        // 背景网格
        ctx.strokeStyle = 'rgba(255,255,255,0.04)';
        ctx.lineWidth = 0.5;
        for (let y = 0; y < h; y += 40) {
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(w, y);
            ctx.stroke();
        }

        // 生成模拟熵值数据
        const bars = 40;
        const barWidth = (w - 40) / bars;
        const entropyData = [];

        for (let i = 0; i < bars; i++) {
            // 模拟: 头部低熵，中间中熵，尾部有加密块高熵
            let base;
            if (i < 8) base = 1.5 + Math.random() * 1.5;        // 头部：结构化
            else if (i < 28) base = 3.5 + Math.random() * 2.5;   // 中部：数据
            else base = 5.5 + Math.random() * 2.5;               // 尾部：可能有加密
            entropyData.push(Math.min(base, 8));
        }

        // 高熵阈值线
        ctx.strokeStyle = 'rgba(255, 71, 87, 0.5)';
        ctx.lineWidth = 1;
        ctx.setLineDash([5, 5]);
        const highY = h - 30 - (7.5 / 8) * (h - 60);
        ctx.beginPath();
        ctx.moveTo(20, highY);
        ctx.lineTo(w - 20, highY);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = 'rgba(255, 71, 87, 0.7)';
        ctx.font = '9px "JetBrains Mono"';
        ctx.fillText('高熵 (7.5)', w - 55, highY - 4);

        // 绘制柱状图
        for (let i = 0; i < bars; i++) {
            const x = 20 + i * barWidth;
            const barH = (entropyData[i] / 8) * (h - 60);
            const y = h - 30 - barH;

            // 颜色根据熵值
            let color;
            if (entropyData[i] < 3.5) color = '#00d2a0';
            else if (entropyData[i] < 6.5) color = '#f0a500';
            else color = '#ff4757';

            const gradient = ctx.createLinearGradient(x, y, x, h - 30);
            gradient.addColorStop(0, color);
            gradient.addColorStop(1, color + '44');
            ctx.fillStyle = gradient;
            ctx.fillRect(x + 1, y, barWidth - 2, barH);

            // 顶部发光点
            ctx.fillStyle = color;
            ctx.beginPath();
            ctx.arc(x + barWidth / 2, y, 2, 0, Math.PI * 2);
            ctx.fill();
        }

        // Y轴标签
        ctx.fillStyle = 'var(--text-muted)';
        ctx.font = '9px "JetBrains Mono"';
        ctx.fillText('8.0', 4, 16);
        ctx.fillText('4.0', 4, h / 2 + 4);
        ctx.fillText('0.0', 4, h - 28);

        // X轴标签
        ctx.fillText('偏移量 (块)', w / 2 - 30, h - 8);
    }

    // --- 加密检测结果 ---
    function updateCryptoResults() {
        const isEncrypted = currentFile?.encrypted !== false;

        document.getElementById('cryptoStatus').textContent = isEncrypted ? '🔴 检测到加密' : '🟢 无加密';
        document.getElementById('cryptoStatus').style.color = isEncrypted ? 'var(--error)' : 'var(--success)';
        document.getElementById('cryptoAlgorithm').textContent = isEncrypted ? 'AES-128-CBC (推测)' : '—';
        document.getElementById('cryptoKeyType').textContent = isEncrypted ? '静态密钥 (嵌入二进制)' : '—';
        document.getElementById('cryptoConfidence').textContent = isEncrypted ? '92.3%' : '—';
    }

    // --- 导出报告 ---
    function exportReport() {
        if (!analysisData && !currentFile) {
            App.toast('请先完成分析再导出报告', 'warning');
            return;
        }
        const report = {
            file: currentFile,
            analysis_time: new Date().toISOString(),
            fields: analysisData?.fields || [],
            agents: agents.map(a => ({ name: a.name, status: a.status })),
        };
        const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `prometheus_report_${Date.now()}.json`;
        a.click();
        URL.revokeObjectURL(url);
        App.toast('报告已导出', 'success');
    }

    // --- WebSocket 更新 ---
    function updateAnalysisProgress(data) {
        if (data.layer !== undefined && data.layer >= 0 && data.layer < 6) {
            const layers = document.querySelectorAll('.dag-node');
            for (let i = 0; i < layers.length; i++) {
                if (i < data.layer) {
                    layers[i].classList.remove('active');
                    layers[i].classList.add('completed');
                } else if (i === data.layer) {
                    layers[i].classList.add('active');
                    layers[i].classList.remove('completed');
                }
            }
            updateAgentForLayer(data.layer);
        }
    }

    function onAnalysisComplete(data) {
        analysisData = data;
        if (data.fields) renderFieldTable(data.fields);
        if (data.fields) document.getElementById('fieldCount').textContent = `${data.fields.length} 个字段`;
        renderHexDump();
        renderEntropyChart();
        updateCryptoResults();
        agents.forEach(a => a.status = 'completed');
        updateAgentGrid();
        isAnalyzing = false;
    }

    // --- 进入视图 ---
    function onViewEnter() {
        if (currentFile) {
            initAgentGrid();
        }
    }

    function sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // --- 公开 API ---
    return {
        loadFile,
        startAnalysis,
        exportReport,
        updateAnalysisProgress,
        onAnalysisComplete,
        onViewEnter,
    };
})();
