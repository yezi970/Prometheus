"""
Agent 1: SaveHunter (存档猎手) — 存档发现与引擎识别
============================================================
职责: 自动发现存档文件位置、识别游戏引擎、格式分类、加密预判
"""
import os
from typing import Dict, List, Any, Optional

from core.save_scanner import SaveScanner, SaveFile, SaveType
from core.config import get_config
from core.binary_parser import BinaryParser


class SaveHunter:
    """存档猎手Agent — 自动发现和识别存档文件"""

    def __init__(self):
        self.config = get_config()
        self.scanner = SaveScanner()

    def execute(
        self,
        save_path: str,
        game_name: Optional[str] = None,
        engine_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        执行存档发现

        Args:
            save_path: 存档路径（文件或目录）
            game_name: 游戏名称提示
            engine_hint: 引擎提示

        Returns:
            Dict: 发现结果
        """
        result = {
            "save_path": save_path,
            "is_directory": os.path.isdir(save_path),
            "files_found": [],
            "detected_engine": None,
            "engine_confidence": 0.0,
            "save_type": None,
            "game_name": game_name,
            "warnings": [],
            "recommendations": [],
        }

        # 判断是文件还是目录
        if os.path.isfile(save_path):
            # 单文件分析
            save_file = self.scanner._analyze_file(save_path)
            if save_file:
                result["files_found"] = [self._serialize_save_file(save_file)]
                result["detected_engine"] = save_file.engine
                result["engine_confidence"] = save_file.engine_confidence
                result["save_type"] = save_file.save_type.value
            else:
                result["warnings"].append("无法解析文件，将作为通用二进制处理")
                result["files_found"] = [{
                    "path": save_path,
                    "filename": os.path.basename(save_path),
                    "size": os.path.getsize(save_path),
                    "engine": None,
                    "save_type": "unknown",
                }]
        else:
            # 目录扫描
            saves = self.scanner.scan_directory(save_path)
            result["files_found"] = [self._serialize_save_file(s) for s in saves]

            if saves:
                # 按引擎分组统计
                engine_counts = {}
                for s in saves:
                    engine = s.engine or "unknown"
                    engine_counts[engine] = engine_counts.get(engine, 0) + 1

                # 选择最常见的引擎
                if engine_counts:
                    best_engine = max(engine_counts, key=engine_counts.get)
                    best_count = engine_counts[best_engine]
                    result["detected_engine"] = best_engine if best_engine != "unknown" else None
                    result["engine_confidence"] = best_count / len(saves) if saves else 0.0

            if not saves:
                result["warnings"].append(f"在 {save_path} 中未找到存档文件")

        # 如果有游戏名称，从注册表获取额外信息
        if game_name:
            game_info = self.config.get_game_info(game_name)
            if game_info:
                result["game_registry_info"] = {
                    "engine": game_info.get("engine"),
                    "encryption": game_info.get("encryption", []),
                    "known_fields": game_info.get("known_fields", []),
                }
                # 验证引擎
                if not result.get("detected_engine"):
                    result["detected_engine"] = game_info.get("engine")
                    result["engine_confidence"] = 0.7  # 来自注册表，但未实地验证

        # 引擎提示覆盖
        if engine_hint and not result.get("detected_engine"):
            result["detected_engine"] = engine_hint
            result["engine_confidence"] = 0.5
            result["recommendations"].append(f"使用用户提供的引擎提示: {engine_hint}")

        # 分析引擎信息
        if result.get("detected_engine"):
            engine_info = self.config.get_engine_info(result["detected_engine"])
            if engine_info:
                result["engine_details"] = {
                    "name": engine_info.get("name"),
                    "encryption_hints": engine_info.get("encryption_hints", []),
                    "endian": engine_info.get("endian", "little"),
                }

        return result

    def _serialize_save_file(self, sf: SaveFile) -> Dict[str, Any]:
        """序列化SaveFile为字典"""
        return {
            "path": sf.path,
            "filename": sf.filename,
            "extension": sf.extension,
            "size": sf.size,
            "engine": sf.engine,
            "engine_confidence": sf.engine_confidence,
            "save_type": sf.save_type.value,
            "magic_bytes": sf.magic_bytes,
            "game_name": sf.game_name,
            "is_backup": sf.is_backup,
        }

    def quick_analyze(self, filepath: str) -> Dict[str, Any]:
        """快速分析单个文件（不执行完整流程）"""
        if not os.path.isfile(filepath):
            return {"error": "文件不存在"}

        size = os.path.getsize(filepath)
        parser = BinaryParser.from_file(filepath)

        return {
            "filename": os.path.basename(filepath),
            "size": size,
            "entropy": parser.calculate_entropy(),
            "magic": parser.peek_bytes(32).hex(),
            "structure_summary": parser.get_structure_summary(),
            "known_patterns": parser.find_known_patterns(),
        }
