#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# MinIO 客户端模块

# 用于在 MinIO 对象存储中存储和管理图片文件
# 配置信息:
# - 地址: http://160.202.254.14:20890

# - 账号: minio
# - 密码: 121474129Nm@

"""
使用方法:
    from backend.app.models.minio_client import MinIOClient
    
    # 初始化客户端
    client = MinIOClient()
    
    # 上传本地文件
    url = client.upload_file(
        file_path="/path/to/image.png",
        object_name="screenshots/2025/test.png"
    )
    
    # 上传二进制数据
    url = client.upload_data(
        data=binary_data,
        object_name="screenshots/2025/test.jpg",
        content_type="image/jpeg"
    )
    
    # 上传PIL图片对象
    from PIL import Image
    pil_image = Image.open("test.png")
    url = client.upload_pil_image(
        pil_image=pil_image,
        object_name="screenshots/2025/test.png"
    )
"""

import os
import io
import uuid
from datetime import datetime, timedelta
from typing import Optional, Union, BinaryIO
from pathlib import Path

from minio import Minio
from minio.error import S3Error
from PIL import Image
import logging

logger = logging.getLogger(__name__)


class MinIOClient:
    """MinIO 客户端类，用于管理 MinIO 对象存储操作"""
    
    def __init__(
        self,
        endpoint: str = "160.202.254.14:20890",
        access_key: str = "minio",
        secret_key: str = "121474129Nm@",
        secure: bool = False,  # 使用HTTP而非HTTPS
        default_bucket: str = "screenshots"
    ):
        """
        初始化 MinIO 客户端
        
        Args:
            endpoint: MinIO 服务器地址，格式为 "主机:端口"
            access_key: 访问密钥（账号）
            secret_key: 秘密密钥（密码）
            secure: 是否使用HTTPS，False表示使用HTTP
            default_bucket: 默认桶名称
        """
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.secure = secure
        self.default_bucket = default_bucket
        
        # 初始化 MinIO 客户端
        self.client = Minio(
            endpoint=self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure
        )
        
        # 确保默认桶存在
        self._ensure_bucket_exists(self.default_bucket)
        
        logger.info(f"MinIO客户端初始化成功，连接至 {endpoint}")
    
    def _ensure_bucket_exists(self, bucket_name: str) -> None:
        """
        确保指定的桶存在，如果不存在则创建
        
        Args:
            bucket_name: 桶名称
        """
        try:
            if not self.client.bucket_exists(bucket_name):
                self.client.make_bucket(bucket_name)
                logger.info(f"创建桶: {bucket_name}")
            else:
                logger.debug(f"桶已存在: {bucket_name}")
        except S3Error as e:
            logger.error(f"检查/创建桶失败: {e}")
            raise
    
    def upload_file(
        self,
        file_path: Union[str, Path],
        object_name: Optional[str] = None,
        bucket_name: Optional[str] = None,
        content_type: Optional[str] = None
    ) -> str:
        """
        上传本地文件到 MinIO
        
        Args:
            file_path: 本地文件路径
            object_name: 对象存储中的名称（可选，默认为文件名）
            bucket_name: 桶名称（可选，默认为默认桶）
            content_type: 内容类型（可选，自动根据扩展名推断）
            
        Returns:
            str: 文件的公开访问URL
            
        Raises:
            FileNotFoundError: 当本地文件不存在时
            S3Error: 当上传失败时
        """
        # 检查文件是否存在
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        # 确定对象名称
        if object_name is None:
            # 生成基于时间戳的唯一文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_ext = file_path.suffix.lower()
            object_name = f"{timestamp}_{uuid.uuid4().hex[:8]}{file_ext}"
        
        # 确定桶名称
        bucket = bucket_name or self.default_bucket
        
        # 确定内容类型
        if content_type is None:
            # 根据文件扩展名推断内容类型
            content_type = self._guess_content_type(file_path.suffix)
        
        try:
            # 上传文件
            self.client.fput_object(
                bucket_name=bucket,
                object_name=object_name,
                file_path=str(file_path),
                content_type=content_type
            )
            
            logger.info(f"文件上传成功: {file_path} -> {bucket}/{object_name}")
            
            # 生成访问URL（7天有效期）
            url = self.get_presigned_url(object_name, bucket, expiry_hours=24*7)
            return url
            
        except S3Error as e:
            logger.error(f"上传文件失败: {e}")
            raise
    
    def upload_data(
        self,
        data: bytes,
        object_name: str,
        bucket_name: Optional[str] = None,
        content_type: str = "application/octet-stream"
    ) -> str:
        """
        上传二进制数据到 MinIO
        
        Args:
            data: 二进制数据
            object_name: 对象存储中的名称
            bucket_name: 桶名称（可选，默认为默认桶）
            content_type: 内容类型
            
        Returns:
            str: 文件的公开访问URL
            
        Raises:
            S3Error: 当上传失败时
        """
        # 确定桶名称
        bucket = bucket_name or self.default_bucket
        
        # 确保对象名称有合理的扩展名
        if not self._has_valid_extension(object_name):
            # 根据内容类型添加扩展名
            ext = self._get_extension_from_content_type(content_type)
            if ext:
                object_name = f"{object_name}{ext}"
        
        try:
            # 将字节数据转换为文件对象
            data_stream = io.BytesIO(data)
            data_length = len(data)
            
            # 上传数据
            self.client.put_object(
                bucket_name=bucket,
                object_name=object_name,
                data=data_stream,
                length=data_length,
                content_type=content_type
            )
            
            logger.info(f"数据上传成功: {len(data)} bytes -> {bucket}/{object_name}")
            
            # 生成访问URL
            url = self.get_presigned_url(object_name, bucket, expiry_hours=24*7)
            return url
            
        except S3Error as e:
            logger.error(f"上传数据失败: {e}")
            raise
    
    def upload_pil_image(
        self,
        pil_image: Image.Image,
        object_name: str,
        bucket_name: Optional[str] = None,
        format: str = "PNG",
        quality: Optional[int] = None
    ) -> str:
        """
        上传PIL图片对象到 MinIO
        
        Args:
            pil_image: PIL Image 对象
            object_name: 对象存储中的名称
            bucket_name: 桶名称（可选，默认为默认桶）
            format: 图片格式（PNG, JPEG等）
            quality: 图片质量（仅对JPEG有效）
            
        Returns:
            str: 图片的公开访问URL
            
        Raises:
            S3Error: 当上传失败时
        """
        # 确定桶名称
        bucket = bucket_name or self.default_bucket
        
        # 确保对象名称有正确的扩展名
        if not object_name.lower().endswith(f".{format.lower()}"):
            object_name = f"{object_name}.{format.lower()}"
        
        # 确定内容类型
        content_type = self._get_content_type_from_format(format)
        
        try:
            # 将PIL图片转换为字节数据
            img_byte_arr = io.BytesIO()
            
            if format.upper() == "JPEG" and pil_image.mode in ("RGBA", "LA"):
                # JPEG不支持透明度，转换为RGB
                pil_image = pil_image.convert("RGB")
            
            save_kwargs = {"format": format}
            if quality is not None:
                save_kwargs["quality"] = quality
            
            pil_image.save(img_byte_arr, **save_kwargs)
            img_byte_arr.seek(0)
            data = img_byte_arr.getvalue()
            
            # 使用upload_data方法上传
            return self.upload_data(
                data=data,
                object_name=object_name,
                bucket_name=bucket,
                content_type=content_type
            )
            
        except Exception as e:
            logger.error(f"上传PIL图片失败: {e}")
            raise
    
    def get_presigned_url(
        self,
        object_name: str,
        bucket_name: Optional[str] = None,
        expiry_hours: int = 24
    ) -> str:
        """
        获取文件的预签名URL，用于临时访问
        
        Args:
            object_name: 对象名称
            bucket_name: 桶名称（可选，默认为默认桶）
            expiry_hours: URL有效期（小时）
            
        Returns:
            str: 预签名URL
        """
        bucket = bucket_name or self.default_bucket
        
        try:
            url = self.client.presigned_get_object(
                bucket_name=bucket,
                object_name=object_name,
                expires=timedelta(hours=expiry_hours)
            )
            return url
        except S3Error as e:
            logger.error(f"生成预签名URL失败: {e}")
            raise
    
    def delete_object(
        self,
        object_name: str,
        bucket_name: Optional[str] = None
    ) -> bool:
        """
        删除 MinIO 中的对象
        
        Args:
            object_name: 对象名称
            bucket_name: 桶名称（可选，默认为默认桶）
            
        Returns:
            bool: 是否删除成功
        """
        bucket = bucket_name or self.default_bucket
        
        try:
            self.client.remove_object(bucket_name=bucket, object_name=object_name)
            logger.info(f"对象删除成功: {bucket}/{object_name}")
            return True
        except S3Error as e:
            logger.error(f"删除对象失败: {e}")
            return False
    
    def list_objects(
        self,
        bucket_name: Optional[str] = None,
        prefix: Optional[str] = None,
        recursive: bool = True
    ) -> list:
        """
        列出桶中的对象
        
        Args:
            bucket_name: 桶名称（可选，默认为默认桶）
            prefix: 对象名称前缀
            recursive: 是否递归列出
            
        Returns:
            list: 对象列表
        """
        bucket = bucket_name or self.default_bucket
        
        try:
            objects = self.client.list_objects(
                bucket_name=bucket,
                prefix=prefix,
                recursive=recursive
            )
            return list(objects)
        except S3Error as e:
            logger.error(f"列出对象失败: {e}")
            return []
    
    def _guess_content_type(self, extension: str) -> str:
        """
        根据文件扩展名猜测内容类型
        
        Args:
            extension: 文件扩展名（如 .png, .jpg）
            
        Returns:
            str: 内容类型
        """
        content_types = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
            ".webp": "image/webp",
            ".svg": "image/svg+xml",
            ".pdf": "application/pdf",
            ".txt": "text/plain",
            ".json": "application/json",
            ".yaml": "application/x-yaml",
            ".yml": "application/x-yaml",
        }
        
        ext_lower = extension.lower()
        return content_types.get(ext_lower, "application/octet-stream")
    
    def _get_content_type_from_format(self, format: str) -> str:
        """
        根据图片格式获取内容类型
        
        Args:
            format: 图片格式（PNG, JPEG等）
            
        Returns:
            str: 内容类型
        """
        format_map = {
            "PNG": "image/png",
            "JPEG": "image/jpeg",
            "JPG": "image/jpeg",
            "GIF": "image/gif",
            "BMP": "image/bmp",
            "WEBP": "image/webp",
            "TIFF": "image/tiff",
        }
        return format_map.get(format.upper(), "image/png")
    
    def _get_extension_from_content_type(self, content_type: str) -> Optional[str]:
        """
        根据内容类型获取文件扩展名
        
        Args:
            content_type: 内容类型
            
        Returns:
            Optional[str]: 文件扩展名，如果无法识别则返回None
        """
        extension_map = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/gif": ".gif",
            "image/bmp": ".bmp",
            "image/webp": ".webp",
            "image/svg+xml": ".svg",
            "application/pdf": ".pdf",
        }
        return extension_map.get(content_type)
    
    def _has_valid_extension(self, object_name: str) -> bool:
        """
        检查对象名称是否有有效的图片扩展名
        
        Args:
            object_name: 对象名称
            
        Returns:
            bool: 是否有有效扩展名
        """
        valid_extensions = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg"}
        return any(object_name.lower().endswith(ext) for ext in valid_extensions)


