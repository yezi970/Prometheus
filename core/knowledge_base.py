"""
Prometheus 知识库 — 持久化知识存储与查询
===============================================
存储: 引擎指纹、加密字典、Schema模板、迁移日志、用户偏好
"""
import json
import sqlite3
import time
import threading
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict

from .config import get_config


@dataclass
class EngineRecord:
    """引擎知识记录"""
    engine_id: str
    name: str
    save_signatures: List[str] = field(default_factory=list)
    encryption_methods: List[str] = field(default_factory=list)
    common_fields: List[str] = field(default_factory=list)
    games_analyzed: int = 0
    success_rate: float = 0.0
    last_updated: float = field(default_factory=time.time)
    notes: str = ""


@dataclass
class SaveSchema:
    """存档Schema模板"""
    schema_id: str
    game_name: str
    engine_id: str
    save_type: str
    version: str = "1.0"
    fields: List[Dict[str, Any]] = field(default_factory=list)
    encryption: Optional[Dict[str, Any]] = None
    checksum: Optional[Dict[str, Any]] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    usage_count: int = 0
    verified: bool = False
    source_save_path: str = ""


@dataclass
class MigrationLog:
    """迁移操作日志"""
    log_id: str
    game_name: str
    action: str  # analyze, decrypt, edit, save
    status: str  # success, failed, partial
    duration: float = 0.0
    token_cost: int = 0
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


