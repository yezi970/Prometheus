"""
Prometheus 二进制解析器 — 高速存档结构分析
=================================================
支持: 字节级解析、字段边界识别、类型推断、大小端自适应
"""
import struct
import math
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple, BinaryIO
from dataclasses import dataclass, field
import numpy as np


class FieldType(Enum):
    """推断的字段类型"""
    UNKNOWN = "unknown"
    INT8 = "int8"
    UINT8 = "uint8"
    INT16 = "int16"
    UINT16 = "uint16"
    INT32 = "int32"
    UINT32 = "uint32"
    INT64 = "int64"
    UINT64 = "uint64"
    FLOAT32 = "float32"
    FLOAT64 = "float64"
    BOOL = "bool"
    STRING_ASCII = "string_ascii"
    STRING_UTF8 = "string_utf8"
    STRING_UTF16 = "string_utf16"
    BYTES = "bytes"
    GUID = "guid"  # 16字节GUID
    ARRAY = "array"
    STRUCT = "struct"
    ENUM = "enum"
    FLAGS = "flags"
    CHECKSUM = "checksum"  # CRC/MD5等
    PADDING = "padding"
    POINTER = "pointer"


@dataclass
class FieldHint:
    """字段提示信息"""
    offset: int
    size: int
    field_type: FieldType = FieldType.UNKNOWN
    name: str = ""
    description: str = ""
    confidence: float = 0.0  # 0.0-1.0
    sample_value: Any = None
    endian: str = "little"  # little/big
    is_array: bool = False
    array_count: int = 0
    array_element_size: int = 0
    parent_struct: Optional[str] = None
    flags: Dict[str, bool] = field(default_factory=dict)


@dataclass
class ParsedField:
    """解析后的字段"""
    hint: FieldHint
    raw_bytes: bytes
    parsed_value: Any
    validation_passed: bool = True
    validation_message: str = ""


@dataclass
class StructureBlock:
    """结构体块"""
    name: str
    offset: int
    size: int
    fields: List[ParsedField]
    is_repeating: bool = False
    repeat_count: int = 1
    repeat_stride: int = 0


