"""
Prometheus 全局配置管理
=========================
加载配置文件，提供全局配置访问
"""
import json
import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class Config:
    """Prometheus全局配置"""

    # 项目根目录
    project_root: Path = field(default_factory=lambda: Path(__file__).parent.parent)

    # 配置文件路径
    engines_config_path: str = "config/engines.json"
    encryption_db_path: str = "config/encryption_db.json"
    game_registry_path: str = "config/game_registry.yaml"

    # 输出目录
    output_dir: str = "output"
    temp_dir: str = "/tmp/prometheus"

    # DAG引擎配置
    dag_max_workers: int = 4
    dag_task_timeout: int = 300  # 秒
    dag_retry_count: int = 3

    # Agent配置
    agent_llm_provider: str = "deepseek"
    agent_llm_model: str = "deepseek-v4-pro"
    agent_max_tokens_per_call: int = 16000
    agent_temperature: float = 0.1

    # 二进制解析配置
    binary_max_file_size: int = 100 * 1024 * 1024  # 100MB
    binary_chunk_size: int = 4096
    binary_entropy_threshold: float = 7.5

    # 加密检测配置
    crypto_xor_max_key_length: int = 256
    crypto_aes_min_block_match: int = 3
    crypto_zlib_max_header_scan: int = 1024

    # Web服务配置
    api_host: str = "0.0.0.0"
    api_port: int = 8899
    api_workers: int = 2

    # 知识库配置
    kb_db_path: str = "output/knowledge.db"
    kb_cache_size: int = 100

    # 加载的配置数据
    engines: Dict[str, Any] = field(default_factory=dict)
    encryption_db: Dict[str, Any] = field(default_factory=dict)
    game_registry: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """加载配置文件"""
        self._load_configs()

    def _load_configs(self):
        """加载所有配置文件"""
        # 加载引擎指纹库
        engines_path = self.project_root / self.engines_config_path
        if engines_path.exists():
            with open(engines_path, "r", encoding="utf-8") as f:
                self.engines = json.load(f)

        # 加载加密数据库
        crypto_path = self.project_root / self.encryption_db_path
        if crypto_path.exists():
            with open(crypto_path, "r", encoding="utf-8") as f:
                self.encryption_db = json.load(f)

        # 加载游戏注册表
        registry_path = self.project_root / self.game_registry_path
        if registry_path.exists():
            with open(registry_path, "r", encoding="utf-8") as f:
                self.game_registry = yaml.safe_load(f)

    def get_engine_info(self, engine_id: str) -> Optional[Dict[str, Any]]:
        """获取引擎信息"""
        engines = self.engines.get("engines", {})
        return engines.get(engine_id)

    def get_game_info(self, game_name: str) -> Optional[Dict[str, Any]]:
        """获取游戏存档信息"""
        games = self.game_registry.get("games", [])
        for game in games:
            if game["name"].lower() == game_name.lower():
                return game
        return None

    def get_encryption_pattern(self, pattern_id: str) -> Optional[Dict[str, Any]]:
        """获取加密模式信息"""
        patterns = self.encryption_db.get("encryption_patterns", {})
        return patterns.get(pattern_id)

    def get_all_engines(self) -> Dict[str, Any]:
        """获取所有引擎"""
        return self.engines.get("engines", {})

    def get_all_games(self) -> list:
        """获取所有游戏"""
        return self.game_registry.get("games", [])

    def ensure_output_dir(self) -> Path:
        """确保输出目录存在"""
        out = self.project_root / self.output_dir
        out.mkdir(parents=True, exist_ok=True)
        return out

    def ensure_temp_dir(self) -> Path:
        """确保临时目录存在"""
        tmp = Path(self.temp_dir)
        tmp.mkdir(parents=True, exist_ok=True)
        return tmp


# 全局配置单例
_config_instance: Optional[Config] = None


def get_config() -> Config:
    """获取全局配置实例"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance


def reload_config() -> Config:
    """重新加载配置"""
    global _config_instance
    _config_instance = Config()
    return _config_instance
