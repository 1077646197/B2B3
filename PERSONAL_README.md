# 个人模块 README

> 负责模块：B2 Skill 工具函数模块 + B3 说明生成与工具调用模块

---

## 1. 模块概述

### 1.1 模块名称

`B2+B3 Agent Skill & Tool Layer`

### 1.2 模块说明

本模块负责 Agent 系统的工具执行层和工具调用管理层，是整个 Agent "感知-推理-行动" 闭环中的执行核心。

- **B2（Skill 工具函数模块）**：实现 7 个具体 Skill，涵盖数学计算、文件读取、本地检索、表格分析、格式转换、代码执行、复合读写转换等能力。每个 Skill 有明确的输入输出规范、参数校验和异常处理。
- **B3（说明生成与工具调用模块）**：读取 `tools.yaml` 配置文件，生成 LLM 可识别的 `tools_schema`；接收 LLM 发出的 `tool_calls`，校验后调用 B2 对应 Skill 执行，返回标准化的 `ToolMessage`。

```text
B2 是"执行者"——提供具体的工具功能，不关心谁调用它。
B3 是"调度者"——管理工具配置、生成 schema、校验入参、调度执行、记录日志。
两者协同构成一个可扩展的工具系统，B3 通过 tools.yaml 声明式地注册任意新 Skill 为可用 Tool。
```

### 1.3 完成情况概览

| 类型 | 完成情况 |
|---|---|
| B2 基础要求 | ✅ 7 个 Skill 全部实现：calculator, file_reader, local_file_search, table_analyzer, format_converter, code_executor, read_and_convert |
| B2 进阶要求 | ✅ 全部 5 项：增强检索、沙箱代码执行、复合 Skill、错误分类体系、超时/权限防护 |
| B3 基础要求 | ✅ tools.yaml 加载、tools_schema 生成、tool_calls 校验与执行、日志记录 |
| B3 进阶要求 | ✅ 全部 5 项：自动源码解析 schema、可恢复错误重试、调用结果缓存、统计指标、批量测试 |
| 可独立运行的演示 | `python b2_run_skill.py --skill <name> --input <json> --outdir <dir>` |
| 与团队系统集成情况 | B2 被 B3 直接 import 调用；B3 被 B1 Agent Runtime 调用，接收 LLM 的 tool_calls |

---

## 2. 环境、模型与数据依赖

### 2.1 运行环境

| 项目 | 要求 |
|---|---|
| Python 版本 | 3.10+ |
| 必要依赖 | 标准库（无第三方依赖） |
| 是否需要模型 | 否 |
| 是否需要 GPU | 否 |
| 是否需要外部数据集 | 否（自带样例数据在 `data/` 目录下） |

### 2.2 模型依赖

