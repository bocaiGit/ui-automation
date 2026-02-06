# -*- coding: utf-8 -*-
"""
数据库模型模块
包含所有数据库表定义和MinIO客户端
"""

from backend.app.models.models import (
    User,
    TestCase,
    TestReport,
    WebRequestRecord
)

from backend.app.models.minio_client import (
    MinIOClient,
    get_minio_client,
    upload_screenshot,
    upload_image_data
)

__all__ = [
    "User",
    "TestCase",
    "TestReport",
    "WebRequestRecord",
    "MinIOClient",
    "get_minio_client",
    "upload_screenshot",
    "upload_image_data",
]