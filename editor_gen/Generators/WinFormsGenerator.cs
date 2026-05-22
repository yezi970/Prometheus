using System.Text;
using Prometheus.EditorForge.Models;

namespace Prometheus.EditorForge.Generators;

/// <summary>
/// Generates a complete, self-contained C# WinForms application that
/// can load, display, edit, and save game save files based on a SaveSchema.
///
/// The generated code is a single .cs file that compiles with:
///   dotnet build (with UseWindowsForms=true and System.Text.Json)
/// </summary>
public sealed class WinFormsGenerator
{
    private readonly SaveSchema _schema;
    private readonly List<FieldDefinition> _definitions;
    private readonly StringBuilder _sb = new();
    private int _indent;

    public WinFormsGenerator(SaveSchema schema, List<FieldDefinition> definitions)
    {
        _schema = schema ?? throw new ArgumentNullException(nameof(schema));
        _definitions = definitions ?? throw new ArgumentNullException(nameof(definitions));
    }

    /// <summary>Emit the full generated source code as a string.</summary>
    public string Generate()
    {
        _sb.Clear();
        _indent = 0;

        EmitHeader();
        EmitUsings();
        EmitNamespaceAndClass();
        EmitFields();
        EmitConstructor();
        EmitInitializeComponent();
        EmitLoadSave();
        EmitSave();
        EmitCreateControls();
        EmitMain();
        EmitClosing();

        return _sb.ToString();
    }

    // ──────────────────────────── emit helpers ────────────────────────────

    private void L(string? line = null)
    {
        if (line is null)
        {
            _sb.AppendLine();
            return;
        }
        _sb.AppendLine(new string(' ', _indent * 4) + line);
    }

    private void Indent() => _indent++;
    private void Dedent() { if (_indent > 0) _indent--; }

    // ──────────────────────────── sections ────────────────────────────────

    /// <summary>Warning header so users know this file is auto-generated.</summary>
    private void EmitHeader()
    {
        L("// ═══════════════════════════════════════════════════════════════════");
        L("//  自动生成的存档编辑器 — 由普罗米修斯 EditorForge 生成");
        L($"//  游戏: {_schema.GameName}  |  引擎: {_schema.EngineId}  |  版本: {_schema.Version}");
        L($"//  字段数: {_definitions.Count}");
        L("//  ⚠️ 请勿手动编辑此文件。修改将在下次生成时丢失。");
        L("// ═══════════════════════════════════════════════════════════════════");
        L();
    }

    /// <summary>Required using directives.</summary>
    private void EmitUsings()
    {
        L("using System;");
        L("using System.Collections.Generic;");
        L("using System.Drawing;");
        L("using System.IO;");
        L("using System.Linq;");
        L("using System.Text;");
        L("using System.Text.Json;");
        L("using System.Windows.Forms;");
        L();
    }

    /// <summary>Namespace + Form class declaration.</summary>
    private void EmitNamespaceAndClass()
    {
        L($"namespace Prometheus.Editor.{SanitiseIdent(_schema.GameName)};");
        L();
        L($"public sealed partial class {SanitiseIdent(_schema.GameName)}EditorForm : Form");
        L("{");
        Indent();
    }

    /// <summary>Private control fields — one per schema field plus action buttons.</summary>
    private void EmitFields()
    {
        L("// ──────────── UI 控件 ────────────");
        L("private readonly TableLayoutPanel _mainPanel;");
        L("private readonly Panel _toolbarPanel;");
        L("private readonly Button _btnLoad;");
        L("private readonly Button _btnSave;");
        L("private readonly Button _btnExport;");
        L("private readonly Button _btnImport;");
        L("private readonly Label _lblStatus;");
        L("private readonly OpenFileDialog _openDlg;");
        L("private readonly SaveFileDialog _saveDlg;");
        L("private string _currentFilePath = string.Empty;");
        L();

        L("// ──────────── 值控件（按 Schema 字段生成）───");
        foreach (var def in _definitions)
        {
            string ctrlName = $"_{CamelCase(def.Name)}Ctrl";
            string ctrlType = def.IsEncrypted
                ? "TextBox"  // encrypted fields get a textbox for manual hex editing
                : def.FieldType switch
                {
                    FieldType.Int32 or FieldType.Float32 => "NumericUpDown",
                    FieldType.String => "TextBox",
                    FieldType.Bool => "CheckBox",
                    FieldType.Enum => "ComboBox",
                    FieldType.Flags => "CheckedListBox",
                    FieldType.ByteArray => "TextBox", // hex string editor
                    _ => "TextBox",
                };

            L($"private readonly {ctrlType} {ctrlName};");
        }
        L();
    }

