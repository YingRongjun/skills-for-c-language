---
name: c-loop-optimize
description: >
  C/C++ 代码自动循环优化：补全 stub → 修复编译错误 → 构建验证 → 质量优化，循环直至无提升空间。
  每 1 小时中断询问用户；支持"离开模式"指定截止时间自动运行。
  每次迭代自动压缩上下文以减少 token 消耗。
  当用户要求"自动优化"、"循环优化"、"全自动改代码"、"帮我跑通代码并优化"时调用。
---

# C/C++ Loop Optimize — 自动循环优化

将不完整 / 有编译错误 / 低质量的 C/C++ 代码，通过自动循环补全、修复、构建、优化，最终达到可发布质量。

## 编译工具链（MSVC / cl.exe）

| 文件 | 路径 |
|------|------|
| vcvars64.bat | 由 `precheck.py` 自动探测，或手动指定 |
| cl.exe (x64) | 由 `precheck.py` 自动探测 |

> 编译参数参考 `skill-build-win-app` 技能中记录的 MSVC 编译选项。

## 核心循环

```
         ┌──────────────────────────────────────────────┐
         │              优化循环 (由 agent 驱动)          │
         │                                              │
         │  CODE_COMPLETE → BUG_FIX → BUILD → QUALITY   │
         │       ↑              ↕             │         │
         │                   TEST_FIX         │         │
         │       └──── 仍有提升空间 ←──────────┘         │
         │                                              │
         │  中断条件:                                    │
         │    • 再无提升空间 → DONE                       │
         │    • 运行 >1h 未询问 → WAIT_USER              │
         │    • 用户设置离开模式 → CONTINUE 至截止时间     │
         │    • 总运行超 8h → FORCE_STOP                  │
         └──────────────────────────────────────────────┘
```

**驱动责任**：循环由 agent 自身根据状态机驱动，外部脚本（`heartbeat.py`）仅做心跳记录和停止标记。

---

## 一、状态机

每次迭代只有一个 **active state**。agent 在每个状态执行特定动作，然后推进到下一个状态。

```
INIT → CODE_COMPLETE → BUG_FIX → BUILD ──PASS──→ QUALITY_OPT → CHECK_DONE
                               ↑       ↘FAIL                            ↓
                               │        TEST_FIX                   HAS_GAP → CODE_COMPLETE
                               └── cl /c ─────────┘               NO_GAP → DONE
```

### 1.1 INIT — 初始化

**触发**：用户给出 C/C++ 代码和任务目标。

**动作**（严格执行以下顺序）：

```yaml
1. 环境预检:
   - 运行 `python scripts/precheck.py --project-dir <dir>`
   - 如果 FAIL，报告缺失项并终止
   - 记录 cl.exe 路径和 vcvars64.bat 路径

2. 项目探测:
   - 扫描项目目录下的 .c / .cpp / .cxx / .cc / .h / .hpp 文件
   - 排除 node_modules/ .git/ 等非源码目录
   - 收集所有源文件清单

3. 扫描占位符:
   - 在收集到的源文件中搜索:
     TODO / FIXME / HACK / XXX / stub / placeholder / /* TODO */ / // TODO

4. 初始编译:
   - 运行编译检查: cl /nologo /utf-8 /W4 /c <src_files>
   - 记录当前错误数和警告数

5. 确定最小循环次数 min_iterations:
   - 解析用户原始请求，判断是否明确指定了轮次（如"跑3轮"、"循环5次"）
   - 如果用户指定了轮次 N（N ≥ 1），则 min_iterations = N
   - 如果用户未指定轮次，**默认 min_iterations = 2**
   - 将 min_iterations 写入 _loop_context.md

6. 创建 _loop_context.md（完整格式）:
   - 任务目标
   - 源文件清单
   - 占位符列表（按文件分组）
   - 编译错误数
   - 最小循环次数（min_iterations）
   - 完成标准

7. 创建 _loop_timer.txt:
   - 运行 `python scripts/timer.py start --timer-dir <dir>`
   - 初始化 max_total_seconds=28800（8 小时硬上限）

8. .gitignore 保护:
   - 检查 .gitignore 中是否有 "_loop_" 条目
   - 如果没有且在 git 仓库中，追加一行 "_loop_*"
```

