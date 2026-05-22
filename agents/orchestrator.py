"""
Agent 8: Orchestrator (编曲家) — 顶层DAG编排协调器
===========================================================
职责:
  - 构建和管理6层DAG流水线
  - ContextBus全局上下文管理
  - 进度追踪和状态汇总
  - 错误处理与降级策略
  - 结果汇总与报告生成
"""
import time
import uuid
from typing import Dict, List, Any, Optional, Callable

from core.dag_engine import DAGEngine, TaskNode, PipelineResult, TaskStatus
from core.context_bus import ContextBus, Message, MessageType
from core.knowledge_base import KnowledgeBase, MigrationLog
from core.error_handler import ErrorHandler, TaskError, ErrorCategory
from core.config import get_config


class Orchestrator:
    """顶层编排器 - 管理整个分析流水线"""

    def __init__(self):
        self.config = get_config()
        self.dag = DAGEngine()
        self.bus = ContextBus()
        self.kb = KnowledgeBase()
        self.error_handler = ErrorHandler()
        self._pipeline_id: Optional[str] = None
        self._start_time: float = 0.0
        self._progress_callbacks: List[Callable] = []
        self._result: Optional[PipelineResult] = None

    def build_pipeline(
        self,
        save_path: str,
        game_name: Optional[str] = None,
        engine_hint: Optional[str] = None,
    ) -> "Orchestrator":
        """
        构建分析流水线

        Args:
            save_path: 存档文件路径
            game_name: 游戏名称（可选）
            engine_hint: 引擎提示（可选）
        """
        context = {
            "save_path": save_path,
            "game_name": game_name,
            "engine_hint": engine_hint,
        }

        # 第1层: 存档发现与引擎识别
        hunter = TaskNode(
            task_id="save_hunter",
            name="存档猎手",
            layer=0,
            handler=self._run_save_hunter,
            timeout=120,
        )

        # 第2层: 二进制解析 + 加密检测 (并行)
        byte_decon = TaskNode(
            task_id="byte_deconstructor",
            name="字节解构师",
            layer=1,
            handler=self._run_byte_deconstructor,
            dependencies=["save_hunter"],
            timeout=180,
        )

        cipher = TaskNode(
            task_id="cipher_breaker",
            name="加密破解者",
            layer=1,
            handler=self._run_cipher_breaker,
            dependencies=["save_hunter"],
            timeout=300,
        )

        # 第3层: 加密破解 (深度)
        cipher_deep = TaskNode(
            task_id="cipher_breaker_deep",
            name="加密深度破解",
            layer=2,
            handler=self._run_cipher_breaker_deep,
            dependencies=["cipher_breaker"],
            timeout=300,
        )

        # 第4层: AI语义推断
        semantic = TaskNode(
            task_id="semantic_inferrer",
            name="语义推断师",
            layer=3,
            handler=self._run_semantic_inferrer,
            dependencies=["byte_deconstructor", "cipher_breaker_deep"],
            timeout=300,
        )

        # 第5层: Schema建模 + 编辑器生成 (并行)
        modeler = TaskNode(
            task_id="structure_modeler",
            name="结构建模师",
            layer=4,
            handler=self._run_structure_modeler,
            dependencies=["semantic_inferrer"],
            timeout=180,
        )

        editor = TaskNode(
            task_id="editor_forge",
            name="编辑器生成者",
            layer=4,
            handler=self._run_editor_forge,
            dependencies=["semantic_inferrer"],
            timeout=180,
        )

        # 第6层: 完整性校验
        guard = TaskNode(
            task_id="integrity_guard",
            name="校验守护者",
            layer=5,
            handler=self._run_integrity_guard,
            dependencies=["structure_modeler", "editor_forge"],
            timeout=120,
        )

        self.dag.add_nodes([
            hunter, byte_decon, cipher, cipher_deep,
            semantic, modeler, editor, guard,
        ])

        # 启动消息总线
        self.bus.start()

        return self

    def run(self, save_path: str, game_name: str = None) -> PipelineResult:
        """执行完整分析流水线"""
        if not self.dag.nodes:
            self.build_pipeline(save_path, game_name)

        self._pipeline_id = str(uuid.uuid4())[:8]
        self._start_time = time.time()

        # 初始上下文
        context = {
            "save_path": save_path,
            "game_name": game_name or "unknown",
            "pipeline_id": self._pipeline_id,
            "bus": self.bus,
            "kb": self.kb,
        }

        # 执行DAG
        self._result = self.dag.execute(context)

        # 记录日志
        self._log_result()

        # 停止消息总线
        self.bus.stop()

        return self._result

    def on_progress(self, callback: Callable[[str, str, float], None]) -> "Orchestrator":
        """注册进度回调"""
        self._progress_callbacks.append(callback)
        return self

    def get_summary(self) -> str:
        """获取执行摘要"""
        if self._result:
            return self.dag.get_execution_summary()
        return "流水线尚未执行"

    def get_mermaid(self) -> str:
        """获取Mermaid流程图"""
        return self.dag.to_mermaid()

    # === Agent执行函数 ===

    def _run_save_hunter(self, context: Dict) -> Dict:
        """存档猎手"""
        from .save_hunter import SaveHunter
        hunter = SaveHunter()
        result = hunter.execute(
            save_path=context["save_path"],
            game_name=context.get("game_name"),
            engine_hint=context.get("engine_hint"),
        )
        # 发布消息
        context["bus"].publish(Message(
            msg_type=MessageType.ENGINE_DETECTED,
            sender="save_hunter",
            payload=result,
        ))
        return result

    def _run_byte_deconstructor(self, context: Dict) -> Dict:
        """字节解构师"""
        from .byte_deconstructor import ByteDeconstructor
        decon = ByteDeconstructor()
        result = decon.execute(
            save_path=context["save_path"],
            engine_info=context.get("save_hunter", {}),
        )
        context["bus"].publish(Message(
            msg_type=MessageType.FIELD_BOUNDARY,
            sender="byte_deconstructor",
            payload={"fields_count": len(result.get("fields", []))},
        ))
        return result

    def _run_cipher_breaker(self, context: Dict) -> Dict:
        """加密破解者"""
        from .cipher_breaker import CipherBreaker
        breaker = CipherBreaker()
        result = breaker.execute(
            save_path=context["save_path"],
        )
        context["bus"].publish(Message(
            msg_type=MessageType.ENCRYPTION_FOUND,
            sender="cipher_breaker",
            payload=result,
        ))
        return result

    def _run_cipher_breaker_deep(self, context: Dict) -> Dict:
        """加密深度破解"""
        from .cipher_breaker import CipherBreaker
        breaker = CipherBreaker()
        result = breaker.execute_deep(
            save_path=context["save_path"],
            initial_detection=context.get("cipher_breaker", {}),
        )
        return result

    def _run_semantic_inferrer(self, context: Dict) -> Dict:
        """语义推断师"""
        from .semantic_inferrer import SemanticInferrer
        inferrer = SemanticInferrer()
        result = inferrer.execute(
            fields=context.get("byte_deconstructor", {}).get("fields", []),
            decrypted=context.get("cipher_breaker_deep", {}).get("decrypted", False),
            game_name=context.get("game_name"),
        )
        context["bus"].publish(Message(
            msg_type=MessageType.SEMANTIC_MATCH,
            sender="semantic_inferrer",
            payload={"labeled_fields": len(result.get("labeled_fields", []))},
        ))
        return result

    def _run_structure_modeler(self, context: Dict) -> Dict:
        """结构建模师"""
        from .structure_modeler import StructureModeler
        modeler = StructureModeler()
        result = modeler.execute(
            labeled_fields=context.get("semantic_inferrer", {}).get("labeled_fields", []),
            game_name=context.get("game_name"),
        )
        context["bus"].publish(Message(
            msg_type=MessageType.SCHEMA_BUILT,
            sender="structure_modeler",
            payload=result,
        ))
        return result

    def _run_editor_forge(self, context: Dict) -> Dict:
        """编辑器生成者"""
        from .editor_forge import EditorForgeAgent
        forge = EditorForgeAgent()
        result = forge.execute(
            schema=context.get("structure_modeler", {}).get("schema", {}),
            game_name=context.get("game_name"),
        )
        return result

    def _run_integrity_guard(self, context: Dict) -> Dict:
        """校验守护者"""
        from .integrity_guard import IntegrityGuard
        guard = IntegrityGuard()
        result = guard.execute(
            schema=context.get("structure_modeler", {}).get("schema", {}),
            original_path=context["save_path"],
        )
        return result

    def _log_result(self):
        """记录执行日志"""
        if not self._result:
            return

        log = MigrationLog(
            log_id=self._pipeline_id or str(uuid.uuid4())[:8],
            game_name="unknown",
            action="full_pipeline",
            status="success" if self._result.success else "failed",
            duration=self._result.total_duration,
            details={
                "completed": self._result.completed_tasks,
                "failed": self._result.failed_tasks,
                "cancelled": self._result.cancelled_tasks,
            },
            error="; ".join(self._result.errors) if self._result.errors else None,
        )
        self.kb.log_migration(log)
