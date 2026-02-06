from datetime import datetime, timedelta
from typing import Optional
from jose import jwt
from passlib.context import CryptContext

# 密钥配置 (实际生产环境应从环境变量获取)
SECRET_KEY = "your-secret-key-should-be-complex"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    """验证密码是否匹配"""
    # 由于我们在 init_db.py 中是直接存储明文 "123456" (为了演示方便)
    # 所以这里需要做一个兼容：如果 hash 看起来不像 bcrypt hash，则直接比对明文
    # 生产环境请务必使用 hash 存储
    if not hashed_password.startswith("$2b$") and not hashed_password.startswith("$2a$"):
         return plain_password == hashed_password
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    """生成密码哈希"""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """创建 JWT Access Token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
