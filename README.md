# 智能 UI 自动化平台
# Smart UI Automation Platform

## 项目结构
- `backend/`: 包含 AutoGen 智能体的 FastAPI 应用程序。
- `frontend/`: React 应用程序。

## 前置条件
- Python 3.10+
- Node.js 16+
- MySQL 数据库 (配置在 `backend/app/core/database.py`)

## 设置与运行

### 后端
1. 进入 `backend` 目录:
   ```bash
   cd backend
   ```
2. 安装依赖:
   ```bash
   pip install -r requirements.txt
   ```
3. 运行服务器:
   ```bash
   uvicorn app.main:app --reload
   ```
   服务器将在 `http://localhost:8000` 启动。

### 前端
1. 进入 `frontend` 目录:
   ```bash
   cd frontend
   ```
2. 安装依赖 (如果尚未安装):
   ```bash
   npm install
   ```
3. 运行开发服务器:
   ```bash
   npm run dev
   ```
   应用将在 `http://localhost:5173` 启动。

## 功能特性
- **智能测试**: 上传 UI 截图并描述需求，自动生成 MidScene.js 脚本。
- **智能体工作流**: 使用 4 个智能体（图片分析、元素分析、交互分析、测试设计）处理请求。
- **实时更新**: 通过 SSE 查看智能体处理进度。

## 配置
- 数据库凭证位于 `backend/app/core/database.py`。
- 模型 API 密钥应在 `backend/app/core/model_factory.py` 中设置，或通过环境变量设置。
