---
name: c-dev-master
description: >
  C/C++ 开发总管家 — 统一管理所有 C/C++ 编写代码/开发项目相关业务：
  规划与架构、创建与实现、审查与质量、修复与调试、跨平台与集成。
  基于 MSVC (cl.exe) 编译工具链，支持全流水线一键执行。
---

# C/C++ Dev Master — C/C++ 开发总管家

**唯一入口，统一调度。** 覆盖从规划设计、编码实现、审查质量、调试修复到跨平台集成的完整生命周期。

## 编译工具链

| 文件 | 路径 |
|------|------|
| vcvars64.bat | `C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat` |
| cl.exe (x64) | `C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.51.36231\bin\Hostx64\x64\cl.exe` |

## 适用场景

| 你说... | 自动路由到 |
|----------|-----------|
| "把这个项目改成 C" / "重构方案" | A 规划与架构 |
| "帮我实现这个 C/C++ 项目" | B 创建与实现 |
| "审查一下代码质量" / "检查内存问题" | C 审查与质量 |
| "编译错误" / "程序崩溃" / "链接失败" | D 修复与调试 |
| "移植到 Linux" / "跨平台" | E 跨平台与集成 |
| "从规划到发布一条龙" | 全流水线模式 |

## 架构

```
用户请求 → 意图路由引擎 → 子模式 A-E
              │
   A 规划 ─→ B 创建 ─→ C 审查 ─→ D 修复 ─→ E 跨平台
```

## 意图路由引擎

| 触发词 | 路由到 |
|--------|--------|
| 重构、C 迁移、架构、规划、模块化 | A 规划与架构 |
| 创建项目、并行实现、写代码、编码、新建 | B 创建与实现 |
| 审查、审计、内存泄漏、未定义行为、去重、/W4 | C 审查与质量 |
| 编译错误、崩溃、闪退、链接错误、运行时 | D 修复与调试 |
| 跨平台、移植 Linux、POSIX、MinGW、WSL | E 跨平台与集成 |
| 一条龙、全流程、从零到发布 | 全流水线模式 |

---

# 共享基础设施

## 编译命令

```cmd
:: 调用环境
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1

:: 快速编译检查（不链接）
cl /nologo /utf-8 /W4 /c *.c

:: 发布构建（控制台）
cl /nologo /utf-8 /O2 /MT /W4 *.c /Fe:app.exe /link /SUBSYSTEM:CONSOLE kernel32.lib

:: 发布构建（GUI）
cl /nologo /utf-8 /O2 /MT /W4 *.c /Fe:app.exe /link /SUBSYSTEM:WINDOWS kernel32.lib user32.lib

:: 全警告 + 静态分析
cl /nologo /utf-8 /Wall /analyze /c *.c
```

## 基础 CMakeLists.txt 模板

```cmake
cmake_minimum_required(VERSION 3.16)
project(MyApp LANGUAGES C)

set(CMAKE_C_STANDARD 17)
set(CMAKE_C_STANDARD_REQUIRED ON)

# MSVC 特定
if(MSVC)
    add_compile_options(/utf-8 /W4 /O2)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")  # /MT
endif()

add_executable(app main.c util.c)
```

## 跨平台宏速查

| 平台 | 宏 | 说明 |
|------|---|------|
| Windows | `_WIN32` | 所有 Windows（32/64 位） |
| Windows x64 | `_WIN64` | 64 位 Windows |
| Linux | `__linux__` | 所有 Linux |
| macOS | `__APPLE__` | macOS / iOS |
| MSVC | `_MSC_VER` | Microsoft 编译器 |
| GCC | `__GNUC__` | GCC / Clang |
| C11+ | `__STDC_VERSION__` | C 标准版本 |

---

# 子模式 A：规划与架构

**触发词：** 重构、C 迁移、架构、模块化

```
① 扫描项目结构（文件数/行数/头文件依赖图）
② 识别核心模块 → 标记高风险模块（内存密集/指针操作/内嵌汇编）
③ 模块解耦：用前向声明减少 #include 链
④ 生成分阶段计划（Phase 0-3）
⑤ 工作量估算（人天）
```

### A1：项目诊断清单

| 维度 | 检查 |
|------|------|
| 编译 | 能否用 /W4 零警告编译？ |
| 头文件 | 是否有循环依赖？是否有 include guard？ |
| 内存 | 是否明确所有权模型？（谁分配谁释放） |
| 错误处理 | 返回值是否检查？errno 是否处理？ |
| 构建 | Makefile / CMake / 直接 cl？ |

---

# 子模式 B：创建与实现

**触发词：** 创建项目、并行实现、写代码、新建

### B1：最小可编译项目模板

```c
/* main.c */
#include <stdio.h>
#include "util.h"

int main(void) {
    printf("hello from %s\n", get_app_name());
    return 0;
}
```

```c
/* util.h */
#ifndef UTIL_H
#define UTIL_H
const char* get_app_name(void);
#endif
```

```c
/* util.c */
#include "util.h"
const char* get_app_name(void) { return "myapp"; }
```

```cmd
:: 编译
cl /nologo /utf-8 /O1 /MT /W4 main.c util.c /Fe:app.exe /link /SUBSYSTEM:CONSOLE kernel32.lib
```

### B2：多文件并行实现

大型项目：按模块拆分 .c/.h → 每个模块独立编译（agent 并行） → 链接验证 → 运行。

