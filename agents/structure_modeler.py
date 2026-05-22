"""
Agent 5: StructureModeler (结构建模师) — Schema构建与类型系统
==================================================================
职责: 将分析结果构建为正式的存档Schema、版本管理、模板化
"""
import json
import time
import uuid
from typing import Dict, List, Any, Optional

from core.knowledge_base import KnowledgeBase, SaveSchema
from core.config import get_config


class StructureModeler:
    """结构建模师Agent — 构建存档Schema"""

    # 类型映射: 语义标签 → Schema类型
    TYPE_MAPPING = {
        "health": "int32",
        "max_health": "int32",
        "mana": "int32",
        "experience": "int64",
        "level": "int32",
        "gold": "int64",
        "position_x": "float32",
        "position_y": "float32",
        "position_z": "float32",
        "timestamp": "uint64",
        "player_name": "string_ascii",
        "game_version": "uint32",
        "save_slot": "uint8",
        "difficulty": "uint8",
    }

    # 值域约束
    VALUE_CONSTRAINTS = {
        "health": {"min": 0, "max": 9999, "step": 1},
        "max_health": {"min": 1, "max": 99999, "step": 1},
        "mana": {"min": 0, "max": 9999, "step": 1},
        "experience": {"min": 0, "max": 999999999, "step": 1},
        "level": {"min": 1, "max": 999, "step": 1},
        "gold": {"min": 0, "max": 999999999, "step": 1},
        "position_x": {"min": -999999.0, "max": 999999.0, "step": 0.01},
        "position_y": {"min": -999999.0, "max": 999999.0, "step": 0.01},
        "position_z": {"min": -999999.0, "max": 999999.0, "step": 0.01},
        "difficulty": {"min": 0, "max": 4, "step": 1},
        "save_slot": {"min": 0, "max": 99, "step": 1},
    }

    def __init__(self):
        self.config = get_config()
        self.kb = KnowledgeBase()

    def execute(
        self,
        labeled_fields: List[Dict[str, Any]],
        game_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        构建存档Schema

        Args:
            labeled_fields: SemanticInferrer标注后的字段列表
            game_name: 游戏名称

        Returns:
            Dict: Schema构建结果
        """
        result = {
            "schema": {},
            "schema_id": str(uuid.uuid4())[:12],
            "field_count": len(labeled_fields),
            "labeled_count": 0,
            "unlabeled_count": 0,
            "known_game": False,
            "template_matched": False,
            "save_schema": None,
        }

        # 构建Schema字段
        schema_fields = []
        labeled_count = 0

        for field in labeled_fields:
            schema_field = self._build_schema_field(field)
            if schema_field.get("semantic_label"):
                labeled_count += 1
            schema_fields.append(schema_field)

        result["labeled_count"] = labeled_count
        result["unlabeled_count"] = len(schema_fields) - labeled_count

        # 推断存档类型
        save_type = self._infer_save_type(schema_fields)

        # 构建完整Schema
        schema = {
            "schema_id": result["schema_id"],
            "version": "1.0",
            "game_name": game_name or "unknown",
            "save_type": save_type,
            "field_count": len(schema_fields),
            "labeled_ratio": labeled_count / max(1, len(schema_fields)),
            "fields": schema_fields,
            "metadata": {
                "created_at": time.time(),
                "modeler_version": "1.0",
                "analysis_version": "1.0",
            },
        }

        result["schema"] = schema

        # 尝试匹配已知模板
        if game_name:
            known_schemas = self.kb.get_schemas_by_game(game_name)
            if known_schemas:
                result["known_game"] = True
                best_match = known_schemas[0]
                result["template_matched"] = True
                result["matched_schema_id"] = best_match.schema_id
                # 合并已知信息
                schema["game_name"] = best_match.game_name
                schema["save_type"] = best_match.save_type

        # 保存到知识库
        save_schema = SaveSchema(
            schema_id=result["schema_id"],
            game_name=schema["game_name"],
            engine_id=schema.get("engine_id", "unknown"),
            save_type=save_type,
            version="1.0",
            fields=schema_fields,
            verified=False,
        )
        self.kb.save_schema(save_schema)
        result["save_schema"] = save_schema

        return result

    def _build_schema_field(self, field: Dict[str, Any]) -> Dict[str, Any]:
        """构建单个Schema字段"""
        schema_field = {
            "offset": field.get("offset", 0),
            "size": field.get("size", 0),
            "original_type": field.get("type", "unknown"),
            "confidence": field.get("confidence", 0),
        }

        # 语义标注
        label = field.get("semantic_label")
        if label:
            schema_field["semantic_label"] = label
            schema_field["display_name"] = field.get("display_name", label)
            schema_field["semantic_confidence"] = field.get("semantic_confidence", 0)

            # 类型映射
            schema_field["schema_type"] = self.TYPE_MAPPING.get(
                label,
                self._infer_best_type(field),
            )

            # 值域约束
            if label in self.VALUE_CONSTRAINTS:
                schema_field["constraints"] = self.VALUE_CONSTRAINTS[label]
        else:
            schema_field["schema_type"] = self._infer_best_type(field)

        # 原始值
        schema_field["sample_value"] = field.get("sample_value")

        # 显示设置
        schema_field["editable"] = label is not None and label != "save_slot"
        schema_field["display_order"] = field.get("offset", 0)

        # 描述
        if label:
            schema_field["description"] = self._get_description(label)
        else:
            schema_field["description"] = f"未知字段 (offset=0x{field.get('offset', 0):04x})"

        return schema_field

    def _infer_best_type(self, field: Dict[str, Any]) -> str:
        """推断最佳Schema类型"""
        orig_type = field.get("type", "unknown")
        size = field.get("size", 0)

        # 根据原始类型映射
        type_map = {
            "int8": "int8",
            "uint8": "uint8",
            "int16": "int16",
            "uint16": "uint16",
            "int32": "int32",
            "uint32": "uint32",
            "int64": "int64",
            "uint64": "uint64",
            "float32": "float32",
            "float64": "float64",
            "string_ascii": "string",
            "string_utf8": "string",
            "bool": "bool",
            "guid": "guid",
            "bytes": "bytes",
        }

        return type_map.get(orig_type, f"unknown_{size}")

    def _infer_save_type(self, fields: List[Dict]) -> str:
        """推断存档类型"""
        labeled = sum(1 for f in fields if f.get("semantic_label"))

        if labeled > 5:
            # 检查是否是角色存档
            player_fields = {"health", "level", "position_x", "experience", "gold"}
            field_labels = {f.get("semantic_label") for f in fields}
            if len(field_labels & player_fields) >= 3:
                return "player_save"

        # 检查是否是配置存档
        config_fields = {"game_version", "difficulty", "save_slot"}
        field_labels = {f.get("semantic_label") for f in fields}
        if len(field_labels & config_fields) >= 2:
            return "config_save"

        return "game_save"

    def _get_description(self, label: str) -> str:
        """获取字段描述"""
        descriptions = {
            "health": "当前生命值",
            "max_health": "最大生命值",
            "mana": "当前法力值/能量",
            "experience": "经验值（修改此值可能影响等级计算）",
            "level": "角色等级（不建议直接修改，建议修改经验值）",
            "gold": "金币/货币数量",
            "position_x": "玩家X坐标（谨慎修改，可能导致卡死）",
            "position_y": "玩家Y坐标",
            "position_z": "玩家Z坐标",
            "timestamp": "存档时间戳",
            "player_name": "角色名称",
            "game_version": "游戏版本（请勿修改）",
            "save_slot": "存档槽位",
            "difficulty": "游戏难度 (0=简单, 1=普通, 2=困难, 3=极难, 4=地狱)",
        }
        return descriptions.get(label, f"{label}字段")
