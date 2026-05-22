using System.Text;
using Prometheus.EditorForge.Models;

namespace Prometheus.EditorForge.Generators;

/// <summary>
/// Generates a single self-contained HTML file that provides a browser-based
/// save file editor. All CSS and JavaScript is embedded — no external dependencies.
///
/// The editor supports:
/// - Loading binary save files via FileReader (local file system)
/// - Editing fields with type-appropriate inputs
/// - Exporting/importing values as JSON
/// - Validation and dark theme
/// </summary>
public sealed class HtmlGenerator
{
    private readonly SaveSchema _schema;
    private readonly List<FieldDefinition> _definitions;
    private readonly StringBuilder _sb = new();
    private int _indent;

    public HtmlGenerator(SaveSchema schema, List<FieldDefinition> definitions)
    {
        _schema = schema ?? throw new ArgumentNullException(nameof(schema));
        _definitions = definitions ?? throw new ArgumentNullException(nameof(definitions));
    }

    /// <summary>Generate the full HTML document as a UTF-8 string.</summary>
    public string Generate()
    {
        _sb.Clear();
        _indent = 0;

        EmitDocType();
        EmitHead();
        EmitBodyStart();
        EmitToolbar();
        EmitEditorTable();
        EmitStatusBar();
        EmitStyles();
        EmitJavaScript();
        EmitBodyEnd();

        return _sb.ToString();
    }

    private void L(string? line = null)
    {
        if (line is null) { _sb.AppendLine(); return; }
        _sb.AppendLine(new string(' ', _indent * 2) + line);
    }

    private void Indent() => _indent++;
    private void Dedent() { if (_indent > 0) _indent--; }

    // ═══════════════════ HTML structure ═══════════════════

    private void EmitDocType()
    {
        L("<!DOCTYPE html>");
        L($"<html lang=\"zh-CN\">");
    }