**输出**：`_loop_context.md`、`_loop_timer.txt`

### 1.2 CODE_COMPLETE — 代码补全

**触发**：进入循环 或 CHECK_DONE 判定"仍有提升空间"

**输入**：上下文文件中的"待补全清单"

**动作**：
- 按优先级补全 TODO/FIXME/HACK 标记的占位符
- 补全缺失的函数体、空函数 `{}`、宏定义
- 添加缺失的 `#include` 和前置声明
- **不做代码质量优化**（只求编译通过）
- **每次只修改 3-5 个问题**，然后转到 BUG_FIX 验证
- 如果所有占位符都已补全但仍有其他问题，也转 BUG_FIX

**输出**：更新后的源文件 + 更新 `_loop_context.md` 的"本次修改摘要"

### 1.3 BUG_FIX — 编译错误修复

**触发**：CODE_COMPLETE 之后 或 TEST_FIX 修复后

**动作**：
- 运行编译检查：
  ```cmd
  call "<vcvars64.bat>" >nul 2>&1
  cl /nologo /utf-8 /W4 /c <源文件...>
  ```
- 解析错误列表，按错误类型分组
- 按优先级逐一修复：

| 优先级 | 错误类型 | 说明 |
|--------|---------|------|
| 1 | syntax error | 语法错误（缺分号、括号不匹配等） |
| 2 | C2xxx / C4xxx | 编译致命错误 |
| 3 | undefined identifier | 未定义的标识符 |
| 4 | type mismatch | 类型不兼容 |
| 5 | implicit declaration | 隐式函数声明 |
| 6 | missing header | 缺少 #include |
| 7 | linker error | 链接错误（多文件时） |

- 每次修复 **3-5 个**错误后重新编译
- 重复直到无 error（warning 不计为 error）
- 如果某类错误连续 3 轮无法修复，记录到 `_loop_context.md` 的"不可处理问题"清单并跳过

**输出**：编译通过的代码 + 上下文中的"错误修复日志"

### 1.4 BUILD — 构建验证

**触发**：BUG_FIX 完成（cl /W4 无 error）

**动作**：
- **完整编译链接**：
  ```cmd
  cl /nologo /utf-8 /O1 /MT /GS- /W4 <源文件> /Fe:<输出.exe> /link /SUBSYSTEM:CONSOLE kernel32.lib
  ```
- 如果项目有 `main()` 或 `WinMain()`，确认 .exe 生成
- 运行生成的 .exe，验证无崩溃（exit code 0）
- 如果没有明显的入口点函数，自动 PASS

**判定**：
- 编译链接成功 + 运行无异常 → QUALITY_OPT
- 链接失败或运行崩溃 → TEST_FIX

### 1.5 TEST_FIX — 测试/运行失败修复

**触发**：BUILD 阶段链接失败或 .exe 运行异常

**动作**：
- 解析链接错误（LNK2xxx）或运行时崩溃信息
- 修复对应的代码
- 重新编译链接并运行
- 如果根因是编译错误，转 BUG_FIX

**循环防护**：同一问题连续 3 次迭代仍然失败，记录"不可处理"并跳过（转到 QUALITY_OPT）

**输出**：修复后的代码

### 1.6 QUALITY_OPT — 代码质量优化

**触发**：BUILD 通过 或 TEST_FIX 完成

**动作**——按优先级逐项执行，**每次迭代只做 1 个 P0 或 2 个 P1**：