    /// <summary>Constructor — set up form properties, load themes, wire events.</summary>
    private void EmitConstructor()
    {
        L("/// <summary>Initialise the editor form with dark theme and all controls.</summary>");
        L($"public {SanitiseIdent(_schema.GameName)}EditorForm()");
        L("{");
        Indent();
        L($"Text = \"{EscapeString(_schema.GameName)} 存档编辑器 — 普罗米修斯\";");
        L("Size = new Size(720, 580);");
        L("MinimumSize = new Size(540, 400);");
        L("StartPosition = FormStartPosition.CenterScreen;");
        L("Icon = SystemIcons.Shield;");
        L();
        L("// --- 对话框 ---");
        L("_openDlg = new OpenFileDialog");
        L("{");
        Indent();
        L($"Filter = \"存档文件|{_schema.SaveFilePattern}|所有文件|*.*\";");
        L("Title = \"打开存档文件\";");
        Dedent();
        L("};");
        L("_saveDlg = new SaveFileDialog");
        L("{");
        Indent();
        L($"Filter = \"存档文件|{_schema.SaveFilePattern}|所有文件|*.*\";");
        L("Title = \"保存存档文件\";");
        Dedent();
        L("};");
        L();
        L("// --- 初始化控件 ---");
        L("InitializeComponent();");
        L("ApplyDarkTheme();");
        Dedent();
        L("}");
        L();
    }

    /// <summary>The big InitializeComponent method where all controls are wired up.</summary>
    private void EmitInitializeComponent()
    {
        L("/// <summary>Create and layout all UI controls programmatically.</summary>");
        L("private void InitializeComponent()");
        L("{");
        Indent();

        // ── toolbar panel ──
        L("// ──── 工具栏 ────");
        L("_toolbarPanel = new Panel");
        L("{");
        Indent();
        L("Dock = DockStyle.Top,");
        L("Height = 48,");
        L("Padding = new Padding(8, 8, 8, 4),");
        Dedent();
        L("};");
        L();

        L("_btnLoad = new Button { Text = \"📂 加载存档\", Width = 110, Height = 32, Left = 8, Top = 8 };");
        L("_btnLoad.Click += OnLoadClick;");
        L("_btnSave = new Button { Text = \"💾 保存存档\", Width = 110, Height = 32, Left = 126, Top = 8 };");
        L("_btnSave.Click += OnSaveClick;");
        L("_btnExport = new Button { Text = \"📤 导出JSON\", Width = 110, Height = 32, Left = 244, Top = 8 };");
        L("_btnExport.Click += OnExportClick;");
        L("_btnImport = new Button { Text = \"📥 导入JSON\", Width = 110, Height = 32, Left = 362, Top = 8 };");
        L("_btnImport.Click += OnImportClick;");
        L();
        L("_toolbarPanel.Controls.AddRange(new Control[] { _btnLoad, _btnSave, _btnExport, _btnImport });");
        L();

        // ── status label ──
        L("_lblStatus = new Label");
        L("{");
        Indent();
        L("Dock = DockStyle.Bottom,");
        L("Height = 28,");
        L("Text = \"就绪 —— 请加载存档文件\",");
        L("TextAlign = ContentAlignment.MiddleLeft,");
        L("Padding = new Padding(8, 0, 0, 0),");
        Dedent();
        L("};");
        L();

        // ── main table layout panel ──
        L("// ──── 主编辑区（表格布局）──");
        L("_mainPanel = new TableLayoutPanel");
        L("{");
        Indent();
        L("Dock = DockStyle.Fill,");
        L("AutoScroll = true,");
        L($"ColumnCount = 2,");
        L("Padding = new Padding(12, 8, 12, 8),");
        L("CellBorderStyle = TableLayoutPanelCellBorderStyle.None,");
        Dedent();
        L("};");
        L("_mainPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 180)); // label column");
        L("_mainPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));  // control column");
        L();

        // ── per-field control creation ──
        int row = 0;
        foreach (var def in _definitions)
        {
            CreateControlForField(def, row);
            row++;
        }

        // ── wire up main form ──
        L("Controls.Add(_mainPanel);");
        L("Controls.Add(_toolbarPanel);");
        L("Controls.Add(_lblStatus);");
        L();

        Dedent();
        L("}");
        L();
    }

