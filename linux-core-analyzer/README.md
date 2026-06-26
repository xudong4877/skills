# Linux Core Dump Analyzer Skill

## 概述

Linux Core Dump Analyzer 是一个 Trae AI 技能，用于分析 Linux 系统中的 core dump 文件。它通过 SSH 连接到远程 Linux 主机，使用 GDB 工具分析崩溃的 core 文件，并结合本地 Windows 源码进行上下文分析，最终生成结构化的 Markdown 分析报告。

## 功能特性

- 🔌 **SSH 远程连接** — 通过 MCP windows-cli 工具连接远程 Linux 主机
- 🔍 **GDB 全面分析** — 自动执行多组 GDB 命令，获取回溯、寄存器、线程、共享库等信息
- 📂 **源码上下文关联** — 读取本地 Windows 源码，结合 GDB 变量值进行深度分析
- 📝 **结构化报告输出** — 生成包含崩溃信号、源码上下文、根因分析的 Markdown 报告
- 🏷️ **智能文件命名** — 报告文件名自动包含进程名和 PID

## 前置条件

| 条件 | 说明 |
|------|------|
| MCP windows-cli 工具 | 用于 SSH 连接远程主机 |
| 远程 Linux 主机已安装 GDB | `gdb` 命令可用 |
| 远程主机可访问 core 文件和可执行文件 | 需要完整路径 |
| 本地 Windows 有对应源码 | 用于上下文分析（可选） |

## 使用方法

### 触发方式

在对话中提及以下关键词即可触发该技能：

- "core文件"、"core dump"、"coredump"
- "段错误"、"segfault"、"segmentation fault"
- "崩溃分析"、"crash analysis"
- "分析 Linux 进程崩溃"
- "GDB 分析 core"

### 输入参数

使用该技能时，需要提供以下信息：

| 参数 | 是否必填 | 说明 | 示例 |
|------|----------|------|------|
| `host` | ✅ 必填 | Linux 主机 IP 地址或主机名 | `192.168.1.100` |
| `port` | ✅ 必填 | SSH 登录端口 | `22` |
| `username` | ✅ 必填 | SSH 登录用户名 | `root` |
| `password` | ✅ 必填 | SSH 登录密码 | `mypassword` |
| `executable_path` | ✅ 必填 | 崩溃进程在远程主机上的完整路径 | `/usr/local/bin/myapp` |
| `core_path` | ✅ 必填 | core 文件在远程主机上的完整路径 | `/var/core/myapp.core.12345` |
| `source_path` | ✅ 必填 | 源码在本地 Windows 上的根目录路径 | `H:\work\source\myapp` |

### 使用示例

**示例 1：基本使用**

```
请帮我分析一下 192.168.1.100 上的 core 文件
- 可执行文件：/usr/local/bin/DataProcessor
- core 文件：/var/core/core.DataProcessor.28675
- 源码路径：H:\work\source\DataProcessor
- SSH 端口：22，用户名：root，密码：admin123
```

**示例 2：简短触发**

```
帮我分析这台 Linux 机器上的段错误 core dump
```

（技能会自动询问缺失的参数）

## 工作流程

```
┌─────────────────────┐
│  1. 收集用户输入     │  ← 主机地址、SSH凭证、文件路径、源码路径
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  2. 建立 SSH 连接    │  ← MCP windows-cli SSH 工具
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  3. 验证环境         │  ← 检查 GDB、可执行文件、core 文件、源码目录
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  4. GDB 远程分析     │  ← 分组执行 GDB 命令（回溯、寄存器、线程、共享库）
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  5. 提取关键信息     │  ← 进程名、PID、源文件引用
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  6. 本地源码分析     │  ← 路径映射 → 读取源码 → 结合变量值分析崩溃原因
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  7. 生成报告         │  ← core_analysis_<进程名>_<pid>.md
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  8. 清理连接         │  ← 断开 SSH，告知用户结果
└─────────────────────┘
```

## 输出报告

### 文件命名规则

```
core_analysis_<进程名>_<PID>.md
```

示例：
- `core_analysis_DataProcessor_28675.md`
- `core_analysis_myapp_12345.md`

### 报告结构

| 章节 | 内容 |
|------|------|
| **基本信息** | 主机地址、文件路径、进程名、PID、源码路径、分析时间 |
| **崩溃信号** | 导致崩溃的信号（如 SIGSEGV、SIGABRT） |
| **崩溃线程回溯** | 主线程完整调用栈，含寄存器、函数参数、局部变量 |
| **源码上下文分析** | 每个关键帧的源码片段（±10行）、变量值、崩溃原因分析 |
| **所有线程回溯** | 所有线程的调用栈信息 |
| **共享库列表** | 加载的动态库列表 |
| **分析结论** | 综合根因分析，含崩溃行号、根因类型、修复建议 |

