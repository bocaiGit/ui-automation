# 解决 `get_db` 依赖注入导致的 500 错误

## 问题复盘
1.  **Pydantic 校验**：已修复（`title` 设为可选）。
2.  **CORS/500 错误**：虽然我在 `run_smart_test` 内部添加了 `try-except` 返回 JSONResponse，但请求依然报 500，且没有任何调试日志输出。
3.  **根本原因**：`run_smart_test` 函数签名为：
    ```python
    async def run_smart_test(request: WebRequest, db: Session = Depends(get_db)):
    ```
    FastAPI 在调用这个函数**之前**，会先解析依赖 `Depends(get_db)`。如果 `get_db` 在建立数据库连接时抛出异常（例如连接超时、密码错误等），FastAPI 会直接在框架层抛出 500 错误，**根本不会进入 `run_smart_test` 函数体**。这就是为什么我加的 `print` 没用的原因。

## 验证与修复方案
既然用户说“数据库正常访问”，但事实是这里报错了，我们需要把数据库连接的错误暴露出来。

**方案 1：手动管理 DB Session**
为了让函数能够执行进去并捕获错误，我将移除函数签名中的 `Depends(get_db)`，改为在函数内部手动调用 `SessionLocal()`。

**修改 `backend/app/routers/smart_test.py`**：

```python
# 修改前
async def run_smart_test(request: WebRequest, db: Session = Depends(get_db)):

# 修改后
async def run_smart_test(request: WebRequest):
    print(f"DEBUG: >>> 收到 smart-test 请求...")
    
    # 手动获取 Session
    try:
        db = SessionLocal()
        print("DEBUG: 数据库连接成功")
    except Exception as e:
        print(f"DEBUG: 数据库连接失败: {e}")
        return JSONResponse(status_code=500, content={"error": f"Database connection failed: {str(e)}"})

    try:
        # 原有逻辑 ...
        # 注意：后续代码中所有使用 db 的地方都需要在 try-finally 中处理 close
    finally:
        db.close()
```

这样修改后，无论数据库是否连接成功，第一行 `print` 都会执行，我们就能在终端看到日志了。如果连接失败，前端也能收到具体的 JSON 错误信息。

**特别注意**：
由于 `run_smart_test` 是 `async` 的，而 `SessionLocal()` 是同步的，这没问题。
原来的 `get_db` 是个 generator，这里直接实例化 `SessionLocal` 类即可。

## 详细步骤
1.  编辑 `backend/app/routers/smart_test.py`。
2.  移除 `Depends(get_db)` 依赖。
3.  在函数内部手动创建 `db` session，并添加 `try-except-finally` 块来管理它。
4.  确保所有数据库操作都在 `try` 块内，并在 `finally` 中关闭连接。

这将彻底解决“由于依赖注入失败导致无法捕获异常”的问题。