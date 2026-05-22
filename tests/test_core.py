"""
Prometheus 测试套件
====================
覆盖: DAG引擎、二进制解析、加密检测、存档扫描、知识库、各Agent
"""
import os
import struct
import pytest
import tempfile
import json
from pathlib import Path

# 添加项目根目录
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestDAGEngine:
    """DAG引擎测试"""

    def test_add_node(self):
        from core.dag_engine import DAGEngine, TaskNode
        engine = DAGEngine()
        node = TaskNode(
            task_id="test1",
            name="测试任务",
            layer=0,
            handler=lambda ctx: {"result": "ok"},
        )
        engine.add_node(node)
        assert "test1" in engine.nodes

    def test_simple_pipeline(self):
        from core.dag_engine import DAGEngine, TaskNode
        engine = DAGEngine()

        def task_a(ctx):
            return {"a": 1}

        def task_b(ctx):
            a_val = ctx.get("task_a", {}).get("a", 0)
            return {"b": a_val + 1}

        engine.add_nodes([
            TaskNode("task_a", "A", 0, task_a),
            TaskNode("task_b", "B", 1, task_b, dependencies=["task_a"]),
        ])

        result = engine.execute()
        assert result.success
        assert result.task_results["task_a"]["a"] == 1
        assert result.task_results["task_b"]["b"] == 2

    def test_parallel_execution(self):
        from core.dag_engine import DAGEngine, TaskNode
        import time
        engine = DAGEngine(max_workers=4)

        def slow(ctx):
            time.sleep(0.1)
            return {"done": True}

        nodes = [
            TaskNode(f"task_{i}", f"T{i}", 1, slow, dependencies=["root"])
            for i in range(4)
        ]
        root = TaskNode("root", "Root", 0, lambda ctx: {"start": True})
        engine.add_node(root)
        engine.add_nodes(nodes)

        start = time.time()
        result = engine.execute()
        elapsed = time.time() - start

        assert result.success
        # 4个任务并行应远小于顺序执行时间(0.4s)
        assert elapsed < 0.3

    def test_validation_cycle_detection(self):
        from core.dag_engine import DAGEngine, TaskNode
        engine = DAGEngine()
        engine.add_nodes([
            TaskNode("a", "A", 0, lambda c: {}, dependencies=["b"]),
            TaskNode("b", "B", 1, lambda c: {}, dependencies=["a"]),
        ])
        valid, errors = engine.validate()
        assert not valid
        assert len(errors) > 0

    def test_mermaid_output(self):
        from core.dag_engine import DAGEngine, TaskNode
        engine = DAGEngine()
        engine.add_nodes([
            TaskNode("a", "A", 0, lambda c: {}),
            TaskNode("b", "B", 1, lambda c: {}, dependencies=["a"]),
        ])
        mermaid = engine.to_mermaid()
        assert "```mermaid" in mermaid
        assert "a --> b" in mermaid


class TestBinaryParser:
    """二进制解析器测试"""

    def test_read_int32_le(self):
        from core.binary_parser import BinaryParser
        data = struct.pack("<i", 42)
        parser = BinaryParser(data, "little")
        assert parser.read_int32() == 42

    def test_read_float32(self):
        from core.binary_parser import BinaryParser
        data = struct.pack("<f", 3.14)
        parser = BinaryParser(data, "little")
        assert abs(parser.read_float32() - 3.14) < 0.001

    def test_read_string_ascii(self):
        from core.binary_parser import BinaryParser
        data = b"Hello\x00World"
        parser = BinaryParser(data)
        assert parser.read_string_ascii() == "Hello"

    def test_entropy_calculation(self):
        from core.binary_parser import BinaryParser
        # 全零数据 = 最低熵
        zero_data = b"\x00" * 256
        parser = BinaryParser(zero_data)
        assert parser.calculate_entropy() == 0.0

        # 随机数据 = 高熵
        import random
        random_data = bytes(random.randint(0, 255) for _ in range(1024))
        parser = BinaryParser(random_data)
        entropy = parser.calculate_entropy()
        assert entropy > 6.0

    def test_infer_type_ascii_string(self):
        from core.binary_parser import BinaryParser, FieldType
        data = b"PlayerSave\x00\x00\x00\x00\x01\x00\x00\x00"
        parser = BinaryParser(data)
        hints = parser.infer_type_at(0)
        # 应该检测到ASCII字符串
        string_hints = [h for h in hints if h.field_type == FieldType.STRING_ASCII]
        assert len(string_hints) > 0

    def test_find_known_patterns(self):
        from core.binary_parser import BinaryParser
        # 构造一个包含版本号和GUID的数据
        data = (
            struct.pack("<I", 5) +  # 版本号
            b"\x00" * 12 +
            bytes([0x00] * 6 + [0x40] + [0x00] * 9)  # GUID-like
        )
        parser = BinaryParser(data)
        patterns = parser.find_known_patterns()
        version_patterns = [p for p in patterns if p.get("type") == "version"]
        assert len(version_patterns) > 0


