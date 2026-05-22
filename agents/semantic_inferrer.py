"""
Agent 4: SemanticInferrer (语义推断师) — AI语义推断字段含义
=================================================================
职责: 使用AI推断二进制字段的语义含义（HP、金币、坐标等）
"""
import re
from typing import Dict, List, Any, Optional

from core.config import get_config


class SemanticInferrer:
    """语义推断师Agent — AI推断字段含义"""

    # 语义模式库：启发式规则
    SEMANTIC_RULES = {
        "health": {
            "patterns": ["hp", "health", "life", "vitality", "血量", "生命"],
            "value_range": (1, 10000),
            "value_type": "integer",
            "common_sizes": [4],
            "hint": "玩家血量/生命值",
        },
        "max_health": {
            "patterns": ["max_hp", "max_health", "hp_max", "最大生命"],
            "value_range": (10, 100000),
            "value_type": "integer",
            "common_sizes": [4],
            "hint": "最大生命值",
        },
        "mana": {
            "patterns": ["mp", "mana", "magic", "energy", "法力", "魔法"],
            "value_range": (0, 10000),
            "value_type": "integer",
            "common_sizes": [4],
            "hint": "法力值/能量",
        },
        "experience": {
            "patterns": ["xp", "exp", "experience", "经验"],
            "value_range": (0, 99999999),
            "value_type": "integer",
            "common_sizes": [4, 8],
            "hint": "经验值",
        },
        "level": {
            "patterns": ["level", "lvl", "等级"],
            "value_range": (1, 999),
            "value_type": "integer",
            "common_sizes": [4],
            "hint": "角色等级",
        },
        "gold": {
            "patterns": ["gold", "money", "coin", "currency", "金币", "金钱"],
            "value_range": (0, 99999999),
            "value_type": "integer",
            "common_sizes": [4, 8],
            "hint": "金币/货币数量",
        },
        "position_x": {
            "patterns": ["pos_x", "position_x", "x", "coord_x", "坐标X"],
            "value_range": (-999999, 999999),
            "value_type": "float",
            "common_sizes": [4],
            "hint": "玩家X坐标",
        },
        "position_y": {
            "patterns": ["pos_y", "position_y", "y", "coord_y", "坐标Y"],
            "value_range": (-999999, 999999),
            "value_type": "float",
            "common_sizes": [4],
            "hint": "玩家Y坐标",
        },
        "position_z": {
            "patterns": ["pos_z", "position_z", "z", "coord_z", "坐标Z"],
            "value_range": (-999999, 999999),
            "value_type": "float",
            "common_sizes": [4],
            "hint": "玩家Z坐标",
        },
        "timestamp": {
            "patterns": ["time", "timestamp", "date", "playtime", "时间"],
            "value_range": (1000000000, 9999999999),
            "value_type": "integer",
            "common_sizes": [4, 8],
            "hint": "时间戳",
        },
        "player_name": {
            "patterns": ["name", "player", "character", "名字", "角色名"],
            "value_type": "string",
            "common_sizes": [0],  # 变长
            "hint": "玩家/角色名称",
        },
        "game_version": {
            "patterns": ["version", "ver", "版本"],
            "value_range": (1, 9999),
            "value_type": "integer",
            "common_sizes": [4],
            "hint": "游戏版本号",
        },
        "save_slot": {
            "patterns": ["slot", "index", "save_id", "存档槽"],
            "value_range": (0, 99),
            "value_type": "integer",
            "common_sizes": [1, 4],
            "hint": "存档槽位编号",
        },
        "difficulty": {
            "patterns": ["difficulty", "diff", "难度"],
            "value_range": (0, 4),
            "value_type": "integer",
            "common_sizes": [1, 4],
            "hint": "游戏难度",
        },
    }

    # 已知游戏的字段顺序启发
    GAME_FIELD_HINTS = {
        "Sifu": {
            "field_order": ["health", "max_health", "focus", "age", "death_count", "xp", "skill_points"],
        },
        "Devil May Cry 5": {
            "field_order": ["red_orbs", "blue_orbs", "gold_orbs", "mission", "style_rank"],
        },
        "It Takes Two": {
            "field_order": ["chapter", "minigames", "collectibles", "cody_abilities", "may_abilities"],
        },
    }

    def __init__(self):
        self.config = get_config()

    def execute(
        self,
        fields: List[Dict[str, Any]],
        decrypted: bool = False,
        game_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        执行语义推断

        Args:
            fields: ByteDeconstructor解析出的字段列表
            decrypted: 是否已解密
            game_name: 游戏名称

        Returns:
            Dict: 推断结果
        """
        result = {
            "labeled_fields": [],
            "unlabeled_fields": [],
            "confidence_summary": {},
            "inference_count": 0,
            "total_fields": len(fields),
            "game_hints_used": False,
        }

        # 游戏特定启发
        game_hints = None
        if game_name:
            for known_game, hints in self.GAME_FIELD_HINTS.items():
                if known_game.lower() in game_name.lower():
                    game_hints = hints
                    result["game_hints_used"] = True

        for field in fields:
            labeled = self._infer_field(field, game_hints)
            if labeled.get("semantic_label"):
                result["labeled_fields"].append(labeled)
                result["inference_count"] += 1
            else:
                result["unlabeled_fields"].append(labeled)

        # 置信度摘要
        confidences = [f.get("semantic_confidence", 0) for f in result["labeled_fields"]]
        if confidences:
            result["confidence_summary"] = {
                "avg": sum(confidences) / len(confidences),
                "max": max(confidences),
                "min": min(confidences),
                "high_confidence": sum(1 for c in confidences if c > 0.7),
                "medium_confidence": sum(1 for c in confidences if 0.3 <= c <= 0.7),
                "low_confidence": sum(1 for c in confidences if c < 0.3),
            }

        return result

    def _infer_field(
        self,
        field: Dict[str, Any],
        game_hints: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """推断单个字段的语义"""
        result = dict(field)  # 复制原始字段
        result["semantic_label"] = None
        result["semantic_confidence"] = 0.0
        result["reasoning"] = ""

        field_type = field.get("type", "unknown")
        sample_value = field.get("sample_value")
        field_size = field.get("size", 0)
        confidence = field.get("confidence", 0)

        # 跳过填充和未知类型
        if field_type in ("padding",) or confidence < 0.2:
            return result

        # 转换sample_value为数值
        num_value = self._parse_numeric(sample_value)

        best_label = None
        best_score = 0.0
        best_reason = ""

        for label, rule in self.SEMANTIC_RULES.items():
            score = 0.0
            reasons = []

            # 值范围匹配
            if num_value is not None and "value_range" in rule:
                lo, hi = rule["value_range"]
                if lo <= num_value <= hi:
                    # 值越在常见范围内，分数越高
                    mid = (lo + hi) / 2
                    range_score = 1.0 - min(1.0, abs(num_value - mid) / ((hi - lo) / 2))
                    score += range_score * 0.4
                    reasons.append(f"值{num_value}在范围[{lo}, {hi}]内")

            # 大小匹配
            if field_size in rule.get("common_sizes", []):
                score += 0.2
                reasons.append(f"大小{field_size}匹配")

            # 类型匹配
            if field_type.startswith(rule.get("value_type", "")):
                score += 0.15
                reasons.append(f"类型{field_type}匹配")

            # 游戏启发
            if game_hints and label in game_hints.get("field_order", []):
                score += 0.15
                reasons.append("游戏特定启发")

            if score > best_score:
                best_score = score
                best_label = label
                best_reason = "; ".join(reasons)

            # 如果字段的sample_value是字符串且匹配pattern
            if sample_value and isinstance(sample_value, str):
                for pattern in rule.get("patterns", []):
                    if pattern.lower() in sample_value.lower():
                        score += 0.3
                        reasons.append(f"名称匹配'{pattern}'")

        if best_label and best_score > 0.15:
            result["semantic_label"] = best_label
            result["semantic_confidence"] = min(best_score, 0.95)
            result["reasoning"] = best_reason
            result["display_name"] = self.SEMANTIC_RULES[best_label]["hint"]

        return result

    def _parse_numeric(self, value: Any) -> Optional[float]:
        """尝试解析数值"""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                return None
        return None

    def get_labeled_summary(self, labeled_fields: List[Dict]) -> str:
        """生成标注摘要"""
        lines = []
        for f in labeled_fields:
            label = f.get("semantic_label", "?")
            display = f.get("display_name", label)
            conf = f.get("semantic_confidence", 0)
            offset = f.get("offset", 0)
            value = f.get("sample_value", "?")
            lines.append(
                f"  [{conf:.0%}] offset=0x{offset:04x} {display} = {value}"
            )
        return "\n".join(lines)
