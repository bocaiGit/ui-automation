#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WebRequestRecord 数据库模型使用演示
展示如何对 WebRequestRecord 进行 CRUD 操作
"""

import sys
from typing import Optional
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, r"e:\Python\ui-automation")

from backend.app.core.database import SessionLocal, engine
from backend.app.models.models import WebRequestRecord
from backend.app.core.web import WebRequest


def create_web_request_record(web_request: WebRequest) -> WebRequestRecord:
    """
    将 WebRequest Pydantic 模型转换为 WebRequestRecord 数据库模型并保存
    
    Args:
        web_request: WebRequest 对象
        
    Returns:
        WebRequestRecord: 保存后的数据库记录
    """
    db = SessionLocal()
    try:
        # 创建数据库记录对象
        db_record = WebRequestRecord(
            title=web_request.title,
            test_description=web_request.test_description,
            additional_context=web_request.additional_context,
            web_url=web_request.web_url,
            target_url=web_request.target_url,
            image_data=web_request.image_data,
            image_url=web_request.image_url,
            image_path=web_request.image_path,
            generate_formats=web_request.generate_formats,
            status="pending",  # 默认状态
        )
        
        # 添加到数据库
        db.add(db_record)
        db.commit()
        db.refresh(db_record)
        
        print(f"✅ Web请求记录创建成功，ID: {db_record.id}")
        return db_record
        
    except Exception as e:
        db.rollback()
        print(f"❌ 创建Web请求记录失败: {e}")
        raise
    finally:
        db.close()


def get_web_request_record(record_id: int) -> Optional[WebRequestRecord]:
    """
    根据ID获取Web请求记录
    
    Args:
        record_id: 记录ID
        
    Returns:
        Optional[WebRequestRecord]: 找到的记录或None
    """
    db = SessionLocal()
    try:
        record = db.query(WebRequestRecord).filter(WebRequestRecord.id == record_id).first()
        
        if record:
            print(f"✅ 找到记录 ID: {record.id}, 标题: {record.title}, 状态: {record.status}")
        else:
            print(f"⚠️  未找到ID为 {record_id} 的记录")
            
        return record
    finally:
        db.close()


def update_web_request_record(record_id: int, **kwargs) -> Optional[WebRequestRecord]:
    """
    更新Web请求记录
    
    Args:
        record_id: 记录ID
        **kwargs: 要更新的字段
        
    Returns:
        Optional[WebRequestRecord]: 更新后的记录
    """
    db = SessionLocal()
    try:
        # 查找记录
        record = db.query(WebRequestRecord).filter(WebRequestRecord.id == record_id).first()
        if not record:
            print(f"❌ 未找到ID为 {record_id} 的记录")
            return None
        
        # 更新字段
        for key, value in kwargs.items():
            if hasattr(record, key):
                setattr(record, key, value)
        
        record.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(record)
        
        print(f"✅ 记录 ID: {record_id} 更新成功")
        return record
        
    except Exception as e:
        db.rollback()
        print(f"❌ 更新记录失败: {e}")
        raise
    finally:
        db.close()


def delete_web_request_record(record_id: int) -> bool:
    """
    删除Web请求记录
    
    Args:
        record_id: 记录ID
        
    Returns:
        bool: 是否删除成功
    """
    db = SessionLocal()
    try:
        record = db.query(WebRequestRecord).filter(WebRequestRecord.id == record_id).first()
        if not record:
            print(f"❌ 未找到ID为 {record_id} 的记录")
            return False
        
        db.delete(record)
        db.commit()
        
        print(f"✅ 记录 ID: {record_id} 删除成功")
        return True
        
    except Exception as e:
        db.rollback()
        print(f"❌ 删除记录失败: {e}")
        raise
    finally:
        db.close()


def list_web_request_records(status: Optional[str] = None, limit: int = 10):
    """
    列出Web请求记录，支持按状态筛选
    
    Args:
        status: 筛选状态
        limit: 返回数量限制
    """
    db = SessionLocal()
    try:
        query = db.query(WebRequestRecord)
        
        if status:
            query = query.filter(WebRequestRecord.status == status)
        
        records = query.order_by(WebRequestRecord.created_at.desc()).limit(limit).all()
        
        print(f"📋 找到 {len(records)} 条记录:")
        for record in records:
            print(f"  ID: {record.id}, 标题: {record.title}, 状态: {record.status}, "
                  f"创建时间: {record.created_at}")
            
        return records
    finally:
        db.close()


def demo_crud_operations():
    """
    完整的CRUD操作演示
    """
    print("=" * 60)
    print("WebRequestRecord CRUD 操作演示")
    print("=" * 60)
    
    # 1. 创建示例 WebRequest 对象
    print("\n1. 创建Web请求记录...")
    web_request = WebRequest(
        title="用户登录页面测试",
        test_description="测试用户登录流程，包括用户名密码输入和登录按钮点击",
        additional_context="测试环境：Chrome浏览器，分辨率1920x1080",
        web_url="https://example.com/login",
        image_path="/screenshots/login_page.png",
        generate_formats=["yaml", "json"]
    )
    
    # 2. 创建记录
    record = create_web_request_record(web_request)
    
    # 3. 查询记录
    print("\n2. 查询刚创建的记录...")
    retrieved = get_web_request_record(record.id)
    
    # 4. 更新记录
    print("\n3. 更新记录状态...")
    updated = update_web_request_record(
        record.id, 
        status="processing",
        additional_context="测试环境已更新为Firefox浏览器"
    )
    
    # 5. 列出所有记录
    print("\n4. 列出所有pending状态的记录...")
    list_web_request_records(status="pending")
    
    # 6. 删除记录（注释掉，避免真的删除）
    # print("\n5. 删除记录...")
    # delete_web_request_record(record.id)
    
    # 7. 验证删除
    # print("\n6. 验证记录是否删除...")
    # get_web_request_record(record.id)
    
    print("\n" + "=" * 60)
    print("演示完成！")
    print("=" * 60)


def integration_example():
    """
    在实际业务中如何集成的示例
    """
    print("\n" + "=" * 60)
    print("实际业务集成示例")
    print("=" * 60)
    
    # 示例：在API路由中使用
    print("""
