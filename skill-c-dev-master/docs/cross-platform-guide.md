# E2：跨平台 API 对照速查

> 摘自 `c-dev-master` 技能 — 子模式 E2。
> 涵盖 C/C++ 项目 Windows/Linux 双平台开发中的 10 个维度差异与最佳实践。

---

## 1. 文件系统

| 问题 | Windows | Linux | 解决 |
|------|---------|-------|------|
| 路径分隔符 | `\` | `/` | 用 `/`（Windows API 也接受） |
| 大小写 | 不敏感 | 敏感 | 代码中统一用小写文件名 |
| MAX_PATH | 260 字符 | 无限制 | Windows 用 `\\?\` 前缀或长路径注册表 |
| 可执行后缀 | `.exe` | 无 | `#ifdef _WIN32` 追加 `.exe` |

```c
#ifdef _WIN32
    /* 宽字符 Windows 路径 */
    CreateDirectoryW(L"data", NULL);
#else
    /* POSIX 路径 */
    mkdir("data", 0755);
#endif
```

---

## 2. 系统 API 对照

| 功能 | Windows | Linux |
|------|---------|-------|
| 创建线程 | `CreateThread` | `pthread_create` |
| 互斥锁 | `CRITICAL_SECTION` / `SRWLOCK` | `pthread_mutex_t` |
| 条件变量 | `CONDITION_VARIABLE` | `pthread_cond_t` |
| 动态库 | `LoadLibrary` / `GetProcAddress` | `dlopen` / `dlsym` |
| 高精度时间 | `QueryPerformanceCounter` | `clock_gettime(CLOCK_MONOTONIC, ...)` |
| 睡眠 | `Sleep(ms)` | `usleep(us)` 或 `nanosleep` |
| 进程退出 | `ExitProcess` | `_exit` / `exit` |
| 环境变量 | `GetEnvironmentVariableW` | `getenv` |
| 当前目录 | `GetCurrentDirectoryW` | `getcwd` |
| 随机数 | `BCryptGenRandom` | `getrandom` / `/dev/urandom` |

---

## 3. 网络 (Socket)

| 头文件 | `winsock2.h` + `ws2tcpip.h` | `sys/socket.h` + `netdb.h` |
|--------|---------------------------|---------------------------|
| 库 | `ws2_32.lib` | 内置 |
| 初始化 | `WSAStartup(MAKEWORD(2,2), &wsadata)` | 无需 |
| 清理 | `WSACleanup()` | 无需 |
| 关闭 socket | `closesocket(s)` | `close(s)` |
| 错误码 | `WSAGetLastError()` | `errno` |
| 非阻塞 | `ioctlsocket(s, FIONBIO, &mode)` | `fcntl(s, F_SETFL, O_NONBLOCK)` |

### 跨平台 socket 模板

```c
#ifdef _WIN32
    #include <winsock2.h>
    #include <ws2tcpip.h>
    #pragma comment(lib, "ws2_32.lib")
    typedef SOCKET socket_t;
    #define SOCK_INVALID INVALID_SOCKET
#else
    #include <sys/socket.h>
    #include <netdb.h>
    #include <unistd.h>
    typedef int socket_t;
    #define SOCK_INVALID (-1)
#endif
```

---

## 4. 线程同步

| 功能 | Windows | Linux | 统一方法 |
|------|---------|-------|---------|
| 原子操作 | `InterlockedExchange` | `__atomic_store_n` | C11 `stdatomic.h` |
| 读写锁 | `SRWLOCK` | `pthread_rwlock_t` | 条件编译 |
| 一次性初始化 | `InitOnceExecuteOnce` | `pthread_once` | C11 `call_once` |

---

## 5. 终端 I/O

| 功能 | Windows | Linux |
|------|---------|-------|
| UTF-8 输出 | `SetConsoleOutputCP(CP_UTF8)` | 自动 |
| 彩色输出 | `ENABLE_VIRTUAL_TERMINAL_PROCESSING` | ANSI escape |
| 键盘输入 | `ReadConsoleInputW` 或 `_getch` | termios |
| 终端尺寸 | `GetConsoleScreenBufferInfo` | `ioctl(TIOCGWINSZ)` |

---

## 6. 环境变量

```c
#ifdef _WIN32
    wchar_t buf[MAX_PATH];
    GetEnvironmentVariableW(L"PATH", buf, MAX_PATH);
#else
    const char* val = getenv("PATH");
#endif
```

---

## 7. 进程管理

```c
#ifdef _WIN32
    STARTUPINFOW si = { sizeof(si) };
    PROCESS_INFORMATION pi;
    CreateProcessW(NULL, L"cmd /c dir", NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
#else
    system("ls");
    /* 或用 fork + exec */
#endif
```

---

## 8. 信号处理

| 信号 | Windows | Linux |
|------|---------|-------|
| Ctrl+C | `SIGINT` (通过 `signal()` 注册) | `SIGINT` |
| 终止 | `SIGTERM` (不支持) | `SIGTERM` |
| 段错误 | `SIGSEGV` (VectoredExceptionHandler) | `SIGSEGV` |

---

## 9. 错误处理

```c
#ifdef _WIN32
    DWORD err = GetLastError();
    wchar_t buf[256];
    FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM, NULL, err, 0, buf, 256, NULL);
#else
    fprintf(stderr, "%s\n", strerror(errno));
#endif
```

---

## 10. 条件编译最佳实践

```c
#if defined(_WIN32)
    /* Windows-specific */
#elif defined(__linux__)
    /* Linux-specific */
#elif defined(__APPLE__)
    /* macOS-specific */
#else
    #error "Unsupported platform"
#endif
```
