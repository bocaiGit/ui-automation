from autogen_core import SingleThreadedAgentRuntime, TopicId, AgentId
from fastapi import APIRouter, UploadFile, File, Form, Depends
from fastapi.responses import StreamingResponse, JSONResponse
from typing import List, Optional, cast
import json
import asyncio
import base64
import tempfile
from pathlib import Path
import requests
from io import BytesIO
import uuid
from datetime import datetime
import logging

from sqlalchemy.orm import Session

from backend.app.core.database import get_db, SessionLocal
from backend.app.core.web import WebRequest
from backend.app.services.agent_workflow import SmartTestWorkflow
from backend.app.models.models import WebRequestRecord
from backend.app.models.minio_client import get_minio_client

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Smart Test"])

def upload_image_to_minio(request: WebRequest) -> Optional[str]:
    """
    根据WebRequest中的图片数据上传到MinIO并返回访问URL
    
    Args:
        request: WebRequest对象，包含图片数据
        
    Returns:
        str: MinIO图片访问URL，如果无图片数据则返回None
    """
    client = get_minio_client()
    minio_url = None
    
    try:
        # 优先级：image_data (base64) > image_url (远程URL) > image_path (本地路径)
        
        # 1. 处理base64图片数据
        if request.image_data:
            logger.info("处理base64图片数据上传到MinIO")
            
            # 解析base64数据
            if request.image_data.startswith('data:image'):
                # 移除data URI前缀
                base64_data = request.image_data.split(',')[1]
            else:
                base64_data = request.image_data
            
            # 解码base64
            try:
                image_bytes = base64.b64decode(base64_data)
                
                # 生成文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                file_ext = ".png"  # 默认扩展名
                mime_type = "image/png"
                
                # 尝试从data URI中获取实际扩展名
                if request.image_data.startswith('data:image'):
                    mime_type = request.image_data.split(';')[0].split(':')[1]
                    if mime_type == "image/jpeg":
                        file_ext = ".jpg"
                    elif mime_type == "image/png":
                        file_ext = ".png"
                    elif mime_type == "image/gif":
                        file_ext = ".gif"
                
                object_name = f"ui-tests/{timestamp}_{uuid.uuid4().hex[:8]}{file_ext}"
                
                # 上传到MinIO
                minio_url = client.upload_data(
                    data=image_bytes,
                    object_name=object_name,
                    content_type=mime_type
                )
                
                logger.info(f"base64图片上传成功: {minio_url}")
                
            except Exception as e:
                logger.error(f"base64图片处理失败: {e}")
                raise
        
        # 2. 处理远程URL图片
        elif request.image_url:
            logger.info(f"处理远程URL图片: {request.image_url}")
            
            try:
                # 下载图片
                response = requests.get(request.image_url)
                response.raise_for_status()
                image_bytes = response.content
                
                # 从URL推断文件扩展名
                url_path = request.image_url.split('?')[0]
                file_ext = Path(url_path).suffix.lower()
                if not file_ext or file_ext not in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']:
                    file_ext = ".jpg"  # 默认扩展名
                
                # 从Content-Type推断内容类型
                content_type = response.headers.get('Content-Type', 'image/jpeg')
                
                # 生成对象名称
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                object_name = f"ui-tests/{timestamp}_{uuid.uuid4().hex[:8]}{file_ext}"
                
                # 上传到MinIO
                minio_url = client.upload_data(
                    data=image_bytes,
                    object_name=object_name,
                    content_type=content_type
                )
                
                logger.info(f"远程图片上传成功: {minio_url}")
                
            except Exception as e:
                logger.error(f"远程图片处理失败: {e}")
                raise
        
        # 3. 处理本地文件路径
        elif request.image_path:
            logger.info(f"处理本地文件路径: {request.image_path}")
            
            try:
                file_path = Path(request.image_path)
                if not file_path.exists():
                    logger.error(f"本地文件不存在: {request.image_path}")
                    return None
                
                # 生成对象名称，保持目录结构
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                object_name = f"ui-tests/{timestamp}_{file_path.name}"
                
                # 上传到MinIO
                minio_url = client.upload_file(
                    file_path=file_path,
                    object_name=object_name
                )
                
                logger.info(f"本地文件上传成功: {minio_url}")
                
            except Exception as e:
                logger.error(f"本地文件处理失败: {e}")
                raise
        
        else:
            logger.warning("没有提供图片数据")
            return None
        
        return minio_url
        
    except Exception as e:
        logger.error(f"图片上传到MinIO失败: {e}")
        raise

import traceback

