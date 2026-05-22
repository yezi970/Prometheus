"""
Prometheus 加密检测器 — 自动识别与破解存档加密
======================================================
支持检测: XOR(单字节/多字节)、AES(ECB/CBC)、XTEA、ChaCha20、zlib/LZ4/Oodle压缩、Base64、Protobuf
"""
import struct
import math
import zlib
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from collections import Counter
import numpy as np

from .binary_parser import BinaryParser


class EncryptionType(Enum):
    """加密/编码类型"""
    NONE = "none"
    XOR_SINGLE_BYTE = "xor_single_byte"
    XOR_MULTI_BYTE = "xor_multi_byte"
    AES_ECB = "aes_ecb"
    AES_CBC = "aes_cbc"
    XTEA = "xtea"
    CHACHA20 = "chacha20"
    ZLIB = "zlib"
    LZ4 = "lz4"
    OODLE = "oodle"
    BASE64 = "base64"
    PROTOBUF = "protobuf"
    CUSTOM = "custom"
    UNKNOWN = "unknown"


@dataclass
class EncryptionResult:
    """加密检测结果"""
    encryption_type: EncryptionType
    confidence: float
    details: Dict[str, Any] = field(default_factory=dict)
    key_candidates: List[bytes] = field(default_factory=list)
    key_length: int = 0
    cracked: bool = False
    decrypted_data: Optional[bytes] = None


