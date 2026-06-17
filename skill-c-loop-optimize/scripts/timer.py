#!/usr/bin/env python3
"""timer.py — 循环计时器管理 (cross-platform)

用法:
  timer.py start                    — 初始化计时器
  timer.py check                    — 检测是否超时 (>=1h / leave expired / max 8h)
  timer.py elapsed                  — 输出已用秒数
  timer.py set-leave <datetime>     — 设置离开模式截止时间
  timer.py iteration-increment      — 迭代计数 +1

Exit code:
  0 = 继续运行
  1 = 错误
  2 = 中断 (hourly/leave_expired/max_time)
"""

import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path


_FIELD = '%Y-%m-%dT%H:%M:%S'
MAX_TOTAL_SECONDS = 28800  # 8h hard limit
HOURLY_INTERVAL = 3600     # 1h between user interrupts


def _timer_path(timer_dir: str = '') -> Path:
    d = Path(timer_dir).resolve() if timer_dir else Path.cwd().resolve()
    return d / '_loop_timer.txt'


def _read_timer(timer_dir: str = '') -> dict | None:
    path = _timer_path(timer_dir)
    if not path.exists():
        return None
    data = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if '=' in line:
            k, v = line.split('=', 1)
            data[k.strip()] = v.strip()
    return data


def _write_timer(data: dict, timer_dir: str = ''):
    path = _timer_path(timer_dir)
    lines = [f'{k}={v}' for k, v in data.items()]
    path.write_text('\n'.join(lines), encoding='utf-8')


def _now() -> str:
    return datetime.now().strftime(_FIELD)


def _prefix(tag: str) -> str:
    return f'TIMER:{tag}'


def cmd_start(timer_dir: str = '') -> int:
    data = {
        'start_time': _now(),
        'leave_mode': 'false',
        'leave_until': '',
        'iterations': '0',
        'last_interrupt': '',
    }
    _write_timer(data, timer_dir)
    print(f"{_prefix('start')} started at {data['start_time']}")
    return 0


def cmd_check(timer_dir: str = '') -> int:
    data = _read_timer(timer_dir)
    if not data:
        print(f"{_prefix('error')} timer_file_not_found")
        return 1

    start = datetime.strptime(data['start_time'], _FIELD)
    elapsed = (datetime.now() - start).total_seconds()
    it = data['iterations']

    # 1. Leave mode check
    if data.get('leave_mode') == 'true' and data.get('leave_until'):
        leave_until = datetime.strptime(data['leave_until'], _FIELD)
        if datetime.now() >= leave_until:
            print(f"{_prefix('interrupt')} reason=leave_expired elapsed={elapsed:.0f} iterations={it}")
            return 2
        remaining_min = (leave_until - datetime.now()).total_seconds() / 60
        print(f"{_prefix('continue')} leave_active remaining_min={remaining_min:.0f} elapsed={elapsed:.0f} iterations={it}")
        return 0

    # 2. Max total time check (8h hard limit)
    if elapsed >= MAX_TOTAL_SECONDS:
        print(f"{_prefix('interrupt')} reason=max_time elapsed={elapsed:.0f} iterations={it}")
        return 2

    # 3. Hourly interrupt check
    if elapsed >= HOURLY_INTERVAL:
        last_interrupt = data.get('last_interrupt', '')
        if last_interrupt:
            li = datetime.strptime(last_interrupt, _FIELD)
            since_last = (datetime.now() - li).total_seconds()
        else:
            since_last = 999999

        if since_last >= HOURLY_INTERVAL:
            data['last_interrupt'] = _now()
            _write_timer(data, timer_dir)
            print(f"{_prefix('interrupt')} reason=hourly elapsed={elapsed:.0f} iterations={it}")
            return 2

    print(f"{_prefix('continue')} elapsed={elapsed:.0f} iterations={it}")
    return 0


def cmd_elapsed(timer_dir: str = '') -> int:
    data = _read_timer(timer_dir)
    if not data:
        print("0")
        return 1
    start = datetime.strptime(data['start_time'], _FIELD)
    elapsed = (datetime.now() - start).total_seconds()
    print(f"{elapsed:.0f}")
    return 0


def cmd_set_leave(timer_dir: str = '', value: str = '') -> int:
    data = _read_timer(timer_dir)
    if not data:
        print(f"{_prefix('error')} no timer, call start first")
        return 1
    data['leave_mode'] = 'true'
    if value:
        data['leave_until'] = value
    _write_timer(data, timer_dir)
    print(f"{_prefix('set_leave')} until {data['leave_until']}")
    return 0


def cmd_iteration_increment(timer_dir: str = '') -> int:
    data = _read_timer(timer_dir)
    if not data:
        print(f"{_prefix('error')} no timer")
        return 1
    it = int(data['iterations']) + 1
    data['iterations'] = str(it)
    _write_timer(data, timer_dir)
    print(f"{_prefix('iteration')} {it}")
    return 0


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['start', 'check', 'elapsed', 'set-leave', 'iteration-increment'])
    parser.add_argument('value', nargs='?', default='')
    parser.add_argument('--timer-dir', default='')
    args = parser.parse_args()

    td = args.timer_dir

    match args.action:
        case 'start':
            ec = cmd_start(td)
        case 'check':
            ec = cmd_check(td)
        case 'elapsed':
            ec = cmd_elapsed(td)
        case 'set-leave':
            ec = cmd_set_leave(td, args.value)
        case 'iteration-increment':
            ec = cmd_iteration_increment(td)
        case _:
            ec = 1

    sys.exit(ec)


if __name__ == '__main__':
    main()
