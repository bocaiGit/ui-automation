# 解决 Pydantic 校验错误导致的请求失败

## 问题分析
用户反馈接口请求依然报错 500 (Internal Server Error) 且终端无日志。

虽然我添加了调试日志，但**如果请求参数验证失败（Pydantic ValidationError），FastAPI 会在进入路由处理函数之前就拦截请求**，并返回 422 Unprocessable Entity 错误。但有时如果是更底层的解析错误，或者中间件干扰，可能会表现得比较奇怪。

不过，根据用户的描述 `net::ERR_FAILED 500 (Internal Server Error)`，如果是 422 应该会显示 422。

**关键线索**：
查看前端代码 `SmartGenerate.jsx` 发送的 Payload：
```javascript
42→      const payload = {
43→        web_url: values.web_url,
...
50→      };
```
这里并没有 `title` 字段！

再看后端 `WebRequest` 定义（`backend/app/core/web.py`）：
```python
63→class WebRequest(BaseModel):
...
75→    title: str = Field(..., description="标题")
```
`title` 字段是**必填**的（没有默认值，且使用了 `...`）。

**结论**：
前端发送的 JSON 数据缺少必填字段 `title`。FastAPI 在解析请求体时抛出了 `ValidationError`。通常这会返回 422 错误，但在某些情况下（或者是用户看错了状态码，或者是之前的 500 掩盖了），这绝对是一个导致请求失败的原因。
而且，因为是在参数校验阶段失败，根本还没进入 `run_smart_test` 函数体，所以**我的调试日志 `print` 根本没机会执行**！这就是为什么终端没有任何输出的原因。

## 修复计划
1.  **修改后端 `WebRequest` 模型**：将 `title` 字段设为可选，或者给定一个默认值。考虑到这是“智能测试”，标题可以由前端提供，也可以默认生成。
    *   方案：`title: Optional[str] = Field(None, description="标题")`

2.  **或者修改前端**：在 payload 中添加 `title`。但修改后端更稳健，防止其他地方调用也缺字段。

为了快速解决并兼容现有前端，我将修改后端模型。

## 详细步骤
1.  编辑 `backend/app/core/web.py`。
2.  将 `title` 字段修改为可选：
    ```python
    title: Optional[str] = Field(default=None, description="标题")
    ```
3.  编辑 `backend/app/routers/smart_test.py`。
    *   在创建 `WebRequestRecord` 时，如果 `request.title` 为空，给一个默认标题（例如 "Smart Test - {timestamp}"）。

这样就能解决参数校验失败的问题，请求应该就能顺利进入后端逻辑了。