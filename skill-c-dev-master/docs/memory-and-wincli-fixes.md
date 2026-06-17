# D3：常见内存 Bug 修复 + Windows CLI 运行时修复

> 摘自 `c-dev-master` 技能 — 子模式 D3。
> 覆盖 C/C++ 项目中最常见的内存 Bug 修复模式（按优先级排列），
> 以及 Windows 特有的 CLI 运行时 Bug 诊断与修复。

---

## 内存 Bug 修复

适用于 C/C++ 项目中的内存管理问题。按优先级排列：

| 优先级 | 问题 | 检测 | 修复 |
|--------|------|------|------|
| 🔴 | use-after-free | CRT debug heap | free 后置 NULL；重新审视所有权 |
| 🔴 | 缓冲区溢出 | `/GS` + 运行时检查 | 用 `strcpy_s`/`memcpy_s`/`sprintf_s` |
| 🔴 | 空指针解引用 | 静态分析 | 每次解引用前检查 NULL |
| 🟠 | 内存泄漏 | `_CrtDumpMemoryLeaks()` | 确保每个 malloc 有对应 free |
| 🟠 | double-free | CRT debug heap | free 后立即置 `ptr = NULL` |
| 🟡 | 未初始化内存读取 | `/RTCu` (Debug) | `calloc` 或显式 `memset` |
| 🟡 | 整数溢出导致小缓冲区 | 静态分析 | 计算前检查上限 |
| ⚪ | 野指针 | `cl /analyze` | 变量声明时初始化 |

### 调试工具启用（Debug 构建）

```c
/* main.c 最开头 */
#ifdef _DEBUG
#define _CRTDBG_MAP_ALLOC
#include <crtdbg.h>
#endif

/* main() 最开头 */
#ifdef _DEBUG
    _CrtSetDbgFlag(_CRTDBG_ALLOC_MEM_DF | _CRTDBG_LEAK_CHECK_DF);
#endif
```

### 关键代码模式

```c
/* malloc → calloc 避免未初始化 */
void* buf = calloc(1, size);  // ✅ 自动初始化为 0

/* free 后置 NULL */
free(p);
p = NULL;            // ✅ 防止野指针

/* strcpy → strcpy_s */
strcpy_s(dst, dst_size, src);  // ✅ 带边界检查
```

---

## Windows CLI 运行时修复

### 1. Unicode 输出乱码

```c
#include <windows.h>
#include <stdio.h>
#include <io.h>
#include <fcntl.h>

int main(void) {
    _setmode(_fileno(stdout), _O_U16TEXT);  // 切换到 UTF-16
    wprintf(L"中文输出\n");
    return 0;
}
```

### 2. ANSI 转义码不显示（Windows 10 1607+）

```c
HANDLE hOut = GetStdHandle(STD_OUTPUT_HANDLE);
DWORD dwMode = 0;
GetConsoleMode(hOut, &dwMode);
dwMode |= ENABLE_VIRTUAL_TERMINAL_PROCESSING;
SetConsoleMode(hOut, dwMode);

printf("\x1b[32m绿色文本\x1b[0m\n");  // ✅ 显示颜色
```

### 3. Ctrl+C 信号处理

```c
#include <signal.h>

static volatile sig_atomic_t g_keep_running = 1;

static void sigint_handler(int sig) {
    (void)sig;
    g_keep_running = 0;
}

int main(void) {
    signal(SIGINT, sigint_handler);
    while (g_keep_running) {
        /* 主循环 */
    }
    printf("clean exit\n");
    return 0;
}
```

### 4. PowerShell 管道编码

```powershell
# 设置 PowerShell 输出编码为 UTF-8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
```

或在 C 代码中：
```c
SetConsoleOutputCP(CP_UTF8);
SetConsoleCP(CP_UTF8);
```