class KnowledgeBase:
    """持久化知识库"""

    def __init__(self, db_path: str = None):
        cfg = get_config()
        self.db_path = db_path or str(cfg.project_root / cfg.kb_db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        """初始化数据库"""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")

            # 引擎记录表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS engine_records (
                    engine_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    save_signatures TEXT DEFAULT '[]',
                    encryption_methods TEXT DEFAULT '[]',
                    common_fields TEXT DEFAULT '[]',
                    games_analyzed INTEGER DEFAULT 0,
                    success_rate REAL DEFAULT 0.0,
                    last_updated REAL DEFAULT 0.0,
                    notes TEXT DEFAULT ''
                )
            """)

            # Schema模板表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS save_schemas (
                    schema_id TEXT PRIMARY KEY,
                    game_name TEXT NOT NULL,
                    engine_id TEXT NOT NULL,
                    save_type TEXT NOT NULL,
                    version TEXT DEFAULT '1.0',
                    fields TEXT DEFAULT '[]',
                    encryption TEXT DEFAULT '{}',
                    checksum TEXT DEFAULT '{}',
                    created_at REAL DEFAULT 0.0,
                    updated_at REAL DEFAULT 0.0,
                    usage_count INTEGER DEFAULT 0,
                    verified INTEGER DEFAULT 0,
                    source_save_path TEXT DEFAULT ''
                )
            """)

            # 索引
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_schemas_game
                ON save_schemas(game_name)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_schemas_engine
                ON save_schemas(engine_id)
            """)

            # 迁移日志表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS migration_logs (
                    log_id TEXT PRIMARY KEY,
                    game_name TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration REAL DEFAULT 0.0,
                    token_cost INTEGER DEFAULT 0,
                    details TEXT DEFAULT '{}',
                    error TEXT,
                    timestamp REAL NOT NULL
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_logs_game
                ON migration_logs(game_name)
            """)

            # 用户设置表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL DEFAULT 0.0
                )
            """)

            conn.commit()
            conn.close()

    # === 引擎记录 ===

    def save_engine_record(self, record: EngineRecord):
        """保存/更新引擎记录"""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                INSERT OR REPLACE INTO engine_records
                (engine_id, name, save_signatures, encryption_methods,
                 common_fields, games_analyzed, success_rate, last_updated, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.engine_id,
                record.name,
                json.dumps(record.save_signatures),
                json.dumps(record.encryption_methods),
                json.dumps(record.common_fields),
                record.games_analyzed,
                record.success_rate,
                time.time(),
                record.notes,
            ))
            conn.commit()
            conn.close()

    def get_engine_record(self, engine_id: str) -> Optional[EngineRecord]:
        """获取引擎记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT * FROM engine_records WHERE engine_id = ?",
            (engine_id,),
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            return EngineRecord(
                engine_id=row[0],
                name=row[1],
                save_signatures=json.loads(row[2]),
                encryption_methods=json.loads(row[3]),
                common_fields=json.loads(row[4]),
                games_analyzed=row[5],
                success_rate=row[6],
                last_updated=row[7],
                notes=row[8],
            )
        return None

    def get_all_engine_records(self) -> List[EngineRecord]:
        """获取所有引擎记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("SELECT * FROM engine_records ORDER BY games_analyzed DESC")
        records = []
        for row in cursor.fetchall():
            records.append(EngineRecord(
                engine_id=row[0], name=row[1],
                save_signatures=json.loads(row[2]),
                encryption_methods=json.loads(row[3]),
                common_fields=json.loads(row[4]),
                games_analyzed=row[5], success_rate=row[6],
                last_updated=row[7], notes=row[8],
            ))
        conn.close()
        return records

    # === Schema模板 ===

    def save_schema(self, schema: SaveSchema) -> str:
        """保存Schema模板"""
        schema.updated_at = time.time()
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                INSERT OR REPLACE INTO save_schemas
                (schema_id, game_name, engine_id, save_type, version,
                 fields, encryption, checksum, created_at, updated_at,
                 usage_count, verified, source_save_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                schema.schema_id,
                schema.game_name,
                schema.engine_id,
                schema.save_type,
                schema.version,
                json.dumps(schema.fields),
                json.dumps(schema.encryption or {}),
                json.dumps(schema.checksum or {}),
                schema.created_at,
                schema.updated_at,
                schema.usage_count,
                1 if schema.verified else 0,
                schema.source_save_path,
            ))
            conn.commit()
            conn.close()
        return schema.schema_id

    def get_schema(self, schema_id: str) -> Optional[SaveSchema]:
        """获取Schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT * FROM save_schemas WHERE schema_id = ?",
            (schema_id,),
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            return SaveSchema(
                schema_id=row[0], game_name=row[1], engine_id=row[2],
                save_type=row[3], version=row[4],
                fields=json.loads(row[5]),
                encryption=json.loads(row[6]),
                checksum=json.loads(row[7]),
                created_at=row[8], updated_at=row[9],
                usage_count=row[10], verified=bool(row[11]),
                source_save_path=row[12],
            )
        return None

    def get_schemas_by_game(self, game_name: str) -> List[SaveSchema]:
        """按游戏名查询Schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT * FROM save_schemas WHERE game_name LIKE ? ORDER BY usage_count DESC",
            (f"%{game_name}%",),
        )
        schemas = []
        for row in cursor.fetchall():
            schemas.append(SaveSchema(
                schema_id=row[0], game_name=row[1], engine_id=row[2],
                save_type=row[3], version=row[4],
                fields=json.loads(row[5]),
                encryption=json.loads(row[6]),
                checksum=json.loads(row[7]),
                created_at=row[8], updated_at=row[9],
                usage_count=row[10], verified=bool(row[11]),
                source_save_path=row[12],
            ))
        conn.close()
        return schemas

    def search_schemas(self, keyword: str, limit: int = 20) -> List[SaveSchema]:
        """搜索Schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            """SELECT * FROM save_schemas
               WHERE game_name LIKE ? OR engine_id LIKE ? OR save_type LIKE ?
               ORDER BY usage_count DESC LIMIT ?""",
            (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", limit),
        )
        schemas = []
        for row in cursor.fetchall():
            schemas.append(SaveSchema(
                schema_id=row[0], game_name=row[1], engine_id=row[2],
                save_type=row[3], version=row[4],
                fields=json.loads(row[5]),
                encryption=json.loads(row[6]),
                checksum=json.loads(row[7]),
                created_at=row[8], updated_at=row[9],
                usage_count=row[10], verified=bool(row[11]),
                source_save_path=row[12],
            ))
        conn.close()
        return schemas

    # === 迁移日志 ===

    def log_migration(self, log: MigrationLog):
        """记录迁移日志"""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                INSERT INTO migration_logs
                (log_id, game_name, action, status, duration,
                 token_cost, details, error, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                log.log_id, log.game_name, log.action, log.status,
                log.duration, log.token_cost,
                json.dumps(log.details), log.error, time.time(),
            ))
            conn.commit()
            conn.close()

    def get_recent_logs(self, limit: int = 50) -> List[MigrationLog]:
        """获取最近日志"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT * FROM migration_logs ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        )
        logs = []
        for row in cursor.fetchall():
            logs.append(MigrationLog(
                log_id=row[0], game_name=row[1], action=row[2],
                status=row[3], duration=row[4], token_cost=row[5],
                details=json.loads(row[6]), error=row[7], timestamp=row[8],
            ))
        conn.close()
        return logs

    def get_logs_by_game(self, game_name: str, limit: int = 50) -> List[MigrationLog]:
        """按游戏查询日志"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT * FROM migration_logs WHERE game_name = ? ORDER BY timestamp DESC LIMIT ?",
            (game_name, limit),
        )
        logs = []
        for row in cursor.fetchall():
            logs.append(MigrationLog(
                log_id=row[0], game_name=row[1], action=row[2],
                status=row[3], duration=row[4], token_cost=row[5],
                details=json.loads(row[6]), error=row[7], timestamp=row[8],
            ))
        conn.close()
        return logs

    # === 用户设置 ===

    def set_setting(self, key: str, value: str):
        """设置用户偏好"""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute(
                "INSERT OR REPLACE INTO user_settings VALUES (?, ?, ?)",
                (key, value, time.time()),
            )
            conn.commit()
            conn.close()

    def get_setting(self, key: str, default: str = "") -> str:
        """获取用户偏好"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT value FROM user_settings WHERE key = ?",
            (key,),
        )
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else default

    # === 统计 ===

    def get_stats(self) -> Dict[str, Any]:
        """获取知识库统计"""
        conn = sqlite3.connect(self.db_path)
        engine_count = conn.execute("SELECT COUNT(*) FROM engine_records").fetchone()[0]
        schema_count = conn.execute("SELECT COUNT(*) FROM save_schemas").fetchone()[0]
        log_count = conn.execute("SELECT COUNT(*) FROM migration_logs").fetchone()[0]
        games_analyzed = conn.execute(
            "SELECT COUNT(DISTINCT game_name) FROM save_schemas"
        ).fetchone()[0]
        conn.close()

        return {
            "engine_records": engine_count,
            "save_schemas": schema_count,
            "migration_logs": log_count,
            "games_analyzed": games_analyzed,
            "db_path": self.db_path,
        }
