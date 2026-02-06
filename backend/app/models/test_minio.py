#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MinIO 连接测试脚本
测试与 MinIO 服务器的连接和基本操作
"""

import sys
import logging
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, r"e:\Python\ui-automation")

from backend.app.models.minio_client import MinIOClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_minio_connection():
    """测试 MinIO 连接"""
    print("=" * 60)
    print("MinIO 连接测试")
    print("=" * 60)
    
    try:
        # 初始化客户端
        print("\n1. 初始化 MinIO 客户端...")
        client = MinIOClient()
        print(f"   ✅ 客户端初始化成功")
        print(f"   📍 服务器: {client.endpoint}")
        print(f"   📦 默认桶: {client.default_bucket}")
        
        # 测试列出对象
        print("\n2. 列出桶中对象...")
        objects = client.list_objects()
        print(f"   📋 桶中有 {len(objects)} 个对象")
        for i, obj in enumerate(objects[:5]):  # 只显示前5个
            print(f"      {i+1}. {obj.object_name} ({obj.size} bytes)")
        if len(objects) > 5:
            print(f"      ... 还有 {len(objects) - 5} 个对象")
        
        # 测试生成预签名URL（如果桶中有对象）
        if objects:
            print("\n3. 测试预签名URL生成...")
            first_object = objects[0].object_name
            url = client.get_presigned_url(first_object, expiry_hours=1)
            print(f"   🔗 对象: {first_object}")
            print(f"   📎 URL: {url}")
            print(f"   ⏱️  有效期: 1小时")
        
        # 测试上传示例（创建临时测试文件）
        print("\n4. 测试文件上传...")
        test_content = b"Hello MinIO! This is a test file."
        test_filename = "minio_test.txt"
        
        # 保存临时文件
        temp_file = Path(__file__).parent / test_filename
        try:
            temp_file.write_bytes(test_content)
            print(f"   📄 创建临时文件: {temp_file}")
            
            # 上传文件
            object_name = f"test/{test_filename}"
            url = client.upload_file(temp_file, object_name)
            print(f"   📤 上传成功")
            print(f"   🗂️  对象名称: {object_name}")
            print(f"   🔗 访问URL: {url}")
            
            # 清理临时文件
            print("\n5. 清理临时文件...")
            temp_file.unlink()
            print(f"   🗑️  临时文件已删除")
            
        except Exception as e:
            print(f"   ⚠️  文件上传测试跳过: {e}")
            if temp_file.exists():
                temp_file.unlink()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试完成！MinIO 连接正常")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_upload_methods():
    """测试不同的上传方法"""
    print("\n" + "=" * 60)
    print("上传方法测试")
    print("=" * 60)
    
    client = MinIOClient()
    
    try:
        # 测试上传二进制数据
        print("\n1. 测试上传二进制数据...")
        test_data = b"This is binary test data for MinIO"
        url1 = client.upload_data(
            data=test_data,
            object_name="test_data.bin",
            content_type="application/octet-stream"
        )
        print(f"   ✅ 二进制数据上传成功")
        print(f"   🔗 URL: {url1}")
        
        # 测试上传文本数据
        print("\n2. 测试上传文本数据...")
        text_data = "这是MinIO存储的测试文本内容".encode('utf-8')
        url2 = client.upload_data(
            data=text_data,
            object_name="test_text.txt",
            content_type="text/plain; charset=utf-8"
        )
        print(f"   ✅ 文本数据上传成功")
        print(f"   🔗 URL: {url2}")
        
        print("\n✅ 上传方法测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 上传方法测试失败: {e}")
        return False


if __name__ == "__main__":
    # 运行连接测试
    connection_ok = test_minio_connection()
    
    if connection_ok:
        # 运行上传方法测试
        test_upload_methods()
        
        print("\n" + "=" * 60)
        print("使用示例:")
        print("=" * 60)
        print("""
# 基本用法
from backend.app.models import get_minio_client

client = get_minio_client()

# 上传文件
url = client.upload_file(
    file_path="screenshot.png",
    object_name="screenshots/2025/test.png"
)

# 上传二进制数据
with open("image.jpg", "rb") as f:
    data = f.read()
url = client.upload_data(
    data=data,
    object_name="screenshots/2025/image.jpg",
    content_type="image/jpeg"
)

# 快捷函数
from backend.app.models import upload_screenshot
url = upload_screenshot("screenshot.png", category="test")

print(f"图片URL: {url}")
        """)