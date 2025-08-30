# Mercury Markets - Stock Market Analysis API

A comprehensive FastAPI-based platform for real-time stock market analysis with AI-powered insights.

## Features

### 🔄 **Two Async Data Collection Processes**

#### 1. Live Data Collector
- **Real-time tick data** from Zerodha Kite WebSocket API
- **Alternative MCP support** for secure Zerodha integration
- **Automatic embedding** of price movements into vector store for RAG
- **Rate limiting** and intelligent buffering to manage data volume

#### 2. Near Real-Time Data Collector
- **News scraping** from MoneyControl and Economic Times Markets
- **NSE quote data** extraction from NSE website
- **Web search intelligence** for market-relevant content
- **Sentiment analysis** and symbol extraction from news

### 🧠 **Stock Analysis Engine**

#### Primary vs. Secondary Research
- **Primary**: Real-time market data and live price movements
- **Secondary**: News articles, market reports, and published analysis

#### Qualitative vs. Quantitative Analysis
- **Qualitative**: News sentiment analysis and market narrative extraction
- **Quantitative**: Technical indicators (RSI, MACD, SMA, Bollinger Bands)

#### Analytics Types
- **Descriptive**: Historical performance and current market state
- **Predictive**: Technical signals and trend analysis
- **Prescriptive**: BUY/SELL/HOLD recommendations with confidence scores

#### Sectoral Analysis
- **Sector performance** comparison and ranking
- **Breadth analysis** (advancing vs declining stocks)
- **Top 10 stock recommendations** per sector

## API Endpoints

### Health & Status
- `GET /health` - Basic health check
- `GET /health/detailed` - Detailed system status
- `GET /status` - Real-time system status

### Analysis Endpoints
- `GET /analyse/rag?q={query}` - RAG-based market intelligence search
- `GET /analyse/sentiment/{symbol}` - Symbol-specific sentiment analysis
- `GET /analyse/compare/symbols?symbols=TCS,INFY` - Compare multiple symbols
- `GET /analyse/sector/{sector}` - Comprehensive sector analysis
- `GET /analyse/sector/{sector}/top-stocks` - Top performing stocks in sector
- `GET /analyse/sectors/compare` - Compare all sectors
- `GET /analyse/recommend/{symbol}` - Individual stock recommendations
- `GET /analyse/recommend/all` - All watchlist recommendations
- `GET /analyse/recommend/buy` - Top buy recommendations
- `GET /analyse/recommend/sell` - Top sell recommendations
- `POST /analyse/comprehensive` - Full market analysis

### Data Ingestion
- `POST /ingest/text` - Manual text ingestion
- `POST /ingest/tick` - Manual tick data ingestion
- `POST /ingest/news` - Manual news ingestion
- `POST /ingest/batch/texts` - Batch text ingestion
- `GET /ingest/stats` - Data ingestion statistics

## Installation & Setup

### Prerequisites
- Python 3.8+
- Zerodha Kite API credentials (optional for live data)
- 8GB+ RAM recommended for vector operations

### Quick Start

1. **Clone and setup environment**:
```bash
git clone <repository>
cd mercury_markets
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. **Configure environment**:
```bash
cp env.example .env
# Edit .env with your settings
```

3. **Environment Variables**:
```env
# Zerodha API (for live data)
KITE_API_KEY=your_kite_api_key
KITE_API_SECRET=your_kite_api_secret
KITE_ACCESS_TOKEN=your_access_token

# Or use MCP server
MCP_SERVER_URL=https://mcp.kite.trade/mcp

# Watchlist & Sectors
WATCHLIST=ADANIPORTS,TCS,INFY,RELIANCE,ICICIBANK,HDFCBANK,SBIN,LT,ITC,BAJFINANCE
SECTORS=Banking,IT,Pharma,Auto,Energy,Metals,FMCG,Infrastructure