| 模型 | 来源 | 项目内相对路径 | 用途 |
|---|---|---|---|
| Qwen3.5-4B（可选） | [项目自带](file:///home/zz/agent/Qwen3.5-4B) | `Qwen3.5-4B/` | B4/B5 本地推理用，B2/B3 模块不依赖 |

### 2.3 数据集或样例数据依赖

| 数据或文件 | 来源 | 项目内相对路径 | 用途 |
|---|---|---|---|
| 文档样例 | 项目自带 | `data/docs/` | 供 file_reader, local_file_search, read_and_convert 测试 |
| 表格样例 | 项目自带 | `data/tables/` | 供 table_analyzer 测试 |
| 工具输入样例 | 项目自带 | `data/tool_inputs/` | 供所有 Skill 独立测试 |
| tools.yaml | 项目自带 | `configs/tools.yaml` | B3 工具配置文件 |

### 2.4 安装步骤

```bash
# B2/B3 不需要任何第三方依赖，标准库即可运行
cd agent
pip install -r requirements.txt  # 安装完整系统依赖（含 B4/B5 可选依赖）
```

---

## 3. 文件结构与接口边界

### 3.1 文件结构

```text
agent/
├── code/
│   ├── b2_run_skill.py          # B2 入口：Skill 调度器，加载并执行 Skill
│   ├── b3_tool_layer.py         # B3 入口：schema 生成 + tool_calls 调度
│   └── common/
│       ├── error_codes.py       # 统一错误分类体系（5 大类，20+ 错误码）
│       ├── schemas.py           # 标准化数据结构（SkillResult, ToolMessage 等）
│       ├── io_utils.py          # JSON/YAML/JSONL 读写工具
│       ├── logging_utils.py     # 时间戳工具
│       └── path_utils.py        # 路径解析工具
├── skills/
│   ├── calculator.py            # 安全算术计算（AST 解析，无 eval）
│   ├── file_reader.py           # 文件读取（.txt / .md）
│   ├── local_file_search.py     # 本地检索（TF-IDF + 关键词混合评分）
│   ├── table_analyzer.py        # 表格分析（CSV / TSV）
│   ├── format_converter.py      # 格式转换（text → markdown / json）
│   ├── code_executor.py         # [进阶] 沙箱代码执行（受限 builtins + 黑名单）
│   └── read_and_convert.py      # [进阶] 复合 Skill：读取文件 → 自动转换格式
├── configs/
│   └── tools.yaml               # B3 工具注册配置文件
├── data/
│   ├── docs/                    # 文档样例
│   ├── tables/                  # 表格样例
│   └── tool_inputs/             # 各 Skill 输入样例（正常 + 异常）
├── outputs/
│   ├── B2_skills/               # B2 运行输出（Skill 执行结果 JSON）
│   └── B3_tools/                # B3 运行输出（schema / tool_messages / 日志 / 统计）
└── README.md                    # 本文件
```

### 3.2 接口边界

| 类型 | 来源 / 去向 | 数据格式 | 说明 |
|---|---|---|---|
| B2 输入 | CLI 命令行 / B3 直接 import | JSON 文件 / Python dict | `--input <json_path>` 或 `run_skill(name, input_data)` |
| B2 输出 | 写入 JSON 文件 / 返回给 B3 | JSON `SkillResult` | 含 status, output, error, latency_ms |
| B3 输入（schema） | CLI 命令行 / B1 Agent Runtime 调用 | tools.yaml 路径 + toolset 名称 | `--export_schema / --export_schema_auto` |
| B3 输入（tool_calls） | CLI 命令行 / B4 LLM 生成 | JSON `tool_calls` 数组 | 含 id, name, args |
| B3 输出 | 写入 JSON 文件 / 返回给 B1 | JSON `ToolMessage[]` | 含 tool_call_id, name, content, status |

---

## 4. 基础要求实现与演示

### 4.1 基础功能说明

**B2 基础要求（7 个 Skill）：**

1. **calculator**：安全数学表达式计算，使用 AST 解析（非 eval），支持四则运算、幂次、模运算
2. **file_reader**：读取本地 .txt / .md 文件，支持 `max_chars` 截断
3. **local_file_search**：在本地目录中搜索相关文件，返回文件路径、命中片段和 TF-IDF 匹配分数
4. **table_analyzer**：读取 CSV / TSV 表格，输出行数列数、列名、预览行和数值列统计摘要
5. **format_converter**：文本转 markdown 列表或格式化 JSON，并写入文件
6. **code_executor**：[进阶] 沙箱代码执行，受限内置函数 + 黑名单过滤 + 超时保护
7. **read_and_convert**：[进阶] 复合 Skill，读取文件后自动转换格式并输出

**B3 基础要求：**

1. 读取 `tools.yaml` 配置文件，解析工具定义
2. 根据指定 toolset 生成标准 `tools_schema`（OpenAI function calling 格式）
3. 接收 `tool_calls`，校验工具名和参数后调用 B2 Skill 执行
4. 构造标准 `ToolMessage`，记录执行日志 JSONL

### 4.2 基础功能实现路径

| 文件 / 函数 | 作用 |
|---|---|
| `b2_run_skill.run_skill()` | B2 核心调度器：加载模块、调用函数、捕获异常、构建 SkillResult |
| `b2_run_skill.SKILL_MODULES` | Skill 注册表：name → Python 模块路径的映射 |
| `b3_tool_layer._load_tools_config()` | 读取并校验 tools.yaml |
| `b3_tool_layer.get_tools_schema()` | 根据工具定义生成 tools_schema |
| `b3_tool_layer._validate_args()` | 校验 tool_call 参数的完整性、类型正确性 |
| `b3_tool_layer.execute_tool_calls()` | 调度执行多个 tool_call，构建 tool_messages |
| `common.error_codes.classify_error()` | 将异常映射到标准化错误码和错误分类 |
| `common.schemas.make_skill_result()` | 构造标准 SkillResult（含 status, output, error, latency_ms） |

流程：

```text
B2: [输入 JSON] → run_skill(name, data) → import_module → function(**kwargs)
     → 成功: SkillResult(status=success, output=...) 
     → 异常: classify_error(exc) → SkillResult(status=error, error=...)

B3 (schema): [tools.yaml] → get_tools_schema() → tools_schema.json
B3 (execute): [tool_calls] → normalize → _validate_args → run_skill → ToolMessage[]
```

### 4.3 基础功能输入格式与样例

#### B2 输入格式

| 字段 | 类型 / 格式 | 说明 |
|---|---|---|
| `--skill` | string | Skill 名称，可选值：calculator, file_reader, local_file_search, table_analyzer, format_converter, code_executor, read_and_convert |
| `--input` | JSON 文件路径 | Skill 的输入参数，各 Skill 参数不同 |
| `--outdir` | 目录路径 | 输出结果保存目录 |

样例输入文件：

| 样例文件 | 用途 |
|---|---|
| `data/tool_inputs/tool_input_calculator.json` | `{"expression": "23 * 17 + 9"}` 正常计算 |
| `data/tool_inputs/tool_input_calculator_error.json` | `{"expression": "__import__('os')"}` 异常输入（注入攻击） |
| `data/tool_inputs/tool_input_file_search.json` | `{"query": "Agent 工具调用", "root_dir": "docs", "top_k": 3}` 本地检索 |
| `data/tool_inputs/tool_input_file_search_error.json` | `{"query": "Agent", "root_dir": "missing", "top_k": 5}` 目录不存在 |
| `data/tool_inputs/tool_input_code_executor.json` | `{"code": "print('Hello')", "timeout_seconds": 5}` 代码执行 |
| `data/tool_inputs/tool_input_code_executor_error.json` | `{"code": "import os\nos.system('rm -rf /')"}` 黑名单拦截 |
| `data/tool_inputs/tool_input_read_and_convert.json` | `{"path": "docs/agent_intro.txt", "target_format": "markdown"}` 复合转换 |

### 4.4 基础功能演示命令

```bash
# B2 独立演示 — 7 个 Skill
cd agent/code

# 1. calculator
python b2_run_skill.py --skill calculator \
  --input ../data/tool_inputs/tool_input_calculator.json \
  --outdir ../outputs/B2_skills

# 2. file_reader
python b2_run_skill.py --skill file_reader \
  --input ../data/tool_inputs/tool_input_file_reader.json \
  --outdir ../outputs/B2_skills

# 3. local_file_search
python b2_run_skill.py --skill local_file_search \
  --input ../data/tool_inputs/tool_input_file_search.json \
  --outdir ../outputs/B2_skills

# 4. table_analyzer
python b2_run_skill.py --skill table_analyzer \
  --input ../data/tool_inputs/tool_input_table_analyzer.json \
  --outdir ../outputs/B2_skills

# 5. format_converter
python b2_run_skill.py --skill format_converter \
  --input ../data/tool_inputs/tool_input_format_converter.json \
  --outdir ../outputs/B2_skills

# 6. code_executor（进阶）
python b2_run_skill.py --skill code_executor \
  --input ../data/tool_inputs/tool_input_code_executor.json \
  --outdir ../outputs/B2_skills

# 7. read_and_convert（进阶）
python b2_run_skill.py --skill read_and_convert \
  --input ../data/tool_inputs/tool_input_read_and_convert.json \
  --outdir ../outputs/B2_skills

# B3 演示 — schema 生成
python b3_tool_layer.py --tools_config ../configs/tools.yaml \
  --toolset basic_tools --export_schema --outdir ../outputs/B3_tools
```

运行后观察：

- 各 Skill 的 `<skill_name>_result.json` 输出文件，含 `status`, `output`, `error`, `latency_ms` 字段
- B3 的 `tools_schema.json` 和 `tool_schema_report.json`
- `skill_run_log.jsonl` 记录每次调用时间、耗时、状态

### 4.5 基础功能输出格式

#### B2 输出 (SkillResult)

| 输出文件 / 返回字段 | 格式 | 说明 |
|---|---|---|
| `<skill>_result.json` | JSON | 完整 Skill 执行结果 |
| `status` | string | `"success"` 或 `"error"` |
| `output` | object | Skill 返回数据（各 Skill 不同） |
| `error` | object/null | 错误信息（type, message, error_code, error_category, recoverable） |
| `latency_ms` | number | 执行耗时（毫秒） |
| `skill_run_log.jsonl` | JSONL | 运行日志，每条含 timestamp, skill_name, status, latency_ms, error_code |

#### B3 输出

| 输出文件 | 格式 | 说明 |
|---|---|---|
| `tools_schema.json` | JSON | OpenAI 格式工具说明，含 name, description, parameters, x-returns |
| `tool_schema_report.json` | JSON | schema 生成报告（toolset, tool_count, tools 列表） |
| `tool_messages.json` | JSON | 标准 ToolMessage 列表（role, tool_call_id, name, content, status） |
| `tool_call_log.jsonl` | JSONL | 每次工具调用的详细记录 |
| `tool_call_stats.json` | JSON | 批量调用统计（total_calls, success_count, error_rate, avg_latency_ms, tool_stats） |
| `tool_call_cache.json` | JSON | 工具调用结果缓存 |

### 4.6 基础功能结果截图

#### calculator 正常输出

```json
{
  "skill_name": "calculator",
  "status": "success",
  "input": {"expression": "23 * 17 + 9"},
  "output": {"result": 401},
  "error": null,
  "latency_ms": 0.041
}
```

#### calculator 异常输出

```json
{
  "skill_name": "calculator",
  "status": "error",
  "input": {"expression": "__import__('os')"},
  "output": null,
  "error": {
    "type": "ValueError",
    "message": "unsupported expression element: Call",
    "error_code": 1003,
    "error_category": "input_validation",
    "recoverable": false
  },
  "latency_ms": 0.047
}
```

#### local_file_search 正常输出

```json
{
  "skill_name": "local_file_search",
  "status": "success",
  "output": {
    "results": [
      {
        "path": "docs/agent_intro.txt",
        "score": 0.7577,
        "snippet": "Agent 系统通常由模型、工具、记忆和执行循环组成。..."
      }
    ],
    "total_files": 3,
    "query": "Agent 工具调用"
  },
  "latency_ms": 1.53
}
```

---

## 5. 进阶要求实现与演示

### 5.1 选择的进阶要求

| 进阶要求 | 是否完成 | 对应文件 / 函数 | 简要说明 |
|---|---|---|---|
| 1. 增强 local_file_search 检索能力 | ✅ | `skills/local_file_search.py` | TF-IDF + 关键词命中混合评分；IDF 全局加权；自适应摘要片段生成 |
| 2. 沙箱代码执行 | ✅ | `skills/code_executor.py` | 受限 builtins 白名单 + 黑名单模式匹配 + SIGALRM 超时控制 |
| 3. 复合 Skill（读取+转换） | ✅ | `skills/read_and_convert.py` | 读取 .txt/.md → 自动格式转换为 markdown/json 并保存 |
| 4. 完善错误分类体系 | ✅ | `common/error_codes.py` | 5 大类 20+ 错误码，含分类函数 classify_error()、可恢复标记 |
| 5. 高耗时/高风险 Skill 防护 | ✅ | 各 Skill 内嵌 | calculator 幂次 ≤12、code_executor 超时 5-30s/黑名单/长度限制 |
| B3-1. 自动源码解析 schema | ✅ | `b3_tool_layer._auto_generate_schema_from_function()` | 通过 inspect 解析函数签名自动生成 tools_schema |
| B3-2. 可恢复错误重试 | ✅ | `b3_tool_layer._execute_with_retry()` | 对 TimeoutError/ConnectionError/OSError 自动重试 3 次 |
| B3-3. 工具调用结果缓存 | ✅ | `b3_tool_layer._get_cache_key()` / `_load_cache()` / `_save_cache()` | SHA256 缓存键，读写 cache.json |
| B3-4. 调用统计指标 | ✅ | `b3_tool_layer.execute_tool_calls()` | 统计 total_calls, success_rate, error_rate, avg_latency_ms, tool_stats |
| B3-5. 批量测试 | ✅ | `outputs/B3_tools/test_all/` | 自行构造批量 tool_calls 完成统计 |

### 5.2 进阶功能 1：增强 `local_file_search` 本地检索

#### 功能说明

基础版本仅支持关键词命中计数。增强版本引入 **TF-IDF 加权检索 + 关键词命中混合评分**：

- 使用 `_tokenize()` 对中英文进行分词（正则匹配 `[\w\u4e00-\u9fff]+`）
- `_build_idf()` 在整个文档集上计算 IDF，罕见词获得更高权重
- 最终评分 = 0.6 × TF-IDF 分数 + 0.4 × 关键词命中对数分
- `_snippet()` 自适应选取最佳命中位置周围文本作为摘要片段

#### 实现路径

| 文件 / 函数 | 作用 |
|---|---|
| `local_file_search._tokenize()` | 中英文分词，过滤单字 |
| `local_file_search._build_idf()` | 全局 IDF 计算 |
| `local_file_search._tfidf_score()` | TF-IDF 相关性评分 |
| `local_file_search._snippet()` | 自适应命中摘要生成 |

```text
[query] → _tokenize → query_tokens
[documents] → _tokenize each → doc_tokens_list → _build_idf → idf_dict
query_tokens + doc_tokens + idf_dict → _tfidf_score(tf) + keyword_score(log1p) → combined = 0.6*tfidf + 0.4*kw
→ sort by score → top_k results with path + score + snippet
```

#### 演示命令

```bash
cd agent/code
python b2_run_skill.py --skill local_file_search \
  --input ../data/tool_inputs/tool_input_file_search.json \
  --outdir ../outputs/B2_skills
```

#### 输出格式

```json
{
  "results": [{"path": "...", "score": 0.7577, "snippet": "..."}],
  "total_files": 3,
  "query": "Agent 工具调用"
}
```

### 5.3 进阶功能 2：沙箱代码执行 `code_executor`

#### 功能说明

在受限沙箱中安全执行 Python 代码，适合 Agent 需要动态计算或数据处理场景。

安全策略：
1. **受限 builtins**：仅暴露 print, len, range, int, float, str, list, dict, sum, min, max 等 28 个安全函数
2. **黑名单过滤**：拦截 `import os`, `import sys`, `import subprocess`, `open(`, `__import__`, `exec(`, `eval(`
3. **超时保护**：通过 SIGALRM 设置执行超时（默认 5 秒，上限 30 秒）
4. **代码长度限制**：最大 10000 字符
5. **stdout/stderr 重定向**：捕获所有输出，不影响沙箱外

#### 实现路径

| 文件 / 函数 | 作用 |
|---|---|
| `code_executor._safe_builtins()` | 构建受限 builtins 白名单 |
| `code_executor._safe_exec()` | SIGALRM 超时 + stdout/stderr 重定向 + exec 执行 |
| `code_executor.code_executor()` | 入口：参数校验、黑名单检测、调用 _safe_exec |

```text
[code + timeout] → 校验(字符串/长度/超时范围) → 黑名单模式匹配
→ _safe_builtins() → signal.alarm(timeout) → exec(code, safe_builtins)
→ 成功: {status: success, stdout, stderr}
→ Timeout: {status: timeout, error}
→ 异常: {status: error, error, traceback}
```

#### 演示命令

```bash
cd agent/code
# 正常执行
python b2_run_skill.py --skill code_executor \
  --input ../data/tool_inputs/tool_input_code_executor.json \
  --outdir ../outputs/B2_skills

# 异常输入（黑名单拦截）
python b2_run_skill.py --skill code_executor \
  --input ../data/tool_inputs/tool_input_code_executor_error.json \
  --outdir ../outputs/B2_skills
```

#### 输出格式

```json
// 正常
{"status": "success", "stdout": "Hello, Agent!\nSum: 45\n", "stderr": "", "code_length": 70, "timeout_limit": 5}

// 黑名单拦截
{"status": "error", "error": "forbidden pattern detected: import os", "error_code": 3002, "recoverable": false}
```

### 5.4 进阶功能 3：复合 Skill `read_and_convert`

#### 功能说明

将"读取文件"和"格式转换"两个步骤串联为一个 Skill。传入文件路径和目标格式，自动完成读取 → 转换 → 保存全流程。

支持两种转换模式：
- **markdown**：将键值对文本转为 `**key**: value` 格式，普通行转为 `- item` 列表
- **json**：尝试 `json.loads` 解析，失败则解析 `key: value` 行并转换为 JSON

#### 实现路径

| 文件 / 函数 | 作用 |
|---|---|
| `read_and_convert._text_to_markdown()` | 文本 → Markdown 格式转换 |
| `read_and_convert._text_to_json()` | 文本 → JSON 格式转换 |
| `read_and_convert._write_output()` | 自动命名输出文件，避免覆盖 |

```text
[path + target_format] → resolve_data_path → read_text(utf-8) → truncate(max_chars)
→ target=markdown: _text_to_markdown → save .md
→ target=json: _text_to_json → save .json
→ return {source_path, target_format, formatted_text, output_file, ...}
```

#### 演示命令

```bash
cd agent/code
python b2_run_skill.py --skill read_and_convert \
  --input ../data/tool_inputs/tool_input_read_and_convert.json \
  --outdir ../outputs/B2_skills
```

#### 输出格式

```json
{
  "source_path": "docs/agent_intro.txt",
  "target_format": "markdown",
  "formatted_text": "- Agent 系统通常由模型、工具、记忆和执行循环组成。\n- ...",
  "output_file": "/path/to/converted.md",
  "original_chars": 92,
  "processed_chars": 92,
  "truncated": false
}
```

### 5.5 进阶功能 4：错误分类体系

#### 功能说明

统一的错误分类体系覆盖 B2/B3 所有异常场景，按模块分层编码：

| 错误码范围 | 分类 | 示例 |
|---|---|---|
| `0` | 成功 | SUCCESS |
| `1000-1999` | 输入校验 | INVALID_INPUT(1000), MISSING_REQUIRED_PARAM(1001), INVALID_PARAM_TYPE(1002), INVALID_PARAM_VALUE(1003), PARAM_OUT_OF_RANGE(1004) |
| `2000-2999` | 文件系统 | FILE_NOT_FOUND(2000), FILE_READ_ERROR(2001), FILE_WRITE_ERROR(2002), FILE_PERMISSION_DENIED(2003), FILE_TOO_LARGE(2004), UNSUPPORTED_FILE_TYPE(2005) |
| `3000-3999` | 执行异常 | EXECUTION_TIMEOUT(3000), EXECUTION_ERROR(3001), EXECUTION_FORBIDDEN(3002), RESOURCE_LIMIT_EXCEEDED(3003) |
| `4000-4999` | 工具系统 | TOOL_NOT_FOUND(4000), TOOL_SCHEMA_INVALID(4001), TOOL_CALL_FAILED(4002), TOOL_VALIDATION_FAILED(4003) |
| `5000-5999` | Skill 系统 | SKILL_NOT_FOUND(5000), SKILL_LOAD_ERROR(5001), SKILL_EXECUTION_ERROR(5002) |

`classify_error()` 函数根据异常类型和消息内容自动映射到最优错误码。`make_error_result()` 附加 `error_category`、`recoverable` 等元信息。

#### 实现路径

| 文件 / 函数 | 作用 |
|---|---|
| `error_codes.ErrorCode` | 错误码常量定义（20+ 个） |
| `error_codes.classify_error()` | 异常 → 错误码映射（按 isinstance + 关键词） |
| `error_codes.get_error_category()` | 错误码 → 大类名称 |
| `error_codes.is_recoverable()` | 判断错误是否可自动恢复重试 |
| `error_codes.make_error_result()` | 构造标准错误结果对象 |

### 5.6 进阶功能 5：高耗时/高风险 Skill 防护

| Skill | 防护措施 | 具体限制 |
|---|---|---|
| `calculator` | 幂次限制 + 结果范围检查 | 指数 `|right| ≤ 12`，结果 `|result| ≤ 1e100`，非有限值拒绝 |
| `code_executor` | 超时 + 黑名单 + 长度限制 | 超时 5-30s，黑名单 7 种危险模式，代码长度 ≤ 10000 |
| `read_and_convert` | 字符截断 | `max_chars` 上限（默认 5000），自动标记 `truncated` |
| `file_reader` | 字符截断 | `max_chars` 上限（默认 2000），自动标记 `truncated` |

### 5.7 B3 进阶功能：自动源码解析 schema

#### 功能说明

`--export_schema_auto` 模式通过 `inspect` 反射 Python 函数签名，自动从源码解析参数名、类型注解、默认值，生成 tools_schema，无需手动维护 schema 定义。

#### 实现路径

| 文件 / 函数 | 作用 |
|---|---|
| `b3_tool_layer._auto_generate_schema_from_function()` | 反射单个函数生成 schema |
| `b3_tool_layer.auto_generate_tools_schema()` | 遍历 toolset 自动生成全部 schema |

#### 演示命令

```bash
cd agent/code
python b3_tool_layer.py --tools_config ../configs/tools.yaml \
  --toolset basic_tools --export_schema_auto --outdir ../outputs/B3_tools
```

### 5.8 B3 进阶功能：可恢复错误重试 + 缓存 + 统计

#### 功能说明

- **重试机制**：对 `TimeoutError`、`ConnectionError`、`OSError` 等可恢复错误自动重试最多 3 次，退避延迟递增
- **缓存机制**：以 `SHA256(name + args)` 为 key 缓存调用结果，相同调用直接复用
- **统计指标**：每次批量调用记录 `total_calls`、`success_count`、`error_count`、`retry_count`、`cache_hits`、`total_latency_ms`，以及每个工具的独立统计

#### 演示命令

```bash
cd agent/code
# 带重试和缓存的工具调用
python b3_tool_layer.py --tools_config ../configs/tools.yaml \
  --toolset basic_tools --tool_calls ../data/messages/ai_message_with_tool_calls.json \
  --execute --outdir ../outputs/B3_tools --enable_retry --enable_cache
```

---

## 6. 与团队系统的集成说明

### B2 集成

B2 在团队系统中处于**被调用层**，不直接对外暴露：

- **B3 调用**：B3 通过 `importlib.import_module(module_path)` 动态加载 Skill，调用 `function(**kwargs)` 执行
- **独立运行**：`b2_run_skill.py` 提供 CLI 入口，方便单 Skill 测试和调试
- **接口格式**：统一返回 `SkillResult` dict，B3 通过 `status` 字段判断是否成功

### B3 集成

B3 是 B1 Agent Runtime 的**工具管理层**：

1. **schema 生成**：B1 在系统初始化时调用 `get_tools_schema(config, toolset)` 获取 LLM 可识别的工具定义列表
2. **tool_calls 执行**：B1 将 B4 LLM 生成的 `tool_calls` 传给 `execute_tool_calls()`，B3 返回标准 `ToolMessage[]`
3. **配置驱动**：新增工具只需在 `tools.yaml` 注册模块路径和函数名，无需修改 B3 代码
4. **日志集成**：B3 输出 `tool_call_log.jsonl`，B5 内存模块可消费此日志进行对话持久化

### 联调注意事项

- B3 的 `_auto_generate_schema_from_function()` 自动跳过 `data_root` 和 `output_dir` 参数（这些由 B3 注入）
- B3 的 `execute_tool_calls()` 同时支持 CLI JSON 文件输入和 B1 直接传参
- 所有 error 结果包含 `recoverable` 标记，B1 可根据此决定是否重试

---

## 7. 已知问题与后续改进

| 问题 | 当前原因 | 后续改进 |
|---|---|---|
| local_file_search 仅支持 .txt/.md/.csv/.tsv | 设计要求限制文本文件类型 | 可扩展支持 .pdf（需引入 PyMuPDF）、.docx（需引入 python-docx） |
| code_executor 的 SIGALRM 超时在 Windows 不可用 | signal.alarm 是 Unix-only | Windows 下改用 threading.Timer 或 multiprocessing |
| read_and_convert 仅支持 .txt/.md 文件读取 | 设计限制 | 可扩展支持 .csv 表格转 markdown 表格格式 |
| 复合 Skill 暂无动态组合框架 | 当前为硬编码串联 | 可设计 DSL 定义 Skill DAG，如 "read → convert → summarize" |
| 工具缓存无过期策略 | 简单实现 | 可增加 TTL 或 LRU 淘汰策略 |
| B3 批量测试数据有限 | 手动构造 | 可引入自动化测试框架 pytest 覆盖更多边界 |