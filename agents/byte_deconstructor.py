"""
Agent 2: ByteDeconstructor (字节解构师) — 二进制结构分析
==============================================================
职责: 解析二进制存档结构、识别字段边界、类型推断、大小端处理
"""
import struct
import math
from typing import Dict, List, Any, Optional

from core.binary_parser import BinaryParser, FieldHint, FieldType, ParsedField, StructureBlock
from core.config import get_config


class ByteDeconstructor:
    """字节解构师Agent — 二进制存档结构分析"""

    # 常见存档结构模式
    STRUCTURE_PATTERNS = {
        "header": {
            "signature": "文件头",
            "typical_fields": ["magic", "version", "flags", "header_size"],
        },
        "save_slot": {
            "signature": "存档槽",
            "typical_fields": ["slot_index", "timestamp", "playtime", "checksum"],
        },
        "player_data": {
            "signature": "玩家数据",
            "typical_fields": ["health", "position_x", "position_y", "position_z", "inventory"],
        },
        "world_state": {
            "signature": "世界状态",
            "typical_fields": ["world_seed", "game_time", "difficulty", "events"],
        },
    }

    def __init__(self):
        self.config = get_config()

    def execute(
        self,
        save_path: str,
        engine_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        执行二进制结构分析

        Args:
            save_path: 存档文件路径
            engine_info: 引擎信息（来自SaveHunter）

        Returns:
            Dict: 分析结果
        """
        result = {
            "save_path": save_path,
            "fields": [],
            "structures": [],
            "known_patterns": [],
            "entropy": 0.0,
            "entropy_blocks": [],
            "size_distribution": {},
            "byte_frequency": {},
            "total_fields": 0,
            "unknown_ratio": 0.0,
            "analysis_summary": "",
        }

        # 加载文件
        try:
            parser = BinaryParser.from_file(save_path)
        except Exception as e:
            return {"error": f"文件读取失败: {e}"}

        # 计算全局熵
        result["entropy"] = parser.calculate_entropy()

        # 分块熵分析（检测加密/压缩区域边界）
        block_size = min(4096, parser.size // 4) if parser.size > 0 else 4096
        if block_size > 0:
            for offset in range(0, parser.size, block_size):
                end = min(offset + block_size, parser.size)
                block_entropy = parser.calculate_entropy(offset, end)
                result["entropy_blocks"].append({
                    "offset": offset,
                    "end": end,
                    "entropy": block_entropy,
                    "category": self._classify_entropy(block_entropy),
                })

        # 扫描字段
        fields = parser.scan_fields()
        result["fields"] = [self._serialize_field(f) for f in fields]
        result["total_fields"] = len(fields)

        # 统计未知字段比例
        unknown_count = sum(1 for f in fields if f.hint.field_type == FieldType.UNKNOWN)
        result["unknown_ratio"] = unknown_count / max(1, len(fields))

        # 字段大小分布
        size_dist = {}
        for f in fields:
            s = f.hint.size
            size_dist[s] = size_dist.get(s, 0) + 1
        result["size_distribution"] = size_dist

        # 字节频率（前64字节）
        result["byte_frequency"] = self._get_byte_frequency(parser.data[:4096])

        # 查找已知模式
        result["known_patterns"] = parser.find_known_patterns()

        # 识别结构块
        result["structures"] = self._identify_structures(fields)

        # 生成分析摘要
        result["analysis_summary"] = self._generate_summary(result)

        return result

    def _serialize_field(self, field: ParsedField) -> Dict[str, Any]:
        """序列化解析字段"""
        return {
            "offset": field.hint.offset,
            "size": field.hint.size,
            "type": field.hint.field_type.value,
            "name": field.hint.name,
            "description": field.hint.description,
            "confidence": field.hint.confidence,
            "sample_value": str(field.parsed_value) if field.parsed_value is not None else None,
            "raw_hex": field.raw_bytes.hex() if len(field.raw_bytes) <= 32 else field.raw_bytes[:16].hex() + "...",
            "endian": field.hint.endian,
            "is_array": field.hint.is_array,
            "validated": field.validation_passed,
        }

    def _classify_entropy(self, entropy: float) -> str:
        """分类熵值"""
        if entropy < 3.0:
            return "low"           # 可能是明文文本/简单数据
        elif entropy < 5.5:
            return "medium"         # 可能是结构化二进制
        elif entropy < 7.0:
            return "high"           # 可能是压缩数据
        else:
            return "very_high"      # 可能是加密数据

    def _get_byte_frequency(self, data: bytes) -> Dict[str, int]:
        """获取字节频率分布"""
        freq = {}
        for b in data:
            key = f"0x{b:02x}"
            freq[key] = freq.get(key, 0) + 1
        # 只返回前20个最常见字节
        sorted_freq = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:20]
        return dict(sorted_freq)

    def _identify_structures(self, fields: List[ParsedField]) -> List[Dict[str, Any]]:
        """识别结构块"""
        structures = []
        current_struct = None

        for i, field in enumerate(fields):
            # 检测结构边界：连续字段、大小相似、类型切换
            if current_struct is None:
                current_struct = {
                    "name": f"block_{len(structures)}",
                    "start_offset": field.hint.offset,
                    "end_offset": field.hint.offset + field.hint.size,
                    "field_count": 1,
                    "fields": [self._serialize_field(field)],
                }
            else:
                gap = field.hint.offset - current_struct["end_offset"]
                if gap > 16:  # 大间隙 = 新结构
                    structures.append(current_struct)
                    current_struct = {
                        "name": f"block_{len(structures)}",
                        "start_offset": field.hint.offset,
                        "end_offset": field.hint.offset + field.hint.size,
                        "field_count": 1,
                        "fields": [self._serialize_field(field)],
                    }
                else:
                    current_struct["end_offset"] = field.hint.offset + field.hint.size
                    current_struct["field_count"] += 1
                    current_struct["fields"].append(self._serialize_field(field))

        if current_struct:
            structures.append(current_struct)

        # 命名结构
        for i, struct in enumerate(structures):
            struct["name"] = f"struct_{i}_{struct['start_offset']:04x}"

        return structures

    def _generate_summary(self, result: Dict) -> str:
        """生成分析摘要"""
        lines = []
        lines.append(f"文件大小: {result.get('save_path', 'N/A')}")
        lines.append(f"总字段数: {result['total_fields']}")
        lines.append(f"结构块数: {len(result['structures'])}")
        lines.append(f"已知模式: {len(result['known_patterns'])}")
        lines.append(f"全局熵值: {result['entropy']:.2f}")
        lines.append(f"未知字段比例: {result['unknown_ratio']:.1%}")

        # 字段类型分布
        type_counts = {}
        for f in result.get("fields", []):
            t = f["type"]
            type_counts[t] = type_counts.get(t, 0) + 1
        type_summary = ", ".join(f"{k}: {v}" for k, v in sorted(type_counts.items(), key=lambda x: -x[1])[:5])
        lines.append(f"主要字段类型: {type_summary}")

        return "\n".join(lines)
