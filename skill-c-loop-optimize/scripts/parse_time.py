#!/usr/bin/env python3
"""parse_time.py — 自然语言时间解析 (cross-platform)

将用户输入的"明天6点"、"再跑2小时"等解析为绝对时间字符串。
用法: parse_time.py --text <自然语言时间> [--base-time <yyyy-MM-ddTHH:mm:ss>]
输出: yyyy-MM-ddTHH:mm:ss 格式的绝对时间
Exit code: 0=解析成功, 1=无法解析
"""

import sys
import re
from datetime import datetime, timedelta


FIELD = '%Y-%m-%dT%H:%M:%S'

# Chinese number word → int (longer compounds first to avoid partial replacement)
_CN_MAP = [
    ('十一', 11), ('十二', 12),
    ('零', 0), ('一', 1), ('二', 2), ('两', 2), ('三', 3),
    ('四', 4), ('五', 5), ('六', 6), ('七', 7), ('八', 8), ('九', 9),
    ('十', 10),
]


def _cn_to_digits(text: str) -> str:
    """Replace Chinese number words in text with Arabic digits."""
    result = text
    for cn, num in _CN_MAP:
        result = result.replace(cn, str(num))
    return result


def _hour_min_from(s: str) -> tuple[int | None, int]:
    """Extract hour and minute from a preprocessed string.
    Returns (hour, minute) or (None, 0) if no time pattern found.
    """
    # Pattern 1: HH:MM
    m = re.search(r'(\d{1,2})[：:](\d{2})(?!\d)', s)
    if m:
        return int(m.group(1)), int(m.group(2))

    # Pattern 2: X点Y分 / X点Y
    m = re.search(r'(\d{1,2})[时点](\d{1,2})?(?:分|刻)?', s)
    if m:
        hour = int(m.group(1))
        minute = 0
        raw_min = m.group(2)

        # Check for "半" (half past)
        if re.search(r'[时点]半', s):
            minute = 30
        # Check for "刻" (quarter), e.g. "六点三刻" = 6:45
        elif re.search(r'[时点](\d+)刻', s):
            k = int(re.search(r'[时点](\d+)刻', s).group(1))
            minute = {1: 15, 2: 30, 3: 45}.get(k, k * 15)
        elif raw_min is not None:
            minute = int(raw_min)

        return hour, minute

    return None, 0


def parse(text: str, base_time: str | None = None) -> str:
    """Parse natural language time string. Returns ISO datetime string or raises ValueError."""
    base = datetime.strptime(base_time, FIELD) if base_time else datetime.now()
    s = _cn_to_digits(text.strip())

    # --- Day offset ---
    day_offset = 1 if re.search(r'(明天|明日)', s) else 0

    # --- Midnight / 24:00 special case ---
    if re.search(r'(午夜|凌晨0|24[：:时])', s):
        return (base.date() + timedelta(days=1)).strftime('%Y-%m-%dT00:00:00')

    # --- Extract hour:minute ---
    hour, minute = _hour_min_from(s)
    if hour is None:
        # --- Relative time ---
        m = re.search(r'(\d+)\s*个?\s*(小时|分钟|分钟钟|秒)', s)
        if m:
            num = int(m.group(1))
            unit = m.group(2)
            delta = (
                timedelta(hours=num) if '小时' in unit else
                timedelta(minutes=num) if '分钟' in unit else
                timedelta(seconds=num)
            )
            return (base + delta).strftime(FIELD)

        # --- Iteration marker ---
        m = re.search(r'(\d+)\s*(轮|次|圈)', s)
        if m:
            return f"ITERATIONS:{m.group(1)}"

        # --- Direct ISO format ---
        try:
            return datetime.strptime(s, FIELD).strftime(FIELD)
        except ValueError:
            pass

        raise ValueError(f"cannot parse time text: '{text}'")

    # --- AM/PM adjustment ---
    is_pm = bool(re.search(r'(下午|晚上|傍晚)', s))
    is_am = bool(re.search(r'(上午|早上|凌晨)', s))
    # "中午" — keep as-is (12:00 is noon)

    if is_pm and hour < 12:
        hour += 12
    if is_am and hour >= 12:
        hour -= 12

    # --- Build target datetime ---
    if day_offset == 1:
        target = (base.date() + timedelta(days=1)).replace(hour=hour, minute=minute, second=0)
    else:
        target = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
        # If no explicit "今天" and target is in the past, advance to next day
        if not re.search(r'(今天|今日)', s) and not re.search(r'(明天|明日)', s) and target <= base:
            target += timedelta(days=1)

    return target.strftime(FIELD)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--text', required=True)
    parser.add_argument('--base-time', default='')
    args = parser.parse_args()

    bt = args.base_time or datetime.now().strftime(FIELD)
    try:
        result = parse(args.text, bt)
        print(result)
        return 0
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