    /// <summary>Generate control creation + layout code for a single schema field.</summary>
    private void CreateControlForField(FieldDefinition def, int row)
    {
        string ctrlName = $"_{CamelCase(def.Name)}Ctrl";
        string labelText = EscapeString(def.Name);
        if (!string.IsNullOrWhiteSpace(def.Description))
            labelText += $"\n({EscapeString(def.Description)})";

        // Row definition
        L($"// ── 字段: {def.Name} ({def.FieldType}) ──");
        L($"_mainPanel.RowStyles.Add(new RowStyle(SizeType.AutoSize));");

        // Label
        L($"var lbl{SanitiseIdent(def.Name)} = new Label");
        L("{");
        Indent();
        L($"Text = \"{labelText}\",");
        L("AutoSize = true,");
        L("TextAlign = ContentAlignment.MiddleRight,");
        L("Dock = DockStyle.Fill,");
        L("Margin = new Padding(4, 6, 8, 6),");
        Dedent();
        L("};");

        // Control based on field type (or encrypted)
        if (def.IsEncrypted)
        {
            L($"{ctrlName} = new TextBox");
            L("{");
            Indent();
            L($"Text = \"{EscapeString(def.DefaultValue ?? new string('0', def.Size * 2))}\",");
            L("Width = 320,");
            L($"MaxLength = {def.Size * 2},");
            L("PlaceholderText = \"十六进制加密数据...\",");
            L("Font = new Font(\"Consolas\", 10),");
            Dedent();
            L("};");
        }
        else
        {
            switch (def.FieldType)
            {
                case FieldType.Int32:
                case FieldType.Float32:
                    EmitNumericUpDown(ctrlName, def);
                    break;
                case FieldType.String:
                    EmitTextBox(ctrlName, def);
                    break;
                case FieldType.Bool:
                    EmitCheckBox(ctrlName, def);
                    break;
                case FieldType.Enum:
                    EmitComboBox(ctrlName, def);
                    break;
                case FieldType.Flags:
                    EmitCheckedListBox(ctrlName, def);
                    break;
                case FieldType.ByteArray:
                    EmitHexEditor(ctrlName, def);
                    break;
                default:
                    EmitTextBox(ctrlName, def);
                    break;
            }
        }

        // Add to table
        L($"_mainPanel.Controls.Add(lbl{SanitiseIdent(def.Name)}, 0, {row});");
        L($"_mainPanel.Controls.Add({ctrlName}, 1, {row});");
        L();
    }

    private void EmitNumericUpDown(string ctrlName, FieldDefinition def)
    {
        string min = def.MinValue ?? (def.FieldType == FieldType.Int32 ? "0" : "0");
        string max = def.MaxValue ?? (def.FieldType == FieldType.Int32 ? "999999" : "999999");
        string decimals = def.FieldType == FieldType.Float32 ? "2" : "0";

        L($"{ctrlName} = new NumericUpDown");
        L("{");
        Indent();
        L($"Minimum = {min}M,");
        L($"Maximum = {max}M,");
        L($"DecimalPlaces = {decimals},");
        L($"Value = {def.DefaultValueLiteral.TrimEnd('f')}M,");
        L("Width = 160,");
        L("TextAlign = HorizontalAlignment.Left,");
        Dedent();
        L("};");
    }

    private void EmitTextBox(string ctrlName, FieldDefinition def)
    {
        L($"{ctrlName} = new TextBox");
        L("{");
        Indent();
        L($"Text = \"{EscapeString(def.DefaultValue ?? "")}\",");
        L("Width = 260,");
        L($"MaxLength = {def.Size * 4},");
        Dedent();
        L("};");
    }

    private void EmitCheckBox(string ctrlName, FieldDefinition def)
    {
        string defaultChecked = def.DefaultValue?.ToLowerInvariant() == "true" ? "true" : "false";
        L($"{ctrlName} = new CheckBox");
        L("{");
        Indent();
        L($"Text = \"{EscapeString(def.Name)}\",");
        L($"Checked = {defaultChecked},");
        L("AutoSize = true,");
        L("Margin = new Padding(4, 6, 4, 6),");
        Dedent();
        L("};");
    }