class TestEncryptionDetector:
    """加密检测器测试"""

    def test_detect_plaintext(self):
        from core.encryption_detector import EncryptionDetector, EncryptionType
        data = b'{"health": 100, "gold": 500}\n' * 10
        detector = EncryptionDetector(data)
        result = detector.detect_best()
        assert result.encryption_type == EncryptionType.NONE

    def test_detect_zlib(self):
        from core.encryption_detector import EncryptionDetector, EncryptionType
        import zlib
        plaintext = b"hello world " * 100
        compressed = zlib.compress(plaintext)
        detector = EncryptionDetector(compressed)
        result = detector.detect_best()
        assert result.encryption_type == EncryptionType.ZLIB

    def test_detect_base64(self):
        from core.encryption_detector import EncryptionDetector, EncryptionType
        import base64
        data = base64.b64encode(b"hello world " * 50)
        detector = EncryptionDetector(data)
        result = detector.detect_best()
        assert result.encryption_type == EncryptionType.BASE64

    def test_xor_crack_known_plaintext(self):
        from core.encryption_detector import EncryptionDetector
        key = b"\x5A"
        plaintext = b"GVAS" + b"\x00" * 100
        encrypted = bytes(b ^ key[0] for b in plaintext)
        detector = EncryptionDetector(encrypted)
        result = detector.try_xor_crack(known_plaintext=b"GVAS")
        assert result.cracked
        assert result.decrypted_data[:4] == b"GVAS"


class TestSaveScanner:
    """存档扫描器测试"""

    def test_scan_directory(self):
        from core.save_scanner import SaveScanner
        scanner = SaveScanner()

        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建测试文件
            (Path(tmpdir) / "SaveGames").mkdir()
            (Path(tmpdir) / "SaveGames" / "slot_01.sav").write_bytes(
                b"GVAS" + b"\x00" * 100
            )
            (Path(tmpdir) / "SaveGames" / "config.json").write_text('{"version":1}')

            saves = scanner.scan_directory(tmpdir)
            assert len(saves) >= 2

            # 应该有.sav文件被识别为UE4引擎
            sav_files = [s for s in saves if s.extension == ".sav"]
            assert len(sav_files) > 0

    def test_game_matching(self):
        from core.save_scanner import SaveScanner
        scanner = SaveScanner()

        path = Path("/fake/AppData/LocalLow/SKS/TheForest/Saves/slot.sav")
        game = scanner._match_game(path)
        assert game == "The Forest"


class TestKnowledgeBase:
    """知识库测试"""

    def test_save_and_get_schema(self):
        from core.knowledge_base import KnowledgeBase, SaveSchema
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            kb = KnowledgeBase(db_path=db_path)
            schema = SaveSchema(
                schema_id="test_001",
                game_name="测试游戏",
                engine_id="unity",
                save_type="game_save",
                fields=[{"offset": 0, "size": 4, "semantic_label": "health"}],
            )
            kb.save_schema(schema)

            retrieved = kb.get_schema("test_001")
            assert retrieved is not None
            assert retrieved.game_name == "测试游戏"
            assert len(retrieved.fields) == 1
        finally:
            os.unlink(db_path)

    def test_stats(self):
        from core.knowledge_base import KnowledgeBase
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            kb = KnowledgeBase(db_path=db_path)
            stats = kb.get_stats()
            assert "engine_records" in stats
            assert "save_schemas" in stats
        finally:
            os.unlink(db_path)


