"""
Prometheus 核心引擎包
================================
AI驱动的跨游戏存档逆向分析引擎

子模块:
  - dag_engine:     DAG任务编排 (Kahn拓扑排序)
  - binary_parser:  高速二进制解析
  - encryption_detector: 加密检测与破解
  - save_scanner:   存档自动发现
  - context_bus:    Agent间通信总线
  - knowledge_base: 持久化知识库
  - error_handler:  错误恢复与重试
  - config:         全局配置管理
"""

from .dag_engine import DAGEngine, TaskNode, PipelineResult
from .binary_parser import BinaryParser, FieldHint, ParsedField
from .encryption_detector import EncryptionDetector, EncryptionResult
from .save_scanner import SaveScanner, SaveFile
from .context_bus import ContextBus, Message, MessageType
from .knowledge_base import KnowledgeBase, EngineRecord, SaveSchema
from .error_handler import ErrorHandler, RetryPolicy
from .config import Config, get_config

__all__ = [
    "DAGEngine", "TaskNode", "PipelineResult",
    "BinaryParser", "FieldHint", "ParsedField",
    "EncryptionDetector", "EncryptionResult",
    "SaveScanner", "SaveFile",
    "ContextBus", "Message", "MessageType",
    "KnowledgeBase", "EngineRecord", "SaveSchema",
    "ErrorHandler", "RetryPolicy",
    "Config", "get_config",
]

__version__ = "1.0.0"