# 在FastAPI路由中使用示例：

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from backend.app.core.database import get_db
from backend.app.models.models import WebRequestRecord
from backend.app.core.web import WebRequest

router = APIRouter(prefix="/api/web-requests", tags=["web-requests"])

@router.post("/", response_model=dict)
async def create_web_request(
    request: WebRequest,
    db: Session = Depends(get_db)
):
    \"\"\"创建Web请求记录\"\"\"
    db_record = WebRequestRecord(
        title=request.title,
        test_description=request.test_description,
        additional_context=request.additional_context,
        web_url=request.web_url,
        target_url=request.target_url,
        image_data=request.image_data,
        image_url=request.image_url,
        image_path=request.image_path,
        generate_formats=request.generate_formats,
        status="pending"
    )
    
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    
    return {
        "id": db_record.id,
        "message": "Web请求记录创建成功",
        "status": db_record.status
    }

@router.get("/{record_id}", response_model=dict)
async def get_web_request(
    record_id: int,
    db: Session = Depends(get_db)
):
    \"\"\"获取Web请求记录\"\"\"
    record = db.query(WebRequestRecord).filter(WebRequestRecord.id == record_id).first()
    
    if not record:
        raise HTTPException(status_code=404, detail="记录未找到")
    
    return {
        "id": record.id,
        "title": record.title,
        "test_description": record.test_description,
        "status": record.status,
        "created_at": record.created_at.isoformat() if record.created_at else None
    }

@router.get("/", response_model=List[dict])
async def list_web_requests(
    status: str = None,
    skip: int = 0,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    \"\"\"列出Web请求记录\"\"\"
    query = db.query(WebRequestRecord)
    
    if status:
        query = query.filter(WebRequestRecord.status == status)
    
    records = query.offset(skip).limit(limit).all()
    
    return [
        {
            "id": record.id,
            "title": record.title,
            "status": record.status,
            "created_at": record.created_at.isoformat() if record.created_at else None
        }
        for record in records
    ]
    """)
    
    print("\n" + "=" * 60)
    print("集成示例代码已生成")
    print("=" * 60)


if __name__ == "__main__":
    # 运行CRUD演示
    demo_crud_operations()
    
    # 显示集成示例
    integration_example()