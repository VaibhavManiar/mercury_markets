"""Analysis endpoints for market intelligence."""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.schemas import (
    AnalysisRequest, AnalysisResponse, RAGQuery, RAGResponse,
    StockRecommendation, SectorAnalysis, RecommendationType
)
from app.analysis.rag import search_market_intelligence, rag_analyzer
from app.analysis.sector import (
    analyze_sector_performance, compare_all_sectors, get_sector_top_stocks
)
from app.analysis.recommend import (
    get_stock_recommendation, get_all_recommendations,
    get_buy_recommendations, get_sell_recommendations
)
from app.config import get_settings

router = APIRouter()

@router.get("/rag")
async def rag_search(
    q: str = Query(..., description="Search query"),
    max_results: int = Query(8, ge=1, le=50, description="Maximum number of results"),
    include_ticks: bool = Query(True, description="Include tick data in results"),
    include_news: bool = Query(True, description="Include news in results"),
    hours_back: Optional[int] = Query(None, ge=1, le=168, description="Filter by hours back")
) -> RAGResponse:
    """Search market data using RAG (Retrieval-Augmented Generation)."""
    try:
        # Search using RAG analyzer
        results = rag_analyzer.search_market_data(
            query=q,
            max_results=max_results,
            include_ticks=include_ticks,
            include_news=include_news,
            time_filter_hours=hours_back
        )
        
        # Generate summary
        if results:
            summary = f"Found {len(results)} relevant market data points. "
            source_counts = {}
            for result in results:
                source_counts[result.source_type] = source_counts.get(result.source_type, 0) + 1
            
            source_summary = ", ".join([f"{count} {source}" for source, count in source_counts.items()])
            summary += f"Sources: {source_summary}"
        else:
            summary = "No relevant market data found for your query."
        
        return RAGResponse(
            query=q,
            results=results,
            summary=summary
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG search failed: {str(e)}")

@router.get("/sentiment/{symbol}")
async def get_symbol_sentiment(
    symbol: str,
    hours_back: int = Query(24, ge=1, le=168, description="Hours to look back for sentiment analysis")
):
    """Get sentiment analysis for a specific symbol."""
    try:
        settings = get_settings()
        
        # Validate symbol
        if symbol.upper() not in [s.upper() for s in settings.watchlist]:
            raise HTTPException(status_code=404, detail=f"Symbol {symbol} not in watchlist")
        
        sentiment_data = rag_analyzer.analyze_symbol_sentiment(symbol.upper(), hours_back)
        
        return {
            "symbol": symbol.upper(),
            "analysis_period_hours": hours_back,
            "sentiment": sentiment_data['sentiment'],
            "confidence": sentiment_data['confidence'],
            "news_count": sentiment_data['news_count'],
            "details": sentiment_data,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sentiment analysis failed: {str(e)}")

@router.get("/compare/symbols")
async def compare_symbols(
    symbols: str = Query(..., description="Comma-separated list of symbols"),
    hours_back: int = Query(24, ge=1, le=168, description="Hours to look back for comparison")
):
    """Compare multiple symbols based on recent data."""
    try:
        settings = get_settings()
        symbol_list = [s.strip().upper() for s in symbols.split(",")]
        
        # Validate symbols
        valid_symbols = []
        for symbol in symbol_list:
            if symbol in [s.upper() for s in settings.watchlist]:
                valid_symbols.append(symbol)
        
        if not valid_symbols:
            raise HTTPException(status_code=400, detail="No valid symbols provided")
        
        comparison_data = rag_analyzer.compare_symbols(valid_symbols, hours_back)
        
        return {
            "requested_symbols": symbol_list,
            "valid_symbols": valid_symbols,
            "comparison": comparison_data,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Symbol comparison failed: {str(e)}")

@router.get("/sector/{sector_name}")
async def analyze_sector(sector_name: str) -> Dict[str, Any]:
    """Analyze a specific sector."""
    try:
        settings = get_settings()
        
        # Validate sector
        if sector_name not in settings.sectors:
            raise HTTPException(status_code=404, detail=f"Sector {sector_name} not found")
        
        sector_analysis = analyze_sector_performance(sector_name)
        
        return {
            "sector": sector_name,
            "analysis": sector_analysis,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sector analysis failed: {str(e)}")

@router.get("/sector/{sector_name}/top-stocks")
async def get_sector_top_performers(
    sector_name: str,
    count: int = Query(10, ge=1, le=50, description="Number of top stocks to return")
):
    """Get top performing stocks in a sector."""
    try:
        settings = get_settings()
        
        # Validate sector
        if sector_name not in settings.sectors:
            raise HTTPException(status_code=404, detail=f"Sector {sector_name} not found")
        
        top_stocks = get_sector_top_stocks(sector_name, count)
        
        return {
            "sector": sector_name,
            "count": len(top_stocks),
            "top_stocks": top_stocks,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get top stocks: {str(e)}")

@router.get("/sectors/compare")
async def compare_sectors():
    """Compare all sectors and rank them by performance."""
    try:
        sector_comparison = compare_all_sectors()
        
        return {
            "sector_comparison": sector_comparison,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sector comparison failed: {str(e)}")

@router.get("/recommend/{symbol}")
async def get_symbol_recommendation(symbol: str) -> Dict[str, Any]:
    """Get recommendation for a specific symbol."""
    try:
        settings = get_settings()
        
        # Validate symbol
        if symbol.upper() not in [s.upper() for s in settings.watchlist]:
            raise HTTPException(status_code=404, detail=f"Symbol {symbol} not in watchlist")
        
        recommendation = get_stock_recommendation(symbol.upper())
        
        return {
            "symbol": symbol.upper(),
            "recommendation": recommendation,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recommendation failed: {str(e)}")

@router.get("/recommend/all")
async def get_all_symbol_recommendations():
    """Get recommendations for all watchlist symbols."""
    try:
        recommendations = get_all_recommendations()
        
        # Group by recommendation type
        buy_recs = [r for r in recommendations if r.recommendation == RecommendationType.BUY]
        sell_recs = [r for r in recommendations if r.recommendation == RecommendationType.SELL]
        hold_recs = [r for r in recommendations if r.recommendation == RecommendationType.HOLD]
        
        return {
            "total_recommendations": len(recommendations),
            "summary": {
                "buy": len(buy_recs),
                "sell": len(sell_recs),
                "hold": len(hold_recs)
            },
            "recommendations": {
                "buy": buy_recs,
                "sell": sell_recs,
                "hold": hold_recs
            },
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get recommendations: {str(e)}")

@router.get("/recommend/buy")
async def get_top_buy_recommendations(
    count: int = Query(5, ge=1, le=20, description="Number of top buy recommendations")
):
    """Get top buy recommendations."""
    try:
        buy_recommendations = get_buy_recommendations(count)
        
        return {
            "type": "BUY",
            "count": len(buy_recommendations),
            "recommendations": buy_recommendations,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get buy recommendations: {str(e)}")

@router.get("/recommend/sell")
async def get_top_sell_recommendations(
    count: int = Query(5, ge=1, le=20, description="Number of top sell recommendations")
):
    """Get top sell recommendations."""
    try:
        sell_recommendations = get_sell_recommendations(count)
        
        return {
            "type": "SELL",
            "count": len(sell_recommendations),
            "recommendations": sell_recommendations,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get sell recommendations: {str(e)}")

@router.post("/comprehensive")
async def comprehensive_analysis(request: AnalysisRequest) -> AnalysisResponse:
    """Perform comprehensive market analysis."""
    try:
        settings = get_settings()
        
        # Use provided symbols or default to watchlist
        symbols_to_analyze = request.symbols or settings.watchlist
        sectors_to_analyze = request.sectors or settings.sectors
        
        # Market overview
        market_overview = {
            "analysis_type": request.analysis_type,
            "symbols_count": len(symbols_to_analyze),
            "sectors_count": len(sectors_to_analyze)
        }
        
        # Sector analysis
        sector_analyses = []
        for sector in sectors_to_analyze:
            try:
                sector_analysis = analyze_sector_performance(sector)
                sector_analyses.append(sector_analysis)
            except Exception as e:
                print(f"Error analyzing sector {sector}: {e}")
                continue
        
        # Stock recommendations
        stock_recommendations = []
        for symbol in symbols_to_analyze[:20]:  # Limit to prevent timeouts
            try:
                recommendation = get_stock_recommendation(symbol)
                stock_recommendations.append(recommendation)
            except Exception as e:
                print(f"Error getting recommendation for {symbol}: {e}")
                continue
        
        # Generate summary
        buy_count = sum(1 for r in stock_recommendations if r.recommendation == RecommendationType.BUY)
        sell_count = sum(1 for r in stock_recommendations if r.recommendation == RecommendationType.SELL)
        hold_count = sum(1 for r in stock_recommendations if r.recommendation == RecommendationType.HOLD)
        
        summary = (f"Analyzed {len(symbols_to_analyze)} symbols and {len(sectors_to_analyze)} sectors. "
                  f"Recommendations: {buy_count} BUY, {sell_count} SELL, {hold_count} HOLD.")
        
        return AnalysisResponse(
            timestamp=datetime.now(),
            market_overview=market_overview,
            sector_analysis=sector_analyses,
            stock_recommendations=stock_recommendations,
            summary=summary
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comprehensive analysis failed: {str(e)}")

@router.get("/market-context")
async def get_market_context(
    query: str = Query(..., description="Market context query"),
    max_results: int = Query(10, ge=1, le=50, description="Maximum number of results")
):
    """Get comprehensive market context for a query."""
    try:
        context_data = rag_analyzer.get_market_context(query, max_results)
        
        return {
            "query": query,
            "context": context_data,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get market context: {str(e)}")
