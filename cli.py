#!/usr/bin/env python3
"""
Prometheus CLI — AI驱动的跨游戏存档逆向分析工具
======================================================
用法:
  prometheus scan <path>             扫描存档文件
  prometheus analyze <path>          分析存档文件
  prometheus forge <path>            生成存档编辑器
  prometheus serve                   启动Web服务
  prometheus schemas                 查看Schema库
  prometheus stats                   查看统计信息
"""
import sys
import os
import json
import time
from pathlib import Path
from typing import Optional

# 确保项目根目录在路径中
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.panel import Panel
from rich.layout import Layout
from rich.syntax import Syntax
from rich import print as rprint

from core.config import get_config, Config
from core.knowledge_base import KnowledgeBase
from agents.orchestrator import Orchestrator
from agents.save_hunter import SaveHunter
from agents.editor_forge import EditorForgeAgent

console = Console()


def print_banner():
    """打印启动横幅"""
    banner = """
    ╔══════════════════════════════════════════════════════╗
    ║                                                      ║
    ║   🔥 Prometheus (普罗米修斯) v1.0.0                  ║
    ║   AI 驱动的跨游戏存档逆向分析与智能编辑器工厂        ║
    ║                                                      ║
    ║   "Steal the fire of knowledge from the gods."      ║
    ║                                                      ║
    ╚══════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold red")


@click.group()
@click.version_option(version="1.0.0", prog_name="Prometheus")
def main():
    """Prometheus — AI驱动的跨游戏存档逆向分析工具"""
    pass


@main.command()
@click.argument("path")
@click.option("--game", "-g", help="游戏名称")
@click.option("--recursive/--no-recursive", default=True, help="递归扫描子目录")
def scan(path: str, game: str, recursive: bool):
    """扫描目录或文件，发现存档"""
    print_banner()

    if os.path.isfile(path):
        with console.status("[bold green]分析文件中..."):
            hunter = SaveHunter()
            result = hunter.quick_analyze(path)

        table = Table(title=f"📁 {os.path.basename(path)}")
        table.add_column("属性", style="cyan")
        table.add_column("值", style="green")
        for key, value in result.items():
            if isinstance(value, dict):
                value = json.dumps(value, indent=2, ensure_ascii=False)
            elif isinstance(value, list):
                value = f"{len(value)} 项"
            table.add_row(key, str(value))
        console.print(table)
    else:
        if not os.path.isdir(path):
            console.print(f"[red]路径不存在: {path}[/red]")
            return

        with console.status("[bold green]扫描存档文件中..."):
            hunter = SaveHunter()
            result = hunter.execute(save_path=path, game_name=game)

        # 汇总表格
        files = result.get("files_found", [])
        console.print(f"\n[bold]发现 {len(files)} 个存档文件[/bold]")

        if result.get("detected_engine"):
            console.print(f"检测到引擎: [cyan]{result['detected_engine']}[/cyan] "
                         f"(置信度: {result['engine_confidence']:.0%})")

        if files:
            table = Table(title="存档文件列表")
            table.add_column("文件名", style="cyan")
            table.add_column("大小", style="green")
            table.add_column("引擎", style="yellow")
            table.add_column("类型", style="magenta")
            for f in files[:20]:
                size_str = f"{f['size']:,}" if isinstance(f['size'], int) else str(f['size'])
                table.add_row(
                    f.get("filename", "?"),
                    size_str,
                    f.get("engine", "?") or "?",
                    f.get("save_type", "?"),
                )
            console.print(table)


@main.command()
@click.argument("path")
@click.option("--game", "-g", help="游戏名称")
@click.option("--engine", "-e", help="引擎提示")
@click.option("--output", "-o", help="输出JSON结果到文件")
def analyze(path: str, game: str, engine: str, output: str):
    """完整分析存档文件（8 Agent流水线）"""
    print_banner()

    if not os.path.isfile(path):
        console.print(f"[red]文件不存在: {path}[/red]")
        return

    console.print(f"[bold]分析目标:[/bold] {path}")
    if game:
        console.print(f"[bold]游戏:[/bold] {game}")
    console.print()

    orchestrator = Orchestrator()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]执行分析流水线...", total=100)

        def update_progress(task_id: str, status: str, pct: float):
            progress.update(task, completed=pct * 100)

        orchestrator.on_progress(update_progress)
        result = orchestrator.run(save_path=path, game_name=game)

        progress.update(task, completed=100)

    # 打印结果
    console.print()
    if result.success:
        console.print(Panel.fit("[bold green]✅ 分析完成![/bold green]"))
    else:
        console.print(Panel.fit("[bold red]❌ 分析失败[/bold red]"))

    console.print(f"流水线ID: {result.pipeline_id}")
    console.print(f"耗时: {result.total_duration:.2f}s")
    console.print(f"完成/失败/取消: {result.completed_tasks}/{result.failed_tasks}/{result.cancelled_tasks}")

    # 打印DAG摘要
    console.print()
    console.print("[bold]DAG执行摘要:[/bold]")
    console.print(orchestrator.get_summary())

    # Schema信息
    schema = result.task_results.get("structure_modeler", {}).get("schema")
    if schema:
        console.print()
        console.print(f"[bold]Schema:[/bold] {schema.get('schema_id')}")
        console.print(f"  游戏: {schema.get('game_name')}")
        console.print(f"  类型: {schema.get('save_type')}")
        console.print(f"  字段数: {len(schema.get('fields', []))}")

        if schema.get("fields"):
            ftable = Table(title="已标注字段")
            ftable.add_column("偏移", style="cyan")
            ftable.add_column("标签", style="green")
            ftable.add_column("类型", style="yellow")
            ftable.add_column("值", style="magenta")
            ftable.add_column("置信度", style="blue")

            for f in schema["fields"]:
                if f.get("semantic_label"):
                    ftable.add_row(
                        f"0x{f['offset']:04x}",
                        f.get("display_name", f.get("semantic_label", "?")),
                        f.get("schema_type", "?"),
                        str(f.get("sample_value", "?"))[:30],
                        f"{f.get('semantic_confidence', 0):.0%}",
                    )
            console.print(ftable)

    # 保存结果
    if output:
        with open(output, "w", encoding="utf-8") as f:
            json.dump(result.task_results, f, indent=2, ensure_ascii=False, default=str)
        console.print(f"\n[green]结果已保存到: {output}[/green]")

    if result.errors:
        console.print()
        console.print("[bold red]错误:[/bold red]")
        for err in result.errors:
            console.print(f"  - {err}")


@main.command()
@click.argument("path")
@click.option("--game", "-g", help="游戏名称")
@click.option("--output", "-o", default="./output/editors", help="输出目录")
@click.option("--format", "-f", "fmt", type=click.Choice(["html", "winforms", "both"]), default="both", help="编辑器格式")
def forge(path: str, game: str, output: str, fmt: str):
    """生成存档编辑器"""
    print_banner()

    if not os.path.isfile(path):
        console.print(f"[red]文件不存在: {path}[/red]")
        return

    console.print(f"[bold]🔨 生成存档编辑器[/bold]")
    console.print(f"  存档: {path}")

    # 先分析
    with console.status("[bold green]分析存档中..."):
        orchestrator = Orchestrator()
        result = orchestrator.run(save_path=path, game_name=game)

    if not result.success:
        console.print("[red]分析失败，无法生成编辑器[/red]")
        return

    schema = result.task_results.get("structure_modeler", {}).get("schema")
    if not schema:
        console.print("[red]未能构建Schema[/red]")
        return

    # 生成编辑器
    with console.status("[bold green]生成编辑器中..."):
        forge_agent = EditorForgeAgent()
        forge_result = forge_agent.execute(schema, game)

    if forge_result["generated"]:
        console.print(f"\n[bold green]✅ 编辑器已生成![/bold green]")
        console.print(f"  类型: {forge_result.get('editor_type')}")
        console.print(f"  路径: {forge_result.get('editor_path')}")
        if forge_result.get("winforms_path"):
            console.print(f"  WinForms: {forge_result['winforms_path']}")
    else:
        console.print("[red]编辑器生成失败[/red]")


@main.command()
@click.option("--host", "-h", default=None, help="绑定地址")
@click.option("--port", "-p", default=None, type=int, help="绑定端口")
@click.option("--reload", is_flag=True, help="热重载模式")
def serve(host: str, port: int, reload: bool):
    """启动Web API服务"""
    print_banner()
    console.print("[bold green]🚀 启动 Prometheus API 服务...[/bold green]")
    console.print(f"  API文档: http://{host or '0.0.0.0'}:{port or 8899}/docs")
    console.print(f"  仪表盘: http://{host or '0.0.0.0'}:{port or 8899}/dashboard/index.html")

    from api.server import serve as api_serve
    api_serve(host=host, port=port, reload=reload)


@main.command()
@click.option("--game", "-g", help="按游戏名筛选")
@click.option("--limit", "-n", default=20, help="返回数量")
def schemas(game: str, limit: int):
    """查看Schema库"""
    kb = KnowledgeBase()

    if game:
        schemas_list = kb.get_schemas_by_game(game)
    else:
        schemas_list = kb.search_schemas("", limit)

    if not schemas_list:
        console.print("[yellow]未找到Schema[/yellow]")
        return

    table = Table(title="📚 Schema库")
    table.add_column("Schema ID", style="cyan")
    table.add_column("游戏", style="green")
    table.add_column("引擎", style="yellow")
    table.add_column("类型", style="magenta")
    table.add_column("字段数", style="blue")
    table.add_column("已验证", style="white")

    for s in schemas_list:
        table.add_row(
            s.schema_id[:12],
            s.game_name,
            s.engine_id,
            s.save_type,
            str(len(s.fields)),
            "✅" if s.verified else "❌",
        )

    console.print(table)


@main.command()
def stats():
    """查看统计信息"""
    kb = KnowledgeBase()
    kb_stats = kb.get_stats()

    print_banner()

    table = Table(title="📊 Prometheus 统计")
    table.add_column("指标", style="cyan")
    table.add_column("值", style="green")

    table.add_row("引擎记录", str(kb_stats["engine_records"]))
    table.add_row("Schema模板", str(kb_stats["save_schemas"]))
    table.add_row("分析日志", str(kb_stats["migration_logs"]))
    table.add_row("已分析游戏", str(kb_stats["games_analyzed"]))
    table.add_row("知识库路径", kb_stats["db_path"])

    console.print(table)

    # 最近日志
    logs = kb.get_recent_logs(10)
    if logs:
        console.print()
        log_table = Table(title="最近分析日志")
        log_table.add_column("时间", style="cyan")
        log_table.add_column("游戏", style="green")
        log_table.add_column("操作", style="yellow")
        log_table.add_column("状态", style="magenta")
        log_table.add_column("耗时", style="blue")

        for log in logs:
            import datetime
            dt = datetime.datetime.fromtimestamp(log.timestamp).strftime("%m-%d %H:%M")
            status_icon = "✅" if log.status == "success" else "❌"
            log_table.add_row(
                dt,
                log.game_name,
                log.action,
                f"{status_icon} {log.status}",
                f"{log.duration:.1f}s" if log.duration else "-",
            )

        console.print(log_table)


if __name__ == "__main__":
    main()
