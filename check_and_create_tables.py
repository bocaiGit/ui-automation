#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查和创建缺失的数据库表
特别是 web_request_records 表
"""

import sys
import logging
from sqlalchemy import inspect, text

# 添加项目根目录到路径
sys.path.insert(0, r"e:\Python\ui-automation")

from backend.app.core.database import engine, Base, SessionLocal
from backend.app.models.models import WebRequestRecord

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def check_database_connection():
    """测试数据库连接"""
    print("=" * 60)
    print("1. 测试数据库连接")
    print("=" * 60)
    
    try:
        # 使用 engine.connect() 测试连接
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            print(f"✅ 数据库连接成功: {result.fetchone()}")
        
        # 获取数据库信息
        with engine.connect() as conn:
            result = conn.execute(text("SELECT VERSION()"))
            db_version = result.fetchone()[0]
            print(f"✅ 数据库版本: {db_version}")
            
        return True
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return False


def list_existing_tables():
    """列出数据库中现有的所有表"""
    print("\n" + "=" * 60)
    print("2. 列出现有数据库表")
    print("=" * 60)
    
    try:
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        if tables:
            print(f"✅ 数据库中有 {len(tables)} 个表:")
            for i, table in enumerate(tables, 1):
                print(f"   {i}. {table}")
        else:
            print("⚠️  数据库中没有任何表")
        
        return tables
    except Exception as e:
        print(f"❌ 列出表失败: {e}")
        return []


def check_web_request_records_table():
    """检查 web_request_records 表是否存在"""
    print("\n" + "=" * 60)
    print("3. 检查 web_request_records 表")
    print("=" * 60)
    
    try:
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        if 'web_request_records' in tables:
            print("✅ web_request_records 表已存在")
            
            # 检查表结构
            columns = inspector.get_columns('web_request_records')
            print(f"   表结构: {len(columns)} 个字段")
            for col in columns:
                print(f"     - {col['name']}: {col['type']}")
            
            return True
        else:
            print("❌ web_request_records 表不存在")
            return False
            
    except Exception as e:
        print(f"❌ 检查表失败: {e}")
        return False


def create_missing_tables():
    """创建缺失的表（使用 SQLAlchemy 的 create_all）"""
    print("\n" + "=" * 60)
    print("4. 创建缺失的表")
    print("=" * 60)
    
    try:
        # 记录创建前的表
        inspector = inspect(engine)
        tables_before = set(inspector.get_table_names())
        
        print(f"创建前的表: {', '.join(tables_before) or '无'}")
        
        # 创建所有定义的表
        print("正在创建表...")
        Base.metadata.create_all(bind=engine)
        
        # 记录创建后的表
        tables_after = set(inspector.get_table_names())
        new_tables = tables_after - tables_before
        
        if new_tables:
            print(f"✅ 成功创建 {len(new_tables)} 个新表:")
            for table in new_tables:
                print(f"   - {table}")
        else:
            print("✅ 所有表已存在，无需创建")
        
        # 检查 web_request_records 是否已创建
        if 'web_request_records' in tables_after:
            print(f"✅ web_request_records 表已成功创建")
            
            # 显示表结构
            columns = inspector.get_columns('web_request_records')
            print(f"   表字段 ({len(columns)} 个):")
            for col in columns:
                nullable = "NULL" if col.get('nullable', True) else "NOT NULL"
                default = f" DEFAULT {col.get('default')}" if col.get('default') else ""
                print(f"     - {col['name']}: {col['type']} {nullable}{default}")
        
        return True
        
    except Exception as e:
        print(f"❌ 创建表失败: {e}")
        return False


def create_table_with_sql():
    """使用原始 SQL 创建 web_request_records 表（备用方案）"""
    print("\n" + "=" * 60)
    print("5. 使用 SQL 创建表（备用方案）")
    print("=" * 60)
    
    create_table_sql = """