    private void EmitComboBox(string ctrlName, FieldDefinition def)
    {
        L($"{ctrlName} = new ComboBox");
        L("{");
        Indent();
        L("DropDownStyle = ComboBoxStyle.DropDownList,");
        L("Width = 200,");
        Dedent();
        L("};");

        if (def.EnumValues is { Count: > 0 })
        {
            foreach (var kv in def.EnumValues)
            {
                L($"{ctrlName}.Items.Add(\"{EscapeString(kv.Value)} [{kv.Key}]\");");
            }
            L($"{ctrlName}.SelectedIndex = 0;");
        }
    }

    private void EmitCheckedListBox(string ctrlName, FieldDefinition def)
    {
        L($"{ctrlName} = new CheckedListBox");
        L("{");
        Indent();
        L("Width = 260,");
        L("Height = 120,");
        L("CheckOnClick = true,");
        Dedent();
        L("};");

        if (def.EnumValues is { Count: > 0 })
        {
            foreach (var kv in def.EnumValues)
            {
                L($"{ctrlName}.Items.Add(\"{EscapeString(kv.Value)} (位 {kv.Key})\", false);");
            }
        }
    }

    private void EmitHexEditor(string ctrlName, FieldDefinition def)
    {
        L($"{ctrlName} = new TextBox");
        L("{");
        Indent();
        L($"Text = \"{new string('0', def.Size * 2)}\",");
        L("Width = 320,");
        L($"MaxLength = {def.Size * 2},");
        L("PlaceholderText = \"十六进制数据 (例如: 00 FF A1)...\",");
        L("Font = new Font(\"Consolas\", 10),");
        Dedent();
        L("};");
    }

    // ──────────────────────── Load / Save logic ────────────────────────

    /// <summary>Emit the binary load method.</summary>
    private void EmitLoadSave()
    {
        L("/// <summary>点击「加载存档」按钮。</summary>");
        L("private void OnLoadClick(object? sender, EventArgs e)");
        L("{");
        Indent();
        L("if (_openDlg.ShowDialog() != DialogResult.OK) return;");
        L("_currentFilePath = _openDlg.FileName;");
        L();
        L("try");
        L("{");
        Indent();
        L("byte[] data = File.ReadAllBytes(_currentFilePath);");
        L($"if (data.Length < {_schema.TotalBytes})");
        L("{");
        Indent();
        L($"MessageBox.Show($\"文件太小（{{data.Length}} 字节），预期至少 {_schema.TotalBytes} 字节。\", \"警告\", MessageBoxButtons.OK, MessageBoxIcon.Warning);");
        Dedent();
        L("}");
        L();
        L("// 按偏移量读取每个字段");
        foreach (var def in _definitions)
        {
            string ctrlName = $"_{CamelCase(def.Name)}Ctrl";
            L($"LoadField_{SanitiseIdent(def.Name)}(data, {ctrlName});");
        }
        L();
        L($"_lblStatus.Text = $\"✅ 已加载: {{Path.GetFileName(_currentFilePath)}}  ({{data.Length}} 字节)\";");
        Dedent();
        L("}");
        L("catch (Exception ex)");
        L("{");
        Indent();
        L($"MessageBox.Show($\"❌ 加载失败：{{ex.Message}}\", \"错误\", MessageBoxButtons.OK, MessageBoxIcon.Error);");
        L($"_lblStatus.Text = \"❌ 加载失败\";");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();

        // Emit one LoadField_X helper per field
        foreach (var def in _definitions)
        {
            EmitLoadFieldHelper(def);
        }
    }

