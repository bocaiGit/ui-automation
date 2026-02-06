# 解决 CORS 和 500 错误

## 问题分析
用户反馈了两个问题：
1.  **CORS 错误**：`Access to fetch at '...' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present...`
2.  **500 错误**：`POST http://localhost:8000/api/smart-test net::ERR_FAILED 500 (Internal Server Error)`

### CORS 错误的原因
虽然我们在 `main.py` 中配置了 CORS，但如果后端代码抛出异常（500 错误），FastAPI 的默认异常处理可能**在 CORS 中间件处理之前**就直接返回了响应，或者返回的错误响应中没有包含正确的 CORS 头。这是一种常见的现象：当服务器崩溃时，它返回了一个原始的 500 错误页面，而不是带有 CORS 头的 JSON 响应，浏览器因此报 CORS 错误。

所以，**根本原因很可能是那个 500 错误**。解决了 500 错误，CORS 问题大概率也会随之消失。

### 500 错误的原因
从 `backend/app/routers/smart_test.py` 的代码来看，在初始化工作流的部分：

```python
206→    try:
...
231→    except Exception as e:
232→        logger.error(f"工作流初始化失败: {e}")
233→        db_record.status = "failed"
234→        db.commit()
235→        return json.dumps({"error": f"工作流初始化失败: {str(e)}"})
```

**问题点**：
当发生异常时，代码返回了一个 `json.dumps(...)` 字符串。
但在 FastAPI 中，路由函数如果返回字符串，FastAPI 会默认将其作为 `application/json` 返回，**但是**，这并不是一个标准的 `Response` 对象，且没有显式地被 FastAPI 的响应模型处理。
更关键的是，如果此时抛出了异常，返回的不是 `Response` 对象而是字符串，可能会导致 FastAPI 内部处理出错，或者返回的内容类型不符合预期。

**更重要的是**，如果是在 `upload_image_to_minio` 或者 `db.commit()` 之前就出错了，可能根本还没走到 try-except 块。

但根据用户之前的反馈，之前的 `ModuleNotFoundError` 已经修复了。现在最可能的 500 原因是：**数据库连接失败** 或者 **MinIO 连接失败**，且这些错误没有被优雅地捕获并返回带有 CORS 头的响应。

**改进方案**：
1.  **增强异常处理**：在 `run_smart_test` 函数的最外层包裹 `try-except`，确保任何错误都能被捕获。
2.  **返回 JSONResponse**：当发生错误时，明确返回 `JSONResponse` 对象，并设置状态码为 500。这样 FastAPI 的中间件（包括 CORS）更有可能正确处理它。
3.  **检查 MinIO/DB 连接**：确保在调用相关服务前有基本的错误处理。

## 修改计划
修改 `backend/app/routers/smart_test.py`：
1.  导入 `JSONResponse`。
2.  在 `run_smart_test` 中，如果捕获到初始化异常，返回 `JSONResponse(status_code=500, content={"error": ...})` 而不是直接 `return json.dumps(...)`。

此外，我还会检查 `main.py` 的 CORS 配置是否在所有路由之前注册（代码中已经是了，这很好）。

**针对 CORS 的额外保险**：
有时候 500 错误会绕过 CORS 中间件。为了调试，我们可以临时允许所有来源 `allow_origins=["*"]`，但这通常不是解决 500 错误的根本办法。

重点修复 `smart_test.py` 中的错误返回方式。

**注意**：代码中第 235 行 `return json.dumps(...)` 是有问题的，因为该接口期望返回 `StreamingResponse`。如果在流开始之前就返回了一个普通字符串，前端 fetch 可能会困惑，或者 FastAPI 可能会报错（因为类型不匹配，虽然 Python 是动态类型，但 FastAPI 会做一些处理）。应该返回一个 JSON 响应。

## 详细步骤
1.  修改 `backend/app/routers/smart_test.py`，引入 `JSONResponse`。
2.  将异常处理块中的 `return json.dumps(...)` 改为 `return JSONResponse(...)`。

这样，即使出错，前端也能收到一个带有正确 CORS 头（由中间件添加）的 JSON 响应，而不是一个导致浏览器报 CORS 错误的原始 500 响应。