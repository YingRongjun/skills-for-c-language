---
name: skill-build-win-app
description: 用 MSVC (cl.exe) 编译 C/C++ 代码，涵盖 Win32 GUI 和控制台应用。最小体积优化、UTF-8 中文支持、多文件编译。
when_to_use: 用户需要编译 C 或 C++ 代码（Win32 API 或控制台），用 cl.exe (MSVC) 时。
---

# 编译 C/C++ 应用 (MSVC)

## 编译器位置（VS 2026 Community / VS 18）

| 文件 | 路径 |
|------|------|
| vcvars64.bat | `C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat` |
| cl.exe (x64) | `C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.51.36231\bin\Hostx64\x64\cl.exe` |

> 不同 MSVC 版本只有中间版本号不同，路径模式一致：`VS\<版本>\Community\VC\Tools\MSVC\<工具链版本>\bin\Hostx64\x64\cl.exe`

## 通用编译命令模板

```cmd
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cl /nologo [选项...] [源文件...] /Fe:<输出.exe> /link [链接选项...]
```

## 常用编译选项

### 语言选择
| 选项 | 作用 |
|------|------|
| `/TC` | 强制按 C 编译所有源文件 |
| `/TP` | 强制按 C++ 编译所有源文件 |
| 不指定 | `.c` 按 C、`.cpp`/`.cxx` 按 C++ 自动识别 |

### 输出 & 字符集
| 选项 | 作用 |
|------|------|
| `/Fe:<name>.exe` | 指定输出文件名 |
| `/Fo:<dir>\` | 指定 .obj 输出目录 |
| `/utf-8` | 源文件和执行字符集为 UTF-8，**含中文必须加** |

### 体积优化
| 选项 | 作用 |
|------|------|
| `/O1` | 优化体积 |
| `/O2` | 优化速度 |
| `/Ox` | 最大优化 |
| `/MT` | 静态链接 CRT，不依赖运行库 DLL |
| `/MD` | 动态链接 CRT（需要 msvcp140.dll 等） |
| `/GS-` | 禁用缓冲区安全检查（减体积） |

### 子系统（链接器）
| 选项 | 作用 | 入口点 |
|------|------|--------|
| `/SUBSYSTEM:CONSOLE` | 控制台应用 | `main` / `wmain` |
| `/SUBSYSTEM:WINDOWS` | GUI 应用（无控制台） | `WinMain` / `wWinMain` |

### 调试 & 诊断
| 选项 | 作用 |
|------|------|
| `/Od /Zi` | 禁用优化 + 生成 PDB 调试信息 |
| `/W3` | 标准警告（推荐） |
| `/W4` | 高警告级别 |
| `/Wall` | 所有警告 |
| `/EHsc` | C++ 异常处理（C++ 项目建议加） |

### C++ 特有
| 选项 | 作用 |
|------|------|
| `/EHsc` | 启用 C++ 异常处理 |
| `/std:c++17` | 指定 C++ 标准（c++14/c++17/c++20/c++latest） |
| `/std:c11` | 指定 C 标准（c11/c17） |

### 链接库

| 应用类型 | 最小链接库 |
|----------|------------|
| 控制台（纯计算/printf） | `kernel32.lib` |
| GUI（Win32 窗口/MessageBox） | `kernel32.lib user32.lib` |
| 需要 GDI 绘图 | 加 `gdi32.lib` |
| 需要通用控件 | 加 `comctl32.lib` |
| 需要 COM 接口 | 加 `ole32.lib` |

## 典型编译场景

### 场景 1：C 控制台应用（最小体积）
```cmd
cl /nologo /utf-8 /O1 /MT /GS- /TC /W3 hello.c /Fe:hello.exe ^
   /link /SUBSYSTEM:CONSOLE kernel32.lib
```

### 场景 2：C Win32 GUI 应用（最小体积）
```cmd
cl /nologo /utf-8 /O1 /MT /GS- /TC /W3 app.c /Fe:app.exe ^
   /link /SUBSYSTEM:WINDOWS kernel32.lib user32.lib
```

### 场景 3：C++ 控制台应用
```cmd
cl /nologo /utf-8 /O1 /MT /GS- /EHsc /std:c++17 /TP /W3 main.cpp ^
   /Fe:app.exe /link /SUBSYSTEM:CONSOLE kernel32.lib
```

### 场景 4：C++ Win32 GUI 应用
```cmd
cl /nologo /utf-8 /O1 /MT /GS- /EHsc /std:c++17 /TP /W3 app.cpp ^
   /Fe:app.exe /link /SUBSYSTEM:WINDOWS kernel32.lib user32.lib
```

### 场景 5：多文件编译
```cmd
cl /nologo /utf-8 /O1 /MT /GS- /TC /W3 main.c util.c /Fe:app.exe ^
   /link /SUBSYSTEM:CONSOLE kernel32.lib
```

### 场景 6：调试版本
```cmd
cl /nologo /utf-8 /Od /Zi /TC /W4 app.c /Fe:app_dbg.exe ^
   /link /SUBSYSTEM:CONSOLE kernel32.lib
```

## 快速决策：选哪个场景？

| 你要写的是 | 用场景 |
|-----------|--------|
| C 语言 `printf` hello world | 场景 1 |
| C 语言 `MessageBox` 弹出窗口 | 场景 2 |
| C++ `cout` 或复杂逻辑 | 场景 3 |
| C++ Win32 窗口程序 | 场景 4 |
| 多个 .c/.cpp 源文件 | 场景 5 |
| 需要断点调试 | 场景 6 |

<!-- memory: 编译器路径也同时记录在 memory reference/msvc-win32-build.md -->
