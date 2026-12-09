
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.routes.documents import router as documents_router

app = FastAPI(
    title="DocuMind API",
    description="AI-powered PDF Knowledge Assistant",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173"],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)

app.include_router(documents_router)


@app.get("/")
async def root():
    return {
        "message": "Welcome to DocuMind!",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy"
    }