| 优先级 | 检查项 | 命令/方法 | 说明 |
|--------|--------|----------|------|
| P0 | 消除所有 warning | `cl /W4` | 处理 C4xxx 警告 |
| P0 | 消除 /Wall warning | `cl /Wall` | 更高的警告级别 |
| P0 | 代码格式化 | `clang-format -i <files>` | 如果 clang-format 可用 |
| P1 | 移除死代码 | 手动检测 | 未使用的函数/变量/宏 |
| P1 | 头文件整理 | 手动检查 `#include` | 移除未使用的 include，添加缺失的 |
| P1 | const 正确性 | 手动检查 | 添加 const 修饰符 |
| P2 | 错误处理 | 手动检查 | 检查返回值、添加 NULL 检查 |
| P2 | 内存安全 | 手动检查 | malloc/free 配对、数组越界 |
| P2 | 注释补全 | 手动检查 | 公开 API/关键逻辑添加注释 |

**规则**：
- 不得一次性修改超过 5 个文件
- 修改后必须重新编译验证（cl /W4）
- clang-format 不可用时静默跳过，不阻断流程

### 1.7 CHECK_DONE — 完成检查

**动作**：
- 重新统计 TODO / FIXME / HACK 剩余数量
- 运行 `cl /nologo /utf-8 /W4 /c <src_files>` 检查编译
- 运行 `cl /Wall /c <src_files>`（如果 /Wall 不可用则用 /W4）
- 运行 `clang-format --dry-run`（如果可用）
- 对比上下文文件中的"任务目标"，判断是否达成
- 读取 `_loop_stop.txt` 检查是否有停止标记
- 运行 `python scripts/timer.py check --timer-dir <dir>` 检查超时

**判定逻辑**（按以下顺序判断，命中第一条即停止）：

```
1. [停止标记] _loop_stop.txt 存在
   → DONE（输出：外部停止）

2. [最小迭代次数未满足] 当前迭代次数 < min_iterations
   → 不论任务是否达成，强制继续循环：
     2a. 仍有 TODO/FIXME 未补全 → HAS_GAP → CODE_COMPLETE
     2b. 有编译 error → HAS_GAP → BUG_FIX
     2c. 有 warning（/W4 或 /Wall）→ HAS_GAP → QUALITY_OPT
     2d. 以上均无 → HAS_GAP → CODE_COMPLETE（再执行一轮全面优化）

3. [任务达成] 无 TODO/FIXME、编译零 error/warning (/W4)、任务目标达成
   → NO_GAP → DONE

4. [本轮有修改] 当前迭代修改了文件
   → HAS_GAP → 回到最前面的欠佳状态

5. [本轮无修改]
   5a. 仍有 TODO/FIXME → HAS_GAP → CODE_COMPLETE
   5b. 有编译 error → HAS_GAP → BUG_FIX
   5c. 有 warning → HAS_GAP → QUALITY_OPT
   5d. 以上均无 → dead_loop_counter++

6. [死循环] dead_loop_counter >= 3
   → DONE（输出：死循环检测，连续 3 轮无修改）

7. [超时中断] timer check 返回 exit code 2
   → WAIT_USER（向用户报告并询问）
```

### 1.8 DONE — 完成

**输出**（格式固定，直接展示给用户）：

```yaml
循环总迭代次数: N
运行总时间: HH:MM:SS
修改文件清单: (git diff --stat)
最终编译状态:
  cl /W4:    PASS (N errors, M warnings)
  cl /Wall:  PASS (N warnings)
  clang-format: PASS / SKIP
构建产物: <exe 路径> (<文件大小>)
剩余已知问题:
  - <不可处理的问题, 如果有>
```

---

## 二、上下文压缩

每次 CHECK_DONE 完成后、进入下一个状态前，必须执行上下文压缩。

### 2.1 压缩标准模板

```
# Loop Context (Iteration N)

## Goal
<用户任务目标，一句话>

## State
<当前状态: 见 §1>

## Min Iterations
<最小循环次数>

## Files Changed
<文件名 | +行/-行>
src/main.c  | +12/-3
src/util.c  | +5/-0

## Remaining Issues (TOP-5)
1. <问题描述>
2. <问题描述>

## Compressed Diff
<git diff --stat 输出，仅包含本次迭代的文件>

## Build Status
- cl /W4: PASS / FAIL (N errors, M warnings)
- .exe: generated / FAIL
- run: PASS / FAIL
```

