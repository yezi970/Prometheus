"""
Agent 6: EditorForgeAgent (编辑器生成者) — 自动生成存档编辑器
==================================================================
职责: 根据Schema自动生成可视化编辑器、WinForms/HTML双格式
"""
import os
import subprocess
from typing import Dict, List, Any, Optional

from core.config import get_config


class EditorForgeAgent:
    """编辑器生成者Agent — 生成存档编辑器"""

    def __init__(self):
        self.config = get_config()

    def execute(
        self,
        schema: Dict[str, Any],
        game_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        生成存档编辑器

        Args:
            schema: StructureModeler构建的Schema
            game_name: 游戏名称

        Returns:
            Dict: 生成结果
        """
        result = {
            "generated": False,
            "editor_path": None,
            "editor_type": None,
            "schema_id": schema.get("schema_id"),
            "game_name": game_name or schema.get("game_name", "unknown"),
            "field_count": len(schema.get("fields", [])),
            "errors": [],
            "warnings": [],
        }

        # 确定输出目录
        output_dir = self.config.ensure_output_dir() / "editors"
        output_dir.mkdir(exist_ok=True)

        game_slug = (game_name or "unknown").lower().replace(" ", "_")
        editor_name = f"{game_slug}_editor"

        # 生成HTML编辑器（更通用）
        html_result = self._generate_html_editor(schema, output_dir, editor_name)
        if html_result["success"]:
            result["generated"] = True
            result["editor_type"] = "html"
            result["editor_path"] = html_result["path"]

        # 尝试生成C# WinForms编辑器
        cs_result = self._generate_winforms_editor(schema, output_dir, editor_name)
        if cs_result["success"]:
            if not result["generated"]:
                result["generated"] = True
                result["editor_type"] = "winforms"
                result["editor_path"] = cs_result["path"]
            else:
                result["editor_type"] = "dual"
                result["winforms_path"] = cs_result["path"]

        if not result["generated"]:
            result["errors"].append("无法生成编辑器")

        return result

    def _generate_html_editor(
        self,
        schema: Dict[str, Any],
        output_dir: Any,
        editor_name: str,
    ) -> Dict[str, Any]:
        """生成HTML编辑器"""
        fields = schema.get("fields", [])
        game_name = schema.get("game_name", "Unknown Game")

        # 生成表单行
        form_rows = []
        for field in fields:
            label = field.get("semantic_label") or field.get("display_name") or "未知"
            description = field.get("description", "")
            field_type = field.get("schema_type", "int32")
            offset = field.get("offset", 0)
            value = field.get("sample_value", 0)

            constraints = field.get("constraints", {})
            min_val = constraints.get("min", 0)
            max_val = constraints.get("max", 99999)
            step = constraints.get("step", 1)

            if field_type in ("string", "string_ascii", "string_utf8"):
                form_rows.append(f'''    <tr>
      <td class="label">{label}<br><small>{description}</small></td>
      <td><input type="text" id="field_{offset}" value="{value or ''}" class="text-input" data-offset="{offset}" data-type="string"></td>
      <td class="hex">offset: 0x{offset:04x}</td>
    </tr>''')
            elif field_type in ("float32", "float64"):
                form_rows.append(f'''    <tr>
      <td class="label">{label}<br><small>{description}</small></td>
      <td><input type="number" id="field_{offset}" value="{value}" step="{step}" class="num-input" data-offset="{offset}" data-type="{field_type}"></td>
      <td class="hex">offset: 0x{offset:04x}</td>
    </tr>''')
            elif field_type in ("bool", "uint8") and max_val <= 1:
                form_rows.append(f'''    <tr>
      <td class="label">{label}<br><small>{description}</small></td>
      <td><input type="checkbox" id="field_{offset}" {"checked" if value else ""} data-offset="{offset}" data-type="bool"></td>
      <td class="hex">offset: 0x{offset:04x}</td>
    </tr>''')
            else:
                form_rows.append(f'''    <tr>
      <td class="label">{label}<br><small>{description}</small></td>
      <td><input type="number" id="field_{offset}" value="{value}" min="{min_val}" max="{max_val}" step="{step}" class="num-input" data-offset="{offset}" data-type="{field_type}"></td>
      <td class="hex">offset: 0x{offset:04x}</td>
    </tr>''')

        html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{game_name} - 存档编辑器 | Prometheus</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ background:#1a1a2e; color:#eee; font-family:'Microsoft YaHei',sans-serif; padding:20px; }}
.container {{ max-width:800px; margin:0 auto; }}
.header {{ text-align:center; padding:20px; border-bottom:2px solid #e94560; margin-bottom:20px; }}
.header h1 {{ color:#e94560; font-size:24px; }}
.header p {{ color:#888; margin-top:5px; }}
table {{ width:100%; border-collapse:collapse; }}
td {{ padding:12px; border-bottom:1px solid #16213e; }}
.label {{ color:#ccc; font-weight:bold; width:35%; }}
.label small {{ color:#666; display:block; margin-top:3px; }}
.hex {{ color:#0f3460; font-family:monospace; font-size:12px; width:20%; }}
.num-input, .text-input {{ background:#16213e; color:#0ff; border:1px solid #0f3460; padding:8px; width:100%; border-radius:4px; font-size:14px; }}
.num-input:focus, .text-input:focus {{ border-color:#e94560; outline:none; }}
.actions {{ text-align:center; margin-top:20px; }}
.btn {{ background:#e94560; color:white; border:none; padding:12px 30px; margin:5px; border-radius:4px; cursor:pointer; font-size:14px; }}
.btn:hover {{ background:#c73652; }}
.btn.secondary {{ background:#0f3460; }}
.btn.secondary:hover {{ background:#16213e; }}
.status {{ margin-top:15px; padding:10px; border-radius:4px; text-align:center; }}
.status.success {{ background:#1a3a1a; color:#0f0; }}
.status.error {{ background:#3a1a1a; color:#f44; }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>🔑 {game_name} 存档编辑器</h1>
    <p>Schema: {schema.get('schema_id', 'N/A')} | 字段数: {len(fields)} | 类型: {schema.get('save_type', 'N/A')}</p>
  </div>
  <form id="editor">
    <table>
      <thead><tr><th>字段</th><th>值</th><th>详情</th></tr></thead>
      <tbody>
{chr(10).join(form_rows)}
      </tbody>
    </table>
  </form>
  <div class="actions">
    <button class="btn" onclick="exportJSON()">📥 导出JSON</button>
    <button class="btn secondary" onclick="importJSON()">📤 导入JSON</button>
  </div>
  <div id="status" class="status"></div>
</div>
<script>
function exportJSON() {{
  const fields = [];
  document.querySelectorAll('[data-offset]').forEach(el => {{
    fields.push({{
      offset: parseInt(el.dataset.offset),
      type: el.dataset.type,
      value: el.type === 'checkbox' ? (el.checked ? 1 : 0) : el.value
    }});
  }});
  const json = JSON.stringify({{ game: "{game_name}", schema_id: "{schema.get('schema_id', '')}", fields: fields }}, null, 2);
  const blob = new Blob([json], {{ type: 'application/json' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = '{editor_name}_data.json'; a.click();
  showStatus('数据已导出!', 'success');
}}

function importJSON() {{
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.json';
  input.onchange = e => {{
    const file = e.target.files[0];
    const reader = new FileReader();
    reader.onload = ev => {{
      const data = JSON.parse(ev.target.result);
      (data.fields || []).forEach(f => {{
        const el = document.getElementById('field_' + f.offset);
        if (el) {{
          el.type === 'checkbox' ? (el.checked = f.value == 1) : (el.value = f.value);
        }}
      }});
      showStatus('数据已导入!', 'success');
    }};
    reader.readAsText(file);
  }};
  input.click();
}}

function showStatus(msg, type) {{
  const s = document.getElementById('status');
  s.textContent = msg;
  s.className = 'status ' + type;
  setTimeout(() => s.textContent = '', 3000);
}}
</script>
</body>
</html>'''

        path = output_dir / f"{editor_name}.html"
        path.write_text(html, encoding="utf-8")

        return {"success": True, "path": str(path)}

    def _generate_winforms_editor(
        self,
        schema: Dict[str, Any],
        output_dir: Any,
        editor_name: str,
    ) -> Dict[str, Any]:
        """生成WinForms编辑器（调用C#生成器）"""
        csproj_dir = self.config.project_root / "editor_gen"

        if not (csproj_dir / "EditorForge.csproj").exists():
            return {"success": False, "error": "C# 编辑器生成器未构建"}

        # 保存schema为JSON
        schema_path = output_dir / f"{editor_name}_schema.json"
        schema_path.write_text(
            __import__("json").dumps(schema, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        # 调用C#生成器
        try:
            result = subprocess.run(
                [
                    "dotnet", "run", "--project", str(csproj_dir),
                    "--", "--schema", str(schema_path),
                    "--output", str(output_dir),
                    "--format", "winforms",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode == 0:
                cs_path = output_dir / f"{editor_name}.cs"
                return {"success": cs_path.exists(), "path": str(cs_path)}
        except Exception:
            pass

        return {"success": False, "error": "WinForms生成失败"}