@router.post("/smart-test")
async def run_smart_test(request: WebRequest):
    """
    智能测试接口，处理图片上传到MinIO并启动工作流

    图片处理优先级：
    1. image_data (base64格式)
    2. image_url (远程URL)
    3. image_path (本地文件路径)
    """

    # DEBUG: 强制打印日志到控制台
    print(f"DEBUG: >>> 收到 smart-test 请求. Title: {request.title}, Web URL: {request.web_url}")
    logger.info(f"接收智能测试请求: {request}")

    # 手动获取数据库会话
    try:
        db = SessionLocal()
        print("DEBUG: 数据库连接成功")
    except Exception as e:
        print(f"DEBUG: 数据库连接失败: {e}")
        return JSONResponse(status_code=500, content={"error": f"Database connection failed: {str(e)}"})

    try:
        # 第一步：上传图片到MinIO
        minio_image_url = None
        try:
            print("DEBUG: 开始上传图片到 MinIO...")
            minio_image_url = upload_image_to_minio(request)
            print(f"DEBUG: MinIO 上传结果: {minio_image_url}")
            if minio_image_url:
                logger.info(f"图片已上传到MinIO: {minio_image_url}")
            else:
                logger.warning("没有图片数据需要上传到MinIO")
        except Exception as e:
            print(f"DEBUG: MinIO 上传失败: {e}")
            logger.error(f"图片上传失败: {e}")
            # 继续处理，不中断工作流

        # 第二步：创建数据库记录，保存MinIO URL
        print("DEBUG: 正在创建数据库记录...")
        db_record = WebRequestRecord(
            title=request.title or f"Test Task {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            test_description=request.test_description,
            additional_context=request.additional_context,
            web_url=request.web_url,
            target_url=request.target_url,
            image_data=None,  # 不保存base64数据到数据库，避免Data too long错误
            image_url=minio_image_url or request.image_url,  # 优先使用MinIO URL
            image_path=request.image_path,
            generate_formats=request.generate_formats,
            status="pending"
        )
        db.add(db_record)
        db.commit()
        db.refresh(db_record)

        logger.info(f"创建数据库记录成功，ID: {db_record.id}")

        # 第三步：准备工作流参数
        try:
            s = WebRequest(
                web_url=request.web_url,
                target_url=request.target_url,
                test_description=request.test_description,
                image_data=request.image_data,
                image_url=minio_image_url,
                image_path=request.image_path,
                additional_context=request.additional_context,
                generate_formats=request.generate_formats
            )
            runtime = SingleThreadedAgentRuntime()
            # 注册时保持不变
            await SmartTestWorkflow.register(runtime, "WebMidSceneAgent", lambda: SmartTestWorkflow(description="智能测试工作流"))
            runtime.start()

            # --- 核心优化部分 ---

            # 使用数据库 ID 作为唯一 key，确保实例隔离（即使在并发情况下）
            # 如果后续改为全局 runtime，这一点至关重要
            agent_key = str(db_record.id)
            agent_id = AgentId(type="WebMidSceneAgent", key=agent_key)

            # 获取 workflow 实例（使用 cast 消除警告）
            # 注意: autogen-core 0.4.x 中 SingleThreadedAgentRuntime 没有 get_agent 方法
            # 使用 try_get_underlying_agent_instance 获取实例
            # 先调用 get(lazy=False) 确保 agent 被创建
            await runtime.get(agent_id, lazy=False)
            workflow = cast(SmartTestWorkflow, await runtime.try_get_underlying_agent_instance(agent_id))
        except Exception as e:
            logger.error(f"工作流初始化失败: {e}")
            db_record.status = "failed"
            db.commit()
            return JSONResponse(status_code=500, content={"error": f"工作流初始化失败: {str(e)}"})

        async def event_generator():
            # 在生成器内部创建新的 DB session，因为外部 session 可能已关闭
            inner_db = SessionLocal()
            try:
                # 确保 image_paths 是列表
                image_url_to_test = minio_image_url or request.image_url or request.image_path
                image_paths_list = [image_url_to_test] if image_url_to_test else []

                async for event in workflow.run_workflow(
                        image_paths=image_paths_list,  # ✅ 传递列表
                        requirement=request.test_description
                ):
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

                # 运行结束，更新数据库状态
                # 需要重新查询 record，因为 db_record 绑定在旧 session 上
                record = inner_db.query(WebRequestRecord).filter(WebRequestRecord.id == db_record.id).first()
                if record:
                    record.status = "completed"
                    inner_db.commit()

            except Exception as e:
                logger.error(f"工作流运行异常: {e}")
                record = inner_db.query(WebRequestRecord).filter(WebRequestRecord.id == db_record.id).first()
                if record:
                    record.status = "failed"
                    inner_db.commit()
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            finally:
                inner_db.close()
                await runtime.stop_when_idle()

        return StreamingResponse(event_generator(), media_type="text/event-stream")
    finally:
        if db:
            db.close()
