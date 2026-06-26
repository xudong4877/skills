# Dump Analyzer Skill

## 概述

Dump Analyzer 是一个 Trae AI 技能，用于分析 Windows 崩溃转储文件（.dmp）。它使用 WinDbg/cdb 命令行调试器对 dump 文件进行自动化分析，结合 PDB 符号文件和源码定位崩溃根因，最终生成结构化的 Markdown 崩溃分析报告。

## 功能特性

- 🪟 **Windows 崩溃分析** — 支持 x86/x64 架构的 .dmp 文件分析
- 🔧 **WinDbg/cdb 自动化** — 自动构建调试脚本，执行 `~*kv`、`!analyze -v`、`.ecxr` 等关键命令
- 🔗 **符号服务器支持** — 自动配置 Microsoft 公共符号服务器，解决系统符号不匹配问题
- 📂 **源码关联分析** — 结合本地源码定位崩溃行，追踪数据流，分析根因
- 📝 **结构化报告** — 生成包含 8 个章节的完整崩溃分析报告
- 🏷️ **智能文件命名** — 报告文件名自动包含进程名和 PID

## 前置条件

| 条件 | 说明 |
|------|------|
| WinDbg/cdb | 已安装 WinDbg 或 Windows SDK 中的 cdb.exe |
| PDB 符号文件 | 与崩溃程序版本匹配的符号文件 |
| .dmp 文件 | Windows 崩溃转储文件 |
| 源码（可选） | 用于定位崩溃行和根因分析 |

## 使用方法

### 触发方式

在对话中提及以下关键词即可触发该技能：

- "dump文件"、".dmp"、"crash dump"、"minidump"
- "崩溃分析"、"crash analysis"
- "WinDbg"、"cdb"
- "access violation"、"段错误"
- "分析崩溃原因"、"进程崩溃"

### 输入参数

使用该技能时，需要提供以下 4 项信息：

| 参数 | 是否必填 | 说明 | 示例 |
|------|----------|------|------|
| **dump位置** | ✅ 必填 | .dmp 文件的完整路径 | `D:\dump\crash.dmp` |
| **pdb位置** | ✅ 必填 | PDB 符号文件目录路径 | `H:\work\packs\out\pdb` |
| **代码位置** | ✅ 必填 | 源码目录路径（多个用分号分隔） | `H:\work\CBB\Set_VxSOE\trunk` |
| **windbg位置** | ✅ 必填 | WinDbg/cdb 安装目录（须含 cdb.exe） | `G:\software\windbg-x86-win10` |

### 使用示例

**示例 1：完整参数**

```
请分析以下 dump 文件：
- dump位置：D:\dump\SupSOEV4.exe_PID_9492_Date_2026_06_15_Time_11_02_10_Auto Dump.dmp
- pdb位置：H:\work\packs\Set_VxSOE\Windows\V6.00.00.26258-20260605\out\pdb
- 代码位置：H:\work\CBB\Set_VxSOE\trunk、H:\work\CBB\Set_SupAdapter\trunk
- windbg位置：G:\software\windbg-x86-win10
```

**示例 2：简短触发**

```
帮我分析这个崩溃 dump：
dump: D:\dumps\TrendBlank.exe_20260613.dmp
pdb: \\build-server\symbols\TrendBlank
source: H:\work\project\src
windbg: C:\Program Files\Windows Kits\10\Debuggers\x86
```

**示例 3：最简触发**

```
进程崩溃了，我有一个 dump 文件在 D:\crash\app_crash.dmp
```

（技能会自动询问缺失的参数）

## 工作流程

```
┌─────────────────────┐
│  1. 收集输入参数     │  ← dump路径、pdb路径、源码路径、WinDbg路径
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  2. 准备工作目录     │  ← 创建 D:\dump\，复制 dump 文件
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  3. 创建调试脚本     │  ← windbg_script.txt（~*kv / !analyze -v / .ecxr / kv / q）
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  4. 执行 cdb.exe     │  ← 运行分析，输出日志到 dump_full.txt
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  5. 解析分析结果     │  ← 提取进程信息、异常信息、调用栈、线程状态
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  6. 源码关联分析     │  ← 搜索崩溃函数 → 读取源码 → 追踪数据流 → 定位根因
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  7. 生成分析报告     │  ← <ProcessName>_PID_<pid>_crash_analysis.md
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  8. 清理临时文件     │  ← 删除 D:\dump\ 下的临时文件
└─────────────────────┘
```

## 分析命令说明

技能自动创建的 WinDbg 脚本包含以下命令：

| 命令 | 作用 |
|------|------|
| `~*kv` | 打印所有线程的调用栈（含帧号和模块信息） |
| `!analyze -v` | 详细崩溃分析（异常类型、故障模块、调用栈） |
| `.ecxr` | 切换到异常上下文（崩溃点） |
| `kv` | 打印崩溃线程在异常点的调用栈 |
| `q` | 退出调试器 |

## 输出报告

### 文件命名规则

```
<进程名>_PID_<PID>_crash_analysis.md
```

示例：
- `SupSOEV4_PID_9492_crash_analysis.md`
- `TrendBlank_PID_3847_crash_analysis.md`

### 报告结构

| 章节 | 内容 |
|------|------|
| **一、基本信息** | 进程名、PID、崩溃时间、操作系统、崩溃线程 |
| **二、异常信息** | 异常类型、异常地址、崩溃模块 |
| **三、崩溃调用栈** | 完整调用栈及注释 |
| **四、根本原因分析** | 崩溃直接原因、触发链路、根因 |
| **五、其他线程状态** | 所有线程状态表 |
| **六、修复方案** | 修复建议及代码示例 |
| **七、复现条件** | 复现所需的条件 |
| **八、风险等级** | 严重程度、触发概率、影响范围、修复难度评估 |

