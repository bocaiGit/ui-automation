from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.database import engine, Base
from backend.app.routers import smart_test, auth

# 创建数据表
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart UI Automation Platform")

# 跨域资源共享 (CORS) 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS", "PUT", "DELETE"],
    allow_headers=["*"],
    expose_headers=["*"]
)

app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(smart_test.router, prefix="/api", tags=["Smart Test"])

# 调试：启动时打印所有注册的路由
@app.on_event("startup")
async def startup_event():
    print("\n" + "=" * 50)
    print("已注册的路由列表:")
    print("=" * 50)
    for route in app.routes:
        if hasattr(route, 'methods') and hasattr(route, 'path'):
            print(f"  {route.methods} -> {route.path}")
    print("=" * 50 + "\n")

@app.get("/")
def read_root():
    return {"message": "Welcome to Smart UI Automation Platform API"}
