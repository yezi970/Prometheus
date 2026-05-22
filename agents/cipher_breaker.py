"""
Agent 3: CipherBreaker (加密破解者) — 加密检测与破解
===========================================================
职责: 检测加密/编码/压缩类型、破解XOR/AES、解压缩、Base64解码
"""
import os
from typing import Dict, List, Any, Optional

from core.encryption_detector import (
    EncryptionDetector, EncryptionType, EncryptionResult,
)
from core.config import get_config


class CipherBreaker:
    """加密破解者Agent — 自动检测和破解存档加密"""

    # 已知文件头明文（用于已知明文攻击）
    KNOWN_HEADERS = {
        "ue4": {
            "gvas": b"GVAS",           # UE4 GvasSaveGame
        },
        "unity": {
            "unityfs": b"UnityFS",      # Unity asset bundle
        },
        "godot": {
            "gdsc": b"GDSC",            # Godot save container
        },
        "re_engine": {
            "re_sv": b"RE_SV",          # RE Engine save
        },
        "generic": {
            "json_start": b"{",
            "json_array": b"[",
            "xml_start": b"<?xml",
            "sqlite": b"SQLite format 3\x00",
        },
    }

    def __init__(self):
        self.config = get_config()

    def execute(self, save_path: str) -> Dict[str, Any]:
        """
        执行加密检测（第2层，快速检测）

        Args:
            save_path: 存档文件路径

        Returns:
            Dict: 检测结果
        """
        result = {
            "save_path": save_path,
            "file_size": os.path.getsize(save_path),
            "detected_types": [],
            "best_guess": None,
            "best_confidence": 0.0,
            "is_encrypted": False,
            "is_compressed": False,
            "is_encoded": False,
            "is_plaintext": False,
            "needs_deep_analysis": False,
        }

        # 读取文件
        with open(save_path, "rb") as f:
            data = f.read()

        # 运行所有检测器
        detector = EncryptionDetector(data)
        detections = detector.detect_all()

        if not detections:
            result["best_guess"] = EncryptionType.UNKNOWN.value
            result["needs_deep_analysis"] = True
            return result

        # 分类结果
        for det in detections:
            result["detected_types"].append({
                "type": det.encryption_type.value,
                "confidence": det.confidence,
                "details": det.details,
                "cracked": det.cracked,
            })

            if det.encryption_type in (
                EncryptionType.XOR_SINGLE_BYTE, EncryptionType.XOR_MULTI_BYTE,
                EncryptionType.AES_ECB, EncryptionType.AES_CBC,
                EncryptionType.XTEA, EncryptionType.CHACHA20,
            ):
                result["is_encrypted"] = True
            elif det.encryption_type in (
                EncryptionType.ZLIB, EncryptionType.LZ4, EncryptionType.OODLE,
            ):
                result["is_compressed"] = True
            elif det.encryption_type == EncryptionType.BASE64:
                result["is_encoded"] = True
            elif det.encryption_type == EncryptionType.NONE:
                result["is_plaintext"] = True

        # 最佳猜测
        best = max(detections, key=lambda d: d.confidence)
        result["best_guess"] = best.encryption_type.value
        result["best_confidence"] = best.confidence

        # 判断是否需要深度分析
        if best.confidence < 0.6:
            result["needs_deep_analysis"] = True
        if best.encryption_type in (
            EncryptionType.AES_ECB, EncryptionType.AES_CBC,
            EncryptionType.XTEA, EncryptionType.CUSTOM,
        ):
            result["needs_deep_analysis"] = True

        return result

    def execute_deep(
        self,
        save_path: str,
        initial_detection: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        执行深度加密破解（第3层）

        Args:
            save_path: 存档文件路径
            initial_detection: 第2层的初始检测结果

        Returns:
            Dict: 破解结果
        """
        result = {
            "save_path": save_path,
            "decrypted": False,
            "decryption_method": None,
            "key_found": None,
            "decompressed": False,
            "output_size": 0,
            "attempts": [],
        }

        with open(save_path, "rb") as f:
            data = f.read()

        detector = EncryptionDetector(data)

        # 尝试已知明文攻击
        best_guess = initial_detection.get("best_guess")
        if best_guess and "xor" in best_guess.lower():
            # 尝试各种已知文件头
            for engine, headers in self.KNOWN_HEADERS.items():
                for header_name, header_bytes in headers.items():
                    attempt = detector.try_xor_crack(known_plaintext=header_bytes)
                    result["attempts"].append({
                        "header": f"{engine}/{header_name}",
                        "success": attempt.cracked if attempt else False,
                        "confidence": attempt.confidence if attempt else 0.0,
                    })
                    if attempt and attempt.cracked:
                        result["decrypted"] = True
                        result["decryption_method"] = f"XOR (known-plaintext: {engine}/{header_name})"
                        result["key_found"] = attempt.key_candidates[0].hex() if attempt.key_candidates else None
                        result["output_size"] = len(attempt.decrypted_data) if attempt.decrypted_data else 0
                        # 保存解密数据
                        output_path = save_path + ".decrypted"
                        with open(output_path, "wb") as f:
                            f.write(attempt.decrypted_data)
                        result["decrypted_path"] = output_path
                        return result

        # 尝试XOR频率分析
        if best_guess and "xor" in best_guess.lower():
            attempt = detector.try_xor_crack()
            result["attempts"].append({
                "header": "frequency_analysis",
                "success": attempt.cracked if attempt else False,
                "confidence": attempt.confidence if attempt else 0.0,
            })
            if attempt and attempt.cracked:
                result["decrypted"] = True
                result["decryption_method"] = "XOR (frequency analysis)"
                result["key_found"] = attempt.key_candidates[0].hex() if attempt.key_candidates else None
                result["output_size"] = len(attempt.decrypted_data) if attempt.decrypted_data else 0
                output_path = save_path + ".decrypted"
                with open(output_path, "wb") as f:
                    f.write(attempt.decrypted_data)
                result["decrypted_path"] = output_path
                return result

        # 尝试zlib解压
        if initial_detection.get("is_compressed"):
            zlib_result = detector._detect_zlib()
            if zlib_result and zlib_result.cracked:
                result["decrypted"] = True
                result["decryption_method"] = "zlib decompression"
                result["decompressed"] = True
                result["output_size"] = len(zlib_result.decrypted_data) if zlib_result.decrypted_data else 0
                output_path = save_path + ".decompressed"
                with open(output_path, "wb") as f:
                    f.write(zlib_result.decrypted_data)
                result["decrypted_path"] = output_path
                return result

        # 未成功破解
        result["decrypted"] = False
        result["error"] = "无法自动破解加密"
        return result

    def get_encryption_summary(self, encryption_result: Dict) -> str:
        """生成加密检测摘要"""
        lines = []
        best = encryption_result.get("best_guess", "unknown")
        conf = encryption_result.get("best_confidence", 0)

        lines.append(f"检测结果: {best} (置信度: {conf:.0%})")

        if encryption_result.get("is_plaintext"):
            lines.append("✅ 文件为明文，可直接分析")
        elif encryption_result.get("is_encrypted"):
            lines.append("🔐 检测到加密，需要破解")
        elif encryption_result.get("is_compressed"):
            lines.append("📦 检测到压缩数据")
        elif encryption_result.get("is_encoded"):
            lines.append("📝 检测到编码数据（如Base64）")

        for dt in encryption_result.get("detected_types", [])[:3]:
            lines.append(f"  - {dt['type']}: {dt['confidence']:.0%}")

        return "\n".join(lines)
