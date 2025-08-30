from pydantic import BaseModel
from functools import lru_cache
import os
from typing import List, Optional

class Settings(BaseModel):
    """Application settings loaded from environment variables."""
    
    # Environment
    env: str = os.getenv("ENV", "dev")
    
    # Stock symbols and sectors
    watchlist: List[str] = os.getenv("WATCHLIST", "ADANIPORTS,TCS,INFY,RELIANCE,ICICIBANK,HDFCBANK,SBIN,LT,ITC,BAJFINANCE").split(",")
    sectors: List[str] = os.getenv("SECTORS", "Banking,IT,Pharma,Auto,Energy,Metals,FMCG,Infrastructure").split(",")
    
    # Zerodha API Configuration
    kite_api_key: Optional[str] = os.getenv("KITE_API_KEY")
    kite_api_secret: Optional[str] = os.getenv("KITE_API_SECRET")
    kite_access_token: Optional[str] = os.getenv("KITE_ACCESS_TOKEN")
    
    # MCP Server (Alternative)
    mcp_server_url: Optional[str] = os.getenv("MCP_SERVER_URL")
    
    # Vector Store Configuration
    vector_backend: str = os.getenv("VECTOR_BACKEND", "faiss")
    vector_path: str = os.getenv("VECTOR_PATH", "./vectors/faiss.index")
    
    # Web Scraping Configuration
    user_agent: str = os.getenv("USER_AGENT", "Mozilla/5.0 (compatible; MarketBot/1.0; +https://example.com/bot)")
    nrt_interval_sec: int = int(os.getenv("NRT_INTERVAL_SEC", "120"))
    request_delay_sec: int = int(os.getenv("REQUEST_DELAY_SEC", "2"))
    
    # Analysis Configuration
    rsi_period: int = int(os.getenv("RSI_PERIOD", "14"))
    sma_short_period: int = int(os.getenv("SMA_SHORT_PERIOD", "20"))
    sma_long_period: int = int(os.getenv("SMA_LONG_PERIOD", "50"))
    top_stocks_per_sector: int = int(os.getenv("TOP_STOCKS_PER_SECTOR", "10"))
    
    # Sector mapping for stocks
    sector_mapping: dict = {
        "ADANIPORTS": "Infrastructure",
        "TCS": "IT",
        "INFY": "IT",
        "RELIANCE": "Energy",
        "ICICIBANK": "Banking",
        "HDFCBANK": "Banking",
        "SBIN": "Banking",
        "LT": "Infrastructure",
        "ITC": "FMCG",
        "BAJFINANCE": "Banking",
        "WIPRO": "IT",
        "HCLTECH": "IT",
        "TECHM": "IT",
        "KOTAKBANK": "Banking",
        "AXISBANK": "Banking",
        "HINDUNILVR": "FMCG",
        "BHARTIARTL": "Telecom",
        "MARUTI": "Auto",
        "TATAMOTORS": "Auto",
        "TATASTEEL": "Metals",
        "JSWSTEEL": "Metals",
        "HINDALCO": "Metals",
        "DRREDDY": "Pharma",
        "SUNPHARMA": "Pharma",
        "CIPLA": "Pharma"
    }

@lru_cache()
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()