### 2.2 代码压缩规则

当需要在上下文中包含代码片段时：

| 场景 | 压缩方式 |
|------|---------|
| 函数体 | 只保留签名 + `{ /* ... */ }` |
| struct/union 定义 | 只保留成员名和类型 |
| switch 语句 | 只保留 case 标签，省略 body |
| #include 块 | 只保留当前用到的 |
| 注释 | 删除，除非 `/* FIXME */` / `/* HACK */` |
| 错误信息 | 只保留 `file.c(line): error C2xxx: <简短描述>` |

### 2.3 大文件处理

对于超过 200 行的源文件：
- 不使用完整文件内容
- 使用 `read_file` 的 `offset=&limit=` 参数只读目标范围 30-50 行
- 或用 `grep_search` 精确定位函数/类型定义

### 2.4 压缩执行

```bash
python scripts/compress.py --project-dir <dir>
```

---

## 三、超时中断

### 3.1 计时机制

- 计时由 `_loop_timer.txt` 文件维护
- 所有时间操作通过 `python scripts/timer.py` 完成
- `timer.py check` 的 **exit code 协议**：

| Exit Code | 含义 | agent 动作 |
|-----------|------|-----------|
| 0 | 继续运行 | 推进到下一个状态 |
| 1 | 错误（文件损坏） | 报告并继续 |
| 2 | 中断触发 | 执行中断流程 |

中断会在以下情况触发 exit 2：
- 自上次中断后**已满 1 小时**（hourly interrupt）
- 离开模式**已到达截止时间**（leave expired）
- **总运行时间超过 8 小时**硬上限

### 3.2 中断流程

```
timer check → exit 2 → agent 暂停循环 → 向用户报告:
  1. 已运行时间
  2. 已完成迭代次数
  3. 当前进度概要
  4. TOP-3 未解决问题

→ 询问用户:
  A. "继续" — 继续下一轮（更新 last_interrupt，重置计时）
  B. "停止" — 写 _loop_stop.txt，执行 DONE
  C. "离开模式，到 <时间>" — 调用 python parse_time.py 解析时间，
     更新 timer.py set-leave，启动 python heartbeat.py 后台监控
```

---

## 四、离开模式

### 4.1 触发方式

用户回复包含以下任意关键词：
- `循环到 <时间>` / `跑到 <时间>` / `运行到 <时间>`
- `离开模式` / `leave mode`
- `自动跑` / `auto run` / `自动运行`
- `再跑 <N>小时` / `再运行 <N>轮`

### 4.2 时间解析

使用 `python scripts/parse_time.py --text <用户输入>` 将自然语言解析为绝对时间。

```bash
python scripts/parse_time.py --text "循环到明天6点"
# 输出: 2026-06-15T06:00:00
```

### 4.3 离开模式行为

进入离开模式后 agent 的行为：

```
1. 解析时间 → 得到绝对截止时间
2. 更新 timer: python scripts/timer.py set-leave <absolute_time> --timer-dir <dir>
3. 启动 heartbeat 后台监控:
   python scripts/heartbeat.py --project-dir <dir> --until <absolute_time>
4. 进入自动循环，不再询问用户
5. 截止时间到达后，执行一次 DONE 并输出最终结果
```

### 4.4 死循环检测

```
每轮 CHECK_DONE:
  if 本轮无修改 AND 上次迭代也无修改:
    dead_loop_counter++
  else:
    dead_loop_counter = 0

  if dead_loop_counter >= 3:
    写入 _loop_stop.txt（原因: dead_loop）
    终止循环，输出 "死循环：连续 3 轮无任何修改，自动退出"
```

---

## 五、循环上下文文件 `_loop_context.md`

### 5.1 文件位置

工作目录下的 `_loop_context.md`，由 INIT 阶段创建。

### 5.2 完整格式（INIT 阶段）

