# -*- coding: utf-8 -*-

from typing import List, Optional, Dict, Any

from autogen_agentchat.messages import BaseMessage
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class AnalysisType(str, Enum):
    """分析类型枚举"""
    IMAGE = "image"
    URL = "url"
    MIXED = "mixed"


# ============ Web模块基础数据模型 ============

class UIElement(BaseModel):
    """Web UI元素信息"""
    element_type: str = Field(..., description="元素类型")
    description: str = Field(..., description="元素描述")
    location: Optional[str] = Field(None, description="元素位置")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="元素属性")
    selector: Optional[str] = Field(None, description="CSS选择器或XPath")
    confidence_score: float = Field(default=0.0, description="AI识别置信度")


class TestAction(BaseModel):
    """Web测试步骤"""
    step_number: int = Field(..., description="步骤序号")
    action: str = Field(..., description="操作类型")
    target: str = Field(..., description="目标元素")
    description: str = Field(..., description="步骤描述")
    expected_result: Optional[str] = Field(None, description="预期结果")
    selector: Optional[str] = Field(None, description="元素选择器")
    input_value: Optional[str] = Field(None, description="输入值")


class PageAnalysis(BaseModel):
    """Web图片分析结果"""
    page_title: Optional[str] = Field(None, description="页面标题")
    page_type: str = Field(default="unknown", description="页面类型")
    main_content: str = Field(default="", description="主要内容描述")
    ui_elements: List[str] = Field(default_factory=list, description="识别的UI元素")
    user_flows: List[str] = Field(default_factory=list, description="用户流程")
    test_scenarios: List[str] = Field(default_factory=list, description="测试场景")
    test_steps: List[TestAction] = Field(default_factory=list, description="测试步骤")
    analysis_summary: str = Field(..., description="分析总结")
    confidence_score: float = Field(default=0.0, description="置信度分数")


class WebGeneratedScript(BaseModel):
    """Web生成的脚本"""
    format: str = Field(..., description="脚本格式: yaml, playwright")
    content: str = Field(..., description="脚本内容")
    file_path: Optional[str] = Field(None, description="文件路径")
    estimated_duration: Optional[str] = Field(None, description="预估执行时间")
    script_type: str = Field(default="automation", description="脚本类型")


class WebRequest(BaseModel):
    """Web请求参数"""
    web_url : Optional[ str] = Field(None, description="网页URL")
    target_url : Optional[ str] = Field(None, description="目标URL")

    image_data : Optional[ str] = Field(None, description="图片数据")
    image_url : Optional[ str] = Field(None, description="图片URL")
    image_path : Optional[ str] = Field(None, description="图片路径")

    test_description: str = Field(..., description="测试需求描述")
    additional_context: Optional[str] = Field(None, description="额外上下文信息")
    generate_formats: List[str] = Field(default=["yaml"], description="生成格式列表")
    title: Optional[str] = Field(default=None, description="标题")


class WebMultimodalAnalysisResponse(BaseModel):
    """Web多模态分析响应消息"""
    session_id: str = Field(..., description="会话ID")
    analysis_id: str = Field(..., description="分析ID")
    analysis_type: AnalysisType = Field(..., description="分析类型")
    page_analysis: PageAnalysis = Field(..., description="页面分析结果")
    generated_scripts: List[WebGeneratedScript] = Field(default_factory=list, description="生成的脚本")
    confidence_score: float = Field(default=0.0, description="置信度分数")
    status: str = Field(..., description="处理状态")
    message: str = Field(..., description="响应消息")
    processing_time: float = Field(default=0.0, description="处理时间（秒）")




    
