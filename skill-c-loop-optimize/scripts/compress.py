#!/usr/bin/env python3
"""compress.py — 上下文压缩 (cross-platform)

读取 _loop_context.md，移除冗余信息，保持模板精简。
用法: compress.py [--project-dir <dir>]

压缩规则:
  1. 超过 CODE_BLOCK_LINE_LIMIT 行的代码块替换为摘要
  2. 只保留标题/列表/表格/分隔线/状态行
  3. 合并连续空行
  4. 超过 MAX_LINES 行则进一步仅保留 H1-H3 + 列表 + 表格

Exit code: 0=成功, 1=文件不存在
"""

import sys
import re
from pathlib import Path


CODE_BLOCK_LINE_LIMIT = 60       # lines
CODE_BLOCK_CHAR_LIMIT = 1800     # chars (~60 lines * 30 cols)
SHORT_LINE_LIMIT = 80            # chars to consider a "short line"
MAX_LINES = 120                  # max lines before aggressive compression


def _compress_code_blocks(content: str) -> str:
    """Replace code blocks exceeding char limit with a summary marker.
    Uses re.finditer to match each block individually (avoids cross-block matching).
    """
    def _replacer(m):
        block_text = m.group(1)
        lines = block_text.splitlines()
        if len(lines) > CODE_BLOCK_LINE_LIMIT or len(block_text) > CODE_BLOCK_CHAR_LIMIT:
            line_count = len(lines)
            # Determine language from opening ```lang
            first_line = lines[0] if lines else ''
            lang = first_line.split('```', 1)[-1].strip() if first_line.startswith('```') else ''
            langs = f' ({lang})' if lang else ''
            return f'```{lang}\n<code block compressed: {line_count} lines{langs}, see source files>\n```'
        return m.group(0)

    # Match complete ```...``` blocks, capturing the inner content (with newlines)
    return re.sub(r'(?s)(```.*?```)', _replacer, content)


def _keep_line(text: str) -> bool:
    """Decide whether a line should be kept in the first pass."""
    if not text:
        return True  # empty lines kept for Rule 3 collapse
    return bool(
        re.match(r'^#{1,6}\s', text)           # heading
        or re.match(r'^[-*\d]+[\.\)]\s', text) # list item
        or re.match(r'^\|.+\|', text)           # table row
        or text == '---'                        # separator
        or re.match(r'^[A-Z]\w+:', text)        # key: value (e.g. "Goal:", "State:")
        or re.search(r'(todo|TODO|FIXME|HACK|error|warning|FAIL|PASS|Iteration|Goal|State)', text)
    )


def _keep_critical_line(text: str) -> bool:
    """Decide whether a line should survive aggressive compression (>120 lines)."""
    if not text:
        return True
    return bool(
        re.match(r'^#{1,3}\s', text)            # H1-H3
        or re.match(r'^-\s', text)              # unordered list
        or re.match(r'^\d+\.\s', text)          # ordered list
        or re.match(r'^\s*\|', text)            # table row
        or re.match(r'^(Goal|State|Files|Issues|Status):', text)
    )


def compress_file(ctx_path: Path) -> int:
    if not ctx_path.exists():
        print(f"COMPRESS: {ctx_path.name} not found", file=sys.stderr)
        return 1

    content = ctx_path.read_text(encoding='utf-8')
    orig_lines = len(content.splitlines())

    # Rule 1: compress long code blocks
    content = _compress_code_blocks(content)

    # Rule 2: keep only key lines
    lines = content.splitlines()
    compressed = []
    in_code = False
    for line in lines:
        if line.startswith('```'):
            in_code = not in_code
            compressed.append(line)
            continue
        if in_code:
            compressed.append(line)
            continue
        text = line.strip()
        if len(text) <= SHORT_LINE_LIMIT and _keep_line(text):
            compressed.append(line)
        elif len(text) > SHORT_LINE_LIMIT:
            # Long lines: keep only if they contain key markers
            if re.search(r'(todo|TODO|FIXME|HACK|error|warning|FAIL|PASS|Iteration)', text):
                compressed.append(line)

    # Rule 3: collapse consecutive empty lines
    result = []
    prev_empty = False
    for line in compressed:
        is_empty = (line.strip() == '')
        if is_empty and prev_empty:
            continue
        result.append(line)
        prev_empty = is_empty

    new_lines = len(result)

    # Rule 4: if still too many lines, keep only essentials
    if new_lines > MAX_LINES:
        critical = []
        in_block = False
        for line in result:
            if line.startswith('```'):
                in_block = not in_block
                critical.append(line)
                continue
            if in_block:
                critical.append(line)
                continue
            if _keep_critical_line(line.strip()):
                critical.append(line)
        result = critical
        new_lines = len(result)

    ctx_path.write_text('\n'.join(result), encoding='utf-8')
    saved = orig_lines - new_lines
    print(f"COMPRESS: {orig_lines} lines -> {new_lines} lines (saved {saved} lines)")
    return 0


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-dir', default='')
    args = parser.parse_args()

    base = Path(args.project_dir).resolve() if args.project_dir else Path.cwd().resolve()
    ctx = base / '_loop_context.md'
    sys.exit(compress_file(ctx))


if __name__ == '__main__':
    main()