## 常见崩溃模式

### Use-After-Free（最常见的崩溃模式）

- **调用栈特征**：析构函数 → operator delete → 通过悬空指针访问
- **排查方向**：事件处理器/回调在对象销毁后仍被调用、观察者模式未取消注册
- **修复建议**：销毁对象前取消回调注册、使用弱引用、增加空指针检查

### 空指针解引用

- **调用栈特征**：Access violation 读写地址 0x00000000 或接近零的地址
- **排查方向**：未检查返回值、未初始化指针、初始化竞态条件
- **修复建议**：增加空指针检查、验证返回值、确保正确的初始化顺序

### 栈溢出

- **调用栈特征**：调用栈中出现递归模式、ntdll!KiUserExceptionDispatcher + stack overflow
- **排查方向**：无限递归、过大的栈上数组分配
- **修复建议**：添加递归深度限制、大对象改用堆分配

### 线程安全问题

- **调用栈特征**：多个线程同时操作数据结构（map、vector、string）时崩溃
- **排查方向**：共享数据无锁访问、工作线程直接操作 UI
- **修复建议**：添加互斥锁/临界区、使用消息传递进行跨线程通信

### C++ 异常

- **调用栈特征**：KERNELBASE!RaiseException → CxxThrowException → ntdll!KiUserExceptionDispatcher
- **排查方向**：未捕获的异常、析构函数中抛出异常、异常处理期间再次抛出
- **修复建议**：添加 try-catch 块、确保析构函数为 noexcept

## 常见问题

### Q: cdb.exe 找不到

**A:** 确认 `windbg位置` 路径正确，目录下应包含 `cdb.exe`（不是 `windbg.exe`）。cdb.exe 是 WinDbg 的命令行版本，与 WinDbg 安装在同一目录。

### Q: dump_full.txt 没有输出

**A:** 尝试以下方法：
1. 在命令末尾添加 `2>&1` 重定向标准错误
2. 检查 dump 文件是否有效（是否损坏）
3. 确认 cdb.exe 架构与 dump 文件匹配（x86 dump 用 x86 cdb，x64 dump 用 x64 cdb）

### Q: 符号未找到（函数名显示为地址）

**A:** 可能原因：
1. PDB 文件路径不正确
2. PDB 文件与二进制版本不匹配
3. PDB 文件目录结构不符合 WinDbg 要求

解决方法：确认 PDB 文件与崩溃程序是同一版本编译生成的。

### Q: "!analyze -v" 报告 "OS symbols are WRONG"

**A:** 这表示系统 DLL（ntdll、kernel32 等）的符号文件与 dump 中的版本不匹配。解决方法：

1. **使用 Microsoft 符号服务器（推荐）**：技能已自动配置 `srv*D:\Symbols*https://msdl.microsoft.com/download/symbols`，会自动下载匹配的系统符号
2. **从崩溃机器拷贝符号**：将 `C:\Windows\System32\ntdll.dll` 和 `ntdll.pdb` 等文件拷贝到本地
3. **使用 symchk 批量下载**：
   ```powershell
   symchk.exe "D:\dump\crash.dmp" /s "srv*D:\Symbols*https://msdl.microsoft.com/download/symbols"
   ```
4. **手动分析**：使用 `~*kv` 获取用户模块的调用栈（即使没有系统符号也能工作）

### Q: `.ecxr` 失败提示 "Minidump doesn't have an exception context"

**A:** 这是 Minidump 类型限制，部分 Minidump 不包含异常上下文。解决方法：
1. 使用 `~*kv` 手动查找崩溃线程
2. 使用 `dps` 命令转储栈内存，搜索异常代码 `0xC0000005`
3. 通过查找调用栈中包含 `KiUserExceptionDispatcher` 或 `UnhandledExceptionFilter` 的线程定位崩溃线程

### Q: cdb.exe 执行时间过长或挂起

**A:** 可能是符号服务器不可达导致超时。解决方法：
1. 终止当前进程
2. 使用不含符号服务器的回退命令（仅本地符号）：
   ```
   <windbg位置>\cdb.exe -y "<pdb位置>" -z "D:\dump\crash.dmp" ...
   ```
3. 或使用更精简的脚本：`!analyze -v; q`

### Q: 如何确认 dump 文件是 x86 还是 x64

**A:** 使用 WinDbg 打开 dump 文件后执行：
```
!cpuid
```
或在 cdb 命令行中查看启动输出中的架构信息。也可以使用：
```powershell
dumpchk.exe <dump文件>
```

## 技能文件结构

```
dump-analyzer/
├── SKILL.md              — 技能主文件（触发条件 + 分析工作流）
└── evals/
    └── evals.json        — 测试用例定义
```

## 与 linux-core-analyzer 的区别

| 特性 | dump-analyzer | linux-core-analyzer |
|------|---------------|---------------------|
| 目标平台 | Windows | Linux |
| 调试工具 | WinDbg / cdb | GDB |
| 连接方式 | 本地执行 | SSH 远程连接 |
| 文件类型 | .dmp | core dump |
| 符号文件 | .pdb | debuginfo / -dbg |
| 源码位置 | 本地 Windows | 本地 Windows（远程路径映射） |

## 版本历史

| 版本 | 日期 | 更新内容 |
|------|------|----------|
| 1.0.0 | - | 初始版本，支持 WinDbg/cdb 自动化崩溃分析 |
