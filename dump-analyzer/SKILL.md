---
name: dump-analyzer
description: |
  Analyze Windows crash dump files (.dmp) using WinDbg/cdb to identify crash root causes.
  Use this skill when the user wants to analyze a crash dump, investigate a process crash,
  debug a coredump/minidump, or asks about why a program crashed. Triggers on mentions of
  dump files, crash analysis, WinDbg, cdb, .dmp files, process crashes, access violations,
  or any request to investigate application failures from dump files.
  Required inputs: dump file path, PDB symbol path, source code path, WinDbg/cdb path.
---

# Dump File Crash Analyzer

Analyze Windows crash dump files using WinDbg/cdb command-line debugger to identify crash root causes and generate structured analysis reports.

## Required Inputs

Before starting, collect these four inputs from the user. If any is missing, ask for it:

| Input | Description | Example |
|-------|-------------|---------|
| **dump位置** | Path to the .dmp crash dump file | `D:\dump\crash.dmp` |
| **pdb位置** | Path to PDB symbol files directory | `H:\work\packs\out\pdb` |
| **代码位置** | Path(s) to source code directories (can be multiple, semicolon-separated) | `H:\work\CBB\Set_VxSOE\trunk` |
| **windbg位置** | Path to WinDbg/cdb installation directory (must contain cdb.exe) | `G:\software\windbg-x86-win10` |

## Analysis Workflow

Execute the following steps in order. Do NOT skip any step.

### Step 1: Prepare Working Directory

Create a temporary working directory and copy the dump file to avoid issues with spaces in file paths:

```
1. Create directory: D:\dump\ (if not exists)
2. Copy dump file to: D:\dump\crash.dmp
3. Verify the copy succeeded (check file size > 0)
```

### Step 2: Create WinDbg Script

Write a WinDbg script file at `D:\dump\windbg_script.txt` with the following content:

```
~*kbn
!analyze -v
.ecxr
kbn
~#s
kbn
.frame 0n0
dv /t /v
q
```

This script:
- `~*kbn` — Prints all threads' call stacks with frame numbers, module info, and parameters (the `n` flag shows frame numbers and args-to-child, which helps identify function parameters)
- `!analyze -v` — Detailed crash analysis (exception type, faulting module, stack)
- `.ecxr` — Switch to exception context (the crash point). May fail if VEH didn't save EXCEPTION_POINTERS
- `kbn` — Print the crash thread's stack at the exception point (with args)
- `~#s` — Switch to the thread that caused the exception (fallback if `.ecxr` failed; `!analyze -v` usually identifies this thread)
- `kbn` — Print the exception thread's stack (with args)
- `.frame 0n0` — Switch to frame 0 (top of stack)
- `dv /t /v` — Display local variables with types and memory locations (reveals `this` pointer, parameters, etc.)
- `q` — Quit the debugger

**Why the enhanced script:**
- `~*kbn` (instead of `~*kv`) — The `n` flag shows function arguments, essential for identifying object pointers like `this=0x...`
- `~#s` + `kbn` — Fallback when `.ecxr` fails (common with VEH-generated dumps). `~#s` switches to the exception thread identified by `!analyze -v`
- `.frame 0n0` + `dv /t /v` — Reveals local variables including the `this` pointer, which is critical for inspecting object state (e.g., `pACSDBConn_ = 0x0` proves NULL pointer)

### Step 3: Execute cdb.exe Analysis

Run cdb.exe with the following command. Use the RunCommand tool with `blocking=true`:

**First attempt — with Microsoft symbol server (recommended):**

```
<windbg位置>\cdb.exe -y "srv*D:\Symbols*https://msdl.microsoft.com/download/symbols;<pdb位置>" -z "D:\dump\crash.dmp" -logo "D:\dump\dump_full.txt" -cf "D:\dump\windbg_script.txt"
```

**If symbol server is unreachable (no internet), fall back to local symbols only:**

```
<windbg位置>\cdb.exe -y "<pdb位置>" -z "D:\dump\crash.dmp" -logo "D:\dump\dump_full.txt" -cf "D:\dump\windbg_script.txt"
```

