# -*- coding: utf-8 -*-
"""
数据库配置模块
包含数据库连接和会话管理
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# 数据库凭证
USER = "root"
PASSWORD = "121474129Nm"
HOST = "gz-cynosdbmysql-grp-c35hbaev.sql.tencentcdb.com"
PORT = 20190
DB_NAME = "ui_automation"

DATABASE_URL = f"mysql+pymysql://{USER}:{PASSWORD}@{HOST}:{PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL, pool_recycle=3600)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
