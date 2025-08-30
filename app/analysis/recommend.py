"""Stock recommendation engine with comprehensive analysis."""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import pandas as pd

from app.config import get_settings
from app.storage.models import get_kv_store
from app.schemas import StockRecommendation, RecommendationType
from app.utils.tech_indicators import calculate_all_indicators, generate_technical_signals
from app.analysis.rag import rag_analyzer
from app.analysis.sector import sector_analyzer

log = logging.getLogger("recommendation_engine")

class RecommendationEngine:
    """Comprehensive stock recommendation engine."""
    
    def __init__(self):
        self.settings = get_settings()
        self.kv_store = get_kv_store()
    
    def _get_historical_price_data(self, symbol: str, days: int = 50) -> Optional[pd.DataFrame]:
        """Get historical price data for technical analysis."""
        try:
            # In a real implementation, this would fetch from your data store
            # For now, we'll simulate some data based on current price
            
            latest_price_data = self.kv_store.get(f"latest_price:{symbol}")
            if not latest_price_data:
                return None
            
            current_price = latest_price_data.get('price', 100)
            
            # Generate mock historical data (in production, use real data)
            import numpy as np
            dates = pd.date_range(end=datetime.now(), periods=days, freq='D')
            
            # Generate realistic price movements
            np.random.seed(hash(symbol) % 2**32)  # Consistent seed per symbol
            returns = np.random.normal(0.001, 0.02, days)  # 0.1% daily return, 2% volatility
            
            prices = [current_price * 0.9]  # Start from 90% of current price
            for ret in returns[1:]:
                prices.append(prices[-1] * (1 + ret))
            
            # Ensure last price matches current price
            adjustment = current_price / prices[-1]
            prices = [p * adjustment for p in prices]
            
            # Create OHLCV data
            df = pd.DataFrame({
                'date': dates,
                'close': prices,
                'open': [p * np.random.uniform(0.995, 1.005) for p in prices],
                'high': [p * np.random.uniform(1.01, 1.03) for p in prices],
                'low': [p * np.random.uniform(0.97, 0.99) for p in prices],
                'volume': np.random.randint(10000, 1000000, days)
            })
            
            return df
            
        except Exception as e:
            log.error(f"Error getting historical data for {symbol}: {e}")
            return None
    
    def _perform_technical_analysis(self, symbol: str) -> Dict[str, Any]:
        """Perform technical analysis on a symbol."""
        try:
            # Get historical data
            df = self._get_historical_price_data(symbol)
            
            if df is None or len(df) < 26:
                return {
                    'error': 'Insufficient data for technical analysis',
                    'indicators': {},
                    'signals': {'overall': 'HOLD'}
                }
            
            # Calculate technical indicators
            indicators = calculate_all_indicators(df)
            
            # Generate signals
            signals = generate_technical_signals(indicators)
            
            return {
                'indicators': indicators,
                'signals': signals,
                'data_points': len(df)
            }
            
        except Exception as e:
            log.error(f"Error in technical analysis for {symbol}: {e}")
            return {
                'error': str(e),
                'indicators': {},
                'signals': {'overall': 'HOLD'}
            }
    
    def _perform_fundamental_analysis(self, symbol: str) -> Dict[str, Any]:
        """Perform fundamental analysis using RAG and sector data."""
        try:
            # Get recent news and sentiment
            sentiment_data = rag_analyzer.analyze_symbol_sentiment(symbol, 48)
            
            # Get sector performance
            sector = self.settings.sector_mapping.get(symbol, 'Unknown')
            sector_analysis = sector_analyzer.analyze_sector(sector)
            
            # Get market context
            market_context = rag_analyzer.get_market_context(f"{symbol} fundamental analysis")
            
            # Calculate fundamental score
            fundamental_score = 0
            
            # Sentiment contribution (40%)
            if sentiment_data['sentiment'] == 'positive':
                fundamental_score += sentiment_data['confidence'] * 40
            elif sentiment_data['sentiment'] == 'negative':
                fundamental_score -= sentiment_data['confidence'] * 40
            
            # Sector performance contribution (30%)
            if sector_analysis.avg_change > 0:
                fundamental_score += min(sector_analysis.avg_change * 3, 30)
            else:
                fundamental_score += max(sector_analysis.avg_change * 3, -30)
            
            # News activity contribution (20%)
            news_activity_score = min(sentiment_data['news_count'] * 2, 20)
            fundamental_score += news_activity_score
            
            # Breadth contribution (10%)
            if sector_analysis.breadth_ratio > 0.6:
                fundamental_score += 10
            elif sector_analysis.breadth_ratio < 0.4:
                fundamental_score -= 10
            
            return {
                'sentiment': sentiment_data,
                'sector_analysis': sector_analysis,
                'market_context': market_context,
                'fundamental_score': fundamental_score,
                'sector': sector
            }
            
        except Exception as e:
            log.error(f"Error in fundamental analysis for {symbol}: {e}")
            return {
                'sentiment': {'sentiment': 'neutral', 'confidence': 0.0},
                'fundamental_score': 0,
                'error': str(e)
            }
    
    def _calculate_composite_score(self, technical_analysis: Dict[str, Any], 
                                 fundamental_analysis: Dict[str, Any]) -> float:
        """Calculate composite recommendation score."""
        try:
            # Technical score (60% weight)
            technical_signals = technical_analysis.get('signals', {})
            technical_score = 0
            
            signal_weights = {
                'overall': 0.4,
                'rsi': 0.2,
                'macd': 0.2,
                'ma': 0.15,
                'bb': 0.05
            }
            
            for signal_type, weight in signal_weights.items():
                signal = technical_signals.get(signal_type, 'HOLD')
                if signal == 'BUY':
                    technical_score += weight * 100
                elif signal == 'SELL':
                    technical_score -= weight * 100
            
            # Fundamental score (40% weight)
            fundamental_score = fundamental_analysis.get('fundamental_score', 0)
            
            # Combine scores
            composite_score = (technical_score * 0.6) + (fundamental_score * 0.4)
            
            return composite_score
            
        except Exception as e:
            log.error(f"Error calculating composite score: {e}")
            return 0.0
    
    def _determine_recommendation(self, composite_score: float, confidence: float) -> RecommendationType:
        """Determine buy/sell/hold recommendation based on score."""
        if composite_score > 20 and confidence > 0.6:
            return RecommendationType.BUY
        elif composite_score < -20 and confidence > 0.6:
            return RecommendationType.SELL
        else:
            return RecommendationType.HOLD
    
    def _calculate_price_targets(self, symbol: str, current_price: float, 
                               recommendation: RecommendationType, 
                               technical_analysis: Dict[str, Any]) -> Dict[str, Optional[float]]:
        """Calculate target price and stop loss."""
        try:
            indicators = technical_analysis.get('indicators', {})
            
            if recommendation == RecommendationType.BUY:
                # Target: 5-15% above current price based on resistance levels
                resistance_levels = indicators.get('resistance_levels', [])
                if resistance_levels:
                    target_price = min(resistance_levels[0], current_price * 1.15)
                else:
                    target_price = current_price * 1.08  # 8% target
                
                # Stop loss: 5% below current price or at support
                support_levels = indicators.get('support_levels', [])
                if support_levels:
                    stop_loss = max(support_levels[-1], current_price * 0.95)
                else:
                    stop_loss = current_price * 0.95
                
            elif recommendation == RecommendationType.SELL:
                # Target: 5-10% below current price
                support_levels = indicators.get('support_levels', [])
                if support_levels:
                    target_price = max(support_levels[-1], current_price * 0.92)
                else:
                    target_price = current_price * 0.92
                
                # Stop loss: 3% above current price
                stop_loss = current_price * 1.03
                
            else:  # HOLD
                target_price = None
                stop_loss = None
            
            return {
                'target_price': target_price,
                'stop_loss': stop_loss
            }
            
        except Exception as e:
            log.error(f"Error calculating price targets for {symbol}: {e}")
            return {'target_price': None, 'stop_loss': None}
    
    def generate_recommendation(self, symbol: str) -> StockRecommendation:
        """Generate comprehensive stock recommendation."""
        try:
            # Get current price
            latest_price_data = self.kv_store.get(f"latest_price:{symbol}")
            if not latest_price_data:
                current_price = 100.0  # Default fallback
            else:
                current_price = latest_price_data.get('price', 100.0)
            
            # Perform technical analysis
            technical_analysis = self._perform_technical_analysis(symbol)
            
            # Perform fundamental analysis
            fundamental_analysis = self._perform_fundamental_analysis(symbol)
            
            # Calculate composite score
            composite_score = self._calculate_composite_score(technical_analysis, fundamental_analysis)
            
            # Calculate confidence
            confidence = min(abs(composite_score) / 100, 1.0)
            
            # Determine recommendation
            recommendation = self._determine_recommendation(composite_score, confidence)
            
            # Calculate price targets
            price_targets = self._calculate_price_targets(symbol, current_price, recommendation, technical_analysis)
            
            # Generate reasoning
            reasoning_parts = []
            
            # Technical reasoning
            if technical_analysis.get('signals', {}).get('overall') == 'BUY':
                reasoning_parts.append("Technical indicators suggest bullish momentum")
            elif technical_analysis.get('signals', {}).get('overall') == 'SELL':
                reasoning_parts.append("Technical indicators suggest bearish momentum")
            else:
                reasoning_parts.append("Technical indicators are mixed")
            
            # Fundamental reasoning
            sentiment = fundamental_analysis.get('sentiment', {})
            if sentiment.get('sentiment') == 'positive':
                reasoning_parts.append(f"Positive news sentiment ({sentiment.get('news_count', 0)} articles)")
            elif sentiment.get('sentiment') == 'negative':
                reasoning_parts.append(f"Negative news sentiment ({sentiment.get('news_count', 0)} articles)")
            
            # Sector reasoning
            sector_data = fundamental_analysis.get('sector_analysis')
            if sector_data and sector_data.avg_change > 1:
                reasoning_parts.append(f"Strong sector performance (+{sector_data.avg_change:.1f}%)")
            elif sector_data and sector_data.avg_change < -1:
                reasoning_parts.append(f"Weak sector performance ({sector_data.avg_change:.1f}%)")
            
            reasoning = ". ".join(reasoning_parts) if reasoning_parts else "Analysis based on available market data"
            
            # Get sentiment score
            sentiment_score = None
            if sentiment.get('sentiment') == 'positive':
                sentiment_score = sentiment.get('confidence', 0.5)
            elif sentiment.get('sentiment') == 'negative':
                sentiment_score = -sentiment.get('confidence', 0.5)
            else:
                sentiment_score = 0.0
            
            return StockRecommendation(
                symbol=symbol,
                recommendation=recommendation,
                confidence=confidence,
                current_price=current_price,
                target_price=price_targets.get('target_price'),
                stop_loss=price_targets.get('stop_loss'),
                reasoning=reasoning,
                technical_indicators=technical_analysis.get('indicators', {}),
                sentiment_score=sentiment_score
            )
            
        except Exception as e:
            log.error(f"Error generating recommendation for {symbol}: {e}")
            return StockRecommendation(
                symbol=symbol,
                recommendation=RecommendationType.HOLD,
                confidence=0.0,
                current_price=0.0,
                reasoning=f"Error generating recommendation: {str(e)}",
                technical_indicators={},
                sentiment_score=0.0
            )
    
    def generate_watchlist_recommendations(self) -> List[StockRecommendation]:
        """Generate recommendations for all watchlist symbols."""
        recommendations = []
        
        for symbol in self.settings.watchlist:
            try:
                recommendation = self.generate_recommendation(symbol)
                recommendations.append(recommendation)
            except Exception as e:
                log.error(f"Error generating recommendation for {symbol}: {e}")
                continue
        
        # Sort by confidence (highest first)
        recommendations.sort(key=lambda x: x.confidence, reverse=True)
        
        return recommendations
    
    def get_top_recommendations_by_type(self, recommendation_type: RecommendationType, 
                                      count: int = 5) -> List[StockRecommendation]:
        """Get top recommendations of a specific type."""
        all_recommendations = self.generate_watchlist_recommendations()
        
        # Filter by type
        filtered_recommendations = [
            r for r in all_recommendations 
            if r.recommendation == recommendation_type
        ]
        
        return filtered_recommendations[:count]

# Global recommendation engine instance
recommendation_engine = RecommendationEngine()

def get_stock_recommendation(symbol: str) -> StockRecommendation:
    """Main function to get stock recommendation."""
    return recommendation_engine.generate_recommendation(symbol)

def get_all_recommendations() -> List[StockRecommendation]:
    """Main function to get all watchlist recommendations."""
    return recommendation_engine.generate_watchlist_recommendations()

def get_buy_recommendations(count: int = 5) -> List[StockRecommendation]:
    """Get top buy recommendations."""
    return recommendation_engine.get_top_recommendations_by_type(RecommendationType.BUY, count)

def get_sell_recommendations(count: int = 5) -> List[StockRecommendation]:
    """Get top sell recommendations."""
    return recommendation_engine.get_top_recommendations_by_type(RecommendationType.SELL, count)
