"""
Prometheus 存档扫描器 — 自动发现游戏存档文件
=================================================
支持: 路径扫描、格式识别、引擎匹配、加密预判
"""
import os
import re
import json
import struct
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field
from enum import Enum

from .config import get_config


class SaveType(Enum):
    """存档类型"""
    BINARY = "binary"
    JSON = "json"
    XML = "xml"
    SQLITE = "sqlite"
    ENCRYPTED = "encrypted"
    COMPRESSED = "compressed"
    CUSTOM = "custom"
    UNKNOWN = "unknown"


@dataclass
class SaveFile:
    """存档文件描述"""
    path: str
    filename: str
    extension: str
    size: int
    engine: Optional[str] = None
    engine_confidence: float = 0.0
    save_type: SaveType = SaveType.UNKNOWN
    encryption_hint: Optional[str] = None
    magic_bytes: Optional[str] = None
    entropy: Optional[float] = None
    game_name: Optional[str] = None
    is_backup: bool = False
    modified_time: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class SaveScanner:
    """存档文件扫描器"""

    # 已知游戏存档路径模式
    SAVE_PATH_PATTERNS = [
        # Unreal Engine
        r".+[/\\]Saved[/\\]SaveGames[/\\].+",
        r".+[/\\]Documents[/\\][Mm]y[ _]Games[/\\].+[/\\].+",
        # Unity
        r".+[/\\]AppData[/\\]LocalLow[/\\].+[/\\].+[/\\].+",
        r".+[/\\]AppData[/\\]Local[/\\].+[/\\]Saves[/\\].+",
        # Godot
        r".+[/\\]app_userdata[/\\].+[/\\]saves[/\\].+",
        r".+[/\\]app_userdata[/\\].+[/\\].+",
        # General
        r".+[/\\]saves?[/\\].+",
        r".+[/\\]Saves?[/\\].+",
        r".+[/\\]savegames?[/\\].+",
        r".+[/\\]SaveGames?[/\\].+",
    ]

    # 存档扩展名
    SAVE_EXTENSIONS = {
        ".sav", ".save", ".dat", ".bin", ".json", ".xml",
        ".es3", ".fwl", ".db", ".sqlite", ".ue4save", ".ue5save",
        ".tres", ".tscn", ".res", ".csf", ".hl2", ".ttp", ".map",
    }

    # 备份文件模式
    BACKUP_PATTERNS = [
        re.compile(r".+\.bak\d*$", re.IGNORECASE),
        re.compile(r".+\.backup\d*$", re.IGNORECASE),
        re.compile(r".+_backup.*$", re.IGNORECASE),
        re.compile(r".+\.old$", re.IGNORECASE),
        re.compile(r".+\.prev$", re.IGNORECASE),
    ]

    # JSON魔数
    JSON_MAGIC = {b"{", b"["}
    # XML魔数
    XML_MAGIC = {b"<?xml", b"<xml"}
    # SQLite魔数
    SQLITE_MAGIC = b"SQLite format 3\x00"

    def __init__(self):
        self.config = get_config()
        self._scanned_count = 0

    def scan_directory(self, directory: str, recursive: bool = True) -> List[SaveFile]:
        """
        扫描目录查找存档文件

        Args:
            directory: 目标目录
            recursive: 是否递归扫描

        Returns:
            List[SaveFile]: 发现的存档文件列表
        """
        saves: List[SaveFile] = []
        path = Path(directory)

        if not path.exists():
            return saves

        pattern = "**/*" if recursive else "*"
        for filepath in path.glob(pattern):
            if not filepath.is_file():
                continue

            ext = filepath.suffix.lower()
            if ext not in self.SAVE_EXTENSIONS and ext not in (".zip", ".rar", ".7z"):
                continue

            save = self._analyze_file(filepath)
            if save:
                saves.append(save)
                self._scanned_count += 1

        return saves

    def scan_multiple(self, directories: List[str], recursive: bool = True) -> List[SaveFile]:
        """扫描多个目录"""
        all_saves = []
        for directory in directories:
            all_saves.extend(self.scan_directory(directory, recursive))
        return all_saves

    def scan_wine_prefix(self, prefix_path: str, game_name: str = None) -> List[SaveFile]:
        """
        扫描Wine/Proton前缀中的存档

        Args:
            prefix_path: Wine prefix路径
            game_name: 游戏名称（可选，缩小搜索范围）

        Returns:
            List[SaveFile]: 发现的存档
        """
        saves = []

        # Wine prefix中的常见存档路径
        save_paths = [
            Path(prefix_path) / "drive_c" / "users" / "steamuser" / "AppData" / "Local",
            Path(prefix_path) / "drive_c" / "users" / "steamuser" / "AppData" / "LocalLow",
            Path(prefix_path) / "drive_c" / "users" / "steamuser" / "AppData" / "Roaming",
            Path(prefix_path) / "drive_c" / "users" / "steamuser" / "Documents",
            Path(prefix_path) / "drive_c" / "users" / "steamuser" / "Saved Games",
        ]

        for sp in save_paths:
            if sp.exists():
                if game_name:
                    # 查找游戏名相关的子目录
                    for subdir in sp.iterdir():
                        if subdir.is_dir() and game_name.lower() in subdir.name.lower():
                            saves.extend(self.scan_directory(str(subdir), recursive=True))
                else:
                    saves.extend(self.scan_directory(str(sp), recursive=True))

        return saves

    def scan_steam_userdata(self, steam_path: str) -> List[SaveFile]:
        """
        扫描Steam userdata目录

        Args:
            steam_path: Steam安装目录

        Returns:
            List[SaveFile]: 发现的存档
        """
        saves = []
        userdata = Path(steam_path) / "userdata"

        if not userdata.exists():
            return saves

        for user_dir in userdata.iterdir():
            if not user_dir.is_dir():
                continue
            for game_dir in user_dir.iterdir():
                if game_dir.is_dir() and game_dir.name.isdigit():
                    # Steam游戏存档通常在 remote/ 子目录
                    remote = game_dir / "remote"
                    if remote.exists():
                        saves.extend(self.scan_directory(str(remote), recursive=False))
                    saves.extend(self.scan_directory(str(game_dir), recursive=False))

        return saves

    def _analyze_file(self, filepath: Path) -> Optional[SaveFile]:
        """分析单个文件"""
        try:
            stat = filepath.stat()
            size = stat.st_size
            mtime = stat.st_mtime
        except (OSError, PermissionError):
            return None

        # 跳过空文件和过大文件
        if size == 0 or size > self.config.binary_max_file_size:
            return None

        # 检查是否为备份文件
        is_backup = any(pattern.match(filepath.name) for pattern in self.BACKUP_PATTERNS)

        ext = filepath.suffix.lower()

        # 读取文件头魔数
        magic = self._read_magic(filepath)

        # 确定存档类型
        save_type = self._determine_save_type(ext, magic, filepath)

        # 尝试匹配引擎
        engine, engine_conf = self._match_engine(ext, magic)

        # 尝试匹配游戏
        game_name = self._match_game(filepath)

        save = SaveFile(
            path=str(filepath),
            filename=filepath.name,
            extension=ext,
            size=size,
            engine=engine,
            engine_confidence=engine_conf,
            save_type=save_type,
            magic_bytes=magic.hex()[:32] if magic else None,
            game_name=game_name,
            is_backup=is_backup,
            modified_time=mtime,
        )

        return save

    def _read_magic(self, filepath: Path, size: int = 32) -> bytes:
        """读取文件头魔数"""
        try:
            with open(filepath, "rb") as f:
                return f.read(size)
        except (OSError, PermissionError):
            return b""

    def _determine_save_type(self, ext: str, magic: bytes, filepath: Path) -> SaveType:
        """判断存档类型"""
        if not magic:
            return SaveType.UNKNOWN

        # JSON
        if magic[:1] in self.JSON_MAGIC or ext == ".json":
            return SaveType.JSON

        # XML
        if any(magic.startswith(m) for m in self.XML_MAGIC) or ext == ".xml":
            return SaveType.XML

        # SQLite
        if magic[:16] == self.SQLITE_MAGIC or ext in (".db", ".sqlite"):
            return SaveType.SQLITE

        # 二进制文件进一步分析
        entropy = self._quick_entropy(magic[:256] if len(magic) >= 256 else magic)

        # 高熵 = 可能是加密/压缩
        if entropy > 7.0:
            # 检查zlib头
            if magic[:2] in (b"\x78\x01", b"\x78\x9C", b"\x78\xDA"):
                return SaveType.COMPRESSED
            return SaveType.ENCRYPTED

        return SaveType.BINARY

    def _match_engine(self, ext: str, magic: bytes) -> tuple:
        """匹配游戏引擎"""
        engines = self.config.get_all_engines()

        for engine_id, engine_info in engines.items():
            if engine_id == "generic":
                continue

            # 检查扩展名匹配
            if ext in engine_info.get("save_extensions", []):
                # 检查魔数匹配
                signatures = engine_info.get("save_signatures", [])
                for sig in signatures:
                    sig_bytes = bytes.fromhex(sig["magic"]) if all(
                        c in "0123456789ABCDEFabcdef" for c in sig["magic"]
                    ) else sig["magic"].encode()
                    if magic[:len(sig_bytes)] == sig_bytes:
                        return engine_id, 0.9

                # 扩展名匹配但魔数不匹配
                return engine_id, 0.4

        return None, 0.0

    def _match_game(self, filepath: Path) -> Optional[str]:
        """通过路径匹配游戏名称"""
        path_str = str(filepath).lower()

        for game in self.config.get_all_games():
            game_name = game["name"].lower()
            if game_name.replace(" ", "") in path_str.replace(" ", ""):
                return game["name"]

        return None

    def _quick_entropy(self, data: bytes) -> float:
        """快速估算熵值"""
        if not data:
            return 0.0

        counts = {}
        for b in data:
            counts[b] = counts.get(b, 0) + 1

        n = len(data)
        import math
        entropy = 0.0
        for count in counts.values():
            p = count / n
            entropy -= p * math.log2(p)

        return entropy

    def get_engine_summary(self, saves: List[SaveFile]) -> Dict[str, int]:
        """获取引擎分布摘要"""
        summary: Dict[str, int] = {}
        for save in saves:
            engine = save.engine or "unknown"
            summary[engine] = summary.get(engine, 0) + 1
        return summary

    def get_type_summary(self, saves: List[SaveFile]) -> Dict[str, int]:
        """获取存档类型分布"""
        summary: Dict[str, int] = {}
        for save in saves:
            st = save.save_type.value
            summary[st] = summary.get(st, 0) + 1
        return summary
