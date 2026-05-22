# Prometheus (普罗米修斯) 🔥🔑

> **AI 驱动的跨游戏存档逆向分析与智能编辑器工厂**
>
> *不再逐个游戏手动分析存档格式——AI 自动识别、解析、编辑任意游戏的存档文件*
>
> *跨引擎·跨格式·AI驱动·全自动*
>
> *Steal the fire of knowledge from the gods, bring it to the players.*

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![C](https://img.shields.io/badge/C-11-555555.svg)]()
[![C#](https://img.shields.io/badge/C%23-.NET%208-512BD4.svg)](https://dotnet.microsoft.com)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com)
[![Agents](https://img.shields.io/badge/Agents-8-orange.svg)]()
[![Engines](https://img.shields.io/badge/Engines-7+-purple.svg)]()
[![Games](https://img.shields.io/badge/Games-35+-red.svg)]()
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 🎯 一句话

**8 个专业化 AI Agent 通过 6 层 DAG 编排协作，C 原生层高速解析二进制存档，C# 自动生成可视化编辑器——将「手动逆向单个游戏存档需数天」压缩为「AI 全自动数分钟」。**

---

## 🔥 为什么 Prometheus 完全与众不同

| | ReVEngine (MAX档) | Chimera | NeoForge | GameAtlas | **Prometheus** |
|---|---|---|---|---|---|
| 操作对象 | 游戏代码 | 角色资产 | Mod注入 | 逆向知识 | **存档文件** |
| 游戏关系 | 单游戏内 | 跨游戏迁移 | 单游戏 | 跨游戏知识 | **跨游戏通用** |
| 核心创新 | 二进制逆向 | 资产融合 | IL织入 | 知识图谱 | **存档语义推断** |
| 用户场景 | Mod开发者 | Mod开发者 | Mod开发者 | 逆向工程师 | **所有玩家** |

**所有现有项目都在操作「游戏本体」——代码、资产、引擎。Prometheus 是唯一操作「玩家数据」的项目——存档是每个玩家最珍视的数字资产。**

**效率提升：~1500 倍（数天手工 → 数分钟 AI）**

---

## 🏗️ 架构

```
Pipeline (6层 DAG · Kahn 拓扑排序):

  第1层: SaveHunter           ─ 存档发现·引擎识别·格式分类·加密预判
         │
  第2层: ByteDeconstructor + CipherBreaker  (并行)
         │                       │
         二进制结构解析          加密/压缩检测
         │                       │
         └───────────┬───────────┘
                     │
  第3层: CipherBreaker         ─ 加密破解（XOR·AES·ChaCha·自定义·压缩解封）
         │
  第4层: SemanticInferrer      ─ AI语义推断（HP·金币·坐标·进度·物品·技能）
         │
  第5层: StructureModeler + EditorForge  (并行)
         │                       │
         Schema数据建模          自动生成编辑器
         │                       │
         └───────────┬───────────┘
                     │
  第6层: IntegrityGuard         ─ 校验修改后存档完整性（Checksum·Hash·结构验证）

  [KnowledgeBase] 贯穿全程 ─ 引擎映射·格式模板·加密字典·迁移日志
  [Orchestrator]  顶层调度 ─ DAG编排·ContextBus·超时熔断·错误恢复
```

### 8 Agent 角色

| # | Agent | 中文名 | 职责 | Token/次 |
|---|-------|--------|------|:---:|
| 1 | **SaveHunter** | 存档猎手 | 自动发现存档位置·引擎识别·格式分类 | ~40 万 |
| 2 | **ByteDeconstructor** | 字节解构师 | 二进制结构解析·字段边界识别·类型推断 | ~150 万 |
| 3 | **CipherBreaker** | 加密破解者 | 加密检测·XOR/AES破解·压缩解封 | ~200 万 |
| 4 | **SemanticInferrer** | 语义推断师 | AI推断字段含义·数值范围分析·关联发现 | ~180 万 |
| 5 | **StructureModeler** | 结构建模师 | Schema构建·类型系统·版本管理 | ~120 万 |
| 6 | **EditorForge** | 编辑器生成者 | 自动生成可视化编辑器·WinForms/HTML | ~150 万 |
| 7 | **IntegrityGuard** | 校验守护者 | 存档完整性校验·Checksum修复·安全回滚 | ~80 万 |
| 8 | **Orchestrator** | 编曲家 | DAG编排·ContextBus·状态机·熔断·结果汇总 | ~60 万 |

**单次存档分析流水线：~980 万 Token · 日均：4000-7000 万 Token**

---

## 🔧 技术栈

| 层 | 技术 | 用途 |
|---|---|---|
| AI编排 | Python 3.10+ | Agent编排·DAG引擎·FastAPI服务 |
| 高性能解析 | C11 | 原生二进制解析·XOR扫描·熵分析 |
| 编辑器生成 | C# .NET 8 | WinForms/HTML编辑器自动生成 |
| Web界面 | HTML5/CSS3/JS | 可视化Dashboard·交互编辑器 |
| 知识存储 | SQLite + JSON | 引擎指纹库·加密字典·Schema模板 |
| 进程通信 | Named Pipes | Python↔C↔C# 跨进程数据交换 |

---

## 🚀 快速开始

```bash
# 编译原生层
cd native && make

# 编译编辑器生成器
cd editor_gen && dotnet build

# 安装Python依赖
pip install -r requirements.txt

# CLI分析存档
python cli.py analyze /path/to/save.dat

# 启动Web服务
python cli.py serve --port 8888

# 一键生成编辑器
python cli.py forge --game "Sifu" --output ./editor/
```

---

## 📊 支持的游戏引擎

| 引擎 | 代表游戏 | 存档格式 |
|---|---|---|
| Unreal Engine 4/5 | Sifu, It Takes Two, 黑神话 | .sav, 自定义二进制 |
| Unity | 7 Days To Die, Valheim | 自定义二进制, JSON |
| Godot | Pratfall | .dat, 自定义 |
| RE Engine | DMC5, 生化危机 | .bin, 自定义加密 |
| Source Engine | 自定义二进制 | .sav |
| CryEngine | 自定义二进制 | .dat |
| Proprietary | 各种独立引擎 | 混合格式 |

---

## 📁 项目结构

```
prometheus/
├── cli.py                      # CLI主入口
├── config/
│   ├── engines.json            # 引擎指纹库 (7+引擎)
│   ├── encryption_db.json      # 加密模式数据库
│   └── game_registry.yaml      # 游戏存档注册表 (35+游戏)
├── core/
│   ├── dag_engine.py           # DAG编排引擎 (Kahn算法)
│   ├── binary_parser.py        # 二进制解析工具
│   ├── save_scanner.py         # 存档自动发现
│   ├── encryption_detector.py  # 加密检测
│   ├── context_bus.py          # Agent间通信总线
│   ├── knowledge_base.py       # 持久化知识库
│   └── error_handler.py        # 错误恢复与重试
├── agents/
│   ├── orchestrator.py         # 顶层编排器
│   ├── save_hunter.py          # 存档猎手
│   ├── byte_deconstructor.py   # 字节解构师
│   ├── cipher_breaker.py       # 加密破解者
│   ├── semantic_inferrer.py    # 语义推断师
│   ├── structure_modeler.py    # 结构建模师
│   ├── editor_forge.py         # 编辑器生成者
│   └── integrity_guard.py      # 校验守护者
├── native/                     # C原生层
│   ├── save_parser.c/h         # 高速二进制解析
│   ├── xor_scanner.c/h         # XOR密钥扫描
│   └── entropy.c/h             # 熵分析器
├── editor_gen/                 # C#编辑器生成器
│   ├── Program.cs
│   ├── Models/SaveSchema.cs
│   ├── Generators/
│   │   ├── WinFormsGenerator.cs
│   │   └── HtmlGenerator.cs
│   └── Templates/editor_template.html
├── api/
│   ├── server.py               # FastAPI服务
│   └── routes/                 # API路由
├── dashboard/                  # Web Dashboard
│   ├── index.html
│   ├── css/style.css
│   └── js/{app,scanner,analyzer,editor}.js
├── tests/                      # 测试套件
├── docs/                       # 文档
└── scripts/                    # 辅助脚本
```

---

## 🌟 核心创新点

1. **AI驱动的存档语义推断** — 首次将LLM应用于二进制存档字段含义的自动识别
2. **多语言混合高性能架构** — C原生层处理热路径·Python编排AI·C#生成GUI
3. **跨引擎通用** — 不绑定任何特定游戏引擎，通过指纹库适配
4. **自动编辑器生成** — AI理解存档结构后，自动生成可视化编辑工具
5. **加密自适应破解** — 自动检测并破解XOR/AES/自定义加密
6. **玩家数据安全** — 自动备份·Checksum修复·完整性校验三重保护

---

**Build the key to every game's deepest secrets.** 🔑
