from sqlalchemy.orm import Session
from backend.app.models.models import User
from backend.app.core.security import verify_password

def authenticate_user(db: Session, username: str, password: str):
    """
    验证用户身份
    :return: User object if valid, False otherwise
    """
    user = db.query(User).filter(User.username == username).first()
    if not user:
        return False
    if not verify_password(password, user.password_hash):
        return False
    return user