class TestSaveHunter:
    """存档猎手测试"""

    def test_quick_analyze(self):
        from agents.save_hunter import SaveHunter
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".sav", delete=False) as f:
            f.write(b"GVAS" + struct.pack("<I", 1) + b"\x00" * 100)
            f.flush()

        try:
            hunter = SaveHunter()
            result = hunter.quick_analyze(f.name)
            assert result["size"] > 0
            assert "entropy" in result
            assert "magic" in result
        finally:
            os.unlink(f.name)


class TestByteDeconstructor:
    """字节解构师测试"""

    def test_execute(self):
        from agents.byte_deconstructor import ByteDeconstructor
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".sav", delete=False) as f:
            # 构造一个简单存档
            data = (
                struct.pack("<I", 1) +          # version
                struct.pack("<i", 100) +         # health
                struct.pack("<i", 500) +         # gold
                struct.pack("<f", 123.45) +      # pos_x
                struct.pack("<f", -67.89) +      # pos_y
                b"Player1\x00" +                 # name
                b"\x00" * 30
            )
            f.write(data)
            f.flush()

        try:
            decon = ByteDeconstructor()
            result = decon.execute(f.name)
            assert result["total_fields"] > 0
            assert result["entropy"] > 0
            assert len(result["fields"]) > 0
        finally:
            os.unlink(f.name)


class TestSemanticInferrer:
    """语义推断师测试"""

    def test_health_inference(self):
        from agents.semantic_inferrer import SemanticInferrer

        inferrer = SemanticInferrer()
        fields = [
            {
                "offset": 4,
                "size": 4,
                "type": "int32",
                "confidence": 0.8,
                "sample_value": 100,
            }
        ]
        result = inferrer.execute(fields)
        labeled = result["labeled_fields"]
        assert len(labeled) > 0
        # 应该推断为health（值100在健康值范围）
        assert labeled[0].get("semantic_label") == "health"

    def test_gold_inference(self):
        from agents.semantic_inferrer import SemanticInferrer

        inferrer = SemanticInferrer()
        fields = [
            {
                "offset": 0,
                "size": 8,
                "type": "int64",
                "confidence": 0.7,
                "sample_value": 99999,
            }
        ]
        result = inferrer.execute(fields)
        labeled = result["labeled_fields"]
        assert len(labeled) > 0
        assert labeled[0].get("semantic_label") == "gold"


class TestIntegrityGuard:
    """校验守护者测试"""

    def test_backup_creation(self):
        from agents.integrity_guard import IntegrityGuard
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".sav", delete=False) as f:
            f.write(b"test data")
            f.flush()

        try:
            guard = IntegrityGuard()
            result = guard.execute({}, f.name)
            assert result["backup_created"]
            assert os.path.exists(result["backup_path"])
        finally:
            os.unlink(f.name)
            # 清理备份
            if result.get("backup_path") and os.path.exists(result["backup_path"]):
                os.unlink(result["backup_path"])

    def test_crc32_detection(self):
        from agents.integrity_guard import IntegrityGuard
        import tempfile
        import zlib

        body = b"save data here " * 10
        crc = struct.pack("<I", zlib.crc32(body) & 0xFFFFFFFF)
        data = body + crc

        with tempfile.NamedTemporaryFile(suffix=".sav", delete=False) as f:
            f.write(data)
            f.flush()

        try:
            guard = IntegrityGuard()
            result = guard._detect_and_fix_checksum(f.name)
            assert result["detected"]
            assert result["type"] == "CRC32"
            assert result["can_fix"]
        finally:
            os.unlink(f.name)

    def test_checksum_fix(self):
        from agents.integrity_guard import IntegrityGuard
        import tempfile
        import zlib

        body = b"modified save data"
        crc = struct.pack("<I", 0xFFFFFFFF)  # 错误的CRC
        data = body + crc

        with tempfile.NamedTemporaryFile(suffix=".sav", delete=False) as f:
            f.write(data)
            f.flush()

        try:
            guard = IntegrityGuard()
            result = guard.fix_checksum_crc32(f.name)
            assert result

            # 验证修复
            with open(f.name, "rb") as f2:
                fixed = f2.read()
            fixed_body = fixed[:-4]
            fixed_crc = struct.unpack("<I", fixed[-4:])[0]
            assert fixed_crc == (zlib.crc32(fixed_body) & 0xFFFFFFFF)
        finally:
            os.unlink(f.name)
