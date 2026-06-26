---
name: linux-core-analyzer
description: |
  Analyze Linux core dump files using GDB over SSH. Use this skill whenever the user wants to analyze a core dump, investigate a Linux process crash, debug a coredump/core file, or asks about why a program crashed on a Linux machine. Also trigger when the user mentions "core文件", "core dump", "段错误", "segfault", "崩溃分析", "crash analysis" in the context of Linux systems. This skill connects to a remote Linux host via SSH, runs GDB commands against the core file, reads local source code for context, and produces a structured Markdown analysis report.
---

# Linux Core Dump Analyzer

This skill analyzes Linux core dump files by connecting to a remote Linux host via SSH and running GDB commands, then cross-references the stack trace with local source code on the Windows machine to provide contextual analysis. It produces a structured Markdown report with crash details, stack traces, source code context, thread information, and root cause analysis.

## Prerequisites

- MCP `windows-cli` tools available for SSH connections
- Remote Linux host has `gdb` installed
- Remote Linux host has core file and corresponding executable accessible
- Source code available on local Windows machine (for contextual analysis)
- User must provide all required connection and file path information

## Workflow

### Step 1: Collect Required Information from User

Use `AskUserQuestion` to collect the following information. Group related fields together and ask up to 4 questions at a time.

**Required parameters:**

| Parameter | Description | Example |
|-----------|-------------|---------|
| `host` | Linux host IP address or hostname | `192.168.1.100` |
| `port` | SSH port | `22` |
| `username` | SSH login username | `root` |
| `password` | SSH login password | `mypassword` |
| `executable_path` | Full path to the crashed executable/binary on remote host | `/usr/local/bin/myapp` |
| `core_path` | Full path to the core dump file on remote host | `/var/core/myapp.core.12345` |
| `source_path` | Full path to the source code root directory on local Windows machine | `H:\work\source\myapp` |

If the user has already provided some of this information in their message, do not ask for it again.

### Step 2: Run GDB Analysis via Script

The skill provides two scripts that work together:

- **`analyze_core.sh`** — Remote GDB script (runs **on the Linux host**), supports modes: all/backtrace/registers/libs/threads
- **`run_gdb_analysis.py`** — Local entry script (runs **on Windows**), handles SSH connection + uploads `analyze_core.sh` to remote + executes it + downloads results

**On Windows, always use `run_gdb_analysis.py` as the unified entry point.** It internally uploads and invokes `analyze_core.sh` on the remote host. **Do NOT create temporary scripts; always use this script directly.**

**Script location:** `<skill_dir>/scripts/run_gdb_analysis.py`

**Command template (run from Windows):**
```
python <skill_dir>/scripts/run_gdb_analysis.py --host <host> --port <port> --user <username> --password <password> --exe <executable_path> --core <core_path> --output <output_dir> [--timeout 300] [--mode all] [--frames 8]
```

**Parameters:**

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--host` | Yes | SSH host IP address |
| `--port` | No | SSH port (default: 22) |
| `--user` | Yes | SSH username |
| `--password` | Yes | SSH password |
| `--exe` | Yes | Remote executable path |
| `--core` | Yes | Remote core file path |
| `--output` | Yes | Local output directory for GDB result files |
| `--timeout` | No | SSH command timeout in seconds (default: 300) |
| `--mode` | No | Analysis mode: all\|backtrace\|registers\|libs\|threads (default: all) |
| `--frames` | No | Number of stack frames to list source for (default: 8) |

**Output files generated in `<output_dir>` (mode=all):**

| File | Content |
|------|---------|
| `gdb_env.txt` | Environment verification (GDB version, file sizes, `file` command output) |
| `gdb_bt.txt` | Thread info, all thread backtraces, full backtrace with locals |
| `gdb_regs.txt` | Registers, frame info, function args, local variables |
| `gdb_libs.txt` | Shared libraries, signals, target info |
| `gdb_src.txt` | Source code listing for top N frames |

**Example:**
```
python C:/Users/xudong2/.trae-cn/skills/linux-core-analyzer/scripts/run_gdb_analysis.py --host 172.20.0.158 --port 22 --user admin --password Supcon123 --exe /home/admin/VisualField-X/VF-X/SupUIAdapterTest.exe --core /home/admin/VisualField-X/VFCoreDump/core-11636-SupUIAdapterTes-1781747478 --output h:\work\dump
```

**Prerequisites:** Python 3 with `paramiko` package installed (`pip install paramiko`).

After the script completes, read the output files using the `Read` tool to analyze the results.

### Step 3: Extract Process Name, PID, and Source File References

From the GDB output or the `file` command output, extract:
- **Process name**: the executable basename (e.g., `myapp` from `/usr/local/bin/myapp`)
- **PID**: from the core filename pattern or from `file <core_path>` output
- **Source file references**: from GDB backtrace, collect all source file paths and line numbers

Common core filename patterns:
- `core.<pid>` — standard Linux pattern
- `core.<executable>.<pid>` — pattern with executable name
- `<executable>.core.<pid>` — alternative pattern
- `core.<pid>.<timestamp>` — pattern with timestamp

Use this regex to extract PID from filenames:
```
\.(\d+)(?:\.\d+)?$
```

### Step 4: Read Local Source Code for Context

For each frame in the backtrace that has a source file reference (format: `source_file.cpp:line_number`), read the corresponding local source file to provide context.

**4a. Map remote paths to local paths:**

GDB output contains Linux-style paths like `/home/user/project/src/main.cpp:42`. Map these to the local Windows source path:

```
Remote: /home/user/project/src/main.cpp:42
Local:  <source_path>\src\main.cpp
```

The mapping strategy:
1. Extract the relative path portion after the project root from the GDB source path
2. Combine with `<source_path>` to form the local Windows path
3. Use `Glob` to search for the file if direct path fails: `Glob("<source_path>/**/main.cpp")`

**4b. Read source context for each crash frame:**

For each relevant frame (focus on the top 5 frames in the crash thread):
1. Use `Read` tool to read the source file
2. Extract lines around the crash line (±10 lines for context)
3. If the file is not found locally, note it in the report and skip source context for that frame

**4c. Analyze source code for crash cause:**

Based on the source code and GDB variable values:
- Check for null pointer dereferences (variable values show `0x0`)
- Check for buffer overflows (array access with out-of-bounds index)
- Check for use-after-free (pointer to freed memory)
- Check for uninitialized variables
- Check for integer overflow/underflow
- Check for invalid type casts

### Step 5: Generate Markdown Report

Write the analysis results to a Markdown file with the following naming convention:

```
core_analysis_<process_name>_<pid>.md
```

For example: `core_analysis_myapp_12345.md`

Save the file in the user's current working directory.

**Report structure — use this exact template:**

```markdown
# Core Dump 分析报告

