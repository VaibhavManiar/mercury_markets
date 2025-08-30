"""Data models for storage layer."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any, List
import json

@dataclass
class TickRecord:
    """Live tick data record."""
    symbol: str
    last_price: float
    timestamp: datetime
    volume: Optional[int] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'last_price': self.last_price,
            'timestamp': self.timestamp.isoformat(),
            'volume': self.volume,
            'change': self.change,
            'change_percent': self.change_percent,
            'open_price': self.open_price,
            'high_price': self.high_price,
            'low_price': self.low_price
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TickRecord':
        return cls(
            symbol=data['symbol'],
            last_price=data['last_price'],
            timestamp=datetime.fromisoformat(data['timestamp']),
            volume=data.get('volume'),
            change=data.get('change'),
            change_percent=data.get('change_percent'),
            open_price=data.get('open_price'),
            high_price=data.get('high_price'),
            low_price=data.get('low_price')
        )

@dataclass
class NewsRecord:
    """News article record."""
    title: str
    url: str
    source: str
    timestamp: datetime
    content: Optional[str] = None
    sentiment_score: Optional[float] = None
    symbols_mentioned: Optional[List[str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'title': self.title,
            'url': self.url,
            'source': self.source,
            'timestamp': self.timestamp.isoformat(),
            'content': self.content,
            'sentiment_score': self.sentiment_score,
            'symbols_mentioned': self.symbols_mentioned or []
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NewsRecord':
        return cls(
            title=data['title'],
            url=data['url'],
            source=data['source'],
            timestamp=datetime.fromisoformat(data['timestamp']),
            content=data.get('content'),
            sentiment_score=data.get('sentiment_score'),
            symbols_mentioned=data.get('symbols_mentioned', [])
        )

@dataclass
class NSEQuoteRecord:
    """NSE quote data record."""
    symbol: str
    last_price: float
    change_percent: float
    timestamp: datetime
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    volume: Optional[int] = None
    market_cap: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'last_price': self.last_price,
            'change_percent': self.change_percent,
            'timestamp': self.timestamp.isoformat(),
            'day_high': self.day_high,
            'day_low': self.day_low,
            'volume': self.volume,
            'market_cap': self.market_cap
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NSEQuoteRecord':
        return cls(
            symbol=data['symbol'],
            last_price=data['last_price'],
            change_percent=data['change_percent'],
            timestamp=datetime.fromisoformat(data['timestamp']),
            day_high=data.get('day_high'),
            day_low=data.get('day_low'),
            volume=data.get('volume'),
            market_cap=data.get('market_cap')
        )

class SimpleKVStore:
    """Simple key-value store using JSON files."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.data: Dict[str, Any] = {}
        self._load()
    
    def _load(self):
        """Load data from file."""
        try:
            with open(self.file_path, 'r') as f:
                self.data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self.data = {}
    
    def _save(self):
        """Save data to file."""
        import os
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        with open(self.file_path, 'w') as f:
            json.dump(self.data, f, indent=2, default=str)
    
    def get(self, key: str, default=None):
        """Get value by key."""
        return self.data.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set value by key."""
        self.data[key] = value
        self._save()
    
    def delete(self, key: str):
        """Delete key."""
        if key in self.data:
            del self.data[key]
            self._save()
    
    def keys(self):
        """Get all keys."""
        return self.data.keys()
    
    def clear(self):
        """Clear all data."""
        self.data = {}
        self._save()

# Global KV store instance
_kv_store: Optional[SimpleKVStore] = None

def get_kv_store() -> SimpleKVStore:
    """Get or create global KV store."""
    global _kv_store
    if _kv_store is None:
        _kv_store = SimpleKVStore("./storage/kv_data.json")
    return _kv_store