# 全局客户端实例，便于使用
_minio_client = None

def get_minio_client() -> MinIOClient:
    """
    获取全局 MinIO 客户端实例（单例模式）
    
    Returns:
        MinIOClient: MinIO客户端实例
    """
    global _minio_client
    if _minio_client is None:
        _minio_client = MinIOClient()
    return _minio_client


def upload_screenshot(file_path: Union[str, Path], category: str = "test") -> str:
    """
    上传截图到 MinIO 的快捷函数
    
    Args:
        file_path: 截图文件路径
        category: 分类目录（如 test, production, staging）
        
    Returns:
        str: 图片的访问URL
    """
    client = get_minio_client()
    
    # 生成对象名称：分类/日期/文件名
    date_str = datetime.now().strftime("%Y/%m/%d")
    file_name = Path(file_path).name
    object_name = f"{category}/{date_str}/{file_name}"
    
    return client.upload_file(file_path, object_name)


def upload_image_data(data: bytes, filename: str, category: str = "test") -> str:
    """
    上传图片二进制数据到 MinIO 的快捷函数
    
    Args:
        data: 图片二进制数据
        filename: 文件名（包含扩展名）
        category: 分类目录
        
    Returns:
        str: 图片的访问URL
    """
    client = get_minio_client()
    
    # 生成对象名称
    date_str = datetime.now().strftime("%Y/%m/%d")
    object_name = f"{category}/{date_str}/{filename}"
    
    # 根据扩展名确定内容类型
    ext = Path(filename).suffix.lower()
    content_type = client._guess_content_type(ext)
    
    return client.upload_data(data, object_name, content_type=content_type)


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.insert(0, r"e:\Python\ui-automation")
    
    logging.basicConfig(level=logging.INFO)
    
    try:
        # 测试客户端初始化
        client = MinIOClient()
        print(f"✅ MinIO客户端初始化成功")
        
        # 测试列出对象
        objects = client.list_objects()
        print(f"📋 桶中有 {len(objects)} 个对象")
        
        # 测试上传示例（如果有测试图片）
        test_image_path = Path(__file__).parent.parent / "test_image.png"
        if test_image_path.exists():
            print(f"📤 上传测试图片: {test_image_path}")
            url = client.upload_file(test_image_path, "test_upload.png")
            print(f"🔗 图片访问URL: {url}")
        else:
            print("⚠️  未找到测试图片，跳过上传测试")
        
        print("✅ 所有测试完成")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()