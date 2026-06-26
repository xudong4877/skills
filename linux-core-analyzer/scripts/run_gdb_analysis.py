#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
run_gdb_analysis.py - 远程 GDB Core Dump 分析脚本（Windows 本地入口）

功能：
  1. 通过 SSH 连接远程 Linux 主机
  2. 上传同目录下的 analyze_core.sh 到远程主机 /tmp
  3. 在远程主机执行 analyze_core.sh 进行 GDB 分析
  4. 将结果分文件下载到本地输出目录

用法：
    python run_gdb_analysis.py --host <IP> --user <用户> --password <密码> \
        --exe <远程可执行文件> --core <远程core文件> --output <本地输出目录> \
        [--port 22] [--timeout 300] [--mode all] [--frames 8]
"""
import paramiko
import sys
import os
import argparse
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REMOTE_SH = "analyze_core.sh"
REMOTE_SH_PATH = "/tmp/analyze_core.sh"

MODE_OUTPUTS = {
    "all": ["gdb_env.txt", "gdb_bt.txt", "gdb_regs.txt", "gdb_libs.txt", "gdb_src.txt"],
    "backtrace": ["gdb_env.txt", "gdb_bt.txt"],
    "registers": ["gdb_env.txt", "gdb_regs.txt"],
    "libs": ["gdb_env.txt", "gdb_libs.txt"],
    "threads": ["gdb_env.txt", "gdb_bt.txt"],
}

GDB_BASE = (
    'gdb -batch '
    '-ex "set pagination off" '
    '-ex "set print pretty on" '
    '-ex "file {exe}" '
    '-ex "core-file {core}"'
)

MODE_GDB_EXTRAS = {
    "all": '-ex "info threads" -ex "thread apply all bt" -ex "bt full" '
           '-ex "info registers" -ex "info frame" -ex "info args" -ex "info locals" '
           '-ex "info sharedlibrary" -ex "info signals" -ex "info target"',
    "backtrace": '-ex "info threads" -ex "thread apply all bt" -ex "bt full"',
    "registers": '-ex "info registers" -ex "info frame" -ex "info args" -ex "info locals"',
    "libs": '-ex "info sharedlibrary" -ex "info signals" -ex "info target"',
    "threads": '-ex "info threads" -ex "thread apply all bt"',
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Remote GDB core dump analysis via SSH (Windows entry point)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--host", required=True, help="SSH host IP")
    parser.add_argument("--port", type=int, default=22, help="SSH port (default: 22)")
    parser.add_argument("--user", required=True, help="SSH username")
    parser.add_argument("--password", required=True, help="SSH password")
    parser.add_argument("--exe", required=True, help="Remote executable path")
    parser.add_argument("--core", required=True, help="Remote core file path")
    parser.add_argument("--output", required=True, help="Local output directory for GDB results")
    parser.add_argument("--timeout", type=int, default=300, help="SSH command timeout in seconds (default: 300)")
    parser.add_argument("--mode", default="all", choices=list(MODE_GDB_EXTRAS.keys()),
                        help="Analysis mode (default: all)")
    parser.add_argument("--frames", type=int, default=8, help="Number of stack frames to list source for (default: 8)")
    return parser.parse_args()


def ssh_connect(host, port, user, password):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(host, port=port, username=user, password=password, timeout=15)
    return client


def run_remote_cmd(client, cmd, timeout):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    return out, err


def save_result(output_dir, fname, out, err):
    output_path = os.path.join(output_dir, fname)
    with open(output_path, "w", encoding="utf-8") as f:
        if out:
            f.write(out)
        if err:
            f.write("\n--- STDERR ---\n")
            f.write(err)
    total = len(out) + len(err)
    print(f"  Saved: {output_path} ({total} bytes)")
    return output_path


def main():
    args = parse_args()
    os.makedirs(args.output, exist_ok=True)

    print(f"Connecting to {args.user}@{args.host}:{args.port} ...")
    client = ssh_connect(args.host, args.port, args.user, args.password)
    print("Connected.")

    results = {}

    # Step 1: 环境验证
    print("Running: gdb_env.txt ...")
    verify_cmd = f'which gdb && gdb --version | head -1 && ls -lh "{args.core}" && ls -la "{args.exe}" && file "{args.core}"'
    out, err = run_remote_cmd(client, verify_cmd, 30)
    results["gdb_env.txt"] = save_result(args.output, "gdb_env.txt", out, err)

    # Step 2: 主分析（bt + regs + libs 合并为一次 GDB 调用，减少 core 加载次数）
    if args.mode in ("all", "backtrace", "registers", "libs", "threads"):
        print(f"Running: GDB analysis (mode={args.mode}) ...")
        t0 = time.time()
        gdb_cmd = GDB_BASE.format(exe=args.exe, core=args.core) + " " + MODE_GDB_EXTRAS[args.mode]
        out, err = run_remote_cmd(client, gdb_cmd + f' "{args.exe}" "{args.core}"', args.timeout)

        if args.mode == "all":
            results["gdb_bt.txt"] = save_result(args.output, "gdb_bt.txt", out, err)
        else:
            fname = MODE_OUTPUTS[args.mode][1]
            results[fname] = save_result(args.output, fname, out, err)
        print(f"  Elapsed: {time.time() - t0:.1f}s")

    # Step 3: 源码上下文（all 模式下单独获取，减少单次 GDB 命令长度）
    if args.mode == "all":
        print("Running: gdb_src.txt ...")
        t0 = time.time()
        frame_extras = ""
        for i in range(args.frames):
            frame_extras += f' -ex "frame {i}" -ex "list" -ex "info line"'
        gdb_src_cmd = GDB_BASE.format(exe=args.exe, core=args.core) + " " + frame_extras.strip()
        out, err = run_remote_cmd(client, gdb_src_cmd + f' "{args.exe}" "{args.core}"', args.timeout)
        results["gdb_src.txt"] = save_result(args.output, "gdb_src.txt", out, err)
        print(f"  Elapsed: {time.time() - t0:.1f}s")

    client.close()
    print("\nSSH connection closed.")
    print("Output files:")
    for fname, path in results.items():
        print(f"  {fname}: {path}")


if __name__ == "__main__":
    main()