### 报告示例

```markdown
# Core Dump 分析报告

## 基本信息

| 项目 | 值 |
|------|-----|
| 主机地址 | 192.168.1.100 |
| 可执行文件 | /usr/local/bin/DataProcessor |
| Core 文件 | /var/core/core.DataProcessor.28675 |
| Core 文件大小 | 256M |
| 进程名 | DataProcessor |
| PID | 28675 |
| 源码路径 | H:\work\source\DataProcessor |
| 分析时间 | 2026-06-16 20:30:00 |

## 崩溃信号

Program terminated with signal SIGSEGV, Segmentation fault.

## 源码上下文分析

### Frame 0: processData (src/processor.cpp:142)

```cpp
132  void processData(DataBuffer* buf) {
133      if (buf == nullptr) return;
134      size_t len = buf->length;
135      for (size_t i = 0; i < len; i++) {
...
142      result = buf->items[i]->value;   // ← 崩溃行
143  }
```

**变量值：**
- buf = 0x7fff23456000
- buf->length = 1024
- buf->items = 0x0          ← 空指针！
- i = 0

**分析：**
buf 指针本身非空，但 buf->items 为空指针（0x0）。
访问 buf->items[i]->value 时对空指针解引用，导致 SIGSEGV。

## 分析结论

**崩溃根因**：空指针解引用
**崩溃位置**：src/processor.cpp:142
**根因描述**：DataBuffer 对象的 items 字段未初始化即为 nullptr，
             在 processData 函数中直接访问 buf->items[i] 导致段错误。
**修复建议**：在访问 items 前增加空指针检查，或在 DataBuffer 构造时初始化 items。
```

## 源码路径映射

GDB 输出中的源码路径是 Linux 风格（如 `/home/user/project/src/main.cpp`），需要映射到本地 Windows 路径。映射策略：

1. **直接映射**：提取 GDB 路径的相对部分，拼接本地源码根目录
2. **模糊搜索**：如果直接映射失败，使用文件名在源码目录下递归搜索
3. **路径后缀匹配**：多个匹配时，优先选择路径后缀与 GDB 路径一致的文件

| GDB 中的路径 | 本地映射路径 |
|-------------|-------------|
| `/home/user/project/src/main.cpp` | `H:\work\source\myapp\src\main.cpp` |
| `/opt/build/project/lib/utils.cpp` | `H:\work\source\myapp\lib\utils.cpp` |

## 常见问题

### Q: GDB 提示 "no debug symbols"

**A:** 可执行文件编译时未加 `-g` 选项。建议重新编译时添加 `-g`，或安装对应的 debuginfo 包：
- CentOS/RHEL: `yum install <package>-debuginfo`
- Ubuntu/Debian: `apt-get install <package>-dbg`

### Q: 源码路径映射失败

**A:** 可能原因：
1. 本地源码目录结构与远程编译目录不一致
2. 源码版本与编译版本不匹配（不同 commit）
3. 路径中包含符号链接

解决方法：确认本地源码版本与崩溃程序版本一致，检查目录结构。

### Q: Core 文件过大导致 GDB 加载缓慢

**A:** 大型 core 文件（>1GB）加载时间较长。可以：
1. 只分析崩溃线程：使用 `bt` 而非 `thread apply all bt`
2. 减少命令组：跳过线程详情分析

### Q: SSH 连接失败

**A:** 检查：
1. 目标主机是否可达（`ping`）
2. SSH 端口是否正确
3. 用户名密码是否正确
4. 防火墙是否放行 SSH 端口

### Q: 如何确认 Linux 系统已开启 core dump 生成

**A:** 在远程主机上执行：
```bash
ulimit -c          # 查看当前限制，unlimited 表示不限制
ulimit -c unlimited  # 临时设置为不限制
cat /proc/sys/kernel/core_pattern  # 查看 core 文件生成路径模式
```

## 技能文件结构

```
linux-core-analyzer/
├── SKILL.md              — 技能主文件（触发条件 + 工作流定义）
├── README.md             — 本帮助文档
└── scripts/
    └── analyze_core.sh   — GDB 分析辅助脚本
```

## 版本历史

| 版本 | 日期 | 更新内容 |
|------|------|----------|
| 1.0.0 | 2026-06-16 | 初始版本，支持 SSH + GDB 远程分析 |
| 1.1.0 | 2026-06-16 | 新增本地源码路径参数，支持源码上下文分析 |
