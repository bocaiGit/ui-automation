#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能测试路由集成测试
测试MinIO上传功能与数据库存储的集成

注意：这是一个演示脚本，实际使用时需要：
1. MinIO服务运行正常
2. MySQL数据库连接正常
3. 适当的测试图片文件
"""

import sys
import os
import json
from pathlib import Path
import tempfile
import base64

# 添加项目根目录到路径
sys.path.insert(0, r"e:\Python\ui-automation")

from backend.app.core.web import WebRequest
from backend.app.core.database import SessionLocal
from backend.app.models.models import WebRequestRecord
from backend.app.routers.smart_test import upload_image_to_minio


def test_webrequest_model():
    """测试WebRequest模型"""
    print("=" * 60)
    print("1. 测试WebRequest模型")
    print("=" * 60)
    
    # 创建示例WebRequest
    request = WebRequest(
        title="登录页面测试",
        test_description="测试用户登录流程",
        additional_context="测试环境：Chrome浏览器",
        web_url="https://example.com/login",
        # 这里不设置图片数据，将在不同测试用例中设置
    )
    
    print(f"✅ WebRequest创建成功")
    print(f"   标题: {request.title}")
    print(f"   描述: {request.test_description}")
    print(f"   URL: {request.web_url}")
    
    return request


def test_database_connection():
    """测试数据库连接"""
    print("\n" + "=" * 60)
    print("2. 测试数据库连接")
    print("=" * 60)
    
    db = SessionLocal()
    try:
        # 测试查询
        count = db.query(WebRequestRecord).count()
        print(f"✅ 数据库连接正常，现有记录数: {count}")
        
        # 创建测试记录
        test_record = WebRequestRecord(
            title="测试记录",
            test_description="数据库连接测试",
            status="pending"
        )
        
        db.add(test_record)
        db.commit()
        db.refresh(test_record)
        
        print(f"✅ 测试记录创建成功，ID: {test_record.id}")
        
        # 清理测试记录
        db.delete(test_record)
        db.commit()
        print(f"✅ 测试记录已清理")
        
        return True
        
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return False
    finally:
        db.close()


def test_minio_upload_logic():
    """测试MinIO上传逻辑（不实际连接）"""
    print("\n" + "=" * 60)
    print("3. 测试MinIO上传逻辑")
    print("=" * 60)
    
    # 测试不同的图片数据场景
    scenarios = [
        {
            "name": "Base64图片数据",
            "image_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
            "expected": "应该生成MinIO URL"
        },
        {
            "name": "远程URL图片",
            "image_url": "https://example.com/test.jpg",
            "expected": "应该下载并上传到MinIO"
        },
        {
            "name": "本地文件路径",
            "image_path": __file__,  # 使用当前文件作为测试（不是真实图片）
            "expected": "应该上传到MinIO"
        },
        {
            "name": "无图片数据",
            "expected": "应该返回None"
        }
    ]
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"\n  场景{i}: {scenario['name']}")
        print(f"    预期: {scenario['expected']}")
        
        # 创建WebRequest
        request_data = {
            "title": f"测试场景{i}",
            "test_description": scenario['name']
        }
        
        # 添加图片数据
        if 'image_data' in scenario:
            request_data['image_data'] = scenario['image_data']
        if 'image_url' in scenario:
            request_data['image_url'] = scenario['image_url']
        if 'image_path' in scenario:
            request_data['image_path'] = scenario['image_path']
        
        try:
            request = WebRequest(**request_data)
            
            # 注意：这里会实际尝试连接MinIO，如果MinIO不可用会失败
            # 在实际测试中应该使用mock或确保MinIO可用
            print(f"    ⚠️  需要实际MinIO连接，跳过实际上传测试")
            print(f"    ✅ WebRequest创建成功")
            
        except Exception as e:
            print(f"    ❌ 创建WebRequest失败: {e}")


def test_full_integration_workflow():
    """测试完整集成工作流（概念演示）"""
    print("\n" + "=" * 60)
    print("4. 完整集成工作流演示")
    print("=" * 60)
    
    print("""
完整工作流步骤：
1. 前端发送WebRequest（包含图片数据）
2. smart_test.py路由接收请求
3. upload_image_to_minio函数处理图片上传到MinIO
4. 获取MinIO URL
5. 创建WebRequestRecord数据库记录，保存MinIO URL
6. 启动SmartTestWorkflow工作流
7. 返回SSE流式响应

