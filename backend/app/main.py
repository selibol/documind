
from fastapi import FastAPI

app = FastAPI(
    title="DocuMind API",
    description="AI-powered PDF Knowledge Assistant",
    version="0.1.0"
)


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
