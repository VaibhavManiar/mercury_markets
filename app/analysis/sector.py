"""Sector analysis module for market intelligence."""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import pandas as pd

from app.config import get_settings
from app.storage.models import get_kv_store
from app.schemas import SectorAnalysis
from app.analysis.rag import rag_analyzer

log = logging.getLogger("sector_analysis")

class SectorAnalyzer:
    """Analyzes sector performance and trends."""
    
    def __init__(self):
        self.settings = get_settings()
        self.kv_store = get_kv_store()
    
    def get_sector_stocks(self, sector: str) -> List[str]:
        """Get list of stocks for a given sector."""
        stocks = []
        for symbol, stock_sector in self.settings.sector_mapping.items():
            if stock_sector.lower() == sector.lower():
                stocks.append(symbol)
        return stocks
    
    def calculate_sector_breadth(self, sector_stocks: List[str]) -> Dict[str, int]:
        """Calculate sector breadth (advancing vs declining stocks)."""
        breadth = {
            'advancing': 0,
            'declining': 0,
            'unchanged': 0
        }
        
        for symbol in sector_stocks:
            try:
                # Get latest price data from KV store
                latest_price_data = self.kv_store.get(f"latest_price:{symbol}")
                if not latest_price_data:
                    continue
                
                change_percent = latest_price_data.get('change_percent', 0)
                
                if change_percent > 0.1:  # More than 0.1% gain
                    breadth['advancing'] += 1
                elif change_percent < -0.1:  # More than 0.1% loss
                    breadth['declining'] += 1
                else:
                    breadth['unchanged'] += 1
                    
            except Exception as e:
                log.warning(f"Error getting price data for {symbol}: {e}")
                continue
        
        return breadth
    
    def calculate_sector_performance(self, sector_stocks: List[str]) -> Dict[str, Any]:
        """Calculate overall sector performance metrics."""
        performance = {
            'total_stocks': len(sector_stocks),
            'avg_change': 0.0,
            'median_change': 0.0,
            'total_volume': 0,
            'market_cap_weighted_change': 0.0,
            'top_performers': [],
            'bottom_performers': [],
            'price_changes': []
        }
        
        stock_changes = []
        stock_performances = []
        
        for symbol in sector_stocks:
            try:
                # Get latest price data
                latest_price_data = self.kv_store.get(f"latest_price:{symbol}")
                if not latest_price_data:
                    continue
                
                change_percent = latest_price_data.get('change_percent', 0)
                price = latest_price_data.get('price', 0)
                
                stock_changes.append(change_percent)
                stock_performances.append({
                    'symbol': symbol,
                    'change_percent': change_percent,
                    'price': price
                })
                
            except Exception as e:
                log.warning(f"Error processing {symbol}: {e}")
                continue
        
        if stock_changes:
            performance['avg_change'] = sum(stock_changes) / len(stock_changes)
            performance['median_change'] = sorted(stock_changes)[len(stock_changes) // 2]
            performance['price_changes'] = stock_changes
            
            # Sort for top/bottom performers
            stock_performances.sort(key=lambda x: x['change_percent'], reverse=True)
            performance['top_performers'] = [p['symbol'] for p in stock_performances[:3]]
            performance['bottom_performers'] = [p['symbol'] for p in stock_performances[-3:]]
        
        return performance
    
    def analyze_sector(self, sector: str) -> SectorAnalysis:
        """Perform comprehensive sector analysis."""
        try:
            # Get stocks in sector
            sector_stocks = self.get_sector_stocks(sector)
            
            if not sector_stocks:
                return SectorAnalysis(
                    sector=sector,
                    total_stocks=0,
                    advancing=0,
                    declining=0,
                    unchanged=0,
                    avg_change=0.0,
                    breadth_ratio=0.0,
                    top_performers=[],
                    bottom_performers=[]
                )
            
            # Calculate breadth
            breadth = self.calculate_sector_breadth(sector_stocks)
            
            # Calculate performance
            performance = self.calculate_sector_performance(sector_stocks)
            
            # Calculate breadth ratio
            total_moving = breadth['advancing'] + breadth['declining']
            breadth_ratio = breadth['advancing'] / max(total_moving, 1)
            
            return SectorAnalysis(
                sector=sector,
                total_stocks=performance['total_stocks'],
                advancing=breadth['advancing'],
                declining=breadth['declining'],
                unchanged=breadth['unchanged'],
                avg_change=performance['avg_change'],
                breadth_ratio=breadth_ratio,
                top_performers=performance['top_performers'],
                bottom_performers=performance['bottom_performers']
            )
            
        except Exception as e:
            log.error(f"Error analyzing sector {sector}: {e}")
            return SectorAnalysis(
                sector=sector,
                total_stocks=0,
                advancing=0,
                declining=0,
                unchanged=0,
                avg_change=0.0,
                breadth_ratio=0.0,
                top_performers=[],
                bottom_performers=[]
            )
    
    def analyze_all_sectors(self) -> List[SectorAnalysis]:
        """Analyze all configured sectors."""
        sector_analyses = []
        
        for sector in self.settings.sectors:
            analysis = self.analyze_sector(sector)
            sector_analyses.append(analysis)
        
        # Sort by average change (best performing first)
        sector_analyses.sort(key=lambda x: x.avg_change, reverse=True)
        
        return sector_analyses
    
    def get_sector_sentiment(self, sector: str, hours_back: int = 24) -> Dict[str, Any]:
        """Get sentiment analysis for a sector based on news."""
        try:
            sector_stocks = self.get_sector_stocks(sector)
            
            if not sector_stocks:
                return {
                    'sector': sector,
                    'sentiment': 'neutral',
                    'confidence': 0.0,
                    'news_count': 0
                }
            
            # Analyze sentiment for each stock in sector
            sentiments = []
            total_news = 0
            positive_count = 0
            negative_count = 0
            
            for symbol in sector_stocks[:self.settings.top_stocks_per_sector]:
                sentiment_data = rag_analyzer.analyze_symbol_sentiment(symbol, hours_back)
                sentiments.append(sentiment_data)
                total_news += sentiment_data['news_count']
                
                if sentiment_data['sentiment'] == 'positive':
                    positive_count += sentiment_data['confidence']
                elif sentiment_data['sentiment'] == 'negative':
                    negative_count += sentiment_data['confidence']
            
            # Calculate overall sector sentiment
            if positive_count > negative_count:
                overall_sentiment = 'positive'
                confidence = positive_count / max(len(sentiments), 1)
            elif negative_count > positive_count:
                overall_sentiment = 'negative'
                confidence = negative_count / max(len(sentiments), 1)
            else:
                overall_sentiment = 'neutral'
                confidence = 0.5
            
            return {
                'sector': sector,
                'sentiment': overall_sentiment,
                'confidence': confidence,
                'news_count': total_news,
                'stocks_analyzed': len(sentiments),
                'stock_sentiments': sentiments
            }
            
        except Exception as e:
            log.error(f"Error getting sector sentiment for {sector}: {e}")
            return {
                'sector': sector,
                'sentiment': 'neutral',
                'confidence': 0.0,
                'news_count': 0
            }
    
    def compare_sectors(self, hours_back: int = 24) -> Dict[str, Any]:
        """Compare all sectors and rank them."""
        try:
            sector_comparisons = []
            
            for sector in self.settings.sectors:
                # Get technical analysis
                technical_analysis = self.analyze_sector(sector)
                
                # Get sentiment analysis
                sentiment_analysis = self.get_sector_sentiment(sector, hours_back)
                
                # Calculate composite score
                score = 0
                
                # Technical score (40% weight)
                score += technical_analysis.avg_change * 0.4
                score += (technical_analysis.breadth_ratio - 0.5) * 20  # Breadth bonus/penalty
                
                # Sentiment score (30% weight)
                if sentiment_analysis['sentiment'] == 'positive':
                    score += sentiment_analysis['confidence'] * 30
                elif sentiment_analysis['sentiment'] == 'negative':
                    score -= sentiment_analysis['confidence'] * 30
                
                # Activity score (30% weight) - more news = more interest
                activity_score = min(sentiment_analysis['news_count'] * 2, 30)
                score += activity_score * 0.3
                
                sector_comparisons.append({
                    'sector': sector,
                    'score': score,
                    'technical': technical_analysis,
                    'sentiment': sentiment_analysis,
                    'activity_score': activity_score
                })
            
            # Sort by score
            sector_comparisons.sort(key=lambda x: x['score'], reverse=True)
            
            # Add rankings
            for i, comparison in enumerate(sector_comparisons):
                comparison['rank'] = i + 1
            
            return {
                'analysis_time': datetime.now().isoformat(),
                'period_hours': hours_back,
                'sectors_analyzed': len(sector_comparisons),
                'rankings': sector_comparisons,
                'summary': {
                    'best_sector': sector_comparisons[0]['sector'] if sector_comparisons else None,
                    'worst_sector': sector_comparisons[-1]['sector'] if sector_comparisons else None,
                    'avg_market_change': sum(s['technical'].avg_change for s in sector_comparisons) / max(len(sector_comparisons), 1)
                }
            }
            
        except Exception as e:
            log.error(f"Error comparing sectors: {e}")
            return {
                'analysis_time': datetime.now().isoformat(),
                'period_hours': hours_back,
                'sectors_analyzed': 0,
                'rankings': [],
                'summary': {
                    'error': str(e)
                }
            }
    
    def get_top_stocks_by_sector(self, sector: str, count: int = 10) -> List[Dict[str, Any]]:
        """Get top performing stocks in a sector."""
        try:
            sector_stocks = self.get_sector_stocks(sector)
            
            if not sector_stocks:
                return []
            
            stock_data = []
            
            for symbol in sector_stocks:
                try:
                    # Get price data
                    latest_price_data = self.kv_store.get(f"latest_price:{symbol}")
                    if not latest_price_data:
                        continue
                    
                    # Get sentiment
                    sentiment_data = rag_analyzer.analyze_symbol_sentiment(symbol, 24)
                    
                    stock_info = {
                        'symbol': symbol,
                        'sector': sector,
                        'price': latest_price_data.get('price', 0),
                        'change_percent': latest_price_data.get('change_percent', 0),
                        'sentiment': sentiment_data['sentiment'],
                        'sentiment_confidence': sentiment_data['confidence'],
                        'news_count': sentiment_data['news_count'],
                        'last_updated': latest_price_data.get('timestamp', '')
                    }
                    
                    stock_data.append(stock_info)
                    
                except Exception as e:
                    log.warning(f"Error processing stock {symbol}: {e}")
                    continue
            
            # Sort by change percent (performance)
            stock_data.sort(key=lambda x: x['change_percent'], reverse=True)
            
            return stock_data[:count]
            
        except Exception as e:
            log.error(f"Error getting top stocks for sector {sector}: {e}")
            return []

# Global sector analyzer instance
sector_analyzer = SectorAnalyzer()

def analyze_sector_performance(sector: str) -> SectorAnalysis:
    """Main function to analyze sector performance."""
    return sector_analyzer.analyze_sector(sector)

def compare_all_sectors() -> Dict[str, Any]:
    """Main function to compare all sectors."""
    return sector_analyzer.compare_sectors()

def get_sector_top_stocks(sector: str, count: int = 10) -> List[Dict[str, Any]]:
    """Main function to get top stocks in a sector."""
    return sector_analyzer.get_top_stocks_by_sector(sector, count)