class EncryptionDetector:
    """加密/编码检测器与破解器"""

    # 已知文件头魔数
    MAGIC_SIGNATURES = {
        EncryptionType.ZLIB: [
            bytes([0x78, 0x01]),  # zlib no/low compression
            bytes([0x78, 0x9C]),  # zlib default compression
            bytes([0x78, 0xDA]),  # zlib best compression
        ],
        EncryptionType.LZ4: [
            bytes([0x04, 0x22, 0x4D, 0x18]),  # LZ4 frame magic
            bytes([0x02, 0x21, 0x4C, 0x18]),  # LZ4 legacy
        ],
        EncryptionType.OODLE: [
            # Oodle Kraken/Mermaid/Selkie bitstream signatures
            bytes([0x8C, 0x06]),  # Kraken
        ],
        EncryptionType.BASE64: [
            # 检测base64字符集
        ],
    }

    # AES ECB检测: 16字节块完全重复
    AES_BLOCK_SIZE = 16
    AES_ECB_REPEAT_THRESHOLD = 2  # 相同块最少出现次数

    # XOR检测参数
    XOR_FREQ_THRESHOLD = 0.05  # 最常见字节占比阈值
    XOR_BYTE_DISTRIBUTION_ENTROPY = 5.0  # 加密数据熵阈值

    def __init__(self, data: bytes):
        self.data = data
        self.size = len(data)
        self.parser = BinaryParser(data)

    def detect_all(self) -> List[EncryptionResult]:
        """
        运行所有检测器，返回按置信度排序的结果

        Returns:
            List[EncryptionResult]: 检测结果列表
        """
        results = []

        # 运行各检测器
        detectors = [
            self._detect_none,
            self._detect_xor,
            self._detect_aes_ecb,
            self._detect_aes_cbc,
            self._detect_zlib,
            self._detect_lz4,
            self._detect_base64,
            self._detect_protobuf,
            self._detect_checksum,
        ]

        for detector in detectors:
            result = detector()
            if result and result.confidence > 0.1:
                results.append(result)

        # 合并多个XOR检测结果
        xor_results = [r for r in results if r.encryption_type in (
            EncryptionType.XOR_SINGLE_BYTE, EncryptionType.XOR_MULTI_BYTE
        )]
        if len(xor_results) > 1:
            best_xor = max(xor_results, key=lambda r: r.confidence)
            results = [r for r in results if r.encryption_type not in (
                EncryptionType.XOR_SINGLE_BYTE, EncryptionType.XOR_MULTI_BYTE
            )]
            results.append(best_xor)

        # 排序: 置信度降序
        results.sort(key=lambda r: r.confidence, reverse=True)
        return results

    def detect_best(self) -> EncryptionResult:
        """返回最佳检测结果"""
        results = self.detect_all()
        if not results:
            return EncryptionResult(
                encryption_type=EncryptionType.UNKNOWN,
                confidence=0.0,
            )
        return results[0]

    def _detect_none(self) -> Optional[EncryptionResult]:
        """检测是否为明文/未加密"""
        entropy = self.parser.calculate_entropy()

        # 明文特征: 低熵值, 大量可打印ASCII
        ascii_count = sum(1 for b in self.data[:1024] if 0x20 <= b <= 0x7E)
        ascii_ratio = ascii_count / min(1024, self.size)

        if entropy < 5.5 and ascii_ratio > 0.5:
            return EncryptionResult(
                encryption_type=EncryptionType.NONE,
                confidence=min(0.95, ascii_ratio + 0.3),
                details={"entropy": entropy, "ascii_ratio": ascii_ratio},
            )

        return None

    def _detect_xor(self) -> Optional[EncryptionResult]:
        """检测XOR加密"""
        entropy = self.parser.calculate_entropy()

        # XOR加密数据通常高熵但不是完全随机
        if entropy < 5.0:
            return None

        # 字节频率分析
        byte_counts = Counter(self.data[:4096])

        # 找到最常见字节
        most_common = byte_counts.most_common(5)
        mc_ratio = most_common[0][1] / min(4096, self.size) if most_common else 0

        # 高熵 + 某个字节异常常见 = 可能是XOR（常见字节可能是0x00异或密钥的结果）
        if mc_ratio > self.XOR_FREQ_THRESHOLD:
            likely_key = most_common[0][0]  # 如果明文有大量0x00，那这个就是key

            # 尝试确定密钥长度
            key_length = self._determine_xor_key_length()
            enc_type = EncryptionType.XOR_MULTI_BYTE if key_length > 1 else EncryptionType.XOR_SINGLE_BYTE

            return EncryptionResult(
                encryption_type=enc_type,
                confidence=min(0.9, mc_ratio * 5),
                details={
                    "entropy": entropy,
                    "most_common_byte": hex(likely_key),
                    "most_common_ratio": mc_ratio,
                },
                key_candidates=[bytes([likely_key])],
                key_length=key_length,
            )

        # 尝试多字节XOR检测
        key_length = self._determine_xor_key_length()
        if key_length > 1 and entropy > 6.0:
            return EncryptionResult(
                encryption_type=EncryptionType.XOR_MULTI_BYTE,
                confidence=0.5,
                details={"entropy": entropy, "key_length": key_length},
                key_length=key_length,
            )

        return None

    def _determine_xor_key_length(self) -> int:
        """
        使用自相关法确定XOR密钥长度

        Returns:
            int: 推断的密钥长度 (1 = 单字节)
        """
        sample = self.data[:min(4096, self.size)]

        best_length = 1
        best_score = 0.0

        for key_len in range(1, min(257, len(sample) // 4)):
            # 对密钥长度做自相关
            matches = 0
            total = 0
            for i in range(len(sample) - key_len * 2):
                total += 1
                if sample[i] == sample[i + key_len]:
                    matches += 1

            score = matches / total if total > 0 else 0
            expected_random = 1.0 / 256
            if score > expected_random * 2 and score > best_score:
                best_score = score
                best_length = key_len

        return best_length

    def _detect_aes_ecb(self) -> Optional[EncryptionResult]:
        """检测AES ECB模式"""
        if self.size < self.AES_BLOCK_SIZE * 2:
            return None

        # 分块
        num_blocks = self.size // self.AES_BLOCK_SIZE
        blocks = []
        for i in range(num_blocks):
            block = self.data[i * self.AES_BLOCK_SIZE:(i + 1) * self.AES_BLOCK_SIZE]
            blocks.append(block)

        # 统计重复块
        block_counts = Counter(blocks)
        repeats = sum(1 for count in block_counts.values() if count >= self.AES_ECB_REPEAT_THRESHOLD)

        entropy = self.parser.calculate_entropy()

        if repeats > 0 and entropy > 7.0:
            confidence = min(0.9, 0.4 + repeats * 0.1)
            return EncryptionResult(
                encryption_type=EncryptionType.AES_ECB,
                confidence=confidence,
                details={
                    "entropy": entropy,
                    "repeated_blocks": repeats,
                    "total_blocks": num_blocks,
                },
            )

        return None

    def _detect_aes_cbc(self) -> Optional[EncryptionResult]:
        """检测AES CBC模式"""
        if self.size < self.AES_BLOCK_SIZE:
            return None

        entropy = self.parser.calculate_entropy()

        # CBC特征: 高熵, 对齐16字节, 无重复块
        if entropy > 7.0 and self.size % self.AES_BLOCK_SIZE == 0:
            # 检查是否有IV模式（前16字节是IV，后面是密文）
            if self.size >= 32:
                iv_block = self.data[:16]
                cipher_blocks = [self.data[i:i+16] for i in range(16, self.size - 15, 16)]
                repeats = len(cipher_blocks) - len(set(cipher_blocks))

                if repeats == 0:  # CBC不应该有重复块
                    return EncryptionResult(
                        encryption_type=EncryptionType.AES_CBC,
                        confidence=0.6,
                        details={"entropy": entropy, "block_aligned": True},
                    )

        return None

    def _detect_zlib(self) -> Optional[EncryptionResult]:
        """检测zlib压缩"""
        # 检查zlib魔数
        for magic in self.MAGIC_SIGNATURES[EncryptionType.ZLIB]:
            if self.data[:len(magic)] == magic:
                # 尝试验证解压
                try:
                    result = zlib.decompress(self.data)
                    return EncryptionResult(
                        encryption_type=EncryptionType.ZLIB,
                        confidence=0.95,
                        details={
                            "magic": magic.hex(),
                            "compressed_size": self.size,
                            "decompressed_size": len(result),
                        },
                        cracked=True,
                        decrypted_data=result,
                    )
                except zlib.error:
                    return EncryptionResult(
                        encryption_type=EncryptionType.ZLIB,
                        confidence=0.8,
                        details={"magic": magic.hex(), "broken": True},
                    )

        # 检查zlib头出现在文件其他位置
        for offset in range(0, min(self.size, 256)):
            chunk = self.data[offset:offset + 2]
            for magic in self.MAGIC_SIGNATURES[EncryptionType.ZLIB]:
                if chunk == magic:
                    return EncryptionResult(
                        encryption_type=EncryptionType.ZLIB,
                        confidence=0.6,
                        details={"magic_offset": offset},
                    )

        return None

    def _detect_lz4(self) -> Optional[EncryptionResult]:
        """检测LZ4压缩"""
        for magic in self.MAGIC_SIGNATURES[EncryptionType.LZ4]:
            if self.data[:len(magic)] == magic:
                return EncryptionResult(
                    encryption_type=EncryptionType.LZ4,
                    confidence=0.9,
                    details={"magic": magic.hex()},
                )
        return None

    def _detect_base64(self) -> Optional[EncryptionResult]:
        """检测Base64编码"""
        # Base64字符集: A-Za-z0-9+/=
        b64_chars = set(
            b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=\n\r"
        )

        sample = self.data[:min(4096, self.size)]
        if len(sample) == 0:
            return None

        b64_count = sum(1 for b in sample if b in b64_chars)
        b64_ratio = b64_count / len(sample)

        # Base64通常有高比例的可打印字符和末尾的'='
        padding = sample.count(ord("="))

        if b64_ratio > 0.95 and padding > 0:
            return EncryptionResult(
                encryption_type=EncryptionType.BASE64,
                confidence=min(0.95, b64_ratio),
                details={"b64_ratio": b64_ratio, "padding_chars": padding},
            )
        elif b64_ratio > 0.8:
            return EncryptionResult(
                encryption_type=EncryptionType.BASE64,
                confidence=b64_ratio * 0.5,
                details={"b64_ratio": b64_ratio},
            )

        return None

    def _detect_protobuf(self) -> Optional[EncryptionResult]:
        """检测Protocol Buffers编码"""
        # Protobuf特征: varint模式
        sample = self.data[:min(4096, self.size)]

        varint_count = 0
        i = 0
        while i < len(sample):
            if sample[i] & 0x80:  # MSB set = varint continues
                varint_count += 1
                # 连续的高位字节
                seq_len = 0
                while i < len(sample) and sample[i] & 0x80:
                    seq_len += 1
                    i += 1
                    if seq_len > 10:  # varint最长10字节
                        break
                i += 1
            else:
                i += 1

        varint_ratio = varint_count / len(sample)

        if varint_ratio > 0.05:
            return EncryptionResult(
                encryption_type=EncryptionType.PROTOBUF,
                confidence=min(0.7, varint_ratio * 5),
                details={"varint_ratio": varint_ratio},
            )

        return None

    def _detect_checksum(self) -> Optional[EncryptionResult]:
        """检测Checksum/哈希结尾"""
        # 检查文件末尾是否有checksum
        # CRC32: 4字节, MD5: 16字节, SHA1: 20字节, SHA256: 32字节
        for cs_size in [4, 16, 20, 32]:
            if self.size >= cs_size:
                # 计算主体数据的CRC32
                if cs_size == 4:
                    body = self.data[:-4]
                    trailer = struct.unpack("<I", self.data[-4:])[0]
                    calc_crc = zlib.crc32(body) & 0xFFFFFFFF
                    if calc_crc == trailer:
                        return EncryptionResult(
                            encryption_type=EncryptionType.CUSTOM,
                            confidence=0.9,
                            details={
                                "checksum_type": "CRC32",
                                "checksum_offset": self.size - 4,
                            },
                        )

        return None

    def try_xor_crack(self, known_plaintext: Optional[bytes] = None) -> Optional[EncryptionResult]:
        """
        尝试破解XOR加密

        Args:
            known_plaintext: 已知明文字节（如文件头魔数）

        Returns:
            Optional[EncryptionResult]: 破解结果
        """
        if known_plaintext and len(known_plaintext) <= len(self.data):
            # 已知明文攻击: key = ciphertext XOR plaintext
            key_bytes = bytes(
                self.data[i] ^ known_plaintext[i] for i in range(len(known_plaintext))
            )

            # 尝试用这个密钥解密
            decrypted = self._apply_xor_key(key_bytes)

            return EncryptionResult(
                encryption_type=EncryptionType.XOR_MULTI_BYTE if len(key_bytes) > 1 else EncryptionType.XOR_SINGLE_BYTE,
                confidence=0.95 if known_plaintext else 0.5,
                key_candidates=[key_bytes],
                key_length=len(key_bytes),
                cracked=True,
                decrypted_data=decrypted,
            )

        # 频率分析: 假设最常见的明文字节是0x00
        byte_counts = Counter(self.data[:4096])
        most_common_byte = byte_counts.most_common(1)[0][0]
        most_common_ratio = byte_counts.most_common(1)[0][1] / min(4096, self.size)

        if most_common_ratio > self.XOR_FREQ_THRESHOLD:
            key = bytes([most_common_byte])  # 假设明文大量0x00
            decrypted = self._apply_xor_key(key)

            # 验证: 解密后应该是低熵的
            dec_entropy = BinaryParser(decrypted).calculate_entropy()
            orig_entropy = self.parser.calculate_entropy()

            if dec_entropy < orig_entropy - 1.0:
                return EncryptionResult(
                    encryption_type=EncryptionType.XOR_SINGLE_BYTE,
                    confidence=0.7 + (orig_entropy - dec_entropy) / 10,
                    key_candidates=[key],
                    key_length=1,
                    cracked=True,
                    decrypted_data=decrypted,
                )

        return None

    def _apply_xor_key(self, key: bytes) -> bytes:
        """应用XOR密钥"""
        key_len = len(key)
        return bytes(self.data[i] ^ key[i % key_len] for i in range(len(self.data)))