    private void EmitHead()
    {
        L("<head>");
        Indent();
        L("<meta charset=\"UTF-8\">");
        L("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">");
        L($"<title>{EscapeHtml(_schema.GameName)} 存档编辑器 — 普罗米修斯</title>");
        L("<!-- 由 EditorForge 自动生成 -->");
        Dedent();
        L("</head>");
    }

    private void EmitBodyStart()
    {
        L("<body>");
    }

    private void EmitToolbar()
    {
        Indent();
        L("<!-- ═══════ 工具栏 ═══════ -->");
        L("<header class=\"toolbar\">");
        Indent();
        L($"<h2>🔥 {EscapeHtml(_schema.GameName)} 存档编辑器</h2>");
        L("<div class=\"toolbar-buttons\">");
        Indent();
        L("<button id=\"btnLoad\" onclick=\"loadFile()\">📂 加载存档</button>");
        L("<button id=\"btnDownload\" onclick=\"downloadFile()\">💾 下载存档</button>");
        L("<button id=\"btnExportJson\" onclick=\"exportJson()\">📤 导出 JSON</button>");
        L("<button id=\"btnImportJson\" onclick=\"importJson()\">📥 导入 JSON</button>");
        L("<input type=\"file\" id=\"fileInput\" accept=\"*/*\" style=\"display:none\" onchange=\"handleFileSelect(event)\">");
        L("<input type=\"file\" id=\"jsonInput\" accept=\".json\" style=\"display:none\" onchange=\"handleJsonImport(event)\">");
        Dedent();
        L("</div>");
        Dedent();
        L("</header>");
    }

    private void EmitEditorTable()
    {
        L();
        L("<!-- ═══════ 编辑区域 ═══════ -->");
        L("<main class=\"editor-area\">");
        Indent();
        L("<table class=\"editor-table\" id=\"editorTable\">");
        Indent();
        L("<thead>");
        Indent();
        L("<tr><th class=\"col-field\">字段名称</th><th class=\"col-value\">当前值</th><th class=\"col-type\">类型</th><th class=\"col-desc\">说明</th></tr>");
        Dedent();
        L("</thead>");
        L("<tbody>");

        foreach (var def in _definitions)
        {
            EmitTableRow(def);
        }

        L("</tbody>");
        Dedent();
        L("</table>");

        // Empty-state message
        L("<div id=\"emptyState\" class=\"empty-state\" style=\"display:none\">");
        Indent();
        L("<p>📭 尚未加载存档文件。点击「📂 加载存档」选择一个游戏存档文件。</p>");
        Dedent();
        L("</div>");

        Dedent();
        L("</main>");
    }

    private void EmitTableRow(FieldDefinition def)
    {
        string fieldId = SanitiseId(def.Name);
        string defaultVal = EscapeHtml(def.DefaultValue ?? "");
        string desc = EscapeHtml(def.Description);
        string typeLabel = def.IsEncrypted ? "🔐 加密" : def.FieldType switch
        {
            FieldType.Int32 => "整数",
            FieldType.Float32 => "浮点数",
            FieldType.String => "字符串",
            FieldType.Bool => "布尔值",
            FieldType.Enum => "枚举",
            FieldType.Flags => "标志位",
            FieldType.ByteArray => "字节数组",
            _ => "未知",
        };

        L($"<tr data-offset=\"{def.Offset}\" data-size=\"{def.Size}\" data-type=\"{def.FieldType}\" data-encrypted=\"{def.IsEncrypted.ToString().ToLowerInvariant()}\">");

        // Field name cell
        L($"  <td class=\"col-field\"><label for=\"{fieldId}\">{EscapeHtml(def.Name)}</label></td>");

        // Value cell — different input based on type
        L($"  <td class=\"col-value\">");
        if (def.IsEncrypted)
        {
            L($"    <input type=\"text\" id=\"{fieldId}\" class=\"field-input mono\" placeholder=\"十六进制加密数据...\" maxlength=\"{def.Size * 2}\" value=\"{new string('0', def.Size * 2)}\">");
        }
        else
        {
            switch (def.FieldType)
            {
                case FieldType.Int32:
                    string iMin = def.MinValue ?? "0";
                    string iMax = def.MaxValue ?? "999999";
                    L($"    <input type=\"number\" id=\"{fieldId}\" class=\"field-input\" value=\"{defaultVal}\" min=\"{iMin}\" max=\"{iMax}\" step=\"1\">");
                    break;
                case FieldType.Float32:
                    string fMin = def.MinValue ?? "0";
                    string fMax = def.MaxValue ?? "999999";
                    L($"    <input type=\"number\" id=\"{fieldId}\" class=\"field-input\" value=\"{defaultVal}\" min=\"{fMin}\" max=\"{fMax}\" step=\"0.01\">");
                    break;
                case FieldType.String:
                    L($"    <input type=\"text\" id=\"{fieldId}\" class=\"field-input\" value=\"{defaultVal}\" maxlength=\"{def.Size * 4}\">");
                    break;
                case FieldType.Bool:
                    string checkedAttr = def.DefaultValue?.ToLowerInvariant() == "true" ? " checked" : "";
                    L($"    <input type=\"checkbox\" id=\"{fieldId}\" class=\"field-checkbox\"{checkedAttr}>");
                    break;
                case FieldType.Enum:
                    L($"    <select id=\"{fieldId}\" class=\"field-select\">");
                    if (def.EnumValues is { Count: > 0 })
                    {
                        foreach (var kv in def.EnumValues)
                            L($"      <option value=\"{kv.Key}\">{EscapeHtml(kv.Value)}</option>");
                    }
                    else
                    {
                        L($"      <option value=\"0\">选项 0</option>");
                    }
                    L($"    </select>");
                    break;
                case FieldType.Flags:
                    L($"    <div id=\"{fieldId}\" class=\"flags-container\">");
                    if (def.EnumValues is { Count: > 0 })
                    {
                        foreach (var kv in def.EnumValues)
                            L($"      <label class=\"flag-label\"><input type=\"checkbox\" class=\"flag-check\" data-bit=\"{kv.Key}\"> {EscapeHtml(kv.Value)}</label>");
                    }
                    L($"    </div>");
                    break;
                case FieldType.ByteArray:
                    L($"    <input type=\"text\" id=\"{fieldId}\" class=\"field-input mono\" placeholder=\"十六进制...\" maxlength=\"{def.Size * 2}\" value=\"{new string('0', def.Size * 2)}\">");
                    break;
                default:
                    L($"    <input type=\"text\" id=\"{fieldId}\" class=\"field-input\" value=\"{defaultVal}\">");
                    break;
            }
        }
        L($"  </td>");

        // Type cell
        L($"  <td class=\"col-type\">{typeLabel}</td>");

        // Description cell
        L($"  <td class=\"col-desc\">{desc}</td>");

        L($"</tr>");
    }

    private void EmitStatusBar()
    {
        L();
        L("<!-- ═══════ 状态栏 ═══════ -->");
        L("<footer class=\"status-bar\" id=\"statusBar\">");
        Indent();
        L("就绪 —— 请加载存档文件");
        Dedent();
        L("</footer>");
        Dedent();
        L();
    }

    private void EmitStyles()
    {
        L("<!-- ═══════ Embedded CSS ═══════ -->");
        L("<style>");
        Indent();
        L(@":root {
  --bg-primary: #1e1e1e;
  --bg-secondary: #2d2d2d;
  --bg-tertiary: #3c3c3c;
  --bg-input: #252525;
  --text-primary: #dcdcdc;
  --text-secondary: #a0a0a0;
  --accent: #007acc;
  --accent-hover: #1a8cde;
  --border: #444;
  --danger: #e74c3c;
  --success: #27ae60;
  --warning: #f39c12;
  --font: 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif;
  --mono: 'Cascadia Code', 'Consolas', 'Fira Code', monospace;
}

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
  font-family: var(--font);
  background: var(--bg-primary);
  color: var(--text-primary);
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* ──── toolbar ──── */
.toolbar {
  background: var(--bg-secondary);
  padding: 12px 20px;
  display: flex;
  align-items: center;
  gap: 16px;
  border-bottom: 2px solid var(--accent);
  flex-wrap: wrap;
}

.toolbar h2 {
  font-size: 1.2rem;
  font-weight: 600;
  white-space: nowrap;
  color: var(--accent);
}

.toolbar-buttons {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.toolbar button {
  background: var(--accent);
  color: white;
  border: none;
  padding: 8px 16px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 0.9rem;
  font-family: var(--font);
  transition: background 0.2s;
}

.toolbar button:hover {
  background: var(--accent-hover);
}

.toolbar button:active {
  transform: scale(0.97);
}

/* ──── editor area ──── */
.editor-area {
  flex: 1;
  overflow: auto;
  padding: 16px 20px;
}

.editor-table {
  width: 100%;
  border-collapse: collapse;
}

.editor-table thead th {
  background: var(--bg-secondary);
  color: var(--text-secondary);
  padding: 10px 12px;
  text-align: left;
  font-weight: 600;
  font-size: 0.85rem;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  border-bottom: 2px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 1;
}

.editor-table tbody tr {
  border-bottom: 1px solid var(--border);
  transition: background 0.15s;
}

.editor-table tbody tr:hover {
  background: var(--bg-secondary);
}

.editor-table td {
  padding: 10px 12px;
  vertical-align: middle;
}

.col-field { width: 20%; min-width: 120px; }
.col-field label {
  font-weight: 500;
  cursor: pointer;
}
.col-value { width: 30%; min-width: 150px; }
.col-type { width: 10%; min-width: 80px; color: var(--text-secondary); font-size: 0.85rem; }
.col-desc { width: 40%; min-width: 120px; color: var(--text-secondary); font-size: 0.85rem; font-style: italic; }

/* ──── inputs ──── */
.field-input {
  width: 100%;
  padding: 6px 10px;
  background: var(--bg-input);
  color: var(--text-primary);
  border: 1px solid var(--border);
  border-radius: 4px;
  font-size: 0.95rem;
  font-family: var(--font);
  transition: border-color 0.2s;
}

.field-input:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(0,122,204,0.25);
}

.field-input.mono {
  font-family: var(--mono);
  letter-spacing: 1px;
}

.field-input:invalid {
  border-color: var(--danger);
}

.field-select {
  width: 100%;
  padding: 6px 10px;
  background: var(--bg-input);
  color: var(--text-primary);
  border: 1px solid var(--border);
  border-radius: 4px;
  font-size: 0.95rem;
  font-family: var(--font);
}

.field-checkbox {
  width: 18px;
  height: 18px;
  accent-color: var(--accent);
  cursor: pointer;
}

.flags-container {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.flag-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.9rem;
  cursor: pointer;
}

.flag-check {
  accent-color: var(--accent);
}

/* ──── empty state ──── */
.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-secondary);
  font-size: 1.1rem;
}

/* ──── status bar ──── */
.status-bar {
  background: var(--bg-secondary);
  padding: 10px 20px;
  font-size: 0.85rem;
  color: var(--text-secondary);
  border-top: 1px solid var(--border);
}

.status-bar.success { color: var(--success); }
.status-bar.error { color: var(--danger); }
.status-bar.warning { color: var(--warning); }

/* ──── toast ──── */
.toast {
  position: fixed;
  bottom: 60px;
  right: 20px;
  background: var(--bg-tertiary);
  color: var(--text-primary);
  padding: 12px 20px;
  border-radius: 6px;
  border-left: 4px solid var(--accent);
  box-shadow: 0 4px 16px rgba(0,0,0,0.4);
  z-index: 1000;
  animation: slideIn 0.3s ease;
  max-width: 400px;
}

.toast.error { border-left-color: var(--danger); }
.toast.success { border-left-color: var(--success); }

@keyframes slideIn {
  from { transform: translateX(120%); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}

/* ──── responsive ──── */
@media (max-width: 768px) {
  .toolbar { flex-direction: column; align-items: flex-start; }
  .toolbar-buttons { width: 100%; }
  .toolbar button { flex: 1; }
  .editor-table thead { display: none; }
  .editor-table tbody tr { display: flex; flex-direction: column; padding: 8px 0; }
  .editor-table td { display: block; width: 100% !important; padding: 4px 12px; }
  .col-type, .col-desc { font-size: 0.75rem; }
}");
        Dedent();
        L("</style>");
    }