代码示例：

```python
# 前端请求示例
request_data = {
    "title": "登录页面自动化测试",
    "test_description": "测试用户登录完整流程",
    "image_data": "data:image/png;base64,...",  # base64图片数据
    "generate_formats": ["yaml", "json"]
}

# 发送POST请求到 /api/smart-test
# 响应为Server-Sent Events流

# 数据库记录将包含：
# - image_url: MinIO访问URL（例如：http://160.202.254.14:20890/screenshots/...）
# - status: pending → processing → completed/failed
```
""")
    
    print("✅ 集成工作流逻辑演示完成")


def create_sample_test_image():
    """创建示例测试图片（实际测试用）"""
    print("\n" + "=" * 60)
    print("5. 创建示例测试图片")
    print("=" * 60)
    
    try:
        # 创建一个简单的PNG图片（1x1像素，红色）
        # 这是一个最小的有效PNG文件
        minimal_png = (
            b'\x89PNG\r\n\x1a\n'  # PNG签名
            b'\x00\x00\x00\rIHDR'  # IHDR块头
            b'\x00\x00\x00\x01'    # 宽度：1
            b'\x00\x00\x00\x01'    # 高度：1
            b'\x08\x02\x00\x00\x00' # 位深度/颜色类型等
            b'\x90wS\xde'          # CRC
            b'\x00\x00\x00\x0cIDAT' # IDAT块头
            b'\x08\xd7c\xf8\x0f\x00\x01\x01\x01\x00' # 压缩数据
            b'\x18\xdd\x87\x68'    # CRC
            b'\x00\x00\x00\x00IEND' # IEND块头
            b'\xaeB`\x82'          # CRC
        )
        
        # 保存为临时文件
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            f.write(minimal_png)
            temp_file_path = f.name
        
        print(f"✅ 创建示例PNG图片: {temp_file_path}")
        print(f"   文件大小: {len(minimal_png)} 字节")
        
        # 转换为base64
        base64_data = base64.b64encode(minimal_png).decode('utf-8')
        data_uri = f"data:image/png;base64,{base64_data}"
        
        print(f"✅ 生成base64 Data URI")
        print(f"   长度: {len(data_uri)} 字符")
        
        return {
            "file_path": temp_file_path,
            "base64_data": data_uri,
            "raw_bytes": minimal_png
        }
        
    except Exception as e:
        print(f"❌ 创建测试图片失败: {e}")
        return None


def cleanup_test_files(test_data):
    """清理测试文件"""
    if test_data and 'file_path' in test_data:
        try:
            os.unlink(test_data['file_path'])
            print(f"✅ 清理测试文件: {test_data['file_path']}")
        except:
            pass


if __name__ == "__main__":
    print("智能测试路由集成测试")
    print("=" * 60)
    
    # 运行测试
    test_webrequest_model()
    
    db_ok = test_database_connection()
    
    if db_ok:
        test_minio_upload_logic()
        test_full_integration_workflow()
        
        # 创建测试图片（可选）
        test_data = create_sample_test_image()
        
        if test_data:
            print("\n" + "=" * 60)
            print("6. 实际测试建议")
            print("=" * 60)
            print("""
要实际测试MinIO上传功能，请执行以下步骤：

1. 确保MinIO服务运行:
   地址: http://160.202.254.14:20890
   账号: minio
   密码: 121474129Nm@

2. 启动FastAPI服务器:
   ```bash
   cd e:\\Python\\ui-automation
   python -m backend.app.main
   ```

3. 发送测试请求:
   ```bash
   curl -X POST "http://localhost:8000/api/smart-test" \\
     -H "Content-Type: application/json" \\
     -d '{
       "title": "测试MinIO上传",
       "test_description": "测试图片上传到MinIO功能",
       "image_data": "''' + test_data['base64_data'][:100] + '''...",
       "generate_formats": ["yaml"]
     }'
   ```

4. 检查数据库记录:
   ```sql
   SELECT id, title, image_url, status FROM web_request_records 
   ORDER BY created_at DESC LIMIT 1;
   ```

5. 访问MinIO中的图片:
   从数据库获取image_url字段，在浏览器中打开验证
            """)
        
        # 清理
        cleanup_test_files(test_data)
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)