**Important notes:**
- The `-y` parameter specifies the symbol path. If PDB files are in multiple directories, separate with semicolons: `path1;path2`
- `srv*D:\Symbols*https://msdl.microsoft.com/download/symbols` configures Microsoft public symbol server with local cache at `D:\Symbols`. This resolves ntdll/kernel32/user32 symbol mismatches that cause `!analyze -v` to fail with "OS symbols are WRONG"
- The `-z` parameter specifies the dump file
- The `-logo` parameter specifies the output log file
- The `-cf` parameter specifies the script file
- cdb.exe is the command-line version of WinDbg, located in the same directory
- For x86 dumps use x86 cdb.exe, for x64 dumps use x64 cdb.exe
- If cdb.exe path contains spaces, use proper quoting
- **Symbol server timeout**: If the symbol server is unreachable, cdb.exe may hang for a long time. In this case, kill the process and retry with the fallback command (without symbol server)

If the first run produces no output or fails, try running with stderr redirection:
```
<windbg位置>\cdb.exe -y "srv*D:\Symbols*https://msdl.microsoft.com/download/symbols;<pdb位置>" -z "D:\dump\crash.dmp" -logo "D:\dump\dump_full.txt" -cf "D:\dump\windbg_script.txt" 2>&1
```

### Step 4: Parse the Analysis Output

Read `D:\dump\dump_full.txt` and extract the following key information:

1. **Process information** — From cdb startup output or `~*kbn` output:
   - Process name (from module list or dump file name)
   - PID (Process ID, typically shown as `Id: <PID>.<TID>` in thread listing, e.g., `Id: 2514.250c` means PID=0x2514)

2. **Exception information** — From `!analyze -v` output:
   - Exception type (e.g., Access Violation, C++ Exception, Stack Overflow)
   - Exception code and address
   - Faulting module name and offset
   - Faulting instruction (if available)

3. **Crash thread call stack** — From `!analyze -v` or `.ecxr` + `kbn` output:
   - Full call stack of the crashing thread
   - Module names and function names at each frame
   - Frame offsets (helps locate exact source line)

4. **All threads overview** — From `~*kbn` output:
   - Thread count
   - Each thread's state (running, waiting, etc.)
   - Brief function at top of each thread's stack

5. **Key patterns to look for**:
   - `ACCESS_VIOLATION` — Null pointer dereference or use-after-free
   - `STATUS_STACK_OVERFLOW` — Infinite recursion or excessive stack allocation
   - `C++ EH` — Unhandled C++ exception
   - `KERNELBASE!RaiseException` — Exception thrown deliberately
   - Functions like `operator delete`, `free`, `~destructor` — Possible use-after-free
   - Functions like `operator new`, `malloc` — Possible allocation failure

6. **Check if crash thread was found** — After parsing, verify ONE of these succeeded:
   - `.ecxr` succeeded (output shows `Stack trace for last set context` with app code frames), OR
   - `~#s` succeeded (output shows a thread with app code frames, not just system waits), OR
   - `!analyze -v` identified the faulting thread and module

   **If NONE of these succeeded** (e.g., `.ecxr` failed with "Minidump doesn't have an exception context", `~#s` shows no exception thread, `!analyze -v` reports "OS symbols are WRONG"), proceed to **Step 4b: Manual Exception Context Recovery**.

### Step 4b: Manual Exception Context Recovery (Fallback)

**When to use:** Step 4 found NO crash thread (`.ecxr` failed, `~#s` failed, `!analyze -v` reported wrong symbols). This is common with VEH-generated dumps where `EXCEPTION_POINTERS` was not saved to the dump's exception stream.

**Core insight:** Even when `.ecxr` fails, the exception `CONTEXT` structure still exists in the process memory (on the stack). The WER (Windows Error Reporting) thread received it via `UnhandledExceptionFilter`. We can find it by dumping stack memory.

#### 4b.1: Identify the WER Thread

From the `~*kbn` output in `dump_full.txt`, find the thread whose stack contains ANY of these functions:
- `ntdll!UnhandledExceptionFilter`
- `kernelbase!BasepReportFault` or `kernel32!BasepReportFault`
- `wer!WerpLaunchAeDebug` or `Faultrep!WerpLaunchAeDebug`
- `ntdll!RtlpExecuteHandlerForException`

Note that thread number (e.g., Thread 22). Also note any thread containing `ntdll!DbgBreakPoint` (debugger attach breakpoint — confirms crash in progress).

#### 4b.2: Identify Threads with Application Code

