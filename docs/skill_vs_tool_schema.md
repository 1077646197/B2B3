# Skill 与 Tool Schema 的区别说明

## 1. 概念定义

### Skill（技能函数）
Skill 是实际可执行的 Python 函数，负责完成具体的业务逻辑。

**特征：**
- 是真实的代码实现（Python 函数）
- 接收具体参数，执行具体操作
- 返回具体的执行结果（字典格式）
- 包含错误处理、异常捕获、业务逻辑
- 可直接被调用执行

**示例：**
```python
def calculator(expression: str) -> dict:
    """计算数学表达式"""
    # 实际计算逻辑
    return {"result": 401}
```

### Tool Schema（工具描述）
Tool Schema 是对 Skill 的元数据描述，用于告诉 LLM "这个工具能做什么、怎么用"。

**特征：**
- 是结构化的描述信息（通常是 JSON/YAML 格式）
- 不包含实际执行逻辑
- 描述工具名称、功能、参数类型、返回值等
- 用于 LLM 理解和调用工具
- 遵循 OpenAI Function Calling 格式

**示例：**
```json
{
  "type": "function",
  "function": {
    "name": "calculator",
    "description": "Calculate a safe arithmetic expression.",
    "parameters": {
      "type": "object",
      "properties": {
        "expression": {
          "type": "string",
          "description": "Arithmetic expression using numbers and supported operators."
        }
      },
      "required": ["expression"]
    }
  }
}
```

## 2. 核心区别

| 维度 | Skill | Tool Schema |
|------|-------|-------------|
| **本质** | 可执行代码 | 元数据描述 |
| **作用** | 执行业务逻辑 | 描述工具能力 |
| **使用者** | B3 模块（工具调用层） | B4 模块（LLM） |
| **格式** | Python 函数 | JSON/YAML 结构 |
| **是否可执行** | ✅ 是 | ❌ 否 |
| **包含内容** | 实现逻辑、错误处理 | 名称、描述、参数定义 |
| **生成方式** | 人工编写 | 从配置或代码解析生成 |

## 3. 工作流程中的关系

```
用户请求
   ↓
B4 LLM 接收请求 + Tool Schema 列表
   ↓
LLM 根据 Tool Schema 理解可用工具
   ↓
LLM 决定调用某个工具，生成 tool_call
   ↓
B3 工具层接收 tool_call
   ↓
B3 根据 tool_call.name 查找对应的 Skill
   ↓
B3 调用 Skill 函数执行
   ↓
Skill 返回结果
   ↓
B3 构造 ToolMessage 返回给 LLM
```

**关键点：**
- Tool Schema 是 LLM 的"菜单"，告诉它有哪些工具可用
- Skill 是"厨房"，实际执行工具的功能
- B3 模块是"服务员"，连接 LLM 和 Skill

## 4. 在本项目中的体现

### Skill 实现位置
```
agent/skills/
├── calculator.py          # calculator 函数
├── file_reader.py         # file_reader 函数
├── local_file_search.py   # local_file_search 函数
├── table_analyzer.py      # table_analyzer 函数
└── format_converter.py    # format_converter 函数
```

### Tool Schema 生成来源
1. **配置文件方式**：`configs/tools.yaml` 中定义工具的元信息
2. **自动生成**：B3 模块读取 `tools.yaml`，转换为 OpenAI 格式的 `tools_schema`
3. **输出位置**：`outputs/B3_tools/tools_schema.json`

### 配置示例（tools.yaml）
```yaml
tools:
  calculator:
    module: skills.calculator
    function: calculator
    description: Calculate a safe arithmetic expression.
    parameters:
      expression:
        type: string
        description: Arithmetic expression using numbers and supported operators.
    required: [expression]
```

B3 读取后生成的 Schema：
```json
{
  "type": "function",
  "function": {
    "name": "calculator",
    "description": "Calculate a safe arithmetic expression.",
    "parameters": {
      "type": "object",
      "properties": {
        "expression": {
          "type": "string",
          "description": "Arithmetic expression using numbers and supported operators."
        }
      },
      "required": ["expression"]
    }
  }
}
```

## 5. 为什么需要分离？

### 解耦设计
- **Skill 开发者**：只关注业务逻辑实现
- **LLM 集成**：只需要 Tool Schema 描述
- **工具注册**：通过配置文件管理，无需修改代码

### 灵活性
- 可以为同一个 Skill 生成不同版本的 Schema（简化版/详细版）
- 可以动态启用/禁用工具（通过 toolsets 配置）
- 可以独立测试 Skill 和 Schema 生成逻辑

### 安全性
- LLM 只能看到 Schema，无法直接访问 Skill 源码
- B3 模块可以做参数校验、权限检查、超时控制
- 可以在调用 Skill 前后添加日志、监控、限流

## 6. 类比理解

| 场景 | Skill | Tool Schema |
|------|-------|-------------|
| 餐厅 | 厨师做菜 | 菜单描述 |
| API | 后端接口实现 | API 文档 |
| 函数库 | 函数实现 | 函数签名文档 |
| 插件 | 插件代码 | 插件能力描述 |

## 7. 总结

- **Skill = 实现**：真正干活的代码
- **Tool Schema = 描述**：告诉 LLM 怎么用的说明书
- **B3 模块 = 桥梁**：连接 LLM 的调用意图和 Skill 的实际执行
- **分离的好处**：解耦、灵活、安全、易维护

理解这个区别对于构建 Agent 系统至关重要：LLM 通过 Schema 理解工具能力，通过 B3 调用 Skill 执行任务，最终完成用户需求。
