# 后端项目解读与接口对接文档

本文档旨在帮助前端开发者快速理解后端架构、数据模型及接口规范，以便顺利进行前后端对接。

## 1. 项目架构概览

后端采用 **FastAPI** 框架，结合 **SQLAlchemy** 进行数据库操作，利用 **AutoGen** 实现多智能体工作流。

### 核心目录结构 (`backend/app/`)
- **`core/`**: 核心配置
    - `database.py`: 数据库连接与会话管理。
    - `security.py`: JWT Token 生成与密码哈希工具。
    - `model_factory.py`: 大模型客户端工厂（对接 OpenAI/兼容接口）。
- **`models/`**: 数据库模型定义 (`User`, `TestCase`, `TestReport`)。
- **`routers/`**: API 路由定义
    - `auth.py`: 用户认证（登录）。
    - `smart_test.py`: 智能测试相关接口（SSE 流式响应）。
- **`services/`**: 业务逻辑层
    - `auth_service.py`: 用户认证逻辑。
    - `agent_workflow.py`: AutoGen 多智能体编排逻辑 (GraphFlow)。
- **`main.py`**: 应用入口，CORS 配置，路由注册。

---

## 2. 接口对接指南

### 2.1 基础配置
- **Base URL**: `http://localhost:8000/api`
- **认证方式**: Bearer Token
    - 所有受保护接口需要在 Header 中携带: `Authorization: Bearer <access_token>`
    - Token 通过登录接口获取。

### 2.2 核心接口详解

#### A. 用户登录
- **Endpoint**: `POST /auth/login`
- **Content-Type**: `application/json`
- **请求参数**:
  ```json
  {
    "username": "admin",
    "password": "your_password"
  }
  ```
- **响应示例**:
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1Ni...",
    "token_type": "bearer"
  }
  ```
- **前端对接注意**:
  - 获取到 `access_token` 后需存储在 `localStorage`。
  - 后续请求通过 Axios 拦截器自动注入 Header。

#### B. 智能测试生成 (SSE 流式接口)
- **Endpoint**: `POST /smart-test`
- **Content-Type**: `multipart/form-data`
- **请求参数**:
    - `files`: 文件列表 (Binary)，对应上传的图片。
    - `requirement`: 字符串，测试需求描述。
- **响应格式**: `text/event-stream` (SSE)
- **事件流数据结构**:
  后端会推送 JSON 格式的字符串，包含智能体执行状态：
  ```json
  {
    "agent": "image_analysis_agent", // 智能体名称
    "status": "thinking",            // 状态: start, thinking, done, complete
    "message": "正在分析图片结构..."    // 详细内容或思考过程
  }
  ```
- **前端对接建议**:
  - 使用 `fetch` 或 `EventSource` (注意 EventSource 默认不支持 POST，可能需要 `fetch-event-source` 库)。
  - 监听流式数据，实时解析 JSON 并更新页面上的步骤条或日志区域。

---

## 3. 数据库模型参考

对接数据展示页面（如“测试用例列表”）时，可参考以下字段：

### Users (用户表)
- `id`: INT, 主键
- `username`: VARCHAR, 用户名
- `created_at`: DATETIME

### TestCases (测试用例表)
- `id`: INT, 主键
- `title`: VARCHAR, 标题 (通常由智能体生成或用户指定)
- `description`: TEXT, 需求描述
- `script_content`: TEXT, 生成的 MidScene.js 脚本
- `image_paths`: JSON, 关联的图片路径列表
- `status`: VARCHAR, 状态 (draft, generating, completed)
- `created_at`: DATETIME

### TestReports (测试报告表)
- `id`: INT, 主键
- `case_id`: INT, 关联用例ID
- `status`: VARCHAR, 执行结果 (passed, failed, error)
- `execution_log`: TEXT, 执行日志
- `result_data`: JSON, 详细结果数据

---

## 4. 开发调试建议

1.  **Swagger 文档**:
    - 启动后端后，访问 `http://localhost:8000/docs` 可查看交互式 API 文档。
    - 可以在 Swagger UI 中直接测试登录接口获取 Token。

2.  **SSE 调试**:
    - 推荐使用 Postman (新版支持 SSE) 或直接在前端使用 `console.log` 打印流式数据进行调试。

3.  **模型配置**:
    - 智能体依赖的大模型配置在 `backend/app/core/model_factory.py`。
    - 确保环境变量或代码中配置了正确的 API Key 和 Base URL。
