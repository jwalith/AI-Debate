"""
AIDebate - Main FastAPI application.
Battle-tested AI debates with comprehensive monitoring.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os
from pathlib import Path

from config import get_settings
from database.db import get_db, close_db
from utils.concentrate_feedback_log import log_config_used
from services.debuglens import get_debuglens, stop_debuglens
from services.concentrate_client import close_client
from routes import debate, stream, debug


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown tasks.
    """
    # Startup
    settings = get_settings()
    print(f"🚀 Starting AIDebate...")
    print(f"📊 DebugLens monitoring enabled")

    # Initialize database
    db = await get_db()
    print(f"✅ Database connected: {settings.database_path}")

    # Initialize DebugLens
    debuglens = await get_debuglens()
    print(f"✅ DebugLens initialized")

    print(f"🎭 Models configured:")
    print(f"   PRO: {settings.pro_model}")
    print(f"   CON: {settings.con_model}")
    print(f"   JUDGE: {settings.judge_model}")
    print(f"   MODERATOR: {settings.moderator_model}")
    print(f"\n🌐 Open http://localhost:{settings.port} in your browser (do not use 0.0.0.0)\n")

    try:
        log_config_used()
    except Exception:
        pass

    yield

    # Shutdown
    print("🛑 Shutting down AIDebate...")
    await stop_debuglens()
    await close_client()
    await close_db()
    print("✅ Shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="AIDebate + DebugLens",
    description="Watch AI models debate controversial topics while monitoring Concentrate API performance",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware (allow frontend access)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(debate.router)
app.include_router(stream.router)
app.include_router(debug.router)

# Serve static files (frontend)
frontend_path = Path(__file__).parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/static", StaticFiles(directory=frontend_path / "static"), name="static")

    @app.get("/")
    async def serve_index():
        """Serve main debate interface."""
        return FileResponse(frontend_path / "index.html")

    @app.get("/debug")
    async def serve_debug():
        """Serve DebugLens dashboard."""
        return FileResponse(frontend_path / "debug.html")

    @app.get("/test-stream")
    async def serve_test_stream():
        """Serve stream test UI: one streaming call, see raw events vs parsed content."""
        return FileResponse(frontend_path / "test-stream.html")

    @app.get("/raw-test")
    async def serve_raw_test():
        """Minimal send/receive: one non-streaming POST, show request + full response."""
        return FileResponse(frontend_path / "raw-test.html")


@app.get("/health")
async def health_check():
    """
    Health check endpoint.

    Returns:
        Status information
    """
    settings = get_settings()

    return {
        "status": "healthy",
        "service": "AIDebate + DebugLens",
        "version": "1.0.0",
        "models": {
            "pro": settings.pro_model,
            "con": settings.con_model,
            "judge": settings.judge_model,
            "moderator": settings.moderator_model,
        }
    }


@app.get("/api/info")
async def get_info():
    """
    Get application information.

    Returns:
        App metadata
    """
    return {
        "name": "AIDebate + DebugLens",
        "description": "Gamified AI debate platform with comprehensive API monitoring",
        "features": [
            "Multi-round debates (Opening, Rebuttal, Closing)",
            "Real-time fact-checking with tool calling",
            "AI judge evaluation",
            "Comprehensive DebugLens monitoring",
            "Streaming performance analytics",
            "Cost tracking and optimization",
            "Anomaly detection",
        ],
        "endpoints": {
            "debate": "/api/debate",
            "stream": "/api/debate/{id}/stream",
            "debug": "/api/debug/metrics",
            "topics": "/api/topics",
        }
    }


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=settings.debug,
    )
