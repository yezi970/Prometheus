"""
Prometheus API 服务 — FastAPI REST接口
===========================================
提供: 存档扫描、分析、编辑、Schema管理、实时进度推送
"""
import os
import time
import uuid
from typing import Dict, Any, Optional
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

from core.config import get_config
from core.knowledge_base import KnowledgeBase
from agents.orchestrator import Orchestrator
from agents.save_hunter import SaveHunter


# === Pydantic Models ===

class ScanRequest(BaseModel):
    path: str = Field(..., description="目录或文件路径")
    recursive: bool = Field(True, description="是否递归扫描")
    game_name: Optional[str] = Field(None, description="游戏名称提示")


class AnalyzeRequest(BaseModel):
    save_path: str = Field(..., description="存档文件路径")
    game_name: Optional[str] = Field(None, description="游戏名称")
    engine_hint: Optional[str] = Field(None, description="引擎提示")


class EditRequest(BaseModel):
    save_path: str = Field(..., description="存档文件路径")
    changes: Dict[str, Any] = Field(..., description="修改内容 {offset: new_value}")
    schema_id: Optional[str] = Field(None, description="Schema ID")


class ScanResult(BaseModel):
    files_found: int
    engines_detected: Dict[str, int]
    files: list


class AnalyzeResult(BaseModel):
    pipeline_id: str
    success: bool
    duration: float
    schema: Optional[Dict] = None
    fields_count: int = 0
    errors: list = []


# === Create App ===

config = get_config()
kb = KnowledgeBase()

app = FastAPI(
    title="Prometheus API",
    description="AI-Powered Cross-Game Save Reverse Engineering & Smart Editor Factory",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dashboard静态文件
dashboard_path = Path(__file__).parent.parent / "dashboard"
if dashboard_path.exists():
    app.mount("/dashboard", StaticFiles(directory=str(dashboard_path)), name="dashboard")


# === Routes ===

@app.get("/")
async def root():
    """API 根路径"""
    return {
        "name": "Prometheus API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "dashboard": "/dashboard/index.html",
    }


@app.get("/health")
async def health():
    """健康检查"""
    stats = kb.get_stats()
    return {
        "status": "healthy",
        "knowledge_base": stats,
        "timestamp": time.time(),
    }


@app.post("/scan", response_model=ScanResult)
async def scan_saves(request: ScanRequest):
    """扫描存档文件"""
    hunter = SaveHunter()

    if os.path.isfile(request.path):
        result = hunter.quick_analyze(request.path)
        return {
            "files_found": 1,
            "engines_detected": {},
            "files": [result],
        }

    if not os.path.isdir(request.path):
        raise HTTPException(status_code=400, detail="路径不存在")

    result = hunter.execute(
        save_path=request.path,
        game_name=request.game_name,
    )

    saves = hunter.scanner.scan_directory(request.path, request.recursive)

    return {
        "files_found": len(saves),
        "engines_detected": hunter.scanner.get_engine_summary(saves),
        "files": [hunter._serialize_save_file(s) for s in saves],
    }


@app.post("/analyze", response_model=AnalyzeResult)
async def analyze_save(request: AnalyzeRequest):
    """分析存档文件（完整流水线）"""
    if not os.path.isfile(request.save_path):
        raise HTTPException(status_code=400, detail="存档文件不存在")

    orchestrator = Orchestrator()
    result = orchestrator.run(
        save_path=request.save_path,
        game_name=request.game_name,
    )

    return {
        "pipeline_id": result.pipeline_id,
        "success": result.success,
        "duration": result.total_duration,
        "schema": result.task_results.get("structure_modeler", {}).get("schema"),
        "fields_count": result.task_results.get("byte_deconstructor", {}).get("total_fields", 0),
        "errors": result.errors,
    }


@app.get("/schemas")
async def list_schemas(
    game: Optional[str] = Query(None, description="按游戏名搜索"),
    limit: int = Query(20, ge=1, le=100),
):
    """获取Schema列表"""
    if game:
        schemas = kb.get_schemas_by_game(game)
    else:
        schemas = kb.search_schemas("", limit)

    return {
        "total": len(schemas),
        "schemas": [
            {
                "schema_id": s.schema_id,
                "game_name": s.game_name,
                "engine_id": s.engine_id,
                "save_type": s.save_type,
                "field_count": len(s.fields),
                "verified": s.verified,
                "usage_count": s.usage_count,
            }
            for s in schemas
        ],
    }


@app.get("/schemas/{schema_id}")
async def get_schema(schema_id: str):
    """获取Schema详情"""
    schema = kb.get_schema(schema_id)
    if not schema:
        raise HTTPException(status_code=404, detail="Schema不存在")
    return {
        "schema_id": schema.schema_id,
        "game_name": schema.game_name,
        "engine_id": schema.engine_id,
        "save_type": schema.save_type,
        "version": schema.version,
        "fields": schema.fields,
        "verified": schema.verified,
        "usage_count": schema.usage_count,
    }


@app.get("/logs")
async def list_logs(
    game: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
):
    """获取分析日志"""
    if game:
        logs = kb.get_logs_by_game(game, limit)
    else:
        logs = kb.get_recent_logs(limit)

    return {
        "total": len(logs),
        "logs": [
            {
                "log_id": l.log_id,
                "game_name": l.game_name,
                "action": l.action,
                "status": l.status,
                "duration": l.duration,
                "timestamp": l.timestamp,
            }
            for l in logs
        ],
    }


@app.get("/stats")
async def get_stats():
    """获取全局统计"""
    kb_stats = kb.get_stats()
    engine_records = kb.get_all_engine_records()

    return {
        "knowledge_base": kb_stats,
        "engines": [
            {"id": e.engine_id, "name": e.name, "games": e.games_analyzed, "success_rate": e.success_rate}
            for e in engine_records
        ],
        "timestamp": time.time(),
    }


# === Main ===

def serve(host: str = None, port: int = None, reload: bool = False):
    """启动API服务"""
    host = host or config.api_host
    port = port or config.api_port
    uvicorn.run(
        "prometheus.api.server:app",
        host=host,
        port=port,
        reload=reload,
        workers=config.api_workers if not reload else 1,
    )


if __name__ == "__main__":
    serve()