    private void EmitJavaScript()
    {
        L();
        L("<!-- ═══════ Embedded JavaScript ═══════ -->");
        L("<script>");
        Indent();

        // ── state ──
        L("// ──── Application state ────");
        L("let saveData = null;       // Uint8Array of the loaded save file");
        L("let fileName = '';         // original file name");
        L($"const SCHEMA_TOTAL_BYTES = {_schema.TotalBytes};");
        L();

        // ── field definitions (injected at generation time) ──
        L("// ──── Field definitions (generated from schema) ────");
        L("const FIELD_DEFS = [");
        Indent();
        for (int i = 0; i < _definitions.Count; i++)
        {
            var def = _definitions[i];
            string comma = i < _definitions.Count - 1 ? "," : "";
            string enumJson = def.EnumValues is { Count: > 0 }
                ? "{" + string.Join(",", def.EnumValues.Select(kv => $"{kv.Key}:\"{EscapeJs(kv.Value)}\"")) + "}"
                : "null";
            L($"{{id:'{SanitiseId(def.Name)}',name:'{EscapeJs(def.Name)}',offset:{def.Offset},size:{def.Size},type:'{def.FieldType}',encrypted:{def.IsEncrypted.ToString().ToLowerInvariant()},enumValues:{enumJson}}}{comma}");
        }
        Dedent();
        L("];");
        L();

        // ── load file ──
        L("// ──── File loading ────");
        L("/** Trigger hidden file input to load a binary save file. */");
        L("function loadFile() {");
        Indent();
        L("document.getElementById('fileInput').click();");
        Dedent();
        L("}");
        L();

        L("/** Handle file selection: read as ArrayBuffer and populate fields. */");
        L("async function handleFileSelect(event) {");
        Indent();
        L("const file = event.target.files[0];");
        L("if (!file) return;");
        L();
        L("try {");
        Indent();
        L("const buffer = await file.arrayBuffer();");
        L("saveData = new Uint8Array(buffer);");
        L("fileName = file.name;");
        L();
        L($"if (saveData.length < SCHEMA_TOTAL_BYTES) {{");
        Indent();
        L($"showToast(`文件太小 (${{saveData.length}} 字节)，预期至少 ${{SCHEMA_TOTAL_BYTES}} 字节。部分字段可能无法读取。`, 'warning');");
        Dedent();
        L("}");
        L();
        L("// Populate each field from binary data");
        L("populateAllFields();");
        L("setStatus(`✅ 已加载: ${{fileName}}  (${{saveData.length}} 字节)`);");
        L("hideEmptyState();");
        Dedent();
        L("} catch (err) {");
        Indent();
        L("showToast('❌ 加载失败: ' + err.message, 'error');");
        L("setStatus('❌ 加载失败');");
        Dedent();
        L("}");
        L();
        L("// Reset file input so the same file can be re-selected");
        L("event.target.value = '';");
        Dedent();
        L("}");
        L();

        // ── populate all fields from binary ──
        L("/** Read values from the binary buffer and update all input controls. */");
        L("function populateAllFields() {");
        Indent();
        L("if (!saveData) return;");
        L("const dv = new DataView(saveData.buffer);");
        L();
        L("for (const def of FIELD_DEFS) {");
        Indent();
        L("const el = document.getElementById(def.id);");
        L("if (!el) continue;");
        L();
        L("// Skip if offset+size exceeds data length");
        L("if (def.offset + def.size > saveData.length) continue;");
        L();
        L("if (def.encrypted) {");
        Indent();
        L("// Encrypted fields displayed as hex");
        L("el.value = bytesToHex(saveData.slice(def.offset, def.offset + def.size));");
        Dedent();
        L("} else {");
        Indent();
        L("switch (def.type) {");
        Indent();
        L("case 'Int32':");
        Indent();
        L("el.value = dv.getInt32(def.offset, true);");
        L("break;");
        Dedent();
        L("case 'Float32':");
        Indent();
        L("el.value = dv.getFloat32(def.offset, true).toFixed(6);");
        L("break;");
        Dedent();
        L("case 'String':");
        Indent();
        L("let str = new TextDecoder('utf-8').decode(saveData.slice(def.offset, def.offset + def.size));");
        L("el.value = str.replace(/\\0+$/g, ''); // trim null terminators");
        L("break;");
        Dedent();
        L("case 'Bool':");
        Indent();
        L("el.checked = saveData[def.offset] !== 0;");
        L("break;");
        Dedent();
        L("case 'Enum':");
        Indent();
        L("const enumVal = dv.getInt32(def.offset, true);");
        L("el.value = enumVal.toString();");
        L("break;");
        Dedent();
        L("case 'Flags':");
        Indent();
        L("const flagsVal = dv.getInt32(def.offset, true);");
        L("const checkboxes = el.querySelectorAll('.flag-check');");
        L("checkboxes.forEach(cb => {");
        Indent();
        L("const bit = parseInt(cb.dataset.bit);");
        L("cb.checked = (flagsVal & (1 << bit)) !== 0;");
        Dedent();
        L("});");
        L("break;");
        Dedent();
        L("case 'ByteArray':");
        Indent();
        L("el.value = bytesToHex(saveData.slice(def.offset, def.offset + def.size));");
        L("break;");
        Dedent();
        L("}");
        Dedent();
        L("}");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();

        // ── download / save ──
        L("// ──── Save / Download ────");
        L("/** Rebuild the binary file from the edited values and trigger download. */");
        L("function downloadFile() {");
        Indent();
        L("if (!saveData) {");
        Indent();
        L("showToast('请先加载一个存档文件。', 'warning');");
        L("return;");
        Dedent();
        L("}");
        L();
        L("try {");
        Indent();
        L("// Clone the original buffer so we only modify the defined offsets");
        L("const out = new Uint8Array(Math.max(saveData.length, SCHEMA_TOTAL_BYTES));");
        L("out.set(saveData); // copy original data");
        L("const dv = new DataView(out.buffer);");
        L();
        L("for (const def of FIELD_DEFS) {");
        Indent();
        L("const el = document.getElementById(def.id);");
        L("if (!el || def.offset + def.size > out.length) continue;");
        L();
        L("if (def.encrypted) {");
        Indent();
        L("const hex = el.value.replace(/\\s/g, '');");
        L("if (hex.length === def.size * 2) {");
        Indent();
        L("for (let i = 0; i < def.size; i++)");
        L("  out[def.offset + i] = parseInt(hex.substr(i * 2, 2), 16);");
        Dedent();
        L("}");
        Dedent();
        L("} else {");
        Indent();
        L("switch (def.type) {");
        Indent();
        L("case 'Int32':");
        Indent();
        L("dv.setInt32(def.offset, parseInt(el.value) || 0, true);");
        L("break;");
        Dedent();
        L("case 'Float32':");
        Indent();
        L("dv.setFloat32(def.offset, parseFloat(el.value) || 0, true);");
        L("break;");
        Dedent();
        L("case 'String':");
        Indent();
        L("const enc = new TextEncoder();");
        L("const strBytes = enc.encode(el.value || '');");
        L("out.fill(0, def.offset, def.offset + def.size); // zero-fill");
        L("out.set(strBytes.slice(0, def.size), def.offset);");
        L("break;");
        Dedent();
        L("case 'Bool':");
        Indent();
        L("out[def.offset] = el.checked ? 1 : 0;");
        L("break;");
        Dedent();
        L("case 'Enum':");
        Indent();
        L("dv.setInt32(def.offset, parseInt(el.value) || 0, true);");
        L("break;");
        Dedent();
        L("case 'Flags':");
        Indent();
        L("let flagsOut = 0;");
        L("const cbList = el.querySelectorAll('.flag-check');");
        L("cbList.forEach(cb => {");
        Indent();
        L("if (cb.checked) flagsOut |= (1 << parseInt(cb.dataset.bit));");
        Dedent();
        L("});");
        L("dv.setInt32(def.offset, flagsOut, true);");
        L("break;");
        Dedent();
        L("case 'ByteArray':");
        Indent();
        L("const hexOut = el.value.replace(/\\s/g, '');");
        L("for (let i = 0; i < Math.min(hexOut.length / 2, def.size); i++)");
        L("  out[def.offset + i] = parseInt(hexOut.substr(i * 2, 2), 16);");
        L("break;");
        Dedent();
        L("}");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();
        L("// Trigger browser download");
        L("const blob = new Blob([out], { type: 'application/octet-stream' });");
        L("const url = URL.createObjectURL(blob);");
        L("const a = document.createElement('a');");
        L("a.href = url;");
        L("a.download = fileName || 'save_edited.dat';");
        L("document.body.appendChild(a);");
        L("a.click();");
        L("document.body.removeChild(a);");
        L("URL.revokeObjectURL(url);");
        L();
        L("setStatus(`💾 已下载: ${{fileName || 'save_edited.dat'}}`);");
        L("showToast('💾 存档已下载！', 'success');");
        Dedent();
        L("} catch (err) {");
        Indent();
        L("showToast('❌ 保存失败: ' + err.message, 'error');");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();

        // ── JSON export ──
        L("// ──── JSON Export / Import ────");
        L("/** Export current field values as a JSON file. */");
        L("function exportJson() {");
        Indent();
        L("const exportObj = {};");
        L("for (const def of FIELD_DEFS) {");
        Indent();
        L("const el = document.getElementById(def.id);");
        L("if (!el) continue;");
        L();
        L("let value;");
        L("if (def.encrypted || def.type === 'String' || def.type === 'ByteArray') {");
        Indent();
        L("value = el.value;");
        Dedent();
        L("} else if (def.type === 'Bool') {");
        Indent();
        L("value = el.checked;");
        Dedent();
        L("} else if (def.type === 'Flags') {");
        Indent();
        L("value = [];");
        L("el.querySelectorAll('.flag-check:checked').forEach(cb => value.push(parseInt(cb.dataset.bit)));");
        Dedent();
        L("} else {");
        Indent();
        L("value = el.value;");
        Dedent();
        L("}");
        L("exportObj[def.name] = value;");
        Dedent();
        L("}");
        L();
        L("const json = JSON.stringify(exportObj, null, 2);");
        L("const blob = new Blob([json], { type: 'application/json' });");
        L("const url = URL.createObjectURL(blob);");
        L("const a = document.createElement('a');");
        L("a.href = url;");
        L($"a.download = '{SanitiseFileName(_schema.GameName)}_values.json';");
        L("a.click();");
        L("URL.revokeObjectURL(url);");
        L("showToast('📤 JSON 已导出！', 'success');");
        Dedent();
        L("}");
        L();

        L("/** Trigger hidden file input for JSON import. */");
        L("function importJson() {");
        Indent();
        L("document.getElementById('jsonInput').click();");
        Dedent();
        L("}");
        L();

        L("/** Parse imported JSON and populate fields. */");
        L("async function handleJsonImport(event) {");
        Indent();
        L("const file = event.target.files[0];");
        L("if (!file) return;");
        L();
        L("try {");
        Indent();
        L("const text = await file.text();");
        L("const obj = JSON.parse(text);");
        L();
        L("for (const def of FIELD_DEFS) {");
        Indent();
        L("if (!(def.name in obj)) continue;");
        L("const el = document.getElementById(def.id);");
        L("if (!el) continue;");
        L();
        L("const val = obj[def.name];");
        L("if (def.encrypted || def.type === 'String' || def.type === 'ByteArray') {");
        Indent();
        L("el.value = val != null ? String(val) : '';");
        Dedent();
        L("} else if (def.type === 'Bool') {");
        Indent();
        L("el.checked = !!val;");
        Dedent();
        L("} else if (def.type === 'Flags' && Array.isArray(val)) {");
        Indent();
        L("const checkboxes = el.querySelectorAll('.flag-check');");
        L("checkboxes.forEach(cb => { cb.checked = val.includes(parseInt(cb.dataset.bit)); });");
        Dedent();
        L("} else {");
        Indent();
        L("el.value = val != null ? String(val) : '';");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();
        L("setStatus(`📥 已从 JSON 导入: ${{file.name}}`);");
        L("showToast('📥 JSON 导入成功！', 'success');");
        Dedent();
        L("} catch (err) {");
        Indent();
        L("showToast('❌ 导入失败: ' + err.message, 'error');");
        Dedent();
        L("}");
        L();
        L("event.target.value = '';");
        Dedent();
        L("}");
        L();

        // ── utilities ──
        L("// ──── Utility functions ────");
        L("/** Convert a Uint8Array to an uppercase hex string with no separators. */");
        L("function bytesToHex(bytes) {");
        Indent();
        L("return Array.from(bytes).map(b => b.toString(16).padStart(2, '0')).join('').toUpperCase();");
        Dedent();
        L("}");
        L();

        L("/** Display a toast notification. */");
        L("function showToast(message, type = 'info') {");
        Indent();
        L("const toast = document.createElement('div');");
        L("toast.className = `toast ${{type}}`;");
        L("toast.textContent = message;");
        L("document.body.appendChild(toast);");
        L("setTimeout(() => {");
        Indent();
        L("toast.style.opacity = '0';");
        L("toast.style.transition = 'opacity 0.3s';");
        L("setTimeout(() => toast.remove(), 300);");
        Dedent();
        L("}, 3000);");
        Dedent();
        L("}");
        L();

        L("/** Update the status bar text and class. */");
        L("function setStatus(msg, cls = '') {");
        Indent();
        L("const bar = document.getElementById('statusBar');");
        L("bar.textContent = msg;");
        L("bar.className = 'status-bar ' + cls;");
        Dedent();
        L("}");
        L();

        L("/** Show the empty-state placeholder. */");
        L("function hideEmptyState() {");
        Indent();
        L("const es = document.getElementById('emptyState');");
        L("if (es) es.style.display = 'none';");
        Dedent();
        L("}");
        L();

        // ── initial page check ──
        L("// ──── Initialise ────");
        L("document.addEventListener('DOMContentLoaded', () => {");
        Indent();
        L("// Show empty state if no data loaded");
        L("const emptyState = document.getElementById('emptyState');");
        L("if (!saveData) emptyState.style.display = 'block';");
        L();
        L("// Allow paste of hex data for encrypted/bytearray fields");
        L("document.querySelectorAll('.field-input.mono').forEach(input => {");
        Indent();
        L("input.addEventListener('input', (e) => {");
        Indent();
        L("// Strip non-hex characters");
        L("e.target.value = e.target.value.replace(/[^0-9a-fA-F]/g, '').toUpperCase();");
        Dedent();
        L("});");
        Dedent();
        L("});");
        Dedent();
        L("});");
        L();

        Dedent();
        L("</script>");
    }

