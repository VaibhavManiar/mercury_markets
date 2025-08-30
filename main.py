#!/usr/bin/env python3
"""
Mercury Markets - FastAPI Stock Market Analysis Platform

This application provides real-time stock market analysis using:
1. Live data collection from Zerodha
2. Near real-time news and market data scraping
3. RAG-based market intelligence
4. Technical and fundamental analysis
5. Stock recommendations with buy/sell/hold signals
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import application modules
from app.config import get_settings
from app.routers import health, analyse, ingest
from app.collectors.live_zerodha import live_loop
from app.collectors.nrt_scraper import nrt_loop
from app.storage.vectors import get_vector_store, save_vector_store

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('mercury_markets.log')
    ]
)

log = logging.getLogger("main")

# Global task storage
background_tasks = []

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle."""
    log.info("Starting Mercury Markets API...")
    
    try:
        # Initialize vector store
        log.info("Initializing vector store...")
        vector_store = get_vector_store()
        log.info(f"Vector store initialized with {vector_store.get_stats()['total_documents']} documents")
        
        # Create stop event for background tasks
        stop_event = asyncio.Event()
        
        # Start background data collection tasks
        log.info("Starting background data collectors...")
        
        # Live data collector
        live_task = asyncio.create_task(live_loop(stop_event))
        background_tasks.append(live_task)
        log.info("Live data collector started")
        
        # Near real-time data collector
        nrt_task = asyncio.create_task(nrt_loop(stop_event))
        background_tasks.append(nrt_task)
        log.info("Near real-time data collector started")
        
        # Auto-save task (save vector store every 10 minutes)
        async def auto_save_task():
            while not stop_event.is_set():
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=600)  # 10 minutes
                    break
                except asyncio.TimeoutError:
                    save_vector_store()
                    log.info("Vector store auto-saved")
        
        save_task = asyncio.create_task(auto_save_task())
        background_tasks.append(save_task)
        
        log.info("All background tasks started successfully")
        
        yield
        
    finally:
        # Graceful shutdown
        log.info("Shutting down Mercury Markets API...")
        
        # Signal background tasks to stop
        stop_event.set()
        
        # Cancel all background tasks
        for task in background_tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if background_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*background_tasks, return_exceptions=True),
                    timeout=30.0
                )
            except asyncio.TimeoutError:
                log.warning("Some background tasks did not complete within timeout")
        
        # Save vector store before exit
        try:
            save_vector_store()
            log.info("Vector store saved on shutdown")
        except Exception as e:
            log.error(f"Failed to save vector store on shutdown: {e}")
        
        log.info("Shutdown complete")

# Create FastAPI application
app = FastAPI(
    title="Mercury Markets API",
    description="Real-time stock market analysis platform with AI-powered insights",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix="/health", tags=["Health"])
app.include_router(analyse.router, prefix="/analyse", tags=["Analysis"])
app.include_router(ingest.router, prefix="/ingest", tags=["Data Ingestion"])

@app.get("/")
async def root():
    """Root endpoint with API information."""
    settings = get_settings()
    
    return {
        "service": "Mercury Markets API",
        "version": "1.0.0",
        "description": "Real-time stock market analysis platform",
        "environment": settings.env,
        "watchlist_size": len(settings.watchlist),
        "sectors_monitored": len(settings.sectors),
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "health": "/health",
            "analysis": "/analyse",
            "data_ingestion": "/ingest",
            "documentation": "/docs",
            "openapi": "/openapi.json"
        }
    }

@app.get("/status")
async def status():
    """Get current system status."""
    try:
        settings = get_settings()
        vector_store = get_vector_store()
        vector_stats = vector_store.get_stats()
        
        return {
            "status": "operational",
            "timestamp": datetime.now().isoformat(),
            "system": {
                "environment": settings.env,
                "watchlist": settings.watchlist,
                "sectors": settings.sectors,
                "vector_store": {
                    "documents": vector_stats.get("total_documents", 0),
                    "dimension": vector_stats.get("dimension", 0)
                }
            },
            "collectors": {
                "live_data": "running",
                "nrt_data": "running"
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "timestamp": datetime.now().isoformat(),
                "error": str(e)
            }
        )

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    log.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An unexpected error occurred",
            "timestamp": datetime.now().isoformat()
        }
    )

if __name__ == "__main__":
    import uvicorn
    
    # Get settings
    settings = get_settings()
    
    # Configure uvicorn
    config = {
        "app": "main:app",
        "host": "0.0.0.0",
        "port": 8000,
        "reload": settings.env == "dev",
        "access_log": True,
        "log_level": "info"
    }
    
    log.info(f"Starting Mercury Markets API on http://{config['host']}:{config['port']}")
    log.info(f"Environment: {settings.env}")
    log.info(f"Watchlist: {settings.watchlist}")
    log.info(f"Documentation available at: http://{config['host']}:{config['port']}/docs")
    
    uvicorn.run(**config)