### B3：TDD 闭环

```
写测试 main() → 最小实现 → 编译运行 → 通过 → 提交 → 下一功能
```

---

# 子模式 C：审查与质量

**触发词：** 审查、审计、内存泄漏、/W4、去重

### C1：全源代码审计

| 维度 | 检查项 |
|------|--------|
| 内存安全 | malloc/free 配对、缓冲区溢出、use-after-free、野指针 |
| 资源管理 | 文件句柄关闭、malloc 后 NULL 检查、realloc 失败处理 |
| 类型安全 | 隐式转换、符号/无符号混用、整数溢出 |
| 错误处理 | errno 检查、返回值检验、SetLastError 检查 |
| 头文件 | include guard、循环依赖、最小 include 原则 |

### C2：内存安全深度审查 → 见 [docs/memory-safety-review.md](docs/memory-safety-review.md)

五维审查：堆分配、栈溢出、指针运算、资源释放、线程安全。

### C3：警告清零 + 去重 → 见 [docs/w4-and-dedup-guide.md](docs/w4-and-dedup-guide.md)

```
/W4 → /Wall → /analyze（递增严格）
重复代码检测：同一模式的函数/宏合并
```

### C3 联合执行协议

```
第一轮：cl /W4 消除所有自有警告
第二轮：cl /Wall 进一步清理（忽略 SDK 头文件警告）
第三轮：重复代码合并、死代码删除
验证：cl /W4 /c + 运行 .exe
```

---

# 子模式 D：修复与调试

**触发词：** 编译错误、崩溃、链接错误

### D1：编译错误诊断

| 错误码 | 含义 | 常见修复 |
|--------|------|---------|
| C2065 | 未声明标识符 | 添加 #include 或前向声明 |
| C2371 | 重定义 | 检查 include guard / extern |
| C2440 | 类型转换失败 | 显式类型转换 |
| C4013 | 隐式函数声明 | 添加函数原型 |
| C4100 | 未引用参数 | `(void)param;` |
| C4700 | 未初始化局部变量 | 显式初始化 |
| LNK2001 | 未解析外部符号 | 添加 .lib 或 .obj |
| LNK2019 | 函数未找到 | 检查链接库 / __stdcall vs __cdecl |

### D2：运行时崩溃诊断

```
0xC0000005: Access Violation → 空指针/野指针/缓冲区溢出
0xC0000094: Division by Zero → 除零错误
0xC00000FD: Stack Overflow → 递归过深或大数组

诊断流程:
  1. 加 /Zi 编译生成 PDB
  2. WinDbg 或 VS 调试器加载 .dmp
  3. 定位崩溃地址 → 反查源码行
```

### D3：Windows CLI 运行时问题 → 见 [docs/memory-and-wincli-fixes.md](docs/memory-and-wincli-fixes.md)

常见问题：ANSI 转义码、Ctrl+C 信号、PowerShell 管道编码、SetConsoleOutputCP。

---

# 子模式 E：跨平台与集成

**触发词：** 跨平台、移植 Linux、POSIX

### E1：Windows → Linux 移植

```
① cl /W4 → 确保 Windows 端零警告
② 识别 Windows API (Win32/Winsock) → 映射到 POSIX/Socket API
③ 用 #ifdef _WIN32 / #ifdef __linux__ 包裹平台代码
④ MinGW/GCC 交叉编译验证
```

### E2：跨平台 API 对照 → 见 [docs/cross-platform-guide.md](docs/cross-platform-guide.md)

覆盖文件系统、网络、线程、信号、终端 I/O 等 10 个维度的差异。

---

# 全流水线模式

```
A 规划 → B 创建 → C 审查 → D 修复 → E 跨平台
```

调用时：
1. 对项目执行 A（规划诊断）
2. 按计划 B（创建/实现模块）
3. C（代码审查 + 内存审计）
4. D（修复问题）
5. E（跨平台验证，如需要）

---

# 故障处理总表

| 问题 | 处理 |
|------|------|
| cl.exe 不在 PATH | 运行 vcvars64.bat 初始化环境 |
| 中文注释乱码 | 加 `/utf-8` 编译选项 |
| LNK2001/LNK2019 | 检查链接库列表 (kernel32.lib user32.lib...) |
| /Wall 在海量 SDK 警告 | 只关注自有代码的警告，忽略 SDK 头文件 |
| malloc 相关崩溃 | 检查 free 配对、缓冲区大小、NULL 检查 |
| 跨平台编译失败 | 检查 `#ifdef` 条件、API 映射表 |
| 多文件编译顺序 | 确保 .c 文件都在 cl 命令行中 |
| 头文件找不到 | 用 `/I<path>` 添加 include 路径 |

---

# 文档索引

| 文档 | 内容 |
|------|------|
| [docs/cross-platform-guide.md](docs/cross-platform-guide.md) | E2 跨平台 API 对照 10 维度完整指南 |
| [docs/w4-and-dedup-guide.md](docs/w4-and-dedup-guide.md) | C3 警告清零 + 代码去重 |
| [docs/memory-safety-review.md](docs/memory-safety-review.md) | C2 内存安全五维深度审查 |
| [docs/memory-and-wincli-fixes.md](docs/memory-and-wincli-fixes.md) | D3 常见内存 Bug + Windows CLI 修复 |
