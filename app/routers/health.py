"""Health check endpoints."""

from fastapi import APIRouter
from datetime import datetime
from app.storage.vectors import get_vector_store
from app.storage.models import get_kv_store

router = APIRouter()

@router.get("/")
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "Mercury Markets API"
    }

@router.get("/detailed")
async def detailed_health_check():
    """Detailed health check with system status."""
    try:
        # Check vector store
        vector_store = get_vector_store()
        vector_stats = vector_store.get_stats()
        
        # Check KV store
        kv_store = get_kv_store()
        kv_keys_count = len(list(kv_store.keys()))
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "service": "Mercury Markets API",
            "components": {
                "vector_store": {
                    "status": "healthy",
                    "documents": vector_stats.get("total_documents", 0),
                    "dimension": vector_stats.get("dimension", 0)
                },
                "kv_store": {
                    "status": "healthy",
                    "keys": kv_keys_count
                }
            }
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "service": "Mercury Markets API",
            "error": str(e)
        }