    private void EmitBodyEnd()
    {
        Dedent(); // end body indent
        L("</body>");
        L("</html>");
    }

    // ──────────────────────── utility helpers ──────────────────────────

    private static string SanitiseId(string name)
    {
        var sb = new StringBuilder();
        foreach (char c in name)
        {
            if (char.IsLetterOrDigit(c) || c == '_' || c == '-') sb.Append(c);
            else sb.Append('_');
        }
        string result = sb.ToString();
        if (result.Length > 0 && char.IsDigit(result[0]))
            result = "_" + result;
        return string.IsNullOrWhiteSpace(result) ? "field" : result;
    }

    private static string SanitiseFileName(string name)
    {
        char[] invalid = Path.GetInvalidFileNameChars();
        var sanitised = new string(name.Where(c => !invalid.Contains(c)).ToArray());
        return string.IsNullOrWhiteSpace(sanitised) ? "game" : sanitised;
    }

    private static string EscapeHtml(string? s)
    {
        if (s is null) return "";
        return s.Replace("&", "&amp;")
                .Replace("<", "&lt;")
                .Replace(">", "&gt;")
                .Replace("\"", "&quot;")
                .Replace("'", "&#39;");
    }

    private static string EscapeJs(string? s)
    {
        if (s is null) return "";
        return s.Replace("\\", "\\\\")
                .Replace("'", "\\'")
                .Replace("\"", "\\\"")
                .Replace("\n", "\\n")
                .Replace("\r", "\\r");
    }
}