CREATE TABLE IF NOT EXISTS web_request_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255),
    test_description TEXT NOT NULL,
    additional_context TEXT,
    web_url TEXT,
    target_url TEXT,
    image_data TEXT,
    image_url TEXT,
    image_path TEXT,
    generate_formats JSON DEFAULT ('["yaml"]'),
    status VARCHAR(50) DEFAULT 'pending',
    case_id INT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    CONSTRAINT fk_case_id FOREIGN KEY (case_id) REFERENCES test_cases(id)
)
    """
    
    try:
        with engine.connect() as conn:
            # 检查表是否存在
            result = conn.execute(text("SHOW TABLES LIKE 'web_request_records'"))
            if result.fetchone():
                print("✅ web_request_records 表已存在（SQL检查）")
                return True
            
            # 创建表
            print("正在执行 SQL 创建表...")
            conn.execute(text(create_table_sql))
            conn.commit()
            
            print("✅ web_request_records 表创建成功（使用SQL）")
            return True
            
    except Exception as e:
        print(f"❌ SQL创建表失败: {e}")
        return False


def test_table_operations():
    """测试表的读写操作"""
    print("\n" + "=" * 60)
    print("6. 测试表操作")
    print("=" * 60)
    
    db = SessionLocal()
    try:
        # 测试写入
        print("测试写入记录...")
        test_record = WebRequestRecord(
            title="数据库连接测试",
            test_description="测试 web_request_records 表的读写功能",
            status="pending"
        )
        
        db.add(test_record)
        db.commit()
        db.refresh(test_record)
        
        print(f"✅ 写入成功，记录ID: {test_record.id}")
        
        # 测试读取
        print("测试读取记录...")
        retrieved = db.query(WebRequestRecord).filter(WebRequestRecord.id == test_record.id).first()
        if retrieved:
            print(f"✅ 读取成功，标题: {retrieved.title}, 状态: {retrieved.status}")
        else:
            print("❌ 读取失败，记录未找到")
        
        # 测试更新
        print("测试更新记录...")
        test_record.status = "completed"
        db.commit()
        
        updated = db.query(WebRequestRecord).filter(WebRequestRecord.id == test_record.id).first()
        if updated and updated.status == "completed":
            print(f"✅ 更新成功，新状态: {updated.status}")
        else:
            print("❌ 更新失败")
        
        # 清理测试记录
        print("清理测试记录...")
        db.delete(test_record)
        db.commit()
        print(f"✅ 清理成功")
        
        return True
        
    except Exception as e:
        print(f"❌ 表操作测试失败: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def main():
    """主函数"""
    print("数据库表检查和创建工具")
    print("=" * 60)
    
    # 1. 测试数据库连接
    if not check_database_connection():
        print("❌ 数据库连接失败，请检查数据库配置")
        return
    
    # 2. 列出现有表
    existing_tables = list_existing_tables()
    
    # 3. 检查 web_request_records 表
    table_exists = check_web_request_records_table()
    
    if not table_exists:
        print("\n" + "=" * 60)
        print("web_request_records 表不存在，正在创建...")
        print("=" * 60)
        
        # 方法1：使用 SQLAlchemy create_all
        print("\n尝试方法1：使用 SQLAlchemy create_all...")
        if not create_missing_tables():
            print("\n方法1失败，尝试方法2：使用原始SQL...")
            if not create_table_with_sql():
                print("❌ 所有创建方法都失败")
                return
        
        # 再次检查
        table_exists = check_web_request_records_table()
    
    if table_exists:
        # 测试表操作
        print("\n" + "=" * 60)
        print("表存在，测试读写操作...")
        print("=" * 60)
        
        if test_table_operations():
            print("\n✅ 所有测试通过！web_request_records 表已准备就绪")
        else:
            print("\n⚠️  表操作测试失败，但表已存在")
    else:
        print("\n❌ web_request_records 表创建失败")
    
    print("\n" + "=" * 60)
    print("后续步骤建议:")
    print("=" * 60)
    print("""
1. 重启 FastAPI 服务器:
   ```bash
   cd e:\\Python\\ui-automation
   python -m backend.app.main
   ```

2. 或者，如果您已经运行了服务器，可以尝试：
   - 停止服务器 (Ctrl+C)
   - 重新启动服务器

3. 验证 API 功能:
   ```bash
   curl -X POST "http://localhost:8000/api/smart-test" \\
     -H "Content-Type: application/json" \\
     -d '{
       "title": "测试表功能",
       "test_description": "测试 web_request_records 表",
       "generate_formats": ["yaml"]
     }'
   ```

4. 检查数据库记录:
   ```sql
   SELECT * FROM web_request_records ORDER BY created_at DESC LIMIT 5;
   ```
    """)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"❌ 脚本执行失败: {e}")
        import traceback
        traceback.print_exc()