```markdown
# Loop Context (Iteration 0)

## Goal
<用户任务目标>

## State
INIT

## Min Iterations
<最小循环次数，默认 2>

## Project Info
- Compiler: <cl.exe 路径>
- vcvars64.bat: <路径>
- Source files: N (.c X, .cpp Y, .h Z)
- Build system: none / Makefile / CMakeLists.txt

## Todos Found
<file.c>:<line> — TODO: ...
<file.cpp>:<line> — FIXME: ...

## Dead Issues (skip list)
<确定无法处理的问题，手动记录>

## Compile Status
- cl /W4: FAIL (N errors, M warnings)
- cl /Wall: not run

## Task Criteria
<完成标准>
```

---

## 六、辅助脚本清单

所有脚本使用 **Python 3** 标准库，零外部依赖，Windows/Linux/macOS 通用。

| 脚本 | 用途 | 调用方式 |
|------|------|---------|
| `scripts/timer.py` | 计时器管理：start/check/set-leave | `python scripts/timer.py <action> --timer-dir <dir>` |
| `scripts/compress.py` | 上下文压缩 | `python scripts/compress.py --project-dir <dir>` |
| `scripts/heartbeat.py` | 心跳监控（离开模式） | `python scripts/heartbeat.py --project-dir <dir> --until <time>` |
| `scripts/parse_time.py` | 自然语言时间解析 | `python scripts/parse_time.py --text <input>` |
| `scripts/precheck.py` | C/C++ 环境前置检查 | `python scripts/precheck.py --project-dir <dir>` |

---

## 七、Git 安全

### 7.1 .gitignore 保护

INIT 阶段自动检查并添加：

```gitignore
# 循环优化技能产生的临时文件
_loop_*
```

### 7.2 提交安全

循环结束输出 DONE 后，agent 应提示用户：
> "循环优化完成。`_loop_*` 文件已在 .gitignore 中忽略，不会提交到仓库。"

---

## 八、快速参考

### 8.1 一次完整迭代的执行步骤

```
1. 读取 _loop_context.md（压缩后）
2. 根据 State 执行对应动作（§1.x）
3. 将修改写入源文件
4. 执行 cl /W4 /c 编译验证（必要时）
5. 更新 _loop_context.md 为压缩格式（§2.1）
6. 运行 python scripts/compress.py --project-dir <dir> 进一步压缩
7. 运行 python scripts/timer.py iteration-increment --timer-dir <dir>
8. 运行 python scripts/timer.py check --timer-dir <dir>
9. 根据 exit code：
   - 0 → 推进到下一状态
   - 2 → 执行中断流程（§3.2）
10. 如果到达 DONE → 输出最终结果（§1.8）
```

### 8.2 编译命令速查

```cmd
:: 仅编译不链接（快速检查）
call "<vcvars64.bat>" >nul 2>&1
cl /nologo /utf-8 /W4 /c file.c file2.c

:: 编译 + 链接（控制台应用）
cl /nologo /utf-8 /O1 /MT /GS- /W4 file.c /Fe:app.exe /link /SUBSYSTEM:CONSOLE kernel32.lib

:: 编译 + 链接（GUI 应用）
cl /nologo /utf-8 /O1 /MT /GS- /W4 file.c /Fe:app.exe /link /SUBSYSTEM:WINDOWS kernel32.lib user32.lib

:: 运行时验证
app.exe
echo %ERRORLEVEL%
```

### 8.3 Token 节省检查清单

- [ ] 上下文使用 §2.1 压缩模板？
- [ ] 代码只保留签名不保留函数体？
- [ ] 错误信息只保留 `file.c(line): error C2xxx:`？
- [ ] 大文件用 `read_file offset=&limit=` ？
- [ ] 删除所有不必要的注释和 debug 输出？
- [ ] `compress.py` 已执行？

### 8.4 紧急停止

任何时候用户说"停" / "停下" / "stop" / "退出" / "终止"：
1. 运行 `python scripts/heartbeat.py --project-dir <dir> --stop`
2. 执行 DONE 输出最终结果
