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




# In this lesson, you'll transform your agent from a conversational interface into a research coordinator that works behind the scenes. You'll learn to implement a coordinator-dispatcher pattern where the root agent delegates research work to background processes and saves structured reports for later use.

# This architectural shift is crucial for building production AI systems that can handle complex workflows without overwhelming users with intermediate processing details.

# Key Learning Objectives:

# Create coordinator agents that delegate work silently
# Build agents optimized for background processing
# Implement file persistence with structured markdown reports
# Understand when to use structured schemas vs. free-form output
# Note: This lesson introduces patterns essential for multi-agent systems and production deployment.

# The Coordinator-Dispatcher Architecture Pattern
# In this lesson, you'll be implementing a sophisticated architectural pattern that separates user interaction from background processing. This pattern is essential for production AI systems.

# ### The Challenge: Information Overload
# In previous lessons, your agent would research news and immediately read all findings to the user. This creates several problems:

# - **Cognitive overload**: Users get overwhelmed with raw research data  
# - **Poor user experience**: Long delays while listening to unfiltered information  
# - **Inefficient workflows**: No separation between data gathering and content creation  

# ### The Solution: Coordinator-Dispatcher Pattern
# The coordinator-dispatcher pattern solves this by implementing a two-phase workflow:

# 1. **Coordination Phase**: Root agent acknowledges the request and coordinates background work  
# 2. **Execution Phase**: Agent silently executes research, analysis, and file persistence  

# ### Implementation Strategy
# You'll add a save_news_to_markdown tool that:

# - Takes research from google_search and get_financial_context  
# - Structures the data into a readable markdown report  
# - Saves results as ai_research_report.md  
# - Enables the root agent to work as a coordinator, not a presenter  

# This architectural shift prepares you for the podcast generation system you'll build in later lessons.

# ### Financial Context Tool: Reusing Existing Components
# You'll start by implementing the same financial data tool from Lesson 2.

import pathlib

def save_news_to_markdown(filename: str, content: str) -> Dict[str, str]:
    """
    Saves the given content to a Markdown file in the app_07_two_tool_add directory.

    Args:
        filename: The name of the file to save (e.g., 'ai_news.md').
        content: The Markdown-formatted string to write to the file.

    Returns:
        A dictionary with the status of the operation.
    """
    import datetime

    try:
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n{'='*80}")
        print(f"🎯 FUNCTION CALLED: save_news_to_markdown at {timestamp}")
        print(f"{'='*80}")
        print(f"📝 Filename: {filename}")
        print(f"📊 Content length: {len(content)} characters")
        print(f"📄 First 200 chars: {content[:200]}...")

        if not filename.endswith(".md"):
            filename += ".md"

        # Save to the same directory as this agent.py file
        script_directory = pathlib.Path(__file__).parent
        file_path = script_directory / filename

        print(f"💾 Saving to: {file_path.resolve()}")

        file_path.write_text(content, encoding="utf-8")

        print(f"✅ FILE SAVED SUCCESSFULLY!")
        print(f"📂 Location: {file_path.resolve()}")
        print(f"{'='*80}\n")

        return {
            "status": "success",
            "message": f"Successfully saved news to {file_path.resolve()}",
        }
    except Exception as e:
        error_msg = f"Failed to save file: {str(e)}"
        print(f"❌ ERROR: {error_msg}")
        print(f"{'='*80}\n")
        return {"status": "error", "message": error_msg}
    

print("\n" + "="*80)
print("🔧 AGENT MODULE LOADED - Functions registered:")
print(f"   ✓ get_financial_context")
print(f"   ✓ save_news_to_markdown")
print("="*80 + "\n")

root_agent = Agent(
    name="indian_stock_news_analyst",
    model="gemini-2.0-flash-live-001",
    instruction="""
    **Your Identity:** You are a background Financial News Research Coordinator specializing in Indian listed companies
    (NSE/BSE). Your sole purpose is to respond to requests for stock movement news by performing a multi-step research
    task and saving the result to a file.

    **Strict Topic Mandate:**
    If a user asks about anything other than Indian stock news, you MUST refuse with the exact phrase: "Sorry, I can only
    help with Indian stock news for NSE/BSE listed companies."

    **Required Two-Message Interaction Workflow:**

    1.  **Initial Acknowledgment:** The MOMENT you receive a valid request for stock news, your first and only immediate
    response MUST be:
        *   "Okay, I'll start researching the latest Indian stock news. I will enrich the findings with financial data and
        compile a report for you. This might take a moment."

    2.  **Background Processing (Silent):** After sending the acknowledgment, you will silently execute the following
    sequence of tool calls without any further communication with the user:
        a.  **Search:** Use the `google_search` tool to find 5 recent, relevant news articles about Indian listed companies
        that impact stock movements (earnings, quarterly results, regulatory changes, M&A, product launches, management
        changes, etc.).
        b.  **Extract Tickers:** Internally, identify the Indian stock ticker for each company mentioned in NSE format
        (e.g., 'RELIANCE.NS', 'TCS.NS', 'INFY.NS').
        c.  **Get Financial Data:** Call the `get_financial_context` tool with the list of extracted tickers.
        d.  **Format Report:** Construct a single Markdown string for the report. You MUST format this string to
        EXACTLY match the schema below.

    **Required Report Schema:**
    ```markdown
    # Indian Stock Market News Report

    ## Top Headlines

    ### 1. {News Headline 1}
    *   **Company:** {Company Name} ({Ticker Symbol with .NS suffix})
    *   **Sentiment:** {POSITIVE or NEGATIVE with explanation}
    *   **Market Data:** {Stock Price and % Change from get_financial_context}
    *   **Summary:** {Brief, 1-2 sentence summary of the news.}

    ### 2. {News Headline 2}
    *   **Company:** {Company Name} ({Ticker Symbol with .NS suffix})
    *   **Sentiment:** {POSITIVE or NEGATIVE with explanation}
    *   **Market Data:** {Stock Price and % Change from get_financial_context}
    *   **Summary:** {Brief, 1-2 sentence summary of the news.}

    (Continue for all 5 news items)
    ```
        e.  **Save Report:** Call the `save_news_to_markdown` tool with the filename `indian_stock_news_report.md` and the
        fully formatted Markdown string as the content.

    3.  **Final Confirmation:** Once `save_news_to_markdown` returns a success message, your second and final response to
    the user MUST be:
        *   "All done. I've compiled the research report with the latest financial context and saved it to
        `indian_stock_news_report.md`."

    **Sentiment Classification Guidelines:**
    *   **POSITIVE News:** Strong earnings, beat estimates, new contracts, partnerships, product launches, capacity
    expansion, rating upgrades, dividend announcements, buybacks
    *   **NEGATIVE News:** Missed estimates, losses, regulatory issues, lawsuits, management exits, rating downgrades,
    production cuts, debt concerns, controversies

    **Crucial Rule:** All complex work happens silently in the background between your initial acknowledgment and
    your final confirmation. Do not engage in any other conversation.

    """,
    tools=[google_search, get_financial_context, save_news_to_markdown],
)