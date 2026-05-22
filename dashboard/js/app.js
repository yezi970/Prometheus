/* ============================================================
   Prometheus Dashboard — 主应用控制器
   app.js — 状态管理、导航、API客户端、WebSocket、通知系统
   ============================================================ */

const App = (() => {
    // --- 私有状态 ---
    const state = {
        currentView: 'dashboard',
        connectionStatus: 'offline', // offline | connecting | online
        ws: null,
        wsReconnectTimer: null,
        apiBaseUrl: 'http://localhost:9090/api',
        wsUrl: 'ws://localhost:9090/ws',
        apiKey: '',
        currentGame: null,
        currentSchema: null,
        editorState: { dirty: false, changes: [] },
        settings: {
            apiEndpoint: 'http://localhost:9090/api',
            wsEndpoint: 'ws://localhost:9090/ws',
            maxFileSize: 512,
            concurrency: 4,
            timeout: 300,
        },
    };

    // --- 粒子背景 ---
    function initParticles() {
        const canvas = document.getElementById('particleCanvas');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        let particles = [];
        const maxParticles = 50;

        function resize() {
            canvas.width = window.innerWidth;
            canvas.height = window.innerHeight;
        }
        resize();
        window.addEventListener('resize', resize);

        class Particle {
            constructor() {
                this.reset();
            }
            reset() {
                this.x = Math.random() * canvas.width;
                this.y = Math.random() * canvas.height;
                this.size = Math.random() * 2 + 0.5;
                this.speedX = (Math.random() - 0.5) * 0.5;
                this.speedY = (Math.random() - 0.5) * 0.5;
                this.opacity = Math.random() * 0.5 + 0.1;
                this.life = Math.random() * 300 + 100;
                this.maxLife = this.life;
            }
            update() {
                this.x += this.speedX;
                this.y += this.speedY;
                this.life--;
                if (this.life <= 0) this.reset();
                if (this.x < 0) this.x = canvas.width;
                if (this.x > canvas.width) this.x = 0;
                if (this.y < 0) this.y = canvas.height;
                if (this.y > canvas.height) this.y = 0;
            }
            draw(ctx) {
                const alpha = (this.life / this.maxLife) * this.opacity;
                ctx.fillStyle = `rgba(233, 69, 96, ${alpha})`;
                ctx.beginPath();
                ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2);
                ctx.fill();
            }
        }

        for (let i = 0; i < maxParticles; i++) {
            particles.push(new Particle());
        }

        function animate() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            // 连线
            ctx.strokeStyle = 'rgba(233, 69, 96, 0.06)';
            ctx.lineWidth = 0.5;
            for (let i = 0; i < particles.length; i++) {
                for (let j = i + 1; j < particles.length; j++) {
                    const dx = particles[i].x - particles[j].x;
                    const dy = particles[i].y - particles[j].y;
                    const dist = Math.sqrt(dx * dx + dy * dy);
                    if (dist < 120) {
                        ctx.beginPath();
                        ctx.moveTo(particles[i].x, particles[i].y);
                        ctx.lineTo(particles[j].x, particles[j].y);
                        ctx.stroke();
                    }
                }
            }
            particles.forEach(p => { p.update(); p.draw(ctx); });
            requestAnimationFrame(animate);
        }
        animate();
    }

    // --- API 客户端 ---
    async function apiRequest(endpoint, options = {}) {
        const url = `${state.apiBaseUrl}${endpoint}`;
        const headers = {
            'Content-Type': 'application/json',
            ...(state.apiKey ? { 'Authorization': `Bearer ${state.apiKey}` } : {}),
            ...options.headers,
        };
        try {
            const response = await fetch(url, { ...options, headers });
            if (!response.ok) {
                const errBody = await response.text().catch(() => '');
                throw new Error(`HTTP ${response.status}: ${errBody || response.statusText}`);
            }
            const contentType = response.headers.get('content-type') || '';
            if (contentType.includes('application/json')) {
                return await response.json();
            }
            return await response.text();
        } catch (err) {
            if (err.name === 'TypeError' && err.message.includes('fetch')) {
                throw new Error('无法连接到引擎服务器，请检查网络连接');
            }
            throw err;
        }
    }

    // --- WebSocket 连接 ---
    function connectWebSocket() {
        if (state.ws && state.ws.readyState === WebSocket.OPEN) return;
        updateConnectionStatus('connecting');

        try {
            state.ws = new WebSocket(state.wsUrl);

            state.ws.onopen = () => {
                updateConnectionStatus('online');
                if (state.wsReconnectTimer) {
                    clearTimeout(state.wsReconnectTimer);
                    state.wsReconnectTimer = null;
                }
                toast('已连接到 Prometheus 引擎', 'success');
            };

            state.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    handleWsMessage(data);
                } catch (e) {
                    console.warn('WebSocket 消息解析失败:', e);
                }
            };

            state.ws.onerror = () => {
                updateConnectionStatus('offline');
            };

            state.ws.onclose = () => {
                updateConnectionStatus('offline');
                scheduleReconnect();
            };
        } catch (e) {
            updateConnectionStatus('offline');
            scheduleReconnect();
        }
    }

    function scheduleReconnect() {
        if (state.wsReconnectTimer) return;
        state.wsReconnectTimer = setTimeout(() => {
            state.wsReconnectTimer = null;
            connectWebSocket();
        }, 5000);
    }

    function handleWsMessage(data) {
        switch (data.type) {
            case 'scan_progress':
                if (typeof Scanner !== 'undefined' && Scanner.updateProgress) {
                    Scanner.updateProgress(data.progress, data.message);
                }
                break;
            case 'scan_complete':
                if (typeof Scanner !== 'undefined' && Scanner.onScanComplete) {
                    Scanner.onScanComplete(data.results);
                }
                break;
            case 'analysis_progress':
                if (typeof Analyzer !== 'undefined' && Analyzer.updateAnalysisProgress) {
                    Analyzer.updateAnalysisProgress(data);
                }
                break;
            case 'analysis_complete':
                if (typeof Analyzer !== 'undefined' && Analyzer.onAnalysisComplete) {
                    Analyzer.onAnalysisComplete(data);
                }
                break;
            case 'agent_status':
                updateAgentStatuses(data.agents);
                break;
            case 'notification':
                toast(data.message, data.level || 'info');
                break;
            default:
                console.log('未处理的消息类型:', data.type);
        }
    }

    function updateConnectionStatus(status) {
        state.connectionStatus = status;
        const dot = document.querySelector('.status-dot');
        const text = document.getElementById('engineStatus');
        if (dot) {
            dot.className = 'status-dot ' + status;
        }
        if (text) {
            const labels = { online: '在线', offline: '离线', connecting: '连接中...' };
            text.textContent = labels[status] || status;
        }
    }

    // --- 通知系统 ---
    function toast(message, level = 'info', duration = 3000) {
        const container = document.getElementById('toastContainer');
        if (!container) return;
        const toastEl = document.createElement('div');
        toastEl.className = `toast toast-${level}`;
        const icons = { success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️' };
        toastEl.innerHTML = `<span>${icons[level] || 'ℹ️'}</span> ${message}`;
        container.appendChild(toastEl);
        setTimeout(() => {
            if (toastEl.parentNode) {
                toastEl.remove();
            }
        }, duration + 300);
    }

    // --- 导航处理 ---
    function navigateTo(viewName) {
        if (state.currentView === viewName) return;

        // 更新导航高亮
        document.querySelectorAll('.nav-item').forEach(item => {
            item.classList.toggle('active', item.dataset.view === viewName);
        });

        // 切换视图
        document.querySelectorAll('.view').forEach(view => {
            view.classList.toggle('active', view.id === `view-${viewName}`);
        });

        state.currentView = viewName;

        // 触发视图特定初始化
        switch (viewName) {
            case 'dashboard':
                refreshDashboard();
                break;
            case 'scanner':
                if (typeof Scanner !== 'undefined' && Scanner.onViewEnter) Scanner.onViewEnter();
                break;
            case 'analyzer':
                if (typeof Analyzer !== 'undefined' && Analyzer.onViewEnter) Analyzer.onViewEnter();
                break;
            case 'editor':
                if (typeof Editor !== 'undefined' && Editor.onViewEnter) Editor.onViewEnter();
                break;
        }

        // 移动端：关闭侧边栏
        if (window.innerWidth <= 900) {
            document.getElementById('sidebar')?.classList.remove('open');
            document.querySelector('.sidebar-overlay')?.classList.remove('open');
        }
    }

    // --- 仪表盘刷新 ---
    function refreshDashboard() {
        // 模拟数据刷新
        animateValue('statTotalScans', 1200, 1257, 800);
        animateValue('statTotalAnalyses', 870, 903, 800);
        animateValue('statTotalSchemas', 54, 58, 600);
        updateUptime();
        toast('仪表盘数据已刷新', 'info', 2000);
    }

    function animateValue(elementId, start, end, duration) {
        const el = document.getElementById(elementId);
        if (!el) return;
        const startTime = performance.now();
        function step(currentTime) {
            const elapsed = currentTime - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3); // ease-out
            const current = Math.round(start + (end - start) * eased);
            el.textContent = current.toLocaleString();
            if (progress < 1) {
                requestAnimationFrame(step);
            }
        }
        requestAnimationFrame(step);
    }

    function updateUptime() {
        const el = document.getElementById('statUptime');
        if (!el) return;
        const hours = Math.floor(127 + (Date.now() / 3600000) % 24);
        el.textContent = hours + 'h';
    }

    function updateAgentStatuses(agents) {
        if (!agents) return;
        agents.forEach(agent => {
            const card = document.querySelector(`.agent-card[data-agent="${agent.name.toLowerCase()}"]`);
            if (card) {
                const bar = card.querySelector('.agent-status-bar');
                const badge = card.querySelector('.agent-badge');
                if (bar) bar.className = 'agent-status-bar ' + agent.status;
                if (badge) {
                    badge.className = 'agent-badge ' + agent.status;
                    const labels = { running: '运行中', idle: '待命', completed: '已完成', failed: '失败' };
                    badge.textContent = labels[agent.status] || agent.status;
                }
            }
        });
    }

    // --- 设置保存 ---
    function saveSettings() {
        const apiEndpoint = document.getElementById('settingApiEndpoint')?.value;
        const wsEndpoint = document.getElementById('settingWsEndpoint')?.value;
        const apiKey = document.getElementById('settingApiKey')?.value;
        const maxFileSize = parseInt(document.getElementById('settingMaxFileSize')?.value) || 512;
        const concurrency = parseInt(document.getElementById('settingConcurrency')?.value) || 4;
        const timeout = parseInt(document.getElementById('settingTimeout')?.value) || 300;

        if (apiEndpoint) state.apiBaseUrl = apiEndpoint;
        if (wsEndpoint) state.wsUrl = wsEndpoint;
        if (apiKey && apiKey !== '••••••••••••••••') state.apiKey = apiKey;
        state.settings = { apiEndpoint: state.apiBaseUrl, wsEndpoint: state.wsUrl, maxFileSize, concurrency, timeout };

        // 重新连接 WebSocket
        if (state.ws) {
            state.ws.close();
        }
        connectWebSocket();

        toast('设置已保存', 'success');
    }

    // --- 模态框 ---
    function openModal(contentHtml) {
        const modal = document.getElementById('modal');
        const content = document.getElementById('modalContent');
        if (modal && content) {
            content.innerHTML = contentHtml;
            modal.style.display = 'flex';
        }
    }

    function closeModal() {
        const modal = document.getElementById('modal');
        if (modal) {
            modal.style.display = 'none';
        }
    }

    // --- 移动端菜单 ---
    function createMobileMenu() {
        if (document.querySelector('.mobile-menu-btn')) return;
        const btn = document.createElement('button');
        btn.className = 'mobile-menu-btn';
        btn.innerHTML = '<span></span><span></span><span></span>';
        btn.onclick = () => {
            const sidebar = document.getElementById('sidebar');
            const overlay = document.querySelector('.sidebar-overlay') || (() => {
                const el = document.createElement('div');
                el.className = 'sidebar-overlay';
                el.onclick = () => {
                    sidebar.classList.remove('open');
                    el.classList.remove('open');
                };
                document.body.appendChild(el);
                return el;
            })();
            sidebar.classList.toggle('open');
            overlay.classList.toggle('open');
        };
        document.body.appendChild(btn);
    }

    // --- 键盘快捷键 ---
    function initKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT') return;
            switch (e.key) {
                case '1': navigateTo('dashboard'); break;
                case '2': navigateTo('scanner'); break;
                case '3': navigateTo('analyzer'); break;
                case '4': navigateTo('editor'); break;
                case '5': navigateTo('schema'); break;
                case '6': navigateTo('settings'); break;
                case 'Escape': closeModal(); break;
            }
        });
    }

    // --- 初始化 ---
    function init() {
        initParticles();
        initKeyboardShortcuts();
        createMobileMenu();

        // 导航事件绑定
        document.querySelectorAll('.nav-item').forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                const viewName = item.dataset.view;
                if (viewName) navigateTo(viewName);
            });
        });

        // URL hash 处理
        function handleHash() {
            const hash = window.location.hash.replace('#', '') || 'dashboard';
            const validViews = ['dashboard', 'scanner', 'analyzer', 'editor', 'schema', 'settings'];
            if (validViews.includes(hash)) {
                navigateTo(hash);
            }
        }
        window.addEventListener('hashchange', handleHash);
        handleHash();

        // 连接 WebSocket
        connectWebSocket();

        // 定时更新运行时间
        setInterval(updateUptime, 60000);

        // 加载设置
        loadSettings();

        console.log('🔥 Prometheus 仪表盘已就绪');
        toast('普罗米修斯引擎仪表盘已就绪', 'info', 2500);
    }

    function loadSettings() {
        try {
            const saved = JSON.parse(localStorage.getItem('prometheus_settings'));
            if (saved) {
                if (saved.apiEndpoint) {
                    state.apiBaseUrl = saved.apiEndpoint;
                    const el = document.getElementById('settingApiEndpoint');
                    if (el) el.value = saved.apiEndpoint;
                }
                if (saved.wsEndpoint) {
                    state.wsUrl = saved.wsEndpoint;
                    const el = document.getElementById('settingWsEndpoint');
                    if (el) el.value = saved.wsEndpoint;
                }
                Object.assign(state.settings, saved);
            }
        } catch (e) {
            console.warn('设置加载失败:', e);
        }
    }

    // --- 公开 API ---
    return {
        init,
        navigateTo,
        refreshDashboard,
        saveSettings,
        openModal,
        closeModal,
        toast,
        apiRequest,
        connectWebSocket,
        getState: () => state,
        updateAgentStatuses,
    };
})();
