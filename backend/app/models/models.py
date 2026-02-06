from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from backend.app.core.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class TestCase(Base):
    __tablename__ = "test_cases"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    script_content = Column(Text, nullable=True)  # MidScene.js 脚本内容
    image_paths = Column(JSON, nullable=True)     # 图片路径列表
    status = Column(String(50), default="draft")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class TestReport(Base):
    __tablename__ = "test_reports"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("test_cases.id"))
    status = Column(String(50), nullable=False)  # passed(通过), failed(失败), error(错误)
    execution_log = Column(Text, nullable=True)
    result_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    test_case = relationship("TestCase")


class WebRequestRecord(Base):
    """Web请求记录表，存储WebRequest数据"""
    __tablename__ = "web_request_records"

    id = Column(Integer, primary_key=True, index=True)
    # 请求基本信息
    title = Column(String(255), nullable=True, comment="任务标题")
    test_description = Column(Text, nullable=False, comment="测试需求描述")
    additional_context = Column(Text, nullable=True, comment="额外上下文信息")
    
    # URL相关字段
    web_url = Column(Text, nullable=True, comment="网页URL")
    target_url = Column(Text, nullable=True, comment="目标URL")
    
    # 图片相关字段
    image_data = Column(Text, nullable=True, comment="图片数据（Base64）")
    image_url = Column(Text, nullable=True, comment="图片URL")
    image_path = Column(Text, nullable=True, comment="图片路径")
    
    # 格式配置
    generate_formats = Column(JSON, default=["yaml"], comment="生成格式列表")
    
    # 状态和时间
    status = Column(String(50), default="pending", comment="请求状态: pending, processing, completed, failed")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联字段（可选）
    case_id = Column(Integer, ForeignKey("test_cases.id"), nullable=True, comment="关联的测试用例ID")
    
    # 关系
    test_case = relationship("TestCase")