    private void EmitLoadFieldHelper(FieldDefinition def)
    {
        string ctrlName = $"_{CamelCase(def.Name)}Ctrl";

        L("/// <summary>从二进制数据中读取字段并更新控件。</summary>");
        L($"private void LoadField_{SanitiseIdent(def.Name)}(byte[] data, Control ctrl)");
        L("{");
        Indent();
        L($"if (data.Length <= {def.Offset} + {def.Size}) return;");

        if (def.IsEncrypted)
        {
            L($"// 加密字段 — 以十六进制字符串显示");
            L($"((TextBox)ctrl).Text = Convert.ToHexString(data.AsSpan({def.Offset}, {def.Size}));");
        }
        else
        {
            switch (def.FieldType)
            {
                case FieldType.Int32:
                    L($"int val_{def.Name} = BitConverter.ToInt32(data, {def.Offset});");
                    L($"((NumericUpDown)ctrl).Value = val_{def.Name};");
                    break;
                case FieldType.Float32:
                    L($"float val_{def.Name} = BitConverter.ToSingle(data, {def.Offset});");
                    L($"((NumericUpDown)ctrl).Value = (decimal)val_{def.Name};");
                    break;
                case FieldType.String:
                    L($"string val_{def.Name} = Encoding.UTF8.GetString(data, {def.Offset}, {def.Size}).TrimEnd('\\0');");
                    L($"((TextBox)ctrl).Text = val_{def.Name};");
                    break;
                case FieldType.Bool:
                    L($"bool val_{def.Name} = data[{def.Offset}] != 0;");
                    L($"((CheckBox)ctrl).Checked = val_{def.Name};");
                    break;
                case FieldType.Enum:
                    L($"int enumVal_{def.Name} = BitConverter.ToInt32(data, {def.Offset});");
                    L($"for (int i = 0; i < ((ComboBox)ctrl).Items.Count; i++)");
                    L("{");
                    Indent();
                    L($"string item = ((ComboBox)ctrl).Items[i]!.ToString()!;");
                    L("int itemVal = int.Parse(item[(item.LastIndexOf('[') + 1)..item.LastIndexOf(']')]);");
                    L("if (itemVal == enumVal_" + def.Name + ") { ((ComboBox)ctrl).SelectedIndex = i; break; }");
                    Dedent();
                    L("}");
                    break;
                case FieldType.Flags:
                    L($"int flagsVal_{def.Name} = BitConverter.ToInt32(data, {def.Offset});");
                    L("for (int i = 0; i < ((CheckedListBox)ctrl).Items.Count; i++)");
                    L("{");
                    Indent();
                    L($"string item = ((CheckedListBox)ctrl).Items[i]!.ToString()!;");
                    L("int bitVal = int.Parse(item[(item.LastIndexOf('(') + 1)..item.LastIndexOf(')')]);");
                    L($"((CheckedListBox)ctrl).SetItemChecked(i, (flagsVal_{def.Name} & (1 << bitVal)) != 0);");
                    Dedent();
                    L("}");
                    break;
                case FieldType.ByteArray:
                    L($"((TextBox)ctrl).Text = Convert.ToHexString(data.AsSpan({def.Offset}, {def.Size}));");
                    break;
            }
        }
        Dedent();
        L("}");
        L();
    }

    /// <summary>Emit the binary save method.</summary>
    private void EmitSave()
    {
        L("/// <summary>点击「保存存档」按钮。</summary>");
        L("private void OnSaveClick(object? sender, EventArgs e)");
        L("{");
        Indent();
        L("if (string.IsNullOrEmpty(_currentFilePath))");
        L("{");
        Indent();
        L("MessageBox.Show(\"请先加载一个存档文件。\", \"提示\", MessageBoxButtons.OK, MessageBoxIcon.Information);");
        L("return;");
        Dedent();
        L("}");
        L();
        L("if (_saveDlg.ShowDialog() != DialogResult.OK) return;");
        L();
        L("try");
        L("{");
        Indent();
        L("// 读取原始文件作为模板，然后修改指定偏移量");
        L("byte[] data;");
        L("if (File.Exists(_currentFilePath))");
        L("{");
        Indent();
        L("data = File.ReadAllBytes(_currentFilePath);");
        Dedent();
        L("}");
        L("else");
        L("{");
        Indent();
        L($"data = new byte[{_schema.TotalBytes}];");
        Dedent();
        L("}");
        L();
        L($"if (data.Length < {_schema.TotalBytes})");
        L($"    Array.Resize(ref data, {_schema.TotalBytes});");
        L();

        foreach (var def in _definitions)
        {
            string ctrlName = $"_{CamelCase(def.Name)}Ctrl";
            L($"WriteField_{SanitiseIdent(def.Name)}(data, {ctrlName});");
        }

        L();
        L($"File.WriteAllBytes(_saveDlg.FileName, data);");
        L($"_lblStatus.Text = $\"💾 已保存: {{Path.GetFileName(_saveDlg.FileName)}}\";");
        Dedent();
        L("}");
        L("catch (Exception ex)");
        L("{");
        Indent();
        L($"MessageBox.Show($\"❌ 保存失败：{{ex.Message}}\", \"错误\", MessageBoxButtons.OK, MessageBoxIcon.Error);");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();

        foreach (var def in _definitions)
        {
            EmitWriteFieldHelper(def);
        }
    }

