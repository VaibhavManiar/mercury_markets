"""Data ingestion endpoints."""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from datetime import datetime

from app.storage.vectors import add_documents, save_vector_store
from app.storage.models import get_kv_store, TickRecord, NewsRecord
from app.schemas import TickData, NewsItem

router = APIRouter()

@router.post("/text")
async def ingest_text(doc_id: str, text: str, metadata: Optional[Dict[str, Any]] = None):
    """Ingest arbitrary text into the vector store."""
    try:
        if not text.strip():
            raise HTTPException(status_code=400, detail="Text content cannot be empty")
        
        # Add metadata
        if metadata is None:
            metadata = {}
        
        metadata.update({
            'type': 'manual_text',
            'ingested_at': datetime.now().isoformat()
        })
        
        # Add to vector store
        add_documents([doc_id], [text], [metadata])
        
        return {
            "status": "success",
            "doc_id": doc_id,
            "text_length": len(text),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest text: {str(e)}")

@router.post("/tick")
async def ingest_tick_data(tick_data: TickData):
    """Ingest live tick data."""
    try:
        kv_store = get_kv_store()
        
        # Store in KV store
        kv_store.set(f"latest_price:{tick_data.symbol}", {
            'price': tick_data.last_price,
            'timestamp': tick_data.timestamp.isoformat(),
            'change_percent': tick_data.change_percent,
            'volume': tick_data.volume
        })
        
        # Create text for vector store
        text = (f"MANUAL TICK {tick_data.symbol} price {tick_data.last_price} "
               f"change {tick_data.change_percent or 0:.2f}% "
               f"volume {tick_data.volume or 0} at {tick_data.timestamp.strftime('%H:%M:%S')}")
        
        doc_id = f"manual_tick:{tick_data.symbol}:{tick_data.timestamp.isoformat()}"
        metadata = {
            'type': 'tick',
            'symbol': tick_data.symbol,
            'price': tick_data.last_price,
            'timestamp': tick_data.timestamp.isoformat(),
            'change_percent': tick_data.change_percent,
            'volume': tick_data.volume,
            'source': 'manual'
        }
        
        # Add to vector store
        add_documents([doc_id], [text], [metadata])
        
        return {
            "status": "success",
            "symbol": tick_data.symbol,
            "price": tick_data.last_price,
            "timestamp": tick_data.timestamp.isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest tick data: {str(e)}")

@router.post("/news")
async def ingest_news(news_item: NewsItem):
    """Ingest news article."""
    try:
        # Create text for vector store
        text = f"NEWS {news_item.source.upper()}: {news_item.title}"
        if news_item.content:
            text += f" - {news_item.content[:500]}"  # Limit content length
        
        doc_id = f"manual_news:{hash(news_item.url)}:{news_item.timestamp.isoformat()}"
        metadata = {
            'type': 'news',
            'source': news_item.source,
            'url': news_item.url,
            'timestamp': news_item.timestamp.isoformat(),
            'title': news_item.title,
            'ingestion_source': 'manual'
        }
        
        # Add to vector store
        add_documents([doc_id], [text], [metadata])
        
        return {
            "status": "success",
            "title": news_item.title,
            "source": news_item.source,
            "timestamp": news_item.timestamp.isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest news: {str(e)}")

@router.post("/batch/texts")
async def ingest_batch_texts(documents: List[Dict[str, Any]]):
    """Ingest multiple text documents in batch."""
    try:
        if not documents:
            raise HTTPException(status_code=400, detail="No documents provided")
        
        doc_ids = []
        texts = []
        metadata_list = []
        
        for doc in documents:
            if 'doc_id' not in doc or 'text' not in doc:
                continue
            
            doc_id = doc['doc_id']
            text = doc['text']
            metadata = doc.get('metadata', {})
            
            metadata.update({
                'type': 'batch_text',
                'ingested_at': datetime.now().isoformat()
            })
            
            doc_ids.append(doc_id)
            texts.append(text)
            metadata_list.append(metadata)
        
        if not doc_ids:
            raise HTTPException(status_code=400, detail="No valid documents found")
        
        # Add to vector store
        add_documents(doc_ids, texts, metadata_list)
        
        return {
            "status": "success",
            "documents_ingested": len(doc_ids),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest batch texts: {str(e)}")

@router.post("/save")
async def save_vector_index():
    """Manually save the vector index to disk."""
    try:
        save_vector_store()
        return {
            "status": "success",
            "message": "Vector store saved to disk",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save vector store: {str(e)}")

@router.get("/stats")
async def get_ingestion_stats():
    """Get statistics about ingested data."""
    try:
        vector_store = get_vector_store()
        vector_stats = vector_store.get_stats()
        
        kv_store = get_kv_store()
        kv_keys = list(kv_store.keys())
        
        # Count different types of keys
        price_keys = [k for k in kv_keys if k.startswith('latest_price:')]
        quote_keys = [k for k in kv_keys if k.startswith('nse_quote:')]
        
        return {
            "vector_store": {
                "total_documents": vector_stats.get("total_documents", 0),
                "dimension": vector_stats.get("dimension", 0),
                "index_size": vector_stats.get("index_size", 0)
            },
            "kv_store": {
                "total_keys": len(kv_keys),
                "price_data_keys": len(price_keys),
                "quote_data_keys": len(quote_keys)
            },
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")
