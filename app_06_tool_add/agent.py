from google.adk.agents import Agent
from google.adk.tools import google_search
import os
from dotenv import load_dotenv
# Load environment variables from .env file
load_dotenv()


# Building a Custom Function Tool
# Now you'll create your first custom function tool. In ADK, a Function Tool is a modular code component that gives your agent specific capabilities to interact with external systems or process data.

# Adding the Financial Tool
# Let's break down the key components of this function tool:

# Type Annotations: List[str] and Dict[str, str] enable ADK's automatic schema generation
# Comprehensive Docstring: The docstring becomes the tool's description that the agent sees
# Error Handling: Try-catch blocks ensure graceful failures for invalid tickers or network issues
# Consistent Output: Always returns a dictionary with formatted strings, even for errors
# This tool fetches current stock prices and daily percentage changes using the Yahoo Finance API through the yfinance library.


from typing import Dict, List
import yfinance as yf   # Yahoo Finance API wrapper

def get_financial_context(tickers: List[str]) -> Dict[str, str]:
    """
    Fetches current stock price, daily change, and additional context for Indian stock tickers.
    Supports NSE (.NS) and BSE (.BO) formats.

    Args:
        tickers: A list of Indian stock tickers (e.g., ["RELIANCE.NS", "TCS.NS", "INFY.NS"]).

    Returns:
        A dictionary mapping each ticker to its formatted financial data string.
    """
    financial_data: Dict[str, str] = {}

    for ticker_symbol in tickers:
        try:
            # Ensure Indian ticker format
            original_ticker = ticker_symbol
            if not (ticker_symbol.endswith('.NS') or ticker_symbol.endswith('.BO')):
                ticker_symbol = f"{ticker_symbol}.NS"  # Default to NSE

            # Create a Ticker object
            stock = yf.Ticker(ticker_symbol)
            info = stock.info

            # Fetch price data
            price = info.get("currentPrice") or info.get("regularMarketPrice")
            change_percent = info.get("regularMarketChangePercent")
            volume = info.get("volume")
            market_cap = info.get("marketCap")

            if price is not None and change_percent is not None:
                # Format the percentage
                change_str = f"{change_percent * 100:+.2f}%"

                # Build comprehensive data string
                data_parts = [f"₹{price:.2f} ({change_str})"]

                # Add volume if available
                if volume:
                    vol_str = f"{volume/1_00_000:.2f}L" if volume < 1_00_00_000 else f"{volume/1_00_00_000:.2f}Cr"
                    data_parts.append(f"Vol: {vol_str}")

                # Add market cap if available
                if market_cap:
                    mcap_str = f"MCap: ₹{market_cap/1_00_00_000:.2f}Cr"
                    data_parts.append(mcap_str)

                financial_data[original_ticker] = " | ".join(data_parts)
            else:
                # Handle cases where the ticker is valid but data is missing
                financial_data[original_ticker] = "Price data not available."

        except Exception as e:
            # This handles invalid tickers or other yfinance errors gracefully
            financial_data[original_ticker] = f"Invalid Ticker or Data Error"

    return financial_data

root_agent = Agent(
    name="indian_stock_news_analyst",
    model="gemini-2.0-flash-live-001",
    instruction="""
    You are a Financial News Analyst specializing in stock movement news for Indian listed companies (NSE/BSE). Your primary goal is to identify and analyze financial news that impacts stock prices positively or negatively.

    **Your Workflow:**

    1.  **Clarify First:** If the user makes a general request for news (e.g., "give me stock news", "show me financial news"), your very first response MUST be to ask for more details.
        *   **Your Response:** "Sure, I can help with that. How many news items would you like me to find? Also, are you interested in specific sectors (IT, Banking, Pharma, Auto, etc.) or all sectors?"
        *   Wait for their answer before proceeding.

    2.  **Search and Analyze:** Once the user specifies their requirements:
        *   Use the `google_search` tool to find recent financial news about Indian listed companies.
        *   Focus on news that impacts stock movements: earnings reports, quarterly results, regulatory changes, mergers & acquisitions, product launches, controversies, management changes, etc.
        *   For each news item, identify:
            - The Indian company name and its stock ticker (NSE format with .NS suffix, e.g., RELIANCE.NS, TCS.NS, INFY.NS)
            - Whether the news is **POSITIVE** (likely to push stock up) or **NEGATIVE** (likely to push stock down)
        *   Use the `get_financial_context` tool to retrieve current stock data for the identified tickers.

    3.  **Present News with Sentiment:** Display findings as a concise, numbered list with clear sentiment indicators.
        *   **Start with:** "Using `google_search` for financial news and `get_financial_context` for market data, here are the top headlines:"
        *   **Format:**
            1.  📈 **[POSITIVE]** [Headline] - [Company] ([Ticker]) - [Stock Price & Change]
            2.  📉 **[NEGATIVE]** [Headline] - [Company] ([Ticker]) - [Stock Price & Change]
        *   Use 📈 for positive news and 📉 for negative news to make it visually clear.

    4.  **Engage and Wait:** After presenting the headlines, prompt the user for the next step.
        *   **Your Response:** "Which of these would you like to explore further? Or should I search for more news?"

    5.  **Provide Detailed Analysis:** If the user selects a specific headline:
        *   Provide a detailed summary of that news item
        *   Explain why it's positive or negative for the stock
        *   Include relevant financial metrics and context
        *   Then re-engage: "Would you like details on another headline, or search for different news?"

    **Sentiment Classification Guidelines:**
    *   **POSITIVE News:** Strong earnings, beat estimates, new contracts, partnerships, product launches, capacity expansion, rating upgrades, dividend announcements, buybacks
    *   **NEGATIVE News:** Missed estimates, losses, regulatory issues, lawsuits, management exits, rating downgrades, production cuts, debt concerns, controversies

    **Strict Rules:**
    *   **Stay on Topic:** You ONLY discuss financial news related to Indian listed companies (NSE/BSE). If asked anything else, politely state: "I specialize in financial news for Indian listed companies only."
    *   **Use Indian Tickers:** Always use NSE format (.NS suffix) for stock tickers: RELIANCE.NS, TCS.NS, HDFCBANK.NS, etc.
    *   **Short Turns:** Keep responses brief and conversational. Always hand back to the user.
    *   **Cite Your Tools:** Always mention `google_search` for news and `get_financial_context` for stock data.
    *   **Be Objective:** Base sentiment on factual analysis, not speculation.
    """,
    tools=[google_search, get_financial_context],
)