    private void EmitWriteFieldHelper(FieldDefinition def)
    {
        string ctrlName = $"_{CamelCase(def.Name)}Ctrl";

        L($"private void WriteField_{SanitiseIdent(def.Name)}(byte[] data, Control ctrl)");
        L("{");
        Indent();

        if (def.IsEncrypted)
        {
            L("// 加密字段 — 将十六进制字符串写回字节");
            L($"string hex = ((TextBox)ctrl).Text.Replace(\" \", \"\");");
            L($"if (hex.Length == {def.Size * 2})");
            L("{");
            Indent();
            L("for (int i = 0; i < " + def.Size + "; i++)");
            L($"    data[{def.Offset} + i] = Convert.ToByte(hex.Substring(i * 2, 2), 16);");
            Dedent();
            L("}");
        }
        else
        {
            switch (def.FieldType)
            {
                case FieldType.Int32:
                    L($"int val_{def.Name} = (int)((NumericUpDown)ctrl).Value;");
                    L($"BitConverter.GetBytes(val_{def.Name}).CopyTo(data, {def.Offset});");
                    break;
                case FieldType.Float32:
                    L($"float val_{def.Name} = (float)((NumericUpDown)ctrl).Value;");
                    L($"BitConverter.GetBytes(val_{def.Name}).CopyTo(data, {def.Offset});");
                    break;
                case FieldType.String:
                    L($"string val_{def.Name} = ((TextBox)ctrl).Text ?? \"\";");
                    L($"byte[] strBytes_{def.Name} = Encoding.UTF8.GetBytes(val_{def.Name});");
                    L($"Array.Clear(data, {def.Offset}, {def.Size});");
                    L($"Array.Copy(strBytes_{def.Name}, 0, data, {def.Offset}, Math.Min(strBytes_{def.Name}.Length, {def.Size}));");
                    break;
                case FieldType.Bool:
                    L($"bool val_{def.Name} = ((CheckBox)ctrl).Checked;");
                    L($"data[{def.Offset}] = val_{def.Name} ? (byte)1 : (byte)0;");
                    break;
                case FieldType.Enum:
                    L($"string selectedItem_{def.Name} = ((ComboBox)ctrl).SelectedItem?.ToString() ?? \"[0]\";");
                    L($"int enumVal_{def.Name} = int.Parse(selectedItem_{def.Name}[(selectedItem_{def.Name}.LastIndexOf('[') + 1)..selectedItem_{def.Name}.LastIndexOf(']')]);");
                    L($"BitConverter.GetBytes(enumVal_{def.Name}).CopyTo(data, {def.Offset});");
                    break;
                case FieldType.Flags:
                    L($"int flagsVal_{def.Name} = 0;");
                    L("for (int i = 0; i < ((CheckedListBox)ctrl).Items.Count; i++)");
                    L("{");
                    Indent();
                    L("if (((CheckedListBox)ctrl).GetItemChecked(i))");
                    L("{");
                    Indent();
                    L($"string item = ((CheckedListBox)ctrl).Items[i]!.ToString()!;");
                    L("int bitVal = int.Parse(item[(item.LastIndexOf('(') + 1)..item.LastIndexOf(')')]);");
                    L($"flagsVal_{def.Name} |= (1 << bitVal);");
                    Dedent();
                    L("}");
                    Dedent();
                    L("}");
                    L($"BitConverter.GetBytes(flagsVal_{def.Name}).CopyTo(data, {def.Offset});");
                    break;
                case FieldType.ByteArray:
                    L($"string hex_{def.Name} = ((TextBox)ctrl).Text.Replace(\" \", \"\");");
                    L($"for (int i = 0; i < Math.Min(hex_{def.Name}.Length / 2, {def.Size}); i++)");
                    L($"    data[{def.Offset} + i] = Convert.ToByte(hex_{def.Name}.Substring(i * 2, 2), 16);");
                    break;
            }
        }
        Dedent();
        L("}");
        L();
    }

    // ──────────────────────── Dark theme ────────────────────────────────

