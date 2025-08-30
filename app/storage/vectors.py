import os
import numpy as np
import json
import logging
from sentence_transformers import SentenceTransformer
from typing import List, Tuple, Optional, Dict, Any
from functools import lru_cache
from datetime import datetime

log = logging.getLogger("vectors")

class InMemoryFAISS:
    """In-memory FAISS vector store with metadata support."""
    
    def __init__(self, path: str, dimension: int = 384):
        """Initialize FAISS index."""
        try:
            import faiss
        except ImportError:
            raise ImportError("Please install faiss-cpu: pip install faiss-cpu")
            
        self.path = path
        self.dimension = dimension
        self.index = faiss.IndexFlatIP(dimension)  # Inner product for normalized vectors
        self.metadata: List[Dict[str, Any]] = []
        self.doc_ids: List[str] = []
        self._load_if_exists()
    
    def _load_if_exists(self):
        """Load existing index and metadata if available."""
        if os.path.exists(self.path):
            try:
                import faiss
                self.index = faiss.read_index(self.path)
                
                # Load metadata
                metadata_path = self.path.replace('.index', '_metadata.json')
                if os.path.exists(metadata_path):
                    with open(metadata_path, 'r') as f:
                        data = json.load(f)
                        self.metadata = data.get('metadata', [])
                        self.doc_ids = data.get('doc_ids', [])
                
                log.info(f"Loaded vector index with {len(self.doc_ids)} documents")
            except Exception as e:
                log.warning(f"Failed to load existing index: {e}")
                # Reset to empty index
                import faiss
                self.index = faiss.IndexFlatIP(self.dimension)
                self.metadata = []
                self.doc_ids = []
    
    def save(self):
        """Save index and metadata to disk."""
        try:
            import faiss
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            
            # Save FAISS index
            faiss.write_index(self.index, self.path)
            
            # Save metadata
            metadata_path = self.path.replace('.index', '_metadata.json')
            with open(metadata_path, 'w') as f:
                json.dump({
                    'metadata': self.metadata,
                    'doc_ids': self.doc_ids,
                    'dimension': self.dimension,
                    'size': len(self.doc_ids)
                }, f, indent=2, default=str)
            
            log.info(f"Saved vector index with {len(self.doc_ids)} documents")
        except Exception as e:
            log.error(f"Failed to save index: {e}")
    
    def add(self, doc_ids: List[str], vectors: np.ndarray, metadata: Optional[List[Dict[str, Any]]] = None):
        """Add vectors to the index."""
        if vectors.shape[0] != len(doc_ids):
            raise ValueError("Number of vectors must match number of doc_ids")
        
        if vectors.shape[1] != self.dimension:
            raise ValueError(f"Vector dimension {vectors.shape[1]} doesn't match index dimension {self.dimension}")
        
        # Normalize vectors for cosine similarity
        vectors = vectors / (np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-8)
        
        # Add to FAISS index
        self.index.add(vectors.astype('float32'))
        
        # Add metadata
        self.doc_ids.extend(doc_ids)
        if metadata:
            self.metadata.extend(metadata)
        else:
            self.metadata.extend([{} for _ in doc_ids])
        
        # Auto-save periodically
        if len(self.doc_ids) % 100 == 0:
            self.save()
    
    def search(self, query_vector: np.ndarray, k: int = 8) -> List[Tuple[str, float, Dict[str, Any]]]:
        """Search for similar vectors."""
        if query_vector.shape[0] != self.dimension:
            query_vector = query_vector.reshape(1, -1)
        
        if query_vector.shape[1] != self.dimension:
            raise ValueError(f"Query vector dimension {query_vector.shape[1]} doesn't match index dimension {self.dimension}")
        
        # Normalize query vector
        query_vector = query_vector / (np.linalg.norm(query_vector) + 1e-8)
        
        try:
            scores, indices = self.index.search(query_vector.astype('float32'), min(k, len(self.doc_ids)))
            
            results = []
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx != -1 and idx < len(self.doc_ids):  # Valid index
                    results.append((
                        self.doc_ids[idx],
                        float(score),
                        self.metadata[idx] if idx < len(self.metadata) else {}
                    ))
            
            return results
        except Exception as e:
            log.error(f"Search failed: {e}")
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """Get index statistics."""
        return {
            "total_documents": len(self.doc_ids),
            "dimension": self.dimension,
            "index_size": self.index.ntotal if hasattr(self.index, 'ntotal') else 0
        }

@lru_cache()
def get_embedder():
    """Get cached sentence transformer model."""
    try:
        model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        log.info("Loaded sentence transformer model")
        return model
    except Exception as e:
        log.error(f"Failed to load embedding model: {e}")
        raise

# Global vector store instance
_vector_store: Optional[InMemoryFAISS] = None

def get_vector_store() -> InMemoryFAISS:
    """Get or create the global vector store instance."""
    global _vector_store
    if _vector_store is None:
        from app.config import get_settings
        settings = get_settings()
        _vector_store = InMemoryFAISS(settings.vector_path)
        log.info("Initialized vector store")
    return _vector_store

def embed_texts(texts: List[str]) -> np.ndarray:
    """Embed list of texts using sentence transformer."""
    if not texts:
        return np.array([]).reshape(0, 384)
    
    model = get_embedder()
    try:
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return embeddings
    except Exception as e:
        log.error(f"Failed to embed texts: {e}")
        raise

def add_documents(doc_ids: List[str], texts: List[str], metadata: Optional[List[Dict[str, Any]]] = None):
    """Add documents to vector store."""
    if len(doc_ids) != len(texts):
        raise ValueError("doc_ids and texts must have the same length")
    
    embeddings = embed_texts(texts)
    store = get_vector_store()
    
    # Add timestamp to metadata
    timestamp = datetime.utcnow().isoformat()
    if metadata:
        for meta in metadata:
            meta['indexed_at'] = timestamp
    else:
        metadata = [{'indexed_at': timestamp} for _ in doc_ids]
    
    store.add(doc_ids, embeddings, metadata)
    log.info(f"Added {len(doc_ids)} documents to vector store")

def search_documents(query: str, k: int = 8, filters: Optional[Dict[str, Any]] = None) -> List[Tuple[str, float, Dict[str, Any]]]:
    """Search documents in vector store."""
    query_embedding = embed_texts([query])
    store = get_vector_store()
    results = store.search(query_embedding, k)
    
    # Apply filters if provided
    if filters:
        filtered_results = []
        for doc_id, score, metadata in results:
            include = True
            for key, value in filters.items():
                if key in metadata and metadata[key] != value:
                    include = False
                    break
            if include:
                filtered_results.append((doc_id, score, metadata))
        return filtered_results
    
    return results

def save_vector_store():
    """Save vector store to disk."""
    store = get_vector_store()
    store.save()
    log.info("Vector store saved to disk")
