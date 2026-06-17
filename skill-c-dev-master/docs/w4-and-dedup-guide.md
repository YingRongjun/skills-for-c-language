# C3：/W4 警告清零 + 代码去重

> 摘自 `c-dev-master` 技能 — 子模式 C3。
> 覆盖 C/C++ 项目提交前的快速警告清理、dead code 审查、重复代码检测与消除。

---

## 编译器警告等级

| 级别 | 命令 | 说明 |
|------|------|------|
| 基础 | `cl /W3` | MSVC 默认级别 |
| 严格 | `cl /W4` | **推荐最低标准** |
| 全部 | `cl /Wall` | 含 SDK 头文件警告 |
| 静态分析 | `cl /analyze` | SAL 注解检查 + 更深层分析 |

## 清零流程

```
Round 1: cl /W4 /c *.c → 消除所有自有代码警告
Round 2: cl /Wall /c *.c → 过滤 SDK 头警告，只修复自有代码
Round 3: dead code 审查 → 代码去重 → cl /W4 最终验证
```

---

## 常见警告修复

| 警告码 | 含义 | 修复 |
|--------|------|------|
| C4100 | 未引用参数 | `(void)param;` |
| C4101 | 未引用局部变量 | 删除或注释说明用途 |
| C4189 | 局部变量已初始化但未引用 | 删除 |
| C4700 | 未初始化局部变量 | 显式初始化 `= {0}` 或 `= NULL` |
| C4244 | 类型转换可能丢失数据 | 显式 `(type)` 强转 |
| C4267 | size_t → int 截断 | 用 `size_t` 类型或显式强转 |
| C4018 | 有符号/无符号不匹配 | 统一类型或用显式强转 |
| C4389 | == 和 = 混用 | 写 `if (0 == x)` 而非 `if (x == 0)` |
| C4715 | 不是所有路径都有返回值 | 补全 return 或加 `__assume(0)` |

---

## /Wall 快速过滤

```cmd
:: 查看 /Wall 中自有代码的警告
cl /nologo /utf-8 /Wall /c *.c 2>&1 | findstr /v "Windows Kits"
```

`/Wall` 在 SDK 头文件中产生大量 C4668/C4820 警告（宏未定义/结构填充），这些应忽略。

---

## Dead Code 检测

| 模式 | 检测方法 |
|------|---------|
| 未使用静态函数 | `grep_search` 函数名是否出现在其他文件中 |
| 未使用全局变量 | 全文搜索变量名 |
| 不可达代码 | 检查 `return` 后的代码、`while(0)` 体 |
| 重复 include | 同一文件多次 `#include` |

---

## 代码去重规则

```
检测规则:
  1. 同项目中两个 .c 文件包含完全相同的函数实现 → 提取到公共 .c
  2. 两个宏定义语义相同但写法不同 → 统一为一个宏
  3. 多个函数有相同的前 3 行后 3 行 → 提取公共逻辑
  4. switch case 分支体相同的部分 → 合并或提取函数
```

### 去重示例

```c
/* 去重前 — file1.c 和 file2.c 各自定义 */
static int clamp_val(int v, int lo, int hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/* 去重后 — common.h */
static inline int clamp_val(int v, int lo, int hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}
```
