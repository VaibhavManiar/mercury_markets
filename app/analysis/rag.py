"""RAG (Retrieval-Augmented Generation) analysis module."""

import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

from app.storage.vectors import search_documents, get_vector_store
from app.config import get_settings
from app.schemas import RAGResult, RAGResponse
from app.utils.parsing import categorize_news_sentiment, extract_numbers_and_percentages

log = logging.getLogger("rag_analysis")

class RAGAnalyzer:
    """Retrieval-Augmented Generation analyzer for market data."""
    
    def __init__(self):
        self.settings = get_settings()
        self.vector_store = get_vector_store()
    
    def search_market_data(self, query: str, max_results: int = 8, 
                          include_ticks: bool = True, include_news: bool = True,
                          time_filter_hours: Optional[int] = None) -> List[RAGResult]:
        """Search for relevant market data using vector similarity."""
        try:
            # Prepare filters
            filters = {}
            if time_filter_hours:
                cutoff_time = datetime.now() - timedelta(hours=time_filter_hours)
                # Note: This would need to be implemented in the vector store search
                # For now, we'll filter results after retrieval
            
            # Search vector store
            results = search_documents(query, k=max_results * 2)  # Get more results to filter
            
            # Process and filter results
            processed_results = []
            for doc_id, score, metadata in results:
                try:
                    # Apply type filters
                    doc_type = metadata.get('type', 'unknown')
                    if not include_ticks and doc_type == 'tick':
                        continue
                    if not include_news and doc_type == 'news':
                        continue
                    
                    # Apply time filter
                    if time_filter_hours and 'timestamp' in metadata:
                        doc_time = datetime.fromisoformat(metadata['timestamp'])
                        if doc_time < cutoff_time:
                            continue
                    
                    # Create content based on type
                    content = self._create_content_from_metadata(doc_id, metadata, doc_type)
                    
                    rag_result = RAGResult(
                        doc_id=doc_id,
                        content=content,
                        score=score,
                        source_type=doc_type
                    )
                    processed_results.append(rag_result)
                    
                    if len(processed_results) >= max_results:
                        break
                        
                except Exception as e:
                    log.warning(f"Error processing search result {doc_id}: {e}")
                    continue
            
            return processed_results
            
        except Exception as e:
            log.error(f"Error in RAG search: {e}")
            return []
    
    def _create_content_from_metadata(self, doc_id: str, metadata: Dict[str, Any], doc_type: str) -> str:
        """Create readable content from document metadata."""
        try:
            if doc_type == 'tick':
                symbol = metadata.get('symbol', 'Unknown')
                price = metadata.get('price', 0)
                change_pct = metadata.get('change_percent', 0)
                timestamp = metadata.get('timestamp', '')
                return f"Live data: {symbol} traded at ₹{price:.2f} ({change_pct:+.2f}%) at {timestamp}"
            
            elif doc_type == 'news':
                source = metadata.get('source', 'Unknown')
                symbols = metadata.get('symbols_mentioned', [])
                timestamp = metadata.get('timestamp', '')
                url = metadata.get('url', '')
                
                # Extract title from doc_id or metadata if available
                title = "News article"  # Would need to store title in metadata
                content = f"News from {source}: {title}"
                if symbols:
                    content += f" (mentions: {', '.join(symbols)})"
                content += f" - {timestamp}"
                return content
            
            elif doc_type == 'nse_quote':
                symbol = metadata.get('symbol', 'Unknown')
                price = metadata.get('price', 0)
                change_pct = metadata.get('change_percent', 0)
                timestamp = metadata.get('timestamp', '')
                return f"NSE quote: {symbol} at ₹{price:.2f} ({change_pct:+.2f}%) - {timestamp}"
            
            else:
                return f"Document {doc_id}: {str(metadata)}"
                
        except Exception as e:
            log.warning(f"Error creating content for {doc_id}: {e}")
            return f"Document {doc_id}"
    
    def analyze_symbol_sentiment(self, symbol: str, hours_back: int = 24) -> Dict[str, Any]:
        """Analyze sentiment for a specific symbol based on recent news."""
        try:
            # Search for symbol-specific news
            query = f"news about {symbol} stock market"
            results = self.search_market_data(
                query=query,
                max_results=20,
                include_ticks=False,
                include_news=True,
                time_filter_hours=hours_back
            )
            
            if not results:
                return {
                    'symbol': symbol,
                    'sentiment': 'neutral',
                    'confidence': 0.0,
                    'news_count': 0,
                    'summary': 'No recent news found'
                }
            
            # Analyze sentiment from news content
            sentiments = []
            positive_count = 0
            negative_count = 0
            neutral_count = 0
            
            for result in results:
                sentiment = categorize_news_sentiment(result.content)
                sentiments.append(sentiment)
                
                if sentiment == 'positive':
                    positive_count += 1
                elif sentiment == 'negative':
                    negative_count += 1
                else:
                    neutral_count += 1
            
            total_news = len(results)
            
            # Determine overall sentiment
            if positive_count > negative_count:
                overall_sentiment = 'positive'
                confidence = positive_count / total_news
            elif negative_count > positive_count:
                overall_sentiment = 'negative'
                confidence = negative_count / total_news
            else:
                overall_sentiment = 'neutral'
                confidence = max(positive_count, negative_count, neutral_count) / total_news
            
            return {
                'symbol': symbol,
                'sentiment': overall_sentiment,
                'confidence': confidence,
                'news_count': total_news,
                'positive_count': positive_count,
                'negative_count': negative_count,
                'neutral_count': neutral_count,
                'summary': f"Analyzed {total_news} news items: {positive_count} positive, {negative_count} negative, {neutral_count} neutral"
            }
            
        except Exception as e:
            log.error(f"Error analyzing sentiment for {symbol}: {e}")
            return {
                'symbol': symbol,
                'sentiment': 'neutral',
                'confidence': 0.0,
                'news_count': 0,
                'summary': f'Error analyzing sentiment: {str(e)}'
            }
    
    def get_market_context(self, query: str, max_results: int = 10) -> Dict[str, Any]:
        """Get comprehensive market context for a query."""
        try:
            # Search for relevant data
            results = self.search_market_data(query, max_results=max_results)
            
            if not results:
                return {
                    'query': query,
                    'context': 'No relevant market data found',
                    'data_points': 0,
                    'sources': []
                }
            
            # Categorize results by type
            ticks = [r for r in results if r.source_type == 'tick']
            news = [r for r in results if r.source_type == 'news']
            quotes = [r for r in results if r.source_type == 'nse_quote']
            
            # Extract key information
            mentioned_symbols = set()
            for result in results:
                # Extract symbols from content
                for symbol in self.settings.watchlist:
                    if symbol in result.content.upper():
                        mentioned_symbols.add(symbol)
            
            # Create summary
            context_parts = []
            if ticks:
                context_parts.append(f"{len(ticks)} live market updates")
            if news:
                context_parts.append(f"{len(news)} news articles")
            if quotes:
                context_parts.append(f"{len(quotes)} NSE quotes")
            
            context = f"Found {', '.join(context_parts)} related to your query."
            if mentioned_symbols:
                context += f" Symbols mentioned: {', '.join(sorted(mentioned_symbols))}"
            
            return {
                'query': query,
                'context': context,
                'data_points': len(results),
                'sources': [r.source_type for r in results],
                'mentioned_symbols': list(mentioned_symbols),
                'results': [
                    {
                        'content': r.content,
                        'source_type': r.source_type,
                        'relevance_score': r.score
                    }
                    for r in results[:5]  # Top 5 results
                ]
            }
            
        except Exception as e:
            log.error(f"Error getting market context: {e}")
            return {
                'query': query,
                'context': f'Error retrieving market context: {str(e)}',
                'data_points': 0,
                'sources': []
            }
    
    def compare_symbols(self, symbols: List[str], hours_back: int = 24) -> Dict[str, Any]:
        """Compare multiple symbols based on recent data."""
        try:
            symbol_data = {}
            
            for symbol in symbols:
                # Get recent data for each symbol
                query = f"{symbol} price movement trading"
                results = self.search_market_data(
                    query=query,
                    max_results=10,
                    time_filter_hours=hours_back
                )
                
                # Analyze sentiment
                sentiment_data = self.analyze_symbol_sentiment(symbol, hours_back)
                
                # Extract price information from results
                prices = []
                for result in results:
                    if result.source_type in ['tick', 'nse_quote']:
                        # Extract price from content
                        import re
                        price_match = re.search(r'₹([\d,]+(?:\.\d+)?)', result.content)
                        if price_match:
                            try:
                                price = float(price_match.group(1).replace(',', ''))
                                prices.append(price)
                            except ValueError:
                                continue
                
                current_price = prices[-1] if prices else None
                price_change = None
                if len(prices) >= 2:
                    price_change = ((prices[-1] - prices[0]) / prices[0]) * 100
                
                symbol_data[symbol] = {
                    'current_price': current_price,
                    'price_change_percent': price_change,
                    'sentiment': sentiment_data['sentiment'],
                    'sentiment_confidence': sentiment_data['confidence'],
                    'news_count': sentiment_data['news_count'],
                    'data_points': len(results)
                }
            
            # Rank symbols
            ranked_symbols = []
            for symbol, data in symbol_data.items():
                score = 0
                
                # Price performance (if available)
                if data['price_change_percent'] is not None:
                    score += data['price_change_percent'] * 0.4
                
                # Sentiment score
                if data['sentiment'] == 'positive':
                    score += data['sentiment_confidence'] * 30
                elif data['sentiment'] == 'negative':
                    score -= data['sentiment_confidence'] * 30
                
                # News activity (more news = more interest)
                score += min(data['news_count'] * 2, 20)
                
                ranked_symbols.append((symbol, score, data))
            
            # Sort by score
            ranked_symbols.sort(key=lambda x: x[1], reverse=True)
            
            return {
                'comparison_period_hours': hours_back,
                'symbols_analyzed': len(symbols),
                'ranking': [
                    {
                        'symbol': symbol,
                        'rank': i + 1,
                        'score': score,
                        'data': data
                    }
                    for i, (symbol, score, data) in enumerate(ranked_symbols)
                ],
                'summary': f"Analyzed {len(symbols)} symbols over {hours_back} hours. Top performer: {ranked_symbols[0][0] if ranked_symbols else 'None'}"
            }
            
        except Exception as e:
            log.error(f"Error comparing symbols: {e}")
            return {
                'comparison_period_hours': hours_back,
                'symbols_analyzed': len(symbols),
                'ranking': [],
                'summary': f'Error comparing symbols: {str(e)}'
            }

# Global RAG analyzer instance
rag_analyzer = RAGAnalyzer()

def search_market_intelligence(query: str, max_results: int = 8) -> RAGResponse:
    """Main function to search market intelligence."""
    try:
        results = rag_analyzer.search_market_data(query, max_results)
        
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
            query=query,
            results=results,
            summary=summary
        )
        
    except Exception as e:
        log.error(f"Error in market intelligence search: {e}")
        return RAGResponse(
            query=query,
            results=[],
            summary=f"Error retrieving market intelligence: {str(e)}"
        )
