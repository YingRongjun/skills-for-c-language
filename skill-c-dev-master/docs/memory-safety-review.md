# C2：C/C++ 内存安全深度审查

> 摘自 `c-dev-master` 技能 — 子模式 C2。
> 五维审查：堆分配、栈安全、指针运算、资源释放、线程安全。

---

## 维度 1：堆分配 (malloc/realloc/calloc)

```c
/* ❌ 危险：未检查 NULL */
void* buf = malloc(size);
memset(buf, 0, size);

/* ✅ 安全：检查 + 初始化 */
void* buf = malloc(size);
if (!buf) { return ERR_OUT_OF_MEMORY; }
memset(buf, 0, size);

/* ❌ 危险：realloc 失败时丢失原指针 */
buf = realloc(buf, new_size);

/* ✅ 安全：先保存到临时指针 */
void* tmp = realloc(buf, new_size);
if (!tmp) { free(buf); return ERR_OUT_OF_MEMORY; }
buf = tmp;
```

### 审计清单

- [ ] 每次 `malloc`/`calloc` 后检查 NULL
- [ ] 每次 `realloc` 后用临时变量接收
- [ ] 每次分配都有对应的 `free`（启用 `/Zi` + CRT 内存泄漏检测）

---

## 维度 2：栈安全

```c
/* ❌ 危险：大数组栈溢出 */
void process(void) {
    char buffer[10 * 1024 * 1024];  // 10MB on stack
}

/* ✅ 安全：大量数据用堆 */
void process(void) {
    char* buffer = malloc(10 * 1024 * 1024);
    if (!buffer) return;
    /* ... */
    free(buffer);
}
```

### 审计清单

- [ ] 局部数组 ≤ 4KB（栈帧限制）
- [ ] 变长数组 (VLA) 需显式边界检查
- [ ] 递归深度有上限

---

## 维度 3：指针运算 & 缓冲区溢出

```c
/* ❌ 危险：无边界检查 */
void copy_str(char* dst, const char* src) {
    while (*src) *dst++ = *src++;
}

/* ✅ 安全：带边界 */
err_t copy_str(char* dst, size_t dst_size, const char* src) {
    size_t i;
    for (i = 0; i < dst_size - 1 && src[i]; i++)
        dst[i] = src[i];
    dst[i] = '\0';
    return (src[i] != '\0') ? ERR_TRUNCATED : OK;
}
```

### 审计清单

- [ ] `memcpy`/`strcpy`/`sprintf` → 替换为 `memcpy_s`/`strcpy_s`/`sprintf_s`
- [ ] 数组索引有上限检查
- [ ] 指针算术不越界

---

## 维度 4：资源释放

```c
/* ❌ 危险：提前 return 跳过 CloseHandle */
HANDLE h = CreateFileW(...);
if (some_error) return;  // 泄漏!
CloseHandle(h);

/* ✅ 安全：统一出口 */
HANDLE h = CreateFileW(...);
if (h == INVALID_HANDLE_VALUE) return ERR_OPEN;
if (some_error) { err = ERR_IO; goto cleanup; }
/* ... */
cleanup:
    CloseHandle(h);
    return err;
```

### 审计清单

- [ ] `CreateFile` ↔ `CloseHandle`
- [ ] `malloc` ↔ `free`（用 `_CrtSetDbgFlag` 检测泄漏）
- [ ] `fopen` ↔ `fclose`
- [ ] GDI 对象 (`CreatePen` ↔ `DeleteObject`)
- [ ] 内核对象 (`CreateEvent` ↔ `CloseHandle`)

---

## 维度 5：线程安全

```c
/* ❌ 危险：多线程写全局变量 */
static int g_counter = 0;
void increment(void) { g_counter++; }

/* ✅ 安全：用 Interlocked 或 CRITICAL_SECTION */
static LONG g_counter = 0;
void increment(void) { InterlockedIncrement(&g_counter); }

/* 或用临界区 */
static CRITICAL_SECTION g_cs;
void init(void) { InitializeCriticalSection(&g_cs); }
void increment(void) {
    EnterCriticalSection(&g_cs);
    g_counter++;
    LeaveCriticalSection(&g_cs);
}
```

### 审计清单

- [ ] 全局/静态变量访问已加锁
- [ ] `_Thread_local` (C11) 或 `__declspec(thread)` 用于线程局部数据
- [ ] 避免在信号处理函数中调用非 async-signal-safe 函数
