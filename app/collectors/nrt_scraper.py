"""Near real-time data collector for news, articles, and NSE quotes."""

import asyncio
import httpx
import time
import logging
import re
import hashlib
from datetime import datetime
from typing import List, Tuple, Dict, Any, Optional
from bs4 import BeautifulSoup
from tenacity import retry, wait_exponential, stop_after_attempt

from app.config import get_settings
from app.storage.vectors import add_documents
from app.storage.models import NewsRecord, NSEQuoteRecord, get_kv_store
from app.utils.parsing import clean_text, extract_symbols_from_text

log = logging.getLogger("nrt_collector")

class NearRealTimeCollector:
    """Collects news, articles, and NSE quotes for market analysis."""
    
    def __init__(self):
        self.settings = get_settings()
        self.kv_store = get_kv_store()
        self.headers = {
            "User-Agent": self.settings.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        }
        
        # URL templates
        self.moneycontrol_base = "https://www.moneycontrol.com/"
        self.et_markets_base = "https://economictimes.indiatimes.com/markets"
        self.nse_quote_template = "https://www.nseindia.com/get-quotes/equity?symbol={symbol}"
        
        # Track processed URLs to avoid duplicates
        self.processed_urls = set()
        self.news_buffer = []
        self.buffer_size = 50
    
    @retry(wait=wait_exponential(multiplier=1, min=2, max=30), stop=stop_after_attempt(3))
    async def _fetch_url(self, client: httpx.AsyncClient, url: str) -> str:
        """Fetch URL content with retry logic."""
        try:
            response = await client.get(url, headers=self.headers, timeout=30, follow_redirects=True)
            response.raise_for_status()
            return response.text
        except httpx.HTTPStatusError as e:
            log.warning(f"HTTP error {e.response.status_code} for {url}")
            raise
        except Exception as e:
            log.warning(f"Request failed for {url}: {e}")
            raise
    
    def _extract_moneycontrol_news(self, html: str, base_url: str) -> List[Tuple[str, str, str]]:
        """Extract news items from Moneycontrol homepage."""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            news_items = []
            
            # Look for news links in various sections
            selectors = [
                'a[href*="/news/"]',
                '.news_list a',
                '.topnews a',
                '.latest_news a'
            ]
            
            for selector in selectors:
                links = soup.select(selector)
                for link in links:
                    title = link.get_text(strip=True)
                    href = link.get('href', '')
                    
                    if not title or len(title) < 10:
                        continue
                    
                    # Make URL absolute
                    if href.startswith('/'):
                        full_url = base_url.rstrip('/') + href
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        continue
                    
                    # Filter relevant financial news
                    if any(keyword in title.lower() for keyword in 
                          ['stock', 'share', 'market', 'nse', 'bse', 'trading', 'investor', 'earnings']):
                        news_items.append((title, full_url, 'moneycontrol'))
            
            return list(set(news_items))[:20]  # Remove duplicates and limit
            
        except Exception as e:
            log.error(f"Error extracting Moneycontrol news: {e}")
            return []
    
    def _extract_et_markets_news(self, html: str, base_url: str) -> List[Tuple[str, str, str]]:
        """Extract news items from Economic Times Markets."""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            news_items = []
            
            # ET Markets specific selectors
            selectors = [
                'a[href*="/markets/"]',
                'a[href*="/stocks/"]',
                '.story-title a',
                '.news-list a'
            ]
            
            for selector in selectors:
                links = soup.select(selector)
                for link in links:
                    title = link.get_text(strip=True)
                    href = link.get('href', '')
                    
                    if not title or len(title) < 10:
                        continue
                    
                    # Make URL absolute
                    if href.startswith('/'):
                        full_url = "https://economictimes.indiatimes.com" + href
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        continue
                    
                    news_items.append((title, full_url, 'economic_times'))
            
            return list(set(news_items))[:20]  # Remove duplicates and limit
            
        except Exception as e:
            log.error(f"Error extracting ET Markets news: {e}")
            return []
    
    def _extract_nse_quote_data(self, html: str, symbol: str) -> Optional[NSEQuoteRecord]:
        """Extract quote data from NSE page."""
        try:
            # NSE pages often have JSON data embedded
            # Look for price patterns in the HTML
            
            price_patterns = [
                r'"lastPrice"\s*:\s*"?([0-9,]+\.?[0-9]*)"?',
                r'"ltp"\s*:\s*"?([0-9,]+\.?[0-9]*)"?',
                r'lastPrice["\']?\s*:\s*["\']?([0-9,]+\.?[0-9]*)["\']?'
            ]
            
            change_patterns = [
                r'"pChange"\s*:\s*"?([-+]?[0-9]+\.?[0-9]*)"?',
                r'"change"\s*:\s*"?([-+]?[0-9]+\.?[0-9]*)"?'
            ]
            
            last_price = None
            change_percent = None
            
            for pattern in price_patterns:
                match = re.search(pattern, html, re.IGNORECASE)
                if match:
                    try:
                        last_price = float(match.group(1).replace(',', ''))
                        break
                    except ValueError:
                        continue
            
            for pattern in change_patterns:
                match = re.search(pattern, html, re.IGNORECASE)
                if match:
                    try:
                        change_percent = float(match.group(1))
                        break
                    except ValueError:
                        continue
            
            if last_price is not None:
                return NSEQuoteRecord(
                    symbol=symbol,
                    last_price=last_price,
                    change_percent=change_percent or 0.0,
                    timestamp=datetime.now()
                )
            
            return None
            
        except Exception as e:
            log.error(f"Error extracting NSE quote for {symbol}: {e}")
            return None
    
    async def _collect_news_data(self, client: httpx.AsyncClient) -> List[NewsRecord]:
        """Collect news from various sources."""
        news_records = []
        current_time = datetime.now()
        
        # Collect from Moneycontrol
        try:
            html = await self._fetch_url(client, self.moneycontrol_base)
            news_items = self._extract_moneycontrol_news(html, self.moneycontrol_base)
            
            for title, url, source in news_items:
                url_hash = hashlib.md5(url.encode()).hexdigest()
                if url_hash not in self.processed_urls:
                    self.processed_urls.add(url_hash)
                    
                    # Extract symbols mentioned in title
                    symbols = extract_symbols_from_text(title, self.settings.watchlist)
                    
                    news_record = NewsRecord(
                        title=title,
                        url=url,
                        source=source,
                        timestamp=current_time,
                        symbols_mentioned=symbols
                    )
                    news_records.append(news_record)
            
            log.info(f"Collected {len(news_items)} news items from Moneycontrol")
            
        except Exception as e:
            log.warning(f"Failed to collect Moneycontrol news: {e}")
        
        # Add delay between requests
        await asyncio.sleep(self.settings.request_delay_sec)
        
        # Collect from Economic Times Markets
        try:
            html = await self._fetch_url(client, self.et_markets_base)
            news_items = self._extract_et_markets_news(html, self.et_markets_base)
            
            for title, url, source in news_items:
                url_hash = hashlib.md5(url.encode()).hexdigest()
                if url_hash not in self.processed_urls:
                    self.processed_urls.add(url_hash)
                    
                    # Extract symbols mentioned in title
                    symbols = extract_symbols_from_text(title, self.settings.watchlist)
                    
                    news_record = NewsRecord(
                        title=title,
                        url=url,
                        source=source,
                        timestamp=current_time,
                        symbols_mentioned=symbols
                    )
                    news_records.append(news_record)
            
            log.info(f"Collected {len(news_items)} news items from Economic Times")
            
        except Exception as e:
            log.warning(f"Failed to collect ET Markets news: {e}")
        
        return news_records
    
    async def _collect_nse_quotes(self, client: httpx.AsyncClient) -> List[NSEQuoteRecord]:
        """Collect NSE quotes for watchlist symbols."""
        quote_records = []
        
        for symbol in self.settings.watchlist:
            try:
                await asyncio.sleep(1)  # Rate limiting
                url = self.nse_quote_template.format(symbol=symbol)
                html = await self._fetch_url(client, url)
                
                quote_record = self._extract_nse_quote_data(html, symbol)
                if quote_record:
                    quote_records.append(quote_record)
                    
                    # Store in KV store
                    self.kv_store.set(f"nse_quote:{symbol}", quote_record.to_dict())
                
            except Exception as e:
                log.warning(f"Failed to collect NSE quote for {symbol}: {e}")
        
        log.info(f"Collected {len(quote_records)} NSE quotes")
        return quote_records
    
    async def _process_and_embed_data(self, news_records: List[NewsRecord], quote_records: List[NSEQuoteRecord]):
        """Process collected data and add to vector store."""
        try:
            doc_ids = []
            texts = []
            metadata = []
            
            # Process news records
            for news in news_records:
                doc_id = f"news:{news.source}:{hashlib.md5(news.url.encode()).hexdigest()}"
                
                # Create embedding text
                text = clean_text(f"NEWS {news.source.upper()}: {news.title}")
                if news.symbols_mentioned:
                    text += f" [Symbols: {', '.join(news.symbols_mentioned)}]"
                
                meta = {
                    'type': 'news',
                    'source': news.source,
                    'url': news.url,
                    'timestamp': news.timestamp.isoformat(),
                    'symbols_mentioned': news.symbols_mentioned or []
                }
                
                doc_ids.append(doc_id)
                texts.append(text)
                metadata.append(meta)
                
                # Add to buffer
                self.news_buffer.append(news)
            
            # Process NSE quote records
            for quote in quote_records:
                doc_id = f"nse_quote:{quote.symbol}:{int(quote.timestamp.timestamp())}"
                
                # Create embedding text
                text = (f"NSE QUOTE {quote.symbol} price {quote.last_price} "
                       f"change {quote.change_percent:.2f}% at {quote.timestamp.strftime('%H:%M:%S')}")
                
                meta = {
                    'type': 'nse_quote',
                    'symbol': quote.symbol,
                    'price': quote.last_price,
                    'change_percent': quote.change_percent,
                    'timestamp': quote.timestamp.isoformat()
                }
                
                doc_ids.append(doc_id)
                texts.append(text)
                metadata.append(meta)
            
            # Add to vector store
            if doc_ids:
                add_documents(doc_ids, texts, metadata)
                log.info(f"Added {len(doc_ids)} documents to vector store")
            
            # Flush news buffer if full
            if len(self.news_buffer) >= self.buffer_size:
                self.news_buffer.clear()
                log.info("Flushed news buffer")
            
        except Exception as e:
            log.error(f"Error processing and embedding data: {e}")
    
    async def run_collection_cycle(self):
        """Run one complete data collection cycle."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Collect news data
                news_records = await self._collect_news_data(client)
                
                # Collect NSE quotes
                quote_records = await self._collect_nse_quotes(client)
                
                # Process and embed data
                await self._process_and_embed_data(news_records, quote_records)
                
                log.info(f"Collection cycle completed: {len(news_records)} news, {len(quote_records)} quotes")
                
        except Exception as e:
            log.error(f"Error in collection cycle: {e}")

# Global collector instance
nrt_collector = NearRealTimeCollector()

async def nrt_loop(stop_event: asyncio.Event):
    """Main near real-time data collection loop."""
    log.info("Starting near real-time data collector")
    
    try:
        while not stop_event.is_set():
            start_time = time.time()
            
            # Run collection cycle
            await nrt_collector.run_collection_cycle()
            
            # Calculate wait time
            cycle_time = time.time() - start_time
            wait_time = max(0, nrt_collector.settings.nrt_interval_sec - cycle_time)
            
            log.info(f"Collection cycle took {cycle_time:.1f}s, waiting {wait_time:.1f}s")
            
            # Wait for next cycle or stop event
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=wait_time)
                break  # Stop event was set
            except asyncio.TimeoutError:
                continue  # Timeout reached, continue with next cycle
                
    except Exception as e:
        log.error(f"NRT collector loop error: {e}")
    finally:
        log.info("Near real-time data collector stopped")
