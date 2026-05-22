"""
Prometheus Agent 包
=====================
8个专业化AI Agent，通过6层DAG协作完成存档分析全流程

Agent角色:
  1. SaveHunter         — 存档猎手
  2. ByteDeconstructor  — 字节解构师
  3. CipherBreaker      — 加密破解者
  4. SemanticInferrer   — 语义推断师
  5. StructureModeler   — 结构建模师
  6. EditorForgeAgent   — 编辑器生成者
  7. IntegrityGuard     — 校验守护者
  8. Orchestrator       — 编曲家
"""

try:
    from .orchestrator import Orchestrator
    from .save_hunter import SaveHunter
    from .byte_deconstructor import ByteDeconstructor
    from .cipher_breaker import CipherBreaker
    from .semantic_inferrer import SemanticInferrer
    from .structure_modeler import StructureModeler
    from .editor_forge import EditorForgeAgent
    from .integrity_guard import IntegrityGuard
except ImportError:
    from agents.orchestrator import Orchestrator
    from agents.save_hunter import SaveHunter
    from agents.byte_deconstructor import ByteDeconstructor
    from agents.cipher_breaker import CipherBreaker
    from agents.semantic_inferrer import SemanticInferrer
    from agents.structure_modeler import StructureModeler
    from agents.editor_forge import EditorForgeAgent
    from agents.integrity_guard import IntegrityGuard

__all__ = [
    "Orchestrator",
    "SaveHunter",
    "ByteDeconstructor",
    "CipherBreaker",
    "SemanticInferrer",
    "StructureModeler",
    "EditorForgeAgent",
    "IntegrityGuard",
]