## 基本信息

| 项目 | 值 |
|------|-----|
| 主机地址 | <host> |
| 可执行文件 | <executable_path> |
| Core 文件 | <core_path> |
| Core 文件大小 | <size from ls -lh> |
| 进程名 | <process_name> |
| PID | <pid> |
| 源码路径 | <source_path> |
| 分析时间 | <current date/time> |

## 崩溃信号

<Signal info from GDB, e.g.: Program terminated with signal SIGSEGV, Segmentation fault>

## 崩溃线程回溯

<Main thread backtrace with full locals/args>

### 寄存器状态

<Register dump for the crash thread>

### 函数参数

<info args output>

### 局部变量

<info locals output>

## 源码上下文分析

### Frame 0: <function_name> (<source_file>:<line>)

<Source code excerpt with ±10 lines around crash line, with the crash line highlighted>

**变量值：**
<Variable values from info locals/args for this frame>

**分析：**
<Specific analysis of what went wrong at this line based on variable values and code logic>

### Frame 1: <function_name> (<source_file>:<line>)

<Source code excerpt with ±10 lines around crash line>

**变量值：**
<Variable values for this frame>

**分析：**
<Analysis for this frame>

<Repeat for each relevant frame up to Frame 4>

## 所有线程回溯

<thread apply all bt output>

## 共享库列表

<info sharedlibrary output>

## 分析结论

<Based on the GDB output AND source code analysis, provide a comprehensive root cause analysis:
- What signal caused the crash?
- Which function/frame did the crash occur in?
- What specific line of code caused the crash?
- What was the root cause (null pointer, buffer overflow, use-after-free, etc.)?
- How did the program reach this state (call chain analysis)?
- Is the crash in user code or a library?
- Are there any deadlock indicators from the thread states?
- Suggested fix or investigation direction>
```

### Step 6: Cleanup

After analysis is complete:
1. Inform the user of the output file path
2. Provide a brief summary of the crash root cause

## Source Code Path Mapping Details

The mapping between remote Linux paths and local Windows paths is critical for source context analysis. Here are common mapping patterns:

| Remote Path Pattern | Local Path Pattern | Example |
|---------------------|-------------------|---------|
| `/home/user/project/src/foo.c` | `<source_path>\src\foo.c` | `H:\work\source\myapp\src\foo.c` |
| `/opt/build/project/lib/bar.cpp` | `<source_path>\lib\bar.cpp` | `H:\work\source\myapp\lib\bar.cpp` |
| `../src/baz.c` | `<source_path>\src\baz.c` | `H:\work\source\myapp\src\baz.c` |

**Mapping algorithm:**
1. Parse the source file path from GDB output (e.g., `at /home/user/project/src/main.cpp:42`)
2. Try to find the file under `<source_path>` using the filename: `Glob("<source_path>/**/<filename>")`
3. If multiple matches found, prefer the one whose relative path suffix matches the GDB path suffix
4. If no match found, note in the report that source file was not found locally

## Error Handling

| Error | Action |
|-------|--------|
| SSH connection failed | Report connection error details, suggest checking host/port/credentials |
| GDB not installed | Report to user, suggest `yum install gdb` or `apt-get install gdb` |
| Executable not found | Report path error, suggest checking the path |
| Core file not found | Report path error, suggest checking core dump location (`/var/core/`, current directory, or `ulimit -c` setting) |
| GDB crashes or hangs | Try running with fewer commands, increase timeout |
| Debug symbols missing | Note in report that analysis is limited without debug symbols, suggest installing `-debuginfo` or `-dbg` packages |
| Source path not found locally | Warn user, continue analysis without source context, note in report |
| Source file not found locally | Note in report for that specific frame, skip source context for that frame |
| Path mapping fails | Use Glob to search by filename, if still not found, skip source context |

## Tips

- If the executable has been updated since the core was generated, GDB will warn about mismatch. Note this in the report as it affects accuracy.
- If debug symbols are not available, the backtrace may show `??` for function names. Suggest installing debug packages.
- For very large core files (>1GB), GDB may take a long time to load. Warn the user.
- The `file` command on a core file can reveal the executable name and signal number even before running GDB.
- Source code analysis is most valuable for the top 3-5 frames of the crash thread. Focus source reading on those frames.
- When reading source code, pay attention to the values of variables shown by GDB — they often reveal the exact cause of the crash.
- If the source code version doesn't match the binary (different commit), note this in the report as line numbers may not correspond.