class BinaryParser:
    """二进制存档解析器"""

    # 类型推断阈�?
    STRING_MIN_LENGTH = 3
    STRING_ASCII_THRESHOLD = 0.85  # ASCII字符比例阈值
    GUID_SIZE = 16
    CHECKSUM_SIZES = {4, 16, 20, 32, 64}  # CRC32/MD5/SHA1/SHA256/SHA512

    def __init__(self, data: bytes, endian: str = "little"):
        self.data = data
        self.size = len(data)
        self.endian = endian
        self._offset = 0
        self._fields: List[ParsedField] = []
        self._structures: List[StructureBlock] = []

    @classmethod
    def from_file(cls, filepath: str, endian: str = "little") -> "BinaryParser":
        """从文件创建解析器"""
        with open(filepath, "rb") as f:
            data = f.read()
        return cls(data, endian)

    def read_bytes(self, count: int) -> bytes:
        """读取指定字节数"""
        if self._offset + count > self.size:
            raise ValueError(f"读取越界: offset={self._offset}, count={count}, size={self.size}")
        result = self.data[self._offset:self._offset + count]
        self._offset += count
        return result

    def peek_bytes(self, count: int) -> bytes:
        """预览字节（不移动指针）"""
        if self._offset + count > self.size:
            return self.data[self._offset:]
        return self.data[self._offset:self._offset + count]

    def read_int8(self) -> int:
        return struct.unpack("b", self.read_bytes(1))[0]

    def read_uint8(self) -> int:
        return struct.unpack("B", self.read_bytes(1))[0]

    def read_int16(self) -> int:
        fmt = "<h" if self.endian == "little" else ">h"
        return struct.unpack(fmt, self.read_bytes(2))[0]

    def read_uint16(self) -> int:
        fmt = "<H" if self.endian == "little" else ">H"
        return struct.unpack(fmt, self.read_bytes(2))[0]

    def read_int32(self) -> int:
        fmt = "<i" if self.endian == "little" else ">i"
        return struct.unpack(fmt, self.read_bytes(4))[0]

    def read_uint32(self) -> int:
        fmt = "<I" if self.endian == "little" else ">I"
        return struct.unpack(fmt, self.read_bytes(4))[0]

    def read_int64(self) -> int:
        fmt = "<q" if self.endian == "little" else ">q"
        return struct.unpack(fmt, self.read_bytes(8))[0]

    def read_uint64(self) -> int:
        fmt = "<Q" if self.endian == "little" else ">Q"
        return struct.unpack(fmt, self.read_bytes(8))[0]

    def read_float32(self) -> float:
        fmt = "<f" if self.endian == "little" else ">f"
        return struct.unpack(fmt, self.read_bytes(4))[0]

    def read_float64(self) -> float:
        fmt = "<d" if self.endian == "little" else ">d"
        return struct.unpack(fmt, self.read_bytes(8))[0]

    def read_string_ascii(self, max_length: int = 256) -> str:
        """读取ASCII字符串（以null结尾或达到最大长度）"""
        result = bytearray()
        for _ in range(max_length):
            if self._offset >= self.size:
                break
            byte = self.data[self._offset]
            self._offset += 1
            if byte == 0:
                break
            if byte < 0x20 or byte > 0x7E:
                # 不是可打印ASCII，回退
                self._offset -= 1
                break
            result.append(byte)
        return result.decode("ascii", errors="replace")

    def infer_type_at(self, offset: int, lookahead: int = 64) -> List[FieldHint]:
        """
        推断指定位置的字段类型

        Args:
            offset: 起始偏移
            lookahead: 前瞻字节数

        Returns:
            List[FieldHint]: 可能的字段类型列表，按置信度排序
        """
        if offset + lookahead > self.size:
            lookahead = self.size - offset
        if lookahead < 1:
            return []

        chunk = self.data[offset:offset + lookahead]
        hints: List[FieldHint] = []

        # 检查ASCII字符�?
        ascii_count = sum(1 for b in chunk if 0x20 <= b <= 0x7E)
        ascii_ratio = ascii_count / len(chunk) if chunk else 0

        # 字符串检测
        if len(chunk) >= self.STRING_MIN_LENGTH and ascii_ratio >= self.STRING_ASCII_THRESHOLD:
            # 找字符串结束位置
            end = 0
            for i, b in enumerate(chunk):
                if b == 0:
                    end = i
                    break
                if b < 0x20 or b > 0x7E:
                    end = i
                    break
            if end >= self.STRING_MIN_LENGTH:
                hints.append(FieldHint(
                    offset=offset, size=end + 1,
                    field_type=FieldType.STRING_ASCII,
                    confidence=min(ascii_ratio, 0.95),
                    sample_value=chunk[:end].decode("ascii", errors="replace"),
                ))

        # 数值类型检�?
        if len(chunk) >= 4:
            # 32位整数
            val_le = struct.unpack("<i", chunk[:4])[0]
            val_be = struct.unpack(">i", chunk[:4])[0]

            # 小值更容易是偏移量/计数
            if abs(val_le) < 1000000:
                hints.append(FieldHint(
                    offset=offset, size=4,
                    field_type=FieldType.INT32,
                    confidence=0.7 if abs(val_le) < 10000 else 0.4,
                    sample_value=val_le,
                    endian="little",
                ))

        if len(chunk) >= 8:
            val_le = struct.unpack("<q", chunk[:8])[0]
            if abs(val_le) < 1000000000:
                hints.append(FieldHint(
                    offset=offset, size=8,
                    field_type=FieldType.INT64,
                    confidence=0.5 if abs(val_le) < 100000 else 0.3,
                    sample_value=val_le,
                    endian="little",
                ))

        # 浮点数检�?
        if len(chunk) >= 4:
            try:
                fval = struct.unpack("<f", chunk[:4])[0]
                if math.isfinite(fval) and abs(fval) < 1e10 and abs(fval) > 1e-10:
                    hints.append(FieldHint(
                        offset=offset, size=4,
                        field_type=FieldType.FLOAT32,
                        confidence=0.6 if 0.001 < abs(fval) < 10000 else 0.3,
                        sample_value=fval,
                    ))
            except (struct.error, OverflowError):
                pass

        # 填充/全零检�?
        if all(b == 0 for b in chunk[:min(8, len(chunk))]):
            hints.append(FieldHint(
                offset=offset, size=8,
                field_type=FieldType.PADDING,
                confidence=0.8,
            ))

        # 排序: 置信度降序
        hints.sort(key=lambda h: h.confidence, reverse=True)
        return hints

    def scan_fields(self, region_start: int = 0, region_end: int = -1) -> List[ParsedField]:
        """
        扫描解析区域内所有字段

        Args:
            region_start: 区域起始
            region_end: 区域结束(-1为到末尾)

        Returns:
            List[ParsedField]: 解析出的字段列表
        """
        if region_end < 0:
            region_end = self.size

        fields = []
        offset = region_start

        while offset < region_end:
            hints = self.infer_type_at(offset)

            if not hints:
                # 无法推断, 读取1字节继续
                raw = self.data[offset:offset + 1]
                fields.append(ParsedField(
                    hint=FieldHint(offset=offset, size=1, field_type=FieldType.UNKNOWN),
                    raw_bytes=raw,
                    parsed_value=raw.hex(),
                ))
                offset += 1
                continue

            best = hints[0]
            if best.confidence > 0.3:
                raw = self.data[best.offset:best.offset + best.size]
                fields.append(ParsedField(
                    hint=best,
                    raw_bytes=raw,
                    parsed_value=best.sample_value,
                ))
                offset = best.offset + best.size
            else:
                raw = self.data[offset:offset + 1]
                fields.append(ParsedField(
                    hint=FieldHint(offset=offset, size=1, field_type=FieldType.UNKNOWN),
                    raw_bytes=raw,
                    parsed_value=raw.hex(),
                ))
                offset += 1

        return fields

    def find_known_patterns(self) -> List[Dict[str, Any]]:
        """
        查找已知数据模式（GUID、版本号、魔数、时间戳等）

        Returns:
            List[Dict]: 发现的模式列表
        """
        patterns = []

        # 扫描GUID模式 (16字节对齐的高熵块)
        for offset in range(0, self.size - 15, 16):
            chunk = self.data[offset:offset + 16]
            # GUID通常有特定格式: 前4字节变化，后12字节相对固定
            if self._looks_like_guid(chunk):
                patterns.append({
                    "type": "guid",
                    "offset": offset,
                    "size": 16,
                    "value": chunk.hex(),
                })

        # 扫描版本�?
        for offset in range(0, min(256, self.size - 4)):
            val = struct.unpack("<I", self.data[offset:offset + 4])[0]
            # 版本号通常是小正整数 (1-1000)
            if 1 <= val <= 1000 and self._is_likely_version_offset(offset):
                patterns.append({
                    "type": "version",
                    "offset": offset,
                    "size": 4,
                    "value": val,
                })

        # 扫描Unix时间�?(1970-2100范围)
        for offset in range(0, self.size - 7, 4):
            ts = struct.unpack("<I", self.data[offset:offset + 4])[0]
            if 0x00000000 < ts < 0xFFFFFFFF:
                # 合理的时间戳范围: 2020-2050
                if 1577836800 < ts < 2524608000:
                    patterns.append({
                        "type": "timestamp",
                        "offset": offset,
                        "size": 4,
                        "value": ts,
                        "confidence": 0.5,
                    })

        return patterns

    def _looks_like_guid(self, chunk: bytes) -> bool:
        """检查是否像GUID格式"""
        if len(chunk) != 16:
            return False
        # GUID特征: 非全0, 非全FF, 有一定的结构
        if chunk == b"\x00" * 16 or chunk == b"\xff" * 16:
            return False
        # 检查是否是合理的GUID结构（包含版本�?）
        # GUID第7字节的高4位通常是版本号(1-5)
        version_nibble = (chunk[7] >> 4) & 0xF
        if version_nibble not in (1, 2, 3, 4, 5, 0):
            return False
        return True

    def _is_likely_version_offset(self, offset: int) -> bool:
        """检查offset是否在版本号常见位�?"""
        # 版本号通常在文件头部的固定位置，或者被0包围
        if offset < 64:
            return True
        # 检查前后是否为0（表示结构中的独立字段）
        before_zero = offset == 0 or self.data[offset - 1] == 0
        after_zero = offset + 4 >= self.size or self.data[offset + 4] == 0
        return before_zero or after_zero

    def calculate_entropy(self, start: int = 0, end: int = -1) -> float:
        """
        计算区域的香农熵

        Args:
            start: 起始偏移
            end: 结束偏移

        Returns:
            float: 熵值 (0.0-8.0)
        """
        if end < 0:
            end = self.size
        chunk = self.data[start:end]
        if not chunk:
            return 0.0

        counts = np.zeros(256, dtype=np.float64)
        for b in chunk:
            counts[b] += 1

        probs = counts / len(chunk)
        probs = probs[probs > 0]  # 过滤零概率

        entropy = -np.sum(probs * np.log2(probs))
        return float(entropy)

    def get_structure_summary(self) -> Dict[str, Any]:
        """获取文件结构摘要"""
        return {
            "total_size": self.size,
            "fields_found": len(self._fields),
            "structures_found": len(self._structures),
            "entropy": self.calculate_entropy(),
            "known_patterns": len(self.find_known_patterns()),
            "endian": self.endian,
        }