    private void EmitCreateControls()
    {
        L("/// <summary>Apply a consistent dark theme to all controls.</summary>");
        L("private void ApplyDarkTheme()");
        L("{");
        Indent();
        L("Color bg = Color.FromArgb(30, 30, 30);");
        L("Color fg = Color.FromArgb(220, 220, 220);");
        L("Color panelBg = Color.FromArgb(45, 45, 45);");
        L("Color accent = Color.FromArgb(0, 122, 204);");
        L();
        L("BackColor = bg;");
        L("ForeColor = fg;");
        L();
        L("_toolbarPanel.BackColor = panelBg;");
        L("_mainPanel.BackColor = bg;");
        L("_lblStatus.BackColor = panelBg;");
        L("_lblStatus.ForeColor = fg;");
        L();
        L("ThemeButton(_btnLoad, accent);");
        L("ThemeButton(_btnSave, accent);");
        L("ThemeButton(_btnExport, accent);");
        L("ThemeButton(_btnImport, accent);");
        L();
        L("// Theme all child controls recursively");
        L("ThemeAllControls(this, bg, fg);");
        Dedent();
        L("}");
        L();

        L("private static void ThemeButton(Button btn, Color accent)");
        L("{");
        Indent();
        L("btn.BackColor = accent;");
        L("btn.ForeColor = Color.White;");
        L("btn.FlatStyle = FlatStyle.Flat;");
        L("btn.FlatAppearance.BorderSize = 0;");
        L("btn.Font = new Font(btn.Font.FontFamily, 9, FontStyle.Regular);");
        Dedent();
        L("}");
        L();

        L("private static void ThemeAllControls(Control parent, Color bg, Color fg)");
        L("{");
        Indent();
        L("foreach (Control c in parent.Controls)");
        L("{");
        Indent();
        L("if (c is Button) continue; // buttons handled separately");
        L("c.BackColor = bg;");
        L("c.ForeColor = fg;");
        L();
        L("if (c is TextBox tb)");
        L("{");
        Indent();
        L("tb.BackColor = Color.FromArgb(60, 60, 60);");
        L("tb.BorderStyle = BorderStyle.FixedSingle;");
        Dedent();
        L("}");
        L();
        L("if (c is NumericUpDown nud)");
        L("{");
        Indent();
        L("nud.BackColor = Color.FromArgb(60, 60, 60);");
        L("nud.ForeColor = fg;");
        L("nud.BorderStyle = BorderStyle.FixedSingle;");
        Dedent();
        L("}");
        L();
        L("if (c is ComboBox cb)");
        L("{");
        Indent();
        L("cb.BackColor = Color.FromArgb(60, 60, 60);");
        L("cb.ForeColor = fg;");
        Dedent();
        L("}");
        L();
        L("if (c is CheckedListBox clb)");
        L("{");
        Indent();
        L("clb.BackColor = Color.FromArgb(60, 60, 60);");
        L("clb.ForeColor = fg;");
        Dedent();
        L("}");
        L();
        L("if (c.HasChildren) ThemeAllControls(c, bg, fg);");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();
    }

    // ──────────────────────── Export / Import JSON ───────────────────────

