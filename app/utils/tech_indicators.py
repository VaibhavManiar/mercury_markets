"""Technical analysis indicators and utilities."""

import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional, Tuple

def simple_moving_average(data: pd.Series, period: int) -> pd.Series:
    """Calculate Simple Moving Average (SMA)."""
    return data.rolling(window=period, min_periods=period).mean()

def exponential_moving_average(data: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average (EMA)."""
    return data.ewm(span=period, adjust=False).mean()

def relative_strength_index(data: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Relative Strength Index (RSI)."""
    delta = data.diff()
    
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    
    # Handle division by zero
    rs = avg_gain / (avg_loss + 1e-10)
    rsi = 100 - (100 / (1 + rs))
    
    return rsi

def bollinger_bands(data: pd.Series, period: int = 20, std_dev: float = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate Bollinger Bands."""
    sma = simple_moving_average(data, period)
    std = data.rolling(window=period, min_periods=period).std()
    
    upper_band = sma + (std * std_dev)
    lower_band = sma - (std * std_dev)
    
    return upper_band, sma, lower_band

def macd(data: pd.Series, fast_period: int = 12, slow_period: int = 26, signal_period: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate MACD (Moving Average Convergence Divergence)."""
    ema_fast = exponential_moving_average(data, fast_period)
    ema_slow = exponential_moving_average(data, slow_period)
    
    macd_line = ema_fast - ema_slow
    signal_line = exponential_moving_average(macd_line, signal_period)
    histogram = macd_line - signal_line
    
    return macd_line, signal_line, histogram

def stochastic_oscillator(high: pd.Series, low: pd.Series, close: pd.Series, k_period: int = 14, d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
    """Calculate Stochastic Oscillator."""
    lowest_low = low.rolling(window=k_period, min_periods=k_period).min()
    highest_high = high.rolling(window=k_period, min_periods=k_period).max()
    
    k_percent = 100 * ((close - lowest_low) / (highest_high - lowest_low + 1e-10))
    d_percent = k_percent.rolling(window=d_period, min_periods=d_period).mean()
    
    return k_percent, d_percent

def average_true_range(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Average True Range (ATR)."""
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = true_range.rolling(window=period, min_periods=period).mean()
    
    return atr

def volume_weighted_average_price(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
    """Calculate Volume Weighted Average Price (VWAP)."""
    typical_price = (high + low + close) / 3
    return (typical_price * volume).cumsum() / volume.cumsum()

def calculate_volatility(data: pd.Series, period: int = 20) -> pd.Series:
    """Calculate rolling volatility (standard deviation)."""
    returns = data.pct_change()
    return returns.rolling(window=period, min_periods=period).std() * np.sqrt(252)  # Annualized

def support_resistance_levels(data: pd.Series, window: int = 20) -> Dict[str, List[float]]:
    """Identify support and resistance levels using local extrema."""
    # Find local maxima (resistance)
    resistance = []
    for i in range(window, len(data) - window):
        if data.iloc[i] == data.iloc[i-window:i+window+1].max():
            resistance.append(data.iloc[i])
    
    # Find local minima (support)
    support = []
    for i in range(window, len(data) - window):
        if data.iloc[i] == data.iloc[i-window:i+window+1].min():
            support.append(data.iloc[i])
    
    return {
        'support': sorted(list(set(support))),
        'resistance': sorted(list(set(resistance)), reverse=True)
    }

def fibonacci_retracement(high: float, low: float) -> Dict[str, float]:
    """Calculate Fibonacci retracement levels."""
    diff = high - low
    levels = {
        '0%': high,
        '23.6%': high - 0.236 * diff,
        '38.2%': high - 0.382 * diff,
        '50%': high - 0.5 * diff,
        '61.8%': high - 0.618 * diff,
        '78.6%': high - 0.786 * diff,
        '100%': low
    }
    return levels

def detect_chart_patterns(data: pd.Series, window: int = 20) -> List[str]:
    """Detect basic chart patterns."""
    patterns = []
    
    if len(data) < window * 2:
        return patterns
    
    recent_data = data.tail(window)
    sma_short = simple_moving_average(data, 10).tail(window)
    sma_long = simple_moving_average(data, 20).tail(window)
    
    # Golden Cross
    if (sma_short.iloc[-1] > sma_long.iloc[-1] and 
        sma_short.iloc[-2] <= sma_long.iloc[-2]):
        patterns.append("Golden Cross")
    
    # Death Cross
    if (sma_short.iloc[-1] < sma_long.iloc[-1] and 
        sma_short.iloc[-2] >= sma_long.iloc[-2]):
        patterns.append("Death Cross")
    
    # Uptrend
    if recent_data.iloc[-1] > recent_data.iloc[0] and sma_short.iloc[-1] > sma_long.iloc[-1]:
        patterns.append("Uptrend")
    
    # Downtrend
    if recent_data.iloc[-1] < recent_data.iloc[0] and sma_short.iloc[-1] < sma_long.iloc[-1]:
        patterns.append("Downtrend")
    
    # Consolidation
    volatility = recent_data.std()
    mean_price = recent_data.mean()
    if volatility < mean_price * 0.02:  # Less than 2% volatility
        patterns.append("Consolidation")
    
    return patterns

def calculate_all_indicators(ohlcv_data: pd.DataFrame) -> Dict[str, Any]:
    """Calculate all technical indicators for OHLCV data."""
    if ohlcv_data.empty or len(ohlcv_data) < 26:
        return {}
    
    high = ohlcv_data['high']
    low = ohlcv_data['low']
    close = ohlcv_data['close']
    volume = ohlcv_data.get('volume', pd.Series([0] * len(ohlcv_data)))
    
    indicators = {}
    
    try:
        # Moving Averages
        indicators['sma_20'] = simple_moving_average(close, 20).iloc[-1] if len(close) >= 20 else None
        indicators['sma_50'] = simple_moving_average(close, 50).iloc[-1] if len(close) >= 50 else None
        indicators['ema_12'] = exponential_moving_average(close, 12).iloc[-1] if len(close) >= 12 else None
        indicators['ema_26'] = exponential_moving_average(close, 26).iloc[-1] if len(close) >= 26 else None
        
        # RSI
        rsi_series = relative_strength_index(close, 14)
        indicators['rsi'] = rsi_series.iloc[-1] if not rsi_series.empty else None
        
        # MACD
        macd_line, signal_line, histogram = macd(close)
        indicators['macd'] = macd_line.iloc[-1] if not macd_line.empty else None
        indicators['macd_signal'] = signal_line.iloc[-1] if not signal_line.empty else None
        indicators['macd_histogram'] = histogram.iloc[-1] if not histogram.empty else None
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = bollinger_bands(close, 20, 2)
        indicators['bb_upper'] = bb_upper.iloc[-1] if not bb_upper.empty else None
        indicators['bb_middle'] = bb_middle.iloc[-1] if not bb_middle.empty else None
        indicators['bb_lower'] = bb_lower.iloc[-1] if not bb_lower.empty else None
        
        # Volatility
        vol_series = calculate_volatility(close, 20)
        indicators['volatility'] = vol_series.iloc[-1] if not vol_series.empty else None
        
        # Current price position
        current_price = close.iloc[-1]
        indicators['current_price'] = current_price
        
        # Support/Resistance
        sr_levels = support_resistance_levels(close, 10)
        indicators['support_levels'] = sr_levels['support'][-3:] if sr_levels['support'] else []
        indicators['resistance_levels'] = sr_levels['resistance'][:3] if sr_levels['resistance'] else []
        
        # Chart patterns
        indicators['patterns'] = detect_chart_patterns(close, 20)
        
        # Price change
        if len(close) >= 2:
            indicators['price_change'] = (close.iloc[-1] - close.iloc[-2]) / close.iloc[-2] * 100
        
    except Exception as e:
        print(f"Error calculating indicators: {e}")
    
    return indicators

def generate_technical_signals(indicators: Dict[str, Any]) -> Dict[str, str]:
    """Generate buy/sell/hold signals based on technical indicators."""
    signals = {}
    
    try:
        # RSI signals
        rsi = indicators.get('rsi')
        if rsi is not None:
            if rsi < 30:
                signals['rsi'] = 'BUY'
            elif rsi > 70:
                signals['rsi'] = 'SELL'
            else:
                signals['rsi'] = 'HOLD'
        
        # MACD signals
        macd = indicators.get('macd')
        macd_signal = indicators.get('macd_signal')
        if macd is not None and macd_signal is not None:
            if macd > macd_signal:
                signals['macd'] = 'BUY'
            else:
                signals['macd'] = 'SELL'
        
        # Moving Average signals
        sma_20 = indicators.get('sma_20')
        sma_50 = indicators.get('sma_50')
        current_price = indicators.get('current_price')
        
        if all(x is not None for x in [sma_20, sma_50, current_price]):
            if current_price > sma_20 > sma_50:
                signals['ma'] = 'BUY'
            elif current_price < sma_20 < sma_50:
                signals['ma'] = 'SELL'
            else:
                signals['ma'] = 'HOLD'
        
        # Bollinger Bands signals
        bb_upper = indicators.get('bb_upper')
        bb_lower = indicators.get('bb_lower')
        if all(x is not None for x in [bb_upper, bb_lower, current_price]):
            if current_price <= bb_lower:
                signals['bb'] = 'BUY'
            elif current_price >= bb_upper:
                signals['bb'] = 'SELL'
            else:
                signals['bb'] = 'HOLD'
        
        # Overall signal (majority vote)
        buy_votes = sum(1 for signal in signals.values() if signal == 'BUY')
        sell_votes = sum(1 for signal in signals.values() if signal == 'SELL')
        
        if buy_votes > sell_votes:
            signals['overall'] = 'BUY'
        elif sell_votes > buy_votes:
            signals['overall'] = 'SELL'
        else:
            signals['overall'] = 'HOLD'
            
    except Exception as e:
        print(f"Error generating signals: {e}")
        signals['overall'] = 'HOLD'
    
    return signals