From the same `~*kbn` output, find threads whose stacks contain application module names (e.g., `FFHADal!`, `FFHAClient!`, `VFHAView!`, or any module from the user's code). These are candidate crash threads. Note their thread numbers and stack addresses (the `ChildEBP` and `ESP` values from the stack trace).

**If NO thread has application code frames in `~*kbn`**, the crash thread's stack was not captured in the minidump. The only way to find the crash point is through the exception context (Step 4b.3).

#### 4b.3: Create Fallback Script to Dump Stack Memory

Create a second WinDbg script at `D:\dump\windbg_fallback.txt`. This script dumps the WER thread's stack memory to find the exception context pointer:

```
~<WER_thread_number>s
r esp
dps esp esp+0x800
~<app_code_thread_number>s
r esp
dps esp esp+0x800
q
```

Replace `<WER_thread_number>` and `<app_code_thread_number>` with the actual thread numbers found in 4b.1 and 4b.2. If there are multiple app-code threads, add `~<n>s` + `dps` blocks for each.

Run this fallback script:
```
<windbg位置>\cdb.exe -y "<pdb位置>" -z "D:\dump\crash.dmp" -logo "D:\dump\dump_fallback.txt" -cf "D:\dump\windbg_fallback.txt"
```

#### 4b.4: Find Exception Context Address

Read `D:\dump\dump_fallback.txt`. In the `dps` output, look for addresses that:
- Point to stack memory (addresses close to the `esp` value shown, typically `07bfXXXX` or `00xxxxxx` range)
- Appear multiple times across different threads' stack dumps
- Are followed by values that look like register dumps (small values, pointers to known modules)

The `EXCEPTION_POINTERS` structure has two pointers:
```
struct EXCEPTION_POINTERS {
    PEXCEPTION_RECORD ExceptionRecord;  // offset +0x00
    PCONTEXT          ContextRecord;    // offset +0x04  ← THIS is what .cxr needs
};
```

So in the `dps` output, look for pairs of pointers where the second one points to stack memory. That second address is the `CONTEXT` structure address.

#### 4b.5: Load Exception Context and Get Crash Stack

Create a third script at `D:\dump\windbg_cxr.txt` that tries `.cxr` on candidate addresses:

```
.cxr <candidate_address_1>
kbn
.frame 0n0
dv /t /v
.cxr <candidate_address_2>
kbn
.frame 0n0
dv /t /v
q
```

Try each candidate address found in 4b.4. When `.cxr` succeeds, `kbn` will show the crash thread's stack with application code frames, and `dv /t /v` will show local variables (including the `this` pointer).

Run:
```
<windbg位置>\cdb.exe -y "<pdb位置>" -z "D:\dump\crash.dmp" -logo "D:\dump\dump_cxr.txt" -cf "D:\dump\windbg_cxr.txt"
```

#### 4b.6: Inspect Object Members (Optional but Powerful)

Once you have the `this` pointer from `dv /t /v` output (e.g., `class CDBSession * this = 0x0b6d0370`), use the `dx` command to inspect object members:

```
dx -r1 ((<Module>!<Class> *)<address>)
```

Example:
```
dx -r1 ((FFHADal!CDBSession *)0xb6d0370)
```

This reveals all member variables and their values, which is critical for identifying:
- NULL member pointers (e.g., `pACSDBConn_ : 0x0`)
- Error codes (e.g., `errDAL_ : FF_ALARM_DAL_E_CONN (7)`)
- Invalid states

Create a script `D:\dump\windbg_dx.txt`:
```
.cxr <working_address>
dx -r1 ((<Module>!<Class> *)<this_address>)
q
```

Run:
```
<windbg位置>\cdb.exe -y "<pdb位置>" -z "D:\dump\crash.dmp" -logo "D:\dump\dump_dx.txt" -cf "D:\dump\windbg_dx.txt"
```

#### 4b.7: Alternative — Use Newer WinDbg (DbgX.Shell)

If the user has a newer WinDbg installed (e.g., `G:\software\Microsoft.WinDbg_*\DbgX.Shell.exe`), the newer `cdb.exe` from that package may automatically load the exception context even when `.ecxr` fails. Try using that `cdb.exe` path instead:

```
G:\software\Microsoft.WinDbg_1.2007.6001.0_neutral__8wekyb3d8bbwe\cdb.exe -y "..." -z "..." -logo "..." -cf "..."
```

(Note: `DbgX.Shell.exe` is the GUI; `cdb.exe` in the same directory is the command-line version.)

### Step 5: Search Source Code for Root Cause

Based on the crash call stack, search the source code directories to find the exact crash location:

1. **Identify the top user-code frame** — Skip system/framework frames (ntdll, kernel32, user32, wxWidgets internals) and find the first frame that belongs to the application's own code.

2. **Search for the crashing function** — Use SearchCodebase or Grep to find the function in the source code directories provided by the user.

3. **Analyze the function** — Read the source file around the crash point. Look for:
   - Null pointer dereference
   - Use-after-free (accessing deleted objects)
   - Out-of-bounds array access
   - Uninitialized variables
   - Thread safety issues (accessing shared data without locks)
   - Object lifetime issues (callback/event handler on destroyed object)

4. **Trace the data flow** — Follow the chain from the crash point backward:
   - Where did the invalid pointer/value come from?
   - What caused the object to be deleted/invalidated?
   - Is there a race condition between threads?

5. **Check related code** — Look at callers, constructors, destructors, and event handlers that interact with the crashing code.

### Step 6: Generate Analysis Report

Write a structured Markdown report to the same directory as the original dump file. Use the naming convention: `<ProcessName>_PID_<pid>_crash_analysis.md`

The PID must be extracted from the dump analysis output (see Step 4). This ensures multiple dump files from different processes can be distinguished.

The report MUST contain these sections:

```markdown
# <ProcessName>.exe 崩溃分析报告

## 一、基本信息

| 项目 | 内容 |
|------|------|
| 进程名 | <name> |
| PID | <pid> |
| 崩溃时间 | <time> |
| 操作系统 | <os version> |
| 崩溃线程 | <thread id> |

## 二、异常信息

| 项目 | 内容 |
|------|------|
| 异常类型 | <exception type> |
| 异常地址 | <address> |
| 崩溃模块 | <module name> |

## 三、崩溃调用栈

<Full call stack with annotations>

## 四、根本原因分析

### 4.1 崩溃直接原因
<What directly caused the crash>

### 4.2 崩溃触发链路
<Step-by-step chain from trigger to crash>

### 4.3 根因
<The underlying design/coding flaw>

## 五、其他线程状态

<Table of all threads and their states>

## 六、修复方案

<One or more fix proposals with code examples>

## 七、复现条件

<Conditions needed to reproduce>

## 八、风险等级

| 维度 | 评估 |
|------|------|
| 严重程度 | <High/Medium/Low> |
| 触发概率 | <High/Medium/Low> |
| 影响范围 | <scope> |
| 修复难度 | <High/Medium/Low> |
```

### Step 7: Cleanup Temporary Files

Remove all temporary files created during analysis (including fallback files from Step 4b):

```
Remove-Item "D:\dump\crash.dmp", "D:\dump\dump_full.txt", "D:\dump\windbg_script.txt", "D:\dump\dump_fallback.txt", "D:\dump\windbg_fallback.txt", "D:\dump\dump_cxr.txt", "D:\dump\windbg_cxr.txt", "D:\dump\dump_dx.txt", "D:\dump\windbg_dx.txt" -Force -ErrorAction SilentlyContinue
```

## Common Crash Patterns and Analysis Tips

### Use-After-Free (最常见的崩溃模式)
- **Call stack signature**: Destructor → operator delete → later access through dangling pointer
- **Look for**: Event handlers/callbacks on destroyed objects, observer patterns without unregistration
- **Fix**: Unregister callbacks before destroying objects, use weak references, add null checks

### Null Pointer Dereference
- **Call stack signature**: Access violation reading/writing address 0x00000000 or near-zero
- **Look for**: Unchecked return values, uninitialized pointers, race conditions in initialization
- **Fix**: Add null checks, validate return values, ensure proper initialization order

### Stack Overflow
- **Call stack signature**: Recursive pattern in call stack, ntdll!KiUserExceptionDispatcher with stack overflow
- **Look for**: Infinite recursion, very large stack-allocated arrays
- **Fix**: Add recursion depth limits, use heap allocation for large data

### Thread Safety Issues / Race Condition
- **Call stack signature**: Crash in data structure operations (map, vector, string) from multiple threads; NULL pointer that was non-NULL moments earlier (check via `dv /t /v` + `dx`)
- **Look for**: Shared data accessed without locks, UI operations from worker threads, pointer checked non-NULL then used as NULL (proves another thread modified it between check and use)
- **Diagnostic technique**: Use `dx -r1 ((Module!Class *)this_ptr)` to inspect object state. If a member pointer is NULL but code passed a NULL check earlier, it was set to NULL by another thread — this proves a race condition
- **Fix**: Add mutex/critical section around ALL access paths (not just the crash point), use message passing for cross-thread communication

### C++ Exception
- **Call stack signature**: KERNELBASE!RaiseException → CxxThrowException → ntdll!KiUserExceptionDispatcher
- **Look for**: Uncaught thrown exceptions, throw in destructors, exception during exception handling
- **Fix**: Add try-catch blocks, ensure destructors are noexcept

## Troubleshooting

| Problem | Solution |
|---------|----------|
| cdb.exe not found | Verify windbg位置 path, check for cdb.exe (not windbg.exe) |
| No output in dump_full.txt | Try running with stderr redirect `2>&1`, check dump file is valid |
| Symbol not found (no function names) | Verify pdb位置 path, ensure PDB files match the binary version |
| Call stack shows only addresses | Symbol files don't match the binary, ask user for correct PDB path |
| Access denied reading dump file | Copy dump to a writable directory first |
| cdb.exe hangs | Add timeout to RunCommand, or use smaller script (just `!analyze -v; q`) |
| **"OS symbols are WRONG"** | See "Resolving System Symbol Mismatches" section below |
| `.ecxr` fails "Minidump doesn't have an exception context" | VEH didn't save `EXCEPTION_POINTERS`. Follow **Step 4b: Manual Exception Context Recovery** — dump WER thread's stack with `dps`, find `CONTEXT` address, use `.cxr <addr>` manually |
| `~#s` shows wrong thread (main thread, no app code) | `!analyze -v` couldn't identify exception thread (wrong symbols). Follow **Step 4b** to find crash thread manually via stack memory dump |
| `dv /t /v` shows no local variables | Wrong frame or no symbols. Ensure `.frame 0n0` is run after `.cxr` succeeds. Verify PDB matches the binary |
| Need to inspect object members | Use `dx -r1 ((Module!Class *)addr)` command (see Step 4b.6). Requires the `this` pointer from `dv /t /v` output |

### Resolving System Symbol Mismatches

When `!analyze -v` reports "OS symbols are WRONG", it means the ntdll.pdb doesn't match the ntdll.dll in the dump. This prevents proper exception analysis.

**Solution 1: Use Microsoft symbol server (recommended, requires internet)**

Add `srv*D:\Symbols*https://msdl.microsoft.com/download/symbols` to the `-y` parameter:

```
cdb -y "srv*D:\Symbols*https://msdl.microsoft.com/download/symbols;<pdb位置>" -z crash.dmp ...
```

This automatically downloads matching system symbols (ntdll, kernel32, user32, etc.) and caches them in `D:\Symbols`.

**Solution 2: Copy symbols from the crashed machine**

Copy these files from the crashed machine to a local directory, then add it to the symbol path:
- `C:\Windows\System32\ntdll.dll` and `ntdll.pdb`
- `C:\Windows\System32\kernel32.dll` and `kernelbase.dll`
- `C:\Windows\System32\user32.dll`

PDB files must be placed in the WinDbg directory structure: `<symroot>\ntdll.pdb\<GUID>\ntdll.pdb`

**Solution 3: Use symchk to batch-download symbols**

```powershell
# Download symbols for all modules in the dump
symchk.exe "D:\dump\crash.dmp" /s "srv*D:\Symbols*https://msdl.microsoft.com/download/symbols"
```

**Solution 4: Manual analysis when symbols cannot be resolved**

If none of the above work, use these techniques to manually extract crash information:

1. `~*kv` — Get all thread stacks (user-module symbols usually work even without system symbols)
2. `~0s` then `dps <stack_range>` — Dump raw stack memory to find exception codes
3. Look for `0xC0000005` (ACCESS_VIOLATION) or `0xC00000FD` (STACK_OVERFLOW) in stack dumps
4. Identify the crash thread by finding the thread with `KiUserExceptionDispatcher` or `UnhandledExceptionFilter` in its stack
