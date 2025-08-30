"""Text parsing and processing utilities."""

import re
from typing import List, Set

def clean_text(text: str) -> str:
    """Clean and normalize text for processing."""
    if not text:
        return ""
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    # Remove special characters but keep basic punctuation
    text = re.sub(r'[^\w\s\.\,\!\?\:\;\-\%\(\)]', ' ', text)
    
    # Limit length
    return text[:2000]

def extract_symbols_from_text(text: str, watchlist: List[str]) -> List[str]:
    """Extract stock symbols mentioned in text."""
    if not text:
        return []
    
    text_upper = text.upper()
    found_symbols = []
    
    for symbol in watchlist:
        # Look for exact symbol match (word boundary)
        pattern = r'\b' + re.escape(symbol.upper()) + r'\b'
        if re.search(pattern, text_upper):
            found_symbols.append(symbol)
    
    return found_symbols

def extract_company_names(text: str) -> List[str]:
    """Extract potential company names from text."""
    if not text:
        return []
    
    # Common company name patterns
    company_patterns = [
        r'\b[A-Z][a-z]+ (?:Ltd|Limited|Corp|Corporation|Inc|Industries|Motors|Bank|Finance|Pharma|Technologies)\b',
        r'\b[A-Z]{2,} (?:Ltd|Limited|Corp|Corporation|Inc|Industries|Motors|Bank|Finance|Pharma|Technologies)\b'
    ]
    
    companies = []
    for pattern in company_patterns:
        matches = re.findall(pattern, text)
        companies.extend(matches)
    
    return list(set(companies))

def extract_numbers_and_percentages(text: str) -> dict:
    """Extract numerical data from text."""
    if not text:
        return {}
    
    # Extract percentages
    percentage_pattern = r'([-+]?\d+(?:\.\d+)?)\s*%'
    percentages = [float(match) for match in re.findall(percentage_pattern, text)]
    
    # Extract prices (assuming Indian currency context)
    price_pattern = r'₹\s*([\d,]+(?:\.\d+)?)|(?:Rs\.?\s*)?([\d,]+(?:\.\d+)?)'
    price_matches = re.findall(price_pattern, text)
    prices = []
    for match in price_matches:
        for group in match:
            if group:
                try:
                    prices.append(float(group.replace(',', '')))
                except ValueError:
                    continue
    
    # Extract general numbers
    number_pattern = r'\b\d+(?:,\d+)*(?:\.\d+)?\b'
    numbers = []
    for match in re.findall(number_pattern, text):
        try:
            numbers.append(float(match.replace(',', '')))
        except ValueError:
            continue
    
    return {
        'percentages': percentages,
        'prices': prices,
        'numbers': numbers
    }

def categorize_news_sentiment(text: str) -> str:
    """Simple rule-based sentiment categorization for financial news."""
    if not text:
        return "neutral"
    
    text_lower = text.lower()
    
    # Positive indicators
    positive_words = [
        'gain', 'rise', 'up', 'surge', 'rally', 'bullish', 'positive', 'growth',
        'profit', 'strong', 'outperform', 'beat', 'exceed', 'record', 'high',
        'boost', 'advance', 'climb', 'soar', 'jump'
    ]
    
    # Negative indicators
    negative_words = [
        'fall', 'drop', 'decline', 'down', 'crash', 'bearish', 'negative', 'loss',
        'weak', 'underperform', 'miss', 'below', 'low', 'slump', 'plunge',
        'tumble', 'slide', 'sink', 'dip'
    ]
    
    positive_count = sum(1 for word in positive_words if word in text_lower)
    negative_count = sum(1 for word in negative_words if word in text_lower)
    
    if positive_count > negative_count:
        return "positive"
    elif negative_count > positive_count:
        return "negative"
    else:
        return "neutral"

def extract_time_references(text: str) -> List[str]:
    """Extract time references from text."""
    if not text:
        return []
    
    time_patterns = [
        r'\b(?:today|yesterday|tomorrow)\b',
        r'\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
        r'\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b',
        r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b',
        r'\b(?:this|next|last)\s+(?:week|month|quarter|year)\b',
        r'\b(?:Q[1-4]|FY\d{2,4})\b'
    ]
    
    time_refs = []
    for pattern in time_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        time_refs.extend(matches)
    
    return list(set(time_refs))
