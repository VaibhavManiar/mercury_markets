"""Live data collector using Zerodha Kite WebSocket API."""

import asyncio
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable
from app.config import get_settings
from app.storage.vectors import add_documents
from app.storage.models import TickRecord, get_kv_store

log = logging.getLogger("live_collector")

class ZerodhaLiveCollector:
    """Collects live market data from Zerodha and embeds into vector store."""
    
    def __init__(self):
        self.settings = get_settings()
        self.kv_store = get_kv_store()
        self.is_running = False
        self.last_tick_times: Dict[str, datetime] = {}
        self.tick_buffer: List[TickRecord] = []
        self.buffer_size = 100
        
    def _get_instrument_tokens(self) -> Dict[str, int]:
        """Get instrument tokens for watchlist symbols."""
        # This would typically load from Kite instruments CSV
        # For demo purposes, using mock tokens
        mock_tokens = {}
        for i, symbol in enumerate(self.settings.watchlist):
            mock_tokens[symbol] = 100000 + i  # Mock instrument tokens
        
        # In production, you'd load from:
        # instruments = kite.instruments()
        # and create mapping from tradingsymbol to instrument_token
        
        return mock_tokens
    
    async def _connect_websocket(self, instrument_tokens: List[int], on_tick_callback: Callable):
        """Connect to Zerodha WebSocket and stream data."""
        try:
            from kiteconnect import KiteTicker
            
            if not all([self.settings.kite_api_key, self.settings.kite_access_token]):
                log.error("Kite API key and access token are required for live data")
                return
            
            kws = KiteTicker(self.settings.kite_api_key, self.settings.kite_access_token)
            
            def on_ticks(ws, ticks):
                """Handle incoming ticks."""
                asyncio.create_task(on_tick_callback(ticks))
            
            def on_connect(ws, response):
                """Handle WebSocket connection."""
                log.info(f"Connected to Kite WebSocket: {response}")
                ws.subscribe(instrument_tokens)
                ws.set_mode(ws.MODE_FULL, instrument_tokens)
            
            def on_close(ws, code, reason):
                """Handle WebSocket disconnection."""
                log.warning(f"WebSocket closed: {code} - {reason}")
            
            def on_error(ws, code, reason):
                """Handle WebSocket errors."""
                log.error(f"WebSocket error: {code} - {reason}")
            
            kws.on_ticks = on_ticks
            kws.on_connect = on_connect
            kws.on_close = on_close
            kws.on_error = on_error
            
            # Run WebSocket in executor since it's blocking
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, kws.connect)
            
        except ImportError:
            log.error("pykiteconnect not installed. Install with: pip install pykiteconnect")
            # Fallback to mock data for demo
            await self._mock_tick_generator(on_tick_callback)
        except Exception as e:
            log.error(f"Failed to connect to Kite WebSocket: {e}")
            # Fallback to mock data
            await self._mock_tick_generator(on_tick_callback)
    
    async def _mock_tick_generator(self, on_tick_callback: Callable):
        """Generate mock tick data for demo purposes."""
        log.info("Using mock data generator (no Kite connection)")
        
        import random
        base_prices = {symbol: 100 + i * 50 for i, symbol in enumerate(self.settings.watchlist)}
        
        while self.is_running:
            mock_ticks = []
            for symbol in self.settings.watchlist:
                # Generate realistic price movement
                current_price = base_prices[symbol]
                change = random.uniform(-0.02, 0.02)  # ±2% change
                new_price = current_price * (1 + change)
                base_prices[symbol] = new_price
                
                mock_tick = {
                    'tradingsymbol': symbol,
                    'last_price': round(new_price, 2),
                    'timestamp': datetime.now(),
                    'volume': random.randint(1000, 100000),
                    'change': round(new_price - current_price, 2),
                    'change_percent': round(change * 100, 2),
                    'ohlc': {
                        'open': round(current_price * 0.99, 2),
                        'high': round(new_price * 1.01, 2),
                        'low': round(new_price * 0.99, 2),
                        'close': round(new_price, 2)
                    }
                }
                mock_ticks.append(mock_tick)
            
            await on_tick_callback(mock_ticks)
            await asyncio.sleep(2)  # Generate ticks every 2 seconds
    
    async def _process_ticks(self, ticks: List[Dict[str, Any]]):
        """Process incoming ticks and add to vector store."""
        try:
            current_time = datetime.now()
            processed_ticks = []
            
            for tick in ticks:
                symbol = tick.get('tradingsymbol', tick.get('instrument_token', 'UNKNOWN'))
                last_price = tick.get('last_price', 0)
                
                if not symbol or not last_price:
                    continue
                
                # Rate limiting: only process if significant time has passed
                last_time = self.last_tick_times.get(symbol)
                if last_time and (current_time - last_time).total_seconds() < 5:
                    continue  # Skip if less than 5 seconds since last tick
                
                self.last_tick_times[symbol] = current_time
                
                # Create tick record
                tick_record = TickRecord(
                    symbol=symbol,
                    last_price=last_price,
                    timestamp=current_time,
                    volume=tick.get('volume'),
                    change=tick.get('change'),
                    change_percent=tick.get('change_percent'),
                    open_price=tick.get('ohlc', {}).get('open'),
                    high_price=tick.get('ohlc', {}).get('high'),
                    low_price=tick.get('ohlc', {}).get('low')
                )
                
                processed_ticks.append(tick_record)
                self.tick_buffer.append(tick_record)
            
            # Process buffer when full
            if len(self.tick_buffer) >= self.buffer_size:
                await self._flush_tick_buffer()
            
            # Store latest prices in KV store
            for tick_record in processed_ticks:
                self.kv_store.set(f"latest_price:{tick_record.symbol}", {
                    'price': tick_record.last_price,
                    'timestamp': tick_record.timestamp.isoformat(),
                    'change_percent': tick_record.change_percent
                })
            
            if processed_ticks:
                log.info(f"Processed {len(processed_ticks)} ticks")
                
        except Exception as e:
            log.error(f"Error processing ticks: {e}")
    
    async def _flush_tick_buffer(self):
        """Flush tick buffer to vector store."""
        if not self.tick_buffer:
            return
        
        try:
            # Create documents for vector store
            doc_ids = []
            texts = []
            metadata = []
            
            for tick in self.tick_buffer:
                doc_id = f"tick:{tick.symbol}:{tick.timestamp.isoformat()}"
                
                # Create text representation for embedding
                text = (f"LIVE TICK {tick.symbol} price {tick.last_price} "
                       f"change {tick.change_percent or 0:.2f}% "
                       f"volume {tick.volume or 0} at {tick.timestamp.strftime('%H:%M:%S')}")
                
                meta = {
                    'type': 'tick',
                    'symbol': tick.symbol,
                    'price': tick.last_price,
                    'timestamp': tick.timestamp.isoformat(),
                    'change_percent': tick.change_percent,
                    'volume': tick.volume
                }
                
                doc_ids.append(doc_id)
                texts.append(text)
                metadata.append(meta)
            
            # Add to vector store
            add_documents(doc_ids, texts, metadata)
            
            # Clear buffer
            self.tick_buffer.clear()
            
            log.info(f"Flushed {len(doc_ids)} ticks to vector store")
            
        except Exception as e:
            log.error(f"Error flushing tick buffer: {e}")
    
    async def start(self, stop_event: asyncio.Event):
        """Start the live data collection."""
        log.info("Starting live data collector")
        self.is_running = True
        
        try:
            # Get instrument tokens
            symbol_to_token = self._get_instrument_tokens()
            instrument_tokens = list(symbol_to_token.values())
            
            log.info(f"Monitoring {len(instrument_tokens)} instruments: {list(symbol_to_token.keys())}")
            
            # Start WebSocket connection
            await self._connect_websocket(instrument_tokens, self._process_ticks)
            
        except Exception as e:
            log.error(f"Error in live data collector: {e}")
        finally:
            self.is_running = False
            # Flush any remaining ticks
            if self.tick_buffer:
                await self._flush_tick_buffer()

# Global collector instance
live_collector = ZerodhaLiveCollector()

async def live_loop(stop_event: asyncio.Event):
    """Main live data collection loop."""
    try:
        await live_collector.start(stop_event)
    except Exception as e:
        log.error(f"Live collector loop error: {e}")
    finally:
        log.info("Live data collector stopped")
