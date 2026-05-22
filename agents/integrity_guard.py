"""
Agent 7: IntegrityGuard (校验守护者) — 存档完整性校验与安全回滚
=====================================================================
职责: 修改后存档校验、Checksum修复、备份与回滚、安全检查
"""
import os
import zlib
import shutil
import struct
import hashlib
import time
from pathlib import Path
from typing import Dict, List, Any, Optional

from core.config import get_config


class IntegrityGuard:
    """校验守护者Agent — 存档安全保护"""

    def __init__(self):
        self.config = get_config()
        self._backups: List[str] = []

    def execute(
        self,
        schema: Dict[str, Any],
        original_path: str,
    ) -> Dict[str, Any]:
        """
        执行完整性校验

        Args:
            schema: Schema信息
            original_path: 原始存档路径

        Returns:
            Dict: 校验结果
        """
        result = {
            "original_path": original_path,
            "checks_ran": [],
            "all_passed": True,
            "warnings": [],
            "errors": [],
            "backup_created": False,
            "backup_path": None,
            "recommendations": [],
        }

        # 检查1: 原始文件备份
        backup_result = self._create_backup(original_path)
        result["checks_ran"].append("backup")
        if backup_result["success"]:
            result["backup_created"] = True
            result["backup_path"] = backup_result["path"]
        else:
            result["errors"].append(f"备份失败: {backup_result.get('error')}")

        # 检查2: 文件完整性
        if os.path.exists(original_path):
            file_check = self._check_file_integrity(original_path)
            result["checks_ran"].append("file_integrity")
            result["file_info"] = file_check
            if file_check.get("warnings"):
                result["warnings"].extend(file_check["warnings"])

        # 检查3: Schema一致性
        if schema:
            schema_check = self._check_schema_consistency(schema, original_path)
            result["checks_ran"].append("schema_consistency")
            if schema_check.get("issues"):
                result["warnings"].extend(schema_check["issues"])

        # 检查4: Checksum检测与修复
        checksum_result = self._detect_and_fix_checksum(original_path)
        result["checks_ran"].append("checksum")
        result["checksum_info"] = checksum_result
        if checksum_result.get("detected"):
            if checksum_result.get("can_fix"):
                result["recommendations"].append(
                    "存档包含校验和，修改后需要重新计算校验和"
                )
            else:
                result["warnings"].append(
                    "检测到未知类型的校验和，修改可能导致存档损坏"
                )

        # 判断总体结果
        result["all_passed"] = len(result["errors"]) == 0

        return result

    def validate_modified(self, original_path: str, modified_path: str) -> Dict[str, Any]:
        """
        验证修改后的存档

        Args:
            original_path: 原始存档（或备份）
            modified_path: 修改后的存档

        Returns:
            Dict: 验证结果
        """
        result = {
            "valid": True,
            "issues": [],
            "diff_summary": {},
        }

        if not os.path.exists(modified_path):
            return {"valid": False, "issues": ["修改后的文件不存在"]}

        orig_size = os.path.getsize(original_path)
        mod_size = os.path.getsize(modified_path)

        result["diff_summary"] = {
            "original_size": orig_size,
            "modified_size": mod_size,
            "size_changed": orig_size != mod_size,
        }

        # 大小变化警告
        if orig_size != mod_size:
            result["issues"].append(
                f"文件大小发生变化 ({orig_size} -> {mod_size})，"
                "这可能表示结构被破坏"
            )
            result["valid"] = False

        # 计算哈希
        with open(original_path, "rb") as f:
            orig_hash = hashlib.sha256(f.read()).hexdigest()
        with open(modified_path, "rb") as f:
            mod_hash = hashlib.sha256(f.read()).hexdigest()

        result["diff_summary"]["original_sha256"] = orig_hash
        result["diff_summary"]["modified_sha256"] = mod_hash

        return result

    def _create_backup(self, filepath: str) -> Dict[str, Any]:
        """创建备份"""
        if not os.path.exists(filepath):
            return {"success": False, "error": "源文件不存在"}

        backup_dir = Path(self.config.ensure_output_dir()) / "backups"
        backup_dir.mkdir(exist_ok=True)

        filename = os.path.basename(filepath)
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        backup_name = f"{filename}.{timestamp}.bak"
        backup_path = backup_dir / backup_name

        try:
            shutil.copy2(filepath, backup_path)
            self._backups.append(str(backup_path))
            return {"success": True, "path": str(backup_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _check_file_integrity(self, filepath: str) -> Dict[str, Any]:
        """检查文件完整性"""
        result = {
            "exists": True,
            "size": os.path.getsize(filepath),
            "readable": False,
            "warnings": [],
        }

        try:
            with open(filepath, "rb") as f:
                data = f.read(1024)
                result["readable"] = True
                result["first_bytes_hex"] = data[:16].hex()
        except Exception as e:
            result["readable"] = False
            result["warnings"].append(f"文件不可读: {e}")

        if result["size"] == 0:
            result["warnings"].append("文件为空")

        if result["size"] > 500 * 1024 * 1024:
            result["warnings"].append("文件过大 (>500MB)")

        return result

    def _check_schema_consistency(self, schema: Dict, filepath: str) -> Dict[str, Any]:
        """检查Schema与文件的一致性"""
        result = {"issues": []}

        field_count = len(schema.get("fields", []))
        file_size = os.path.getsize(filepath) if os.path.exists(filepath) else 0

        # 验证：最后一个字段的offset+size不应超过文件大小
        if schema.get("fields"):
            last_field = schema["fields"][-1]
            last_end = last_field.get("offset", 0) + last_field.get("size", 0)
            if last_end > file_size:
                result["issues"].append(
                    f"Schema最后一个字段超出文件范围 "
                    f"(schema_end={last_end}, file_size={file_size})"
                )

        return result

    def _detect_and_fix_checksum(self, filepath: str) -> Dict[str, Any]:
        """检测和修复Checksum"""
        result = {
            "detected": False,
            "type": None,
            "offset": None,
            "can_fix": False,
            "instructions": "",
        }

        if not os.path.exists(filepath):
            return result

        size = os.path.getsize(filepath)
        if size < 8:
            return result

        with open(filepath, "rb") as f:
            data = f.read()

        # CRC32检测 (末尾4字节)
        if size >= 8:
            body = data[:-4]
            trailer = struct.unpack("<I", data[-4:])[0]
            calc_crc = zlib.crc32(body) & 0xFFFFFFFF
            if calc_crc == trailer:
                result["detected"] = True
                result["type"] = "CRC32"
                result["offset"] = size - 4
                result["can_fix"] = True
                result["instructions"] = "修改后运行 fix_checksum_crc32()"

        # MD5检测 (末尾16字节)
        if not result["detected"] and size >= 32:
            body = data[:-16]
            trailer = data[-16:]
            calc_md5 = hashlib.md5(body).digest()
            if calc_md5 == trailer:
                result["detected"] = True
                result["type"] = "MD5"
                result["offset"] = size - 16
                result["can_fix"] = True
                result["instructions"] = "修改后运行 fix_checksum_md5()"

        return result

    def fix_checksum_crc32(self, filepath: str) -> bool:
        """修复CRC32校验和"""
        with open(filepath, "rb") as f:
            data = f.read()

        body = data[:-4]
        calc_crc = zlib.crc32(body) & 0xFFFFFFFF
        fixed = body + struct.pack("<I", calc_crc)

        # 先备份
        backup = filepath + ".pre_fix"
        shutil.copy2(filepath, backup)

        with open(filepath, "wb") as f:
            f.write(fixed)

        return True

    def fix_checksum_md5(self, filepath: str) -> bool:
        """修复MD5校验和"""
        with open(filepath, "rb") as f:
            data = f.read()

        body = data[:-16]
        calc_md5 = hashlib.md5(body).digest()
        fixed = body + calc_md5

        backup = filepath + ".pre_fix"
        shutil.copy2(filepath, backup)

        with open(filepath, "wb") as f:
            f.write(fixed)

        return True

    def rollback(self, backup_path: str, target_path: str) -> bool:
        """回滚到备份"""
        if not os.path.exists(backup_path):
            return False
        shutil.copy2(backup_path, target_path)
        return True

    def get_backup_list(self) -> List[str]:
        """获取备份列表"""
        return self._backups
