#!/usr/bin/env python3
"""heartbeat.py — 循环心跳监控 (cross-platform, 离开模式用)

在后台运行，定期记录心跳和检测停滞。
具体循环驱动由 agent 根据 SKILL.md 状态机自行完成。
本脚本只负责: 记录时间戳、检测停滞、到达截止时间后写入停止标记。

用法:
  heartbeat.py --project-dir <dir> --until <yyyy-MM-ddTHH:mm:ss>
  heartbeat.py --project-dir <dir> --stop

Exit code: 0=正常停止, 1=参数错误
"""

import sys
import time
import hashlib
import re
from datetime import datetime
from pathlib import Path


STOP_REASON_MANUAL = 'manual'
STOP_REASON_DEADLINE = 'deadline'
POLL_SECONDS = 30
STALL_WARN_THRESHOLD = 10  # 10 polls * 30s = 5 min


def _write_stop(stop_file: Path, reason: str):
    ts = datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    stop_file.write_text(f'stop_reason={reason}\nstop_time={ts}\n', encoding='utf-8')
    print(f"HEARTBEAT: stop signal written (reason={reason})")


def _write_heartbeat(heartbeat_file: Path, iteration: int | None, ctx_hash: str):
    ts = datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    parts = [f'timestamp={ts}', f'iteration={iteration if iteration is not None else "?"}', f'ctx_hash={ctx_hash}']
    heartbeat_file.write_text('\n'.join(parts), encoding='utf-8')


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-dir', default='')
    parser.add_argument('--until', default='')
    parser.add_argument('--stop', action='store_true')
    args = parser.parse_args()

    base = Path(args.project_dir).resolve() if args.project_dir else Path.cwd().resolve()
    stop_file = base / '_loop_stop.txt'
    ctx_file = base / '_loop_context.md'
    timer_file = base / '_loop_timer.txt'
    heartbeat_file = base / '_loop_heartbeat.txt'

    if args.stop:
        _write_stop(stop_file, STOP_REASON_MANUAL)
        return 0

    if not args.until:
        print("HEARTBEAT: requires --until <datetime>", file=sys.stderr)
        return 1

    stop_at = datetime.strptime(args.until, '%Y-%m-%dT%H:%M:%S')
    print(f"HEARTBEAT: monitoring until {args.until}")

    last_hash = ''
    last_iter = -1
    stall_count = 0

    try:
        while datetime.now() < stop_at:
            if stop_file.exists():
                print("HEARTBEAT: stop file detected, exiting")
                break

            # Check context file changes
            if ctx_file.exists():
                h = hashlib.md5(ctx_file.read_bytes()).hexdigest()
                if h != last_hash:
                    last_hash = h
                    print(f"HEARTBEAT: context updated at {datetime.now().strftime('%H:%M:%S')}")

            # Read current iteration from timer file
            current_iter = None
            if timer_file.exists():
                raw = timer_file.read_text(encoding='utf-8')
                m = re.search(r'iterations=(\d+)', raw)
                if m:
                    cur = int(m.group(1))
                    current_iter = cur
                    if cur == last_iter and last_iter >= 0:
                        stall_count += 1
                        if stall_count >= STALL_WARN_THRESHOLD:
                            print(f"HEARTBEAT: WARNING - stalled for 5+ minutes (iteration {cur})")
                            stall_count = 0
                    else:
                        last_iter = cur
                        stall_count = 0

            # Write heartbeat timestamp
            _write_heartbeat(heartbeat_file, current_iter, last_hash)

            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        pass

    # Deadline reached
    if datetime.now() >= stop_at and not stop_file.exists():
        _write_stop(stop_file, STOP_REASON_DEADLINE)

    print(f"HEARTBEAT: stopped at {datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
