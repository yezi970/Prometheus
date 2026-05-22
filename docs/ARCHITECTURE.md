# Prometheus 架构设计文档

## 1. 系统概览

Prometheus 是一个AI驱动的跨游戏存档逆向分析与编辑器生成系统。系统采用8个专业化AI Agent通过6层DAG流水线协作，配合C原生高速解析层和C#编辑器生成引擎，实现从存档发现到编辑器生成的完整自动化。

## 2. 核心设计原则

### 2.1 关注点分离
- **Python层**: Agent编排、AI推理、API服务
- **C层**: 高性能二进制解析、加密破解
- **C#层**: 可视化编辑器生成
- **Web层**: 用户交互界面

### 2.2 流水线架构
采用Kahn拓扑排序实现DAG并行执行，同层无依赖任务可并行推进，依赖任务严格按拓扑序执行。支持超时熔断、自动重试和错误降级。

### 2.3 知识复用
通过SQLite知识库持久化引擎指纹、加密字典和Schema模板，实现知识的跨会话复用和持续进化。

## 3. 模块详解

### 3.1 DAG引擎 (`core/dag_engine.py`)
- **算法**: Kahn拓扑排序
- **并行**: ThreadPoolExecutor并行执行同层任务
- **容错**: 超时熔断 + 指数退避重试 + 级联取消
- **监控**: 实时进度回调 + 状态追踪

### 3.2 二进制解析器 (`core/binary_parser.py`)
- **类型推断**: 启发式规则 + 熵分析 + 模式匹配
- **字段检测**: ASCII字符串、整数、浮点、GUID、时间戳
- **结构识别**: 连续字段聚合 + 间隙检测

### 3.3 加密检测器 (`core/encryption_detector.py`)
- **检测类型**: XOR(单/多字节)、AES(ECB/CBC)、XTEA、ChaCha20、zlib、LZ4、Base64、Protobuf
- **破解方法**: 已知明文攻击、频率分析、自相关密钥长度检测

### 3.4 8 Agent协作流程

```
SaveHunter → [引擎识别, 格式分类]
    ↓
ByteDeconstructor + CipherBreaker (并行层)
    ↓               ↓
[字段解析]    [加密检测]
    ↓               ↓
    └──────┬────────┘
           ↓
    CipherBreaker(深度) → [加密破解]
           ↓
    SemanticInferrer → [AI语义标注]
           ↓
    StructureModeler + EditorForge (并行层)
           ↓               ↓
    [Schema建模]    [编辑器生成]
           ↓               ↓
    IntegrityGuard → [校验回滚]
```

## 4. 数据流

### 4.1 ContextBus通信
Agent间通过ContextBus进行发布/订阅消息通信，支持:
- 类型过滤
- 历史回溯
- 优先级队列
- 消息过期

### 4.2 共享上下文
DAG执行上下文在Agent间传递，累积分析结果:
```
context = {
    "save_path": str,
    "game_name": str,
    "save_hunter": {引擎信息},
    "byte_deconstructor": {字段列表},
    "cipher_breaker": {加密检测},
    "cipher_breaker_deep": {破解结果},
    "semantic_inferrer": {标注字段},
    "structure_modeler": {Schema},
    "editor_forge": {编辑器路径},
}
```

## 5. 外部接口

### 5.1 CLI
```bash
prometheus scan /path/to/saves          # 扫描存档
prometheus analyze save.sav -g "Sifu"    # 分析存档
prometheus forge save.sav                # 生成编辑器
prometheus serve                         # 启动API
prometheus schemas                       # 查看Schema库
```

### 5.2 REST API
```
POST /scan       - 扫描存档
POST /analyze    - 完整分析
GET  /schemas    - Schema列表
GET  /schemas/:id - Schema详情
GET  /logs       - 分析日志
GET  /stats      - 统计信息
```

### 5.3 Web Dashboard
静态HTML/CSS/JS，提供:
- 存档扫描器 (拖放上传)
- 分析查看器 (6层DAG可视化)
- 存档编辑器 (动态表单)
- Schema库浏览

## 6. 安全设计

- 操作前自动备份
- CRC32/MD5校验和自动修复
- 一键回滚到备份
- 文件大小/结构一致性验证
