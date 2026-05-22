/* ============================================================
   Prometheus Dashboard — 存档编辑器模块
   editor.js — 动态表单生成、输入验证、Hex显示、保存/导出、变更对比
   ============================================================ */

const Editor = (() => {
    // --- 私有状态 ---
    let schemaFields = [];
    let originalValues = {};
    let currentValues = {};
    let editorFile = null;

    // --- 模拟 Schema 字段 ---
    const defaultSchemaFields = [
        { offset: '0x0000', type: 'uint32', name: 'magic_number', value: '0x53415645', hexValue: '53 41 56 45', size: 4, readonly: true, description: '文件魔数标识' },
        { offset: '0x0004', type: 'uint32', name: 'version', value: '18', hexValue: '12 00 00 00', size: 4, readonly: true, description: '存档版本号' },
        { offset: '0x0010', type: 'uint32', name: 'player_level', value: '125', hexValue: '7D 00 00 00', size: 4, min: 1, max: 999, description: '玩家等级' },
        { offset: '0x0014', type: 'float32', name: 'health', value: '800.0', hexValue: '00 00 48 44', size: 4, min: 0, max: 9999, description: '当前生命值' },
        { offset: '0x0018', type: 'float32', name: 'max_health', value: '1000.0', hexValue: '00 00 7A 44', size: 4, min: 1, max: 99999, description: '最大生命值' },
        { offset: '0x001C', type: 'float32', name: 'stamina', value: '150.0', hexValue: '00 00 16 43', size: 4, min: 0, max: 999, description: '当前耐力值' },
        { offset: '0x0020', type: 'float32', name: 'mana', value: '320.0', hexValue: '00 00 A0 43', size: 4, min: 0, max: 9999, description: '当前魔力值' },
        { offset: '0x0024', type: 'uint32', name: 'experience', value: '1572340', hexValue: 'F4 FF 17 00', size: 4, min: 0, max: 99999999, description: '经验值' },
        { offset: '0x0028', type: 'uint32', name: 'gold', value: '45210', hexValue: 'A2 B0 00 00', size: 4, min: 0, max: 999999999, description: '金币数量' },
        { offset: '0x002C', type: 'float32', name: 'pos_x', value: '1042.56', hexValue: '00 00 82 44', size: 4, description: '玩家X坐标' },
        { offset: '0x0030', type: 'float32', name: 'pos_y', value: '387.21', hexValue: '00 00 C1 43', size: 4, description: '玩家Y坐标' },
        { offset: '0x0034', type: 'float32', name: 'pos_z', value: '-15.33', hexValue: '00 00 75 C1', size: 4, description: '玩家Z坐标' },
        { offset: '0x0038', type: 'string', name: 'player_name', value: 'DragonSlayer99', hexValue: '44 72 61 67 ...', size: 32, maxLength: 16, description: '玩家名称' },
        { offset: '0x005A', type: 'uint8', name: 'difficulty', value: '3', hexValue: '03', size: 1, min: 0, max: 4, description: '难度等级 (0-4)' },
        { offset: '0x0060', type: 'uint32', name: 'inventory_slot_0', value: '103', hexValue: '67 00 00 00', size: 4, min: 0, max: 99999, description: '物品栏位0' },
        { offset: '0x0064', type: 'uint32', name: 'inventory_slot_1', value: '245', hexValue: 'F5 00 00 00', size: 4, min: 0, max: 99999, description: '物品栏位1' },
    ];

    // --- 加载存档文件 ---
    function loadFile(fileData) {
        if (fileData) {
            editorFile = fileData;
        } else {
            // 模拟加载
            editorFile = {
                name: 'savegame_001.sav',
                path: '/games/eldenring/saves/',
                engine: 'Unreal Engine',
                size: '2.4 MB',
            };
        }

        schemaFields = defaultSchemaFields.map(f => ({ ...f }));

        // 存储原始值
        originalValues = {};
        currentValues = {};
        schemaFields.forEach(f => {
            originalValues[f.name] = f.value;
            currentValues[f.name] = f.value;
        });

        // 显示文件信息
        const infoPanel = document.getElementById('editorFileInfo');
        if (infoPanel) infoPanel.style.display = '';
        document.getElementById('editorFileName').textContent = editorFile.name;
        document.getElementById('editorFileSchema').textContent = 'Schema: ' + (editorFile.engine || 'Custom');

        // 渲染表单
        renderEditorForm(schemaFields);
        updateHexPreview();

        App.toast(`已加载存档: ${editorFile.name}`, 'success');
    }

    // --- 渲染编辑器表单 ---
    function renderEditorForm(fields) {
        const container = document.getElementById('editorFormContainer');
        if (!container) return;

        if (!fields || fields.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">📂</span>
                    <p>请先加载存档文件以编辑字段</p>
                    <button class="btn btn-primary" onclick="Editor.loadFile()">📂 加载存档</button>
                </div>`;
            return;
        }

        container.innerHTML = fields.map(f => {
            const isModified = currentValues[f.name] !== originalValues[f.name];
            const rowClass = isModified ? 'editor-field-row modified' : 'editor-field-row';
            const inputClass = isModified ? 'editor-field-input modified' : 'editor-field-input';

            let inputHtml;
            if (f.readonly) {
                inputHtml = `<input type="text" class="editor-field-input" value="${escapeAttr(f.value)}" readonly disabled style="opacity:0.6;cursor:not-allowed;">`;
            } else if (f.type === 'string') {
                inputHtml = `<input type="text" class="${inputClass}" value="${escapeAttr(f.value)}" data-field="${f.name}" onchange="Editor.onFieldChange(this)" maxlength="${f.maxLength || 64}">`;
            } else if (f.type === 'float32' || f.type === 'float64') {
                inputHtml = `<input type="number" class="${inputClass}" value="${escapeAttr(f.value)}" data-field="${f.name}" onchange="Editor.onFieldChange(this)" step="any" min="${f.min ?? ''}" max="${f.max ?? ''}">`;
            } else if (f.type === 'uint8') {
                inputHtml = `<input type="number" class="${inputClass}" value="${escapeAttr(f.value)}" data-field="${f.name}" onchange="Editor.onFieldChange(this)" min="${f.min ?? 0}" max="${f.max ?? 255}" step="1">`;
            } else {
                inputHtml = `<input type="number" class="${inputClass}" value="${escapeAttr(f.value)}" data-field="${f.name}" onchange="Editor.onFieldChange(this)" min="${f.min ?? ''}" max="${f.max ?? ''}" step="1">`;
            }

            // 只读标记
            const readOnlyBadge = f.readonly ? '<span style="font-size:10px;color:var(--warning);background:var(--warning-bg);padding:1px 6px;border-radius:8px;">只读</span>' : '';

            return `
                <div class="${rowClass}" data-field-name="${f.name}">
                    <span class="editor-field-offset">${f.offset}</span>
                    <span class="editor-field-type">${f.type}</span>
                    <span class="editor-field-name" title="${f.description || ''}">${f.name}</span>
                    ${readOnlyBadge}
                    ${inputHtml}
                    <span class="editor-field-hex">${f.hexValue || ''}</span>
                </div>`;
        }).join('');
    }

    // --- 字段值变更 ---
    function onFieldChange(inputEl) {
        const fieldName = inputEl.dataset.field;
        const newValue = inputEl.value;

        // 查找字段定义
        const field = schemaFields.find(f => f.name === fieldName);
        if (!field) return;

        // 输入验证
        const numVal = parseFloat(newValue);
        if (field.type !== 'string' && isNaN(numVal) && newValue !== '') {
            App.toast(`字段 "${fieldName}" 需要数值类型`, 'warning');
            inputEl.value = currentValues[fieldName];
            return;
        }

        if (field.min !== undefined && numVal < field.min) {
            App.toast(`字段 "${fieldName}" 最小值为 ${field.min}`, 'warning');
            inputEl.value = field.min;
            currentValues[fieldName] = String(field.min);
        } else if (field.max !== undefined && numVal > field.max) {
            App.toast(`字段 "${fieldName}" 最大值为 ${field.max}`, 'warning');
            inputEl.value = field.max;
            currentValues[fieldName] = String(field.max);
        } else if (field.type === 'string' && field.maxLength && newValue.length > field.maxLength) {
            App.toast(`字段 "${fieldName}" 最大长度为 ${field.maxLength} 字符`, 'warning');
            inputEl.value = newValue.substring(0, field.maxLength);
            currentValues[fieldName] = inputEl.value;
        } else {
            currentValues[fieldName] = newValue;
        }

        // 更新行样式
        updateFieldRowStyle(fieldName);
        updateHexPreview();
    }

    function updateFieldRowStyle(fieldName) {
        const row = document.querySelector(`.editor-field-row[data-field-name="${fieldName}"]`);
        const input = document.querySelector(`.editor-field-input[data-field="${fieldName}"]`);
        if (!row || !input) return;

        const isModified = currentValues[fieldName] !== originalValues[fieldName];
        row.classList.toggle('modified', isModified);
        input.classList.toggle('modified', isModified);
    }

    // --- 过滤字段 ---
    function filterFields(query) {
        if (!query || query.trim() === '') {
            renderEditorForm(schemaFields);
            return;
        }
        const q = query.toLowerCase();
        const filtered = schemaFields.filter(f =>
            f.name.toLowerCase().includes(q) ||
            f.type.toLowerCase().includes(q) ||
            (f.description && f.description.toLowerCase().includes(q))
        );
        renderEditorForm(filtered);
    }

    // --- 保存修改 ---
    function saveChanges() {
        const changes = getChanges();
        if (changes.length === 0) {
            App.toast('没有检测到修改', 'info');
            return;
        }

        // 更新原始值（模拟保存）
        changes.forEach(c => {
            originalValues[c.field] = c.newValue;
        });

        // 刷新表单
        renderEditorForm(schemaFields);

        App.toast(`已保存 ${changes.length} 处修改`, 'success');
    }

    // --- 获取变更列表 ---
    function getChanges() {
        const changes = [];
        schemaFields.forEach(f => {
            if (f.readonly) return;
            const oldVal = originalValues[f.name];
            const newVal = currentValues[f.name];
            if (oldVal !== newVal) {
                changes.push({ field: f.name, offset: f.offset, type: f.type, oldValue: oldVal, newValue: newVal });
            }
        });
        return changes;
    }

    // --- 显示变更对比 ---
    function showDiff() {
        const changes = getChanges();
        const panel = document.getElementById('diffPanel');
        const container = document.getElementById('diffContainer');
        if (!panel || !container) return;

        panel.style.display = '';

        if (changes.length === 0) {
            container.innerHTML = '<p style="color:var(--text-muted);text-align:center;padding:20px;">暂无变更记录</p>';
            return;
        }

        container.innerHTML = changes.map(c => `
            <div class="diff-row">
                <span class="diff-field">${c.field} <span style="color:var(--text-muted);font-size:10px;">(${c.type})</span></span>
                <span class="diff-old">${escapeHtml(c.oldValue)}</span>
                <span class="diff-arrow">→</span>
                <span class="diff-new">${escapeHtml(c.newValue)}</span>
            </div>
        `).join('');
    }

    function hideDiff() {
        const panel = document.getElementById('diffPanel');
        if (panel) panel.style.display = 'none';
    }

    // --- 导出文件 ---
    function exportFile() {
        const hasChanges = getChanges().length > 0;
        if (hasChanges) {
            // 模拟导出
            const exportData = {
                file: editorFile?.name || 'unknown.sav',
                export_time: new Date().toISOString(),
                fields: schemaFields.map(f => ({
                    name: f.name,
                    offset: f.offset,
                    type: f.type,
                    value: currentValues[f.name],
                })),
            };
            const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/octet-stream' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = (editorFile?.name || 'exported') + '.prometheus';
            a.click();
            URL.revokeObjectURL(url);
            App.toast('存档已导出', 'success');
        } else {
            App.toast('没有修改需要导出', 'info');
        }
    }

    // --- 更新 Hex 预览 ---
    function updateHexPreview() {
        const container = document.getElementById('editorHexPreview');
        if (!container) return;

        const hexLines = schemaFields.map(f => {
            const offset = f.offset;
            const hex = f.hexValue || '-- -- -- --';
            const name = f.name;
            const value = currentValues[f.name] !== undefined ? currentValues[f.name] : f.value;
            const isModified = currentValues[f.name] !== originalValues[f.name];
            const prefix = isModified ? '<span style="color:var(--warning);">✎</span> ' : '  ';
            return `${prefix}<span style="color:var(--text-muted);">${offset}</span>  <span style="color:var(--text-bright);">${hex}</span>  <span style="color:var(--text-secondary);">; ${name} = ${value}</span>`;
        });

        container.innerHTML = '<pre>' + hexLines.join('\n') + '</pre>';
    }

    // --- 进入视图 ---
    function onViewEnter() {
        // 如果已有数据，刷新显示
        if (schemaFields.length > 0) {
            renderEditorForm(schemaFields);
            updateHexPreview();
        }
    }

    function escapeAttr(str) {
        return String(str).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function escapeHtml(str) {
        return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    // --- 公开 API ---
    return {
        loadFile,
        onFieldChange,
        filterFields,
        saveChanges,
        showDiff,
        hideDiff,
        exportFile,
        onViewEnter,
        getChanges,
    };
})();