# Vector Store
VECTOR_BACKEND=faiss
VECTOR_PATH=./vectors/faiss.index
```

4. **Run the application**:
```bash
python main.py
```

The API will be available at:
- **Main API**: http://localhost:8000
- **Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    Mercury Markets API                       │
├─────────────────────────────────────────────────────────────┤
│  Live Data Collector           Near Real-Time Collector     │
│  ├─ Zerodha WebSocket         ├─ MoneyControl Scraper       │
│  ├─ MCP Integration           ├─ Economic Times Scraper     │
│  └─ Tick Processing           └─ NSE Quote Extractor        │
├─────────────────────────────────────────────────────────────┤
│                    Vector Store (FAISS)                     │
│                  ├─ Live Ticks                              │
│                  ├─ News Articles                           │
│                  └─ Market Quotes                           │
├─────────────────────────────────────────────────────────────┤
│  Analysis Engine                                             │
│  ├─ RAG Intelligence          ├─ Technical Analysis         │
│  ├─ Sentiment Analysis        ├─ Sector Analysis            │
│  └─ Recommendation Engine     └─ Risk Assessment            │
├─────────────────────────────────────────────────────────────┤
│                      FastAPI Endpoints                      │
│  ├─ /analyse/*               ├─ /ingest/*                   │
│  ├─ /health/*                └─ /status                     │
└─────────────────────────────────────────────────────────────┘
```

## Example Usage

### 1. Get Market Intelligence
```bash
curl "http://localhost:8000/analyse/rag?q=TCS latest earnings performance"
```

### 2. Sector Analysis
```bash
curl "http://localhost:8000/analyse/sector/IT"
```

### 3. Stock Recommendations
```bash
curl "http://localhost:8000/analyse/recommend/TCS"
```

### 4. Compare Symbols
```bash
curl "http://localhost:8000/analyse/compare/symbols?symbols=TCS,INFY,WIPRO"
```

### 5. Manual Data Ingestion
```bash
curl -X POST "http://localhost:8000/ingest/text" \
  -H "Content-Type: application/json" \
  -d '{"doc_id": "custom_analysis_1", "text": "TCS reports strong Q3 earnings with 15% growth"}'
```

## Configuration

### Watchlist Symbols
Default symbols are major Indian stocks. Modify `WATCHLIST` in `.env`:
```env
WATCHLIST=ADANIPORTS,TCS,INFY,RELIANCE,ICICIBANK,HDFCBANK,SBIN,LT,ITC,BAJFINANCE
```

### Sectors
Configured sectors for analysis:
```env
SECTORS=Banking,IT,Pharma,Auto,Energy,Metals,FMCG,Infrastructure
```

### Data Collection Intervals
```env
NRT_INTERVAL_SEC=120    # Near real-time collection interval
REQUEST_DELAY_SEC=2     # Delay between web requests
```

## Production Deployment

### Docker Setup
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["python", "main.py"]
```

### Environment Configuration
- Set `ENV=production` in production
- Configure proper CORS origins
- Use environment-specific logging
- Set up monitoring and health checks

### Scaling Considerations
- **Vector Store**: Consider PostgreSQL with pgvector for production
- **Background Tasks**: Use Celery for distributed task processing
- **Caching**: Add Redis for frequently accessed data
- **Rate Limiting**: Implement proper rate limiting for external APIs

## Legal & Compliance

### Data Sources
- **Zerodha**: Official API with proper authentication required
- **Web Scraping**: Respect robots.txt and rate limits
- **News Sources**: Consider licensing for commercial use
- **NSE Data**: Check terms of service for usage rights

### Disclaimer
This software is for educational and research purposes. Not financial advice. Users are responsible for compliance with applicable regulations and API terms of service.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

MIT License - see LICENSE file for details.

## Support

For issues and questions:
- Create an issue in the repository
- Check the `/docs` endpoint for API documentation
- Monitor logs in `mercury_markets.log`

---

**Mercury Markets** - Powered by FastAPI, FAISS, and Sentence Transformers