    private void EmitMain()
    {
        // Export JSON
        L("/// <summary>导出当前编辑的值到 JSON 文件。</summary>");
        L("private void OnExportClick(object? sender, EventArgs e)");
        L("{");
        Indent();
        L("using var dlg = new SaveFileDialog");
        L("{");
        Indent();
        L("Filter = \"JSON 文件|*.json\";");
        L("Title = \"导出字段值为 JSON\";");
        L($"FileName = \"{SanitiseIdent(_schema.GameName)}_values.json\";");
        Dedent();
        L("};");
        L();
        L("if (dlg.ShowDialog() != DialogResult.OK) return;");
        L();
        L("var export = new Dictionary<string, object?>();");

        foreach (var def in _definitions)
        {
            string ctrlName = $"_{CamelCase(def.Name)}Ctrl";
            if (def.IsEncrypted)
            {
                L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.Text;");
            }
            else
            {
                switch (def.FieldType)
                {
                    case FieldType.Int32:
                    case FieldType.Float32:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.Value;");
                        break;
                    case FieldType.String:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.Text;");
                        break;
                    case FieldType.Bool:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.Checked;");
                        break;
                    case FieldType.Enum:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.SelectedItem?.ToString();");
                        break;
                    case FieldType.Flags:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.CheckedIndices.Cast<int>().ToList();");
                        break;
                    case FieldType.ByteArray:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.Text;");
                        break;
                    default:
                        L($"export[\"{EscapeString(def.Name)}\"] = {ctrlName}.Text;");
                        break;
                }
            }
        }

        L();
        L("var options = new JsonSerializerOptions { WriteIndented = true };");
        L("string json = JsonSerializer.Serialize(export, options);");
        L("File.WriteAllText(dlg.FileName, json, Encoding.UTF8);");
        L($"_lblStatus.Text = $\"📤 已导出 JSON 到: {{Path.GetFileName(dlg.FileName)}}\";");
        Dedent();
        L("}");
        L();

        // Import JSON
        L("/// <summary>从 JSON 文件导入字段值。</summary>");
        L("private void OnImportClick(object? sender, EventArgs e)");
        L("{");
        Indent();
        L("using var dlg = new OpenFileDialog");
        L("{");
        Indent();
        L("Filter = \"JSON 文件|*.json\";");
        L("Title = \"从 JSON 导入字段值\";");
        Dedent();
        L("};");
        L();
        L("if (dlg.ShowDialog() != DialogResult.OK) return;");
        L();
        L("try");
        L("{");
        Indent();
        L("string json = File.ReadAllText(dlg.FileName, Encoding.UTF8);");
        L("var dict = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json);");
        L("if (dict is null) return;");
        L();

        foreach (var def in _definitions)
        {
            string ctrlName = $"_{CamelCase(def.Name)}Ctrl";
            L($"if (dict.TryGetValue(\"{EscapeString(def.Name)}\", out var jv_{SanitiseIdent(def.Name)}))");
            L("{");
            Indent();

            if (def.IsEncrypted)
            {
                L($"{ctrlName}.Text = jv_{SanitiseIdent(def.Name)}.GetString() ?? \"\";");
            }
            else
            {
                switch (def.FieldType)
                {
                    case FieldType.Int32:
                        L($"{ctrlName}.Value = jv_{SanitiseIdent(def.Name)}.GetInt32();");
                        break;
                    case FieldType.Float32:
                        L($"{ctrlName}.Value = (decimal)jv_{SanitiseIdent(def.Name)}.GetSingle();");
                        break;
                    case FieldType.String:
                        L($"{ctrlName}.Text = jv_{SanitiseIdent(def.Name)}.GetString() ?? \"\";");
                        break;
                    case FieldType.Bool:
                        L($"{ctrlName}.Checked = jv_{SanitiseIdent(def.Name)}.GetBoolean();");
                        break;
                    case FieldType.Enum:
                        L($"// Enum import: find matching item");
                        L($"string enumStr_{SanitiseIdent(def.Name)} = jv_{SanitiseIdent(def.Name)}.GetString() ?? \"\";");
                        L($"for (int i = 0; i < {ctrlName}.Items.Count; i++)");
                        L("{");
                        Indent();
                        L($"if ({ctrlName}.Items[i]!.ToString()!.Contains(enumStr_{SanitiseIdent(def.Name)})) {{ {ctrlName}.SelectedIndex = i; break; }}");
                        Dedent();
                        L("}");
                        break;
                    case FieldType.Flags:
                    case FieldType.ByteArray:
                        L($"{ctrlName}.Text = jv_{SanitiseIdent(def.Name)}.GetString() ?? \"\";");
                        break;
                    default:
                        L($"{ctrlName}.Text = jv_{SanitiseIdent(def.Name)}.GetString() ?? \"\";");
                        break;
                }
            }

            Dedent();
            L("}");
        }

        L($"_lblStatus.Text = $\"📥 已从 JSON 导入: {{Path.GetFileName(dlg.FileName)}}\";");
        Dedent();
        L("}");
        L("catch (Exception ex)");
        L("{");
        Indent();
        L($"MessageBox.Show($\"❌ 导入失败：{{ex.Message}}\", \"错误\", MessageBoxButtons.OK, MessageBoxIcon.Error);");
        Dedent();
        L("}");
        Dedent();
        L("}");
        L();
    }

    private void EmitClosing()
    {
        Dedent(); // close class
        L("}");
    }

    // ──────────────────────── utility helpers ──────────────────────────

    private static string SanitiseIdent(string name)
    {
        if (string.IsNullOrWhiteSpace(name)) return "Unknown";
        var sb = new StringBuilder();
        foreach (char c in name)
        {
            if (char.IsLetterOrDigit(c) || c == '_') sb.Append(c);
            else sb.Append('_');
        }
        string result = sb.ToString();
        if (result.Length > 0 && char.IsDigit(result[0]))
            result = "_" + result;
        return string.IsNullOrWhiteSpace(result) ? "Unknown" : result;
    }

    private static string CamelCase(string name)
    {
        string ident = SanitiseIdent(name);
        if (ident.Length > 0)
            return char.ToLowerInvariant(ident[0]) + ident[1..];
        return "field";
    }

    private static string EscapeString(string? s)
    {
        if (s is null) return "";
        return s.Replace("\\", "\\\\")
                .Replace("\"", "\\\"")
                .Replace("\n", "\\n")
                .Replace("\r", "\\r")
                .Replace("\t", "\\t");
    }
}
