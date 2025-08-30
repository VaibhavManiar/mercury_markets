from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class RecommendationType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"

class TickData(BaseModel):
    """Live tick data schema."""
    symbol: str
    last_price: float
    timestamp: datetime
    volume: Optional[int] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None

class NewsItem(BaseModel):
    """News article schema."""
    title: str
    url: str
    source: str
    timestamp: datetime
    content: Optional[str] = None

class SectorAnalysis(BaseModel):
    """Sector analysis result schema."""
    sector: str
    total_stocks: int
    advancing: int
    declining: int
    unchanged: int
    avg_change: float
    breadth_ratio: float
    top_performers: List[str]
    bottom_performers: List[str]

class StockRecommendation(BaseModel):
    """Stock recommendation schema."""
    symbol: str
    recommendation: RecommendationType
    confidence: float
    current_price: float
    target_price: Optional[float] = None
    stop_loss: Optional[float] = None
    reasoning: str
    technical_indicators: Dict[str, Any]
    sentiment_score: Optional[float] = None

class AnalysisRequest(BaseModel):
    """Analysis request schema."""
    symbols: Optional[List[str]] = None
    sectors: Optional[List[str]] = None
    analysis_type: str = "comprehensive"  # comprehensive, technical, fundamental, sentiment

class AnalysisResponse(BaseModel):
    """Analysis response schema."""
    timestamp: datetime
    market_overview: Dict[str, Any]
    sector_analysis: List[SectorAnalysis]
    stock_recommendations: List[StockRecommendation]
    summary: str

class RAGQuery(BaseModel):
    """RAG query schema."""
    query: str
    max_results: int = 8
    include_ticks: bool = True
    include_news: bool = True

class RAGResult(BaseModel):
    """RAG search result."""
    doc_id: str
    content: str
    score: float
    source_type: str  # tick, news, nse_quote

class RAGResponse(BaseModel):
    """RAG response schema."""
    query: str
    results: List[RAGResult]
    summary: Optional[str] = None
