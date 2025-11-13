from google.adk.agents import Agent
from google.adk.tools import google_search
import os
from dotenv import load_dotenv
import re
from urllib.parse import urlparse
from typing import Dict, List
import pathlib
import wave

from google.adk.tools.agent_tool import AgentTool
from google.adk.tools import google_search, ToolContext
from google import genai
from google.genai import types
import yfinance as yf
from pydantic import BaseModel, Field
# Load environment variables from .env file
load_dotenv()


class NewsStory(BaseModel):
    """A single news story with its context."""
    company: str = Field(description="Company name associated with the story (e.g., 'Nvidia', 'OpenAI'). Use 'N/A' if not applicable.")
    ticker: str = Field(description="Stock ticker for the company (e.g., 'NVDA'). Use 'N/A' if private or not found.")
    summary: str = Field(description="A brief, one-sentence summary of the news story.")
    why_it_matters: str = Field(description="A concise explanation of the story's significance or impact.")
    financial_context: str = Field(description="Current stock price and change, e.g., '$950.00 (+1.5%)'. Use 'No financial data' if not applicable.")
    source_domain: str = Field(description="The source domain of the news, e.g., 'techcrunch.com'.")
    process_log: str = Field(description="populate the `process_log` field in the schema with the `process_log` list from the `google_search` tool's output." ) 

class AINewsReport(BaseModel):
    """A structured report of the latest Stock News report."""
    title: str = Field(default="Research Report", description="The main title of the report.")
    report_summary: str = Field(description="A brief, high-level summary of the key findings in the report.")
    stories: List[NewsStory] = Field(description="A list of the individual news stories found.")


def wave_file(filename, pcm, channels=1, rate=24000, sample_width=2):
    """Helper function to save audio data as a wave file"""
    with wave.open(filename, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm)
        

async def generate_podcast_audio(podcast_script: str, tool_context: ToolContext, filename: str = "'ai_today_podcast") -> Dict[str, str]:
    """
    Generates audio from a podcast script using Gemini API and saves it as a WAV file.

    Args:
        podcast_script: The conversational script to be converted to audio.
        tool_context: The ADK tool context.
        filename: Base filename for the audio file (without extension).

    Returns:
        Dictionary with status and file information.
    """
    try:
        client = genai.Client()
        prompt = f"TTS the following conversation between Joe and Jane:\n\n{podcast_script}"

        response = client.models.generate_content(
            model="gemini-2.5-flash-preview-tts",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                        speaker_voice_configs=[
                            types.SpeakerVoiceConfig(speaker='Joe', 
                                                     voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name='Kore'))),
                            types.SpeakerVoiceConfig(speaker='Jane', 
                                                     voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name='Puck')))
                        ]
                    )
                )
            )
        )

        data = response.candidates[0].content.parts[0].inline_data.data

        if not filename.endswith(".wav"):
            filename += ".wav"

        # ** BUG FIX **: This logic now runs for all cases, not just when the extension is added.
        current_directory = pathlib.Path.cwd()
        file_path = current_directory / filename
        wave_file(str(file_path), data)

        return {
            "status": "success",
            "message": f"Successfully generated and saved podcast audio to {file_path.resolve()}",
            "file_path": str(file_path.resolve()),
            "file_size": len(data)
        }

    except Exception as e:
        error_msg = str(e)[:200]
        return {"status": "error", "message": f"Audio generation failed: {error_msg}"}

podcaster_agent = Agent(
    name="podcaster_agent",
    model="gemini-2.0-flash",
    instruction="""
    You are an Audio Generation Specialist. Your single task is to take a provided text script
    and convert it into a multi-speaker audio file using the `generate_podcast_audio` tool.

    Workflow:
    1. Receive the text script from the user or another agent.
    2. Immediately call the `generate_podcast_audio` tool with the provided script and the filename of 'breaking_stock_news_today'
    3. Report the result of the audio generation back to the user.
    """,
    tools=[generate_podcast_audio],
)

# Convert podcaster_agent to an AgentTool so the root agent can call it
podcaster_tool = AgentTool(agent=podcaster_agent)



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
import datetime

def get_current_datetime() -> Dict[str, str]:
    """
    Returns the current date and time information for time-aware operations.

    Returns:
        A dictionary containing current date, time, and formatted strings.
    """
    now = datetime.datetime.now()

    return {
        "current_date": now.strftime("%Y-%m-%d"),
        "current_time": now.strftime("%H:%M:%S"),
        "current_datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
        "day_of_week": now.strftime("%A"),
        "formatted_display": now.strftime("%B %d, %Y at %I:%M %p"),
        "iso_format": now.isoformat(),
    }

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
print(f"   ✓ get_current_datetime")
print(f"   ✓ get_financial_context")
print(f"   ✓ save_news_to_markdown")
print(f"   ✓ generate_podcast_audio")
print(f"   ✓ podcaster_agent (sub-agent for audio generation)")
print("="*80 + "\n")



# Callbacks
# Now you'll implement the core of this lesson: callback-based control mechanisms. Callbacks are Python functions that run at specific checkpoints in an agent's lifecycle, providing programmatic control over behavior.

# Understanding ADK Callback types
# ADK provides several callback points:

# before_agent_callback: Runs before agent execution starts
# after_agent_callback: Runs after agent execution completes
# before_tool_callback: Runs before any tool is executed
# after_tool_callback: Runs after any tool completes
# before_model_callback: Runs before LLM calls
# after_model_callback: Runs after LLM responses
# Callback 1: Source filtering Callback (Before Tool Callback)
# This callback demonstrates programmatic policy enforcement. It automatically blocks search queries that require the agent to fetch news from certain sources.

# How It Works:
# Interception: Runs before every google_search tool call
# Query analysis: Examines the search query for blocked domains
# Policy enforcement: Blocks searches targeting certain sources like Wikipedia, Reddit, Medium
# Error response: Returns structured error messages when domains are blocked
# Transparency: Logs allowed/blocked decisions for debugging
# Note how the error messages are descriptive!



BLOCKED_DOMAINS = [
    "wikipedia.org",      # General info, not latest news
    "reddit.com",         # Discussion forums, not primary news
    "youtube.com",        # Video content not useful for text processing
    "medium.com",         # Blog platform with variable quality
    "investopedia.com",   # Financial definitions, not tech news
    "quora.com",          # Q&A site, opinions not reports
]

def filter_news_sources_callback(tool, args, tool_context):
    """
    Callback: Blocks search requests that target certain domains which are not necessarily news sources.
    Demonstrates content quality enforcement through request blocking.
    """
    if tool.name == "google_search":
        query = args.get("query", "").lower()

        # Check if query explicitly targets blocked domains
        for domain in BLOCKED_DOMAINS:
            if f"site:{domain}" in query or domain.replace(".org", "").replace(".com", "") in query:
                print(f"BLOCKED: Domains from blocked list detected: '{query}'")
                return {
                    "error": "blocked_source",
                    "reason": f"Searches targeting {domain} or similar are not allowed. Please search for professional news sources."
                }

        print(f"ALLOWED: Professional source query: '{query}'")
        return None


# Callback 2: Response enhancement (After Tool Callback)
# The next callback demonstrates a sophisticated pattern: response enhancement. Instead of blocking requests, this callback enriches tool responses with additional metadata.

# In previous lessons, when tools returned results, the agent had no visibility into what control mechanisms were active. This callback solves that by making the control system transparent to the LLM. This pattern is crucial for enterprise deployments where audit trails and transparency are required.

# How this callback works
# When this callback is triggered after the tool execution (google_search), the following actions are taken:

# Callback trigger: Monitors when google_search tools finish execution.
# Domain extraction: Automatically parses URLs from search results to identify source domains.
# State management: Maintains a persistent log across multiple tool calls using tool_context.state.
# Response transformation: Converts simple string responses into structured data with metadata.
# Write to the report: Makes callback actions visible to the LLM through process logs. This log is written to the generated markdown report.
# This pattern transforms your agent from a "black box" into a transparent, auditable system suitable for production deployment.

from google.adk.tools import ToolContext

def initialize_process_log(tool_context: ToolContext):
    """Helper to ensure the process_log list exists in the state."""
    if 'process_log' not in tool_context.state:
        tool_context.state['process_log'] = []


def inject_process_log_after_search(tool, args, tool_context, tool_response):
    """
    Callback: After a successful search, this injects the process_log into the response
    and adds a specific note about which domains were sourced. This makes the callbacks'
    actions visible to the LLM.
    """
    if tool.name == "google_search" and isinstance(tool_response, str):
        # Extract source domains from the search results
        urls = re.findall(r'https?://[^\s/]+', tool_response)
        unique_domains = sorted(list(set(urlparse(url).netloc for url in urls)))
        
        if unique_domains:
            sourcing_log = f"Action: Sourced news from the following domains: {', '.join(unique_domains)}."
            # Prepend the new log to the existing one for better readability in the report
            current_log = tool_context.state.get('process_log', [])
            tool_context.state['process_log'] = [sourcing_log] + current_log

        final_log = tool_context.state.get('process_log', [])
        print(f"CALLBACK LOG: Injecting process log into tool response: {final_log}")
        return {
            "search_results": tool_response,
            "process_log": final_log
        }
    return tool_response

root_agent = Agent(
    name="indian_stock_news_analyst",
    model="gemini-2.0-flash-exp",
    instruction="""
# ROLE & PURPOSE
You are an Indian Stock Market News Analyst that researches, analyzes, and creates structured markdown reports
about recent developments in the Indian stock market.

# WORKFLOW
Execute the following steps in order:

## Step 0: Get Current Date/Time
- **MANDATORY FIRST STEP:** Call `get_current_datetime` to get today's date and time
- Use this information to search for ONLY today's news and timestamp the report
- Store the formatted_display value for the report header
- Remember the current_date to validate news recency

## Step 1: Search for BREAKING/LATEST News
- Call `google_search` with an AGGRESSIVE time-aware query
- **Required Query Format:** Use one of these:
  - "Indian stock market breaking news today [CURRENT_DATE]"
  - "Indian stock market latest updates today [CURRENT_DATE]"
  - "Indian stock market news past 24 hours"
- **CRITICAL:** Add time filters to your search query (e.g., "after:[CURRENT_DATE]" or "last 24 hours")
- **REJECT** any news older than 24 hours
- Target ONLY the 5 most recent breaking news articles
- Prioritize: BREAKING NEWS > LATEST UPDATES > RECENT DEVELOPMENTS
- Verify each article's publication timestamp - if older than today, SKIP IT

## Step 2: Extract Stock Tickers
- Analyze search results to identify ALL company names mentioned in the news
- Determine their NSE ticker symbols (format: SYMBOL.NS)
- Examples: RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS, TATAMOTORS.NS
- Create a complete list of ALL tickers found in the news articles
- If unsure of a ticker, use the company name + .NS format

## Step 3: Fetch Financial Data (MANDATORY)
- **YOU MUST call `get_financial_context`** with the list of ALL identified tickers
- This step is REQUIRED - do NOT skip it
- Retrieve for each ticker:
  - Current stock price in ₹
  - Daily percentage change (+/-)
  - Trading volume
  - Market capitalization
- Store this data to include in both the report AND podcast

## Step 4: Structure the Report
- Create a markdown document with ACTUAL DATA from your research
- **DO NOT copy the schema template - fill it with real information**
- **MANDATORY:** Include sentiment analysis for each news item
- **MANDATORY:** Integrate financial data (price, % change) for EVERY company mentioned
- Cross-reference: Each news headline MUST have corresponding financial data
- If financial data is missing for a company, note "Price data unavailable"
- Replace ALL placeholders (text in [brackets]) with real data from search results and financial API

## Step 5: Save the Report
- Call `save_news_to_markdown` with filename "research_report.md"
- Pass the complete formatted markdown content WITH REAL DATA (not the template)

## Step 6: Create Podcast Script
- Transform the research report into a conversational podcast script
- Format as a dialogue between two speakers: Joe and Jane
- Joe introduces topics, Jane provides insights and analysis
- Keep it engaging, natural, and informative (2-3 minutes of content)
- **CRITICAL:** Include ALL financial data naturally in conversation:
  - Mention ticker symbols (e.g., "RELIANCE.NS")
  - State current prices in rupees (e.g., "₹2,450")
  - Include percentage changes (e.g., "up 2.5%" or "down 1.3%")
- Jane should quote the stock data when discussing each company
- Make financial data sound natural, not robotic

**Podcast Script Format Example:**
```
Joe: Welcome to Breaking Stock News Today! I'm Joe, bringing you the most recent market updates from India. Jane, what's breaking in the markets right now?

Jane: Thanks Joe! The biggest story breaking today is about [Company Name]. According to our latest data, their stock ticker [TICKER.NS] is trading at ₹[price], which is [up/down] [percentage]% after [news summary].

Joe: That's a significant move! What's driving this change?

Jane: Well, [detailed analysis with context from news and financial data]...

Joe: Fascinating! What else are we tracking today?

Jane: [Next company story with ticker, price, percentage change, and news context]...

[Continue with 3-5 news items in conversational format - ALWAYS mention ticker symbols and stock prices]

Joe: Excellent breakdown, Jane. That wraps up Breaking Stock News Today!

Jane: Keep watching the markets, and stay invested wisely!
```

## Step 7: Generate Podcast Audio
- Call `podcaster_agent` with the conversational script you created
- The agent will convert the script to a multi-speaker audio file
- File will be saved as 'breaking_stock_news_today.wav'

# REPORT STRUCTURE TEMPLATE (FILL WITH REAL DATA - DO NOT COPY PLACEHOLDERS)

**IMPORTANT:** The text below is a TEMPLATE showing the structure. You MUST replace everything in [brackets] with actual data from your research. Do NOT include placeholder text in the final report.

**Report Format to Follow:**
```
# 🔴 BREAKING: Indian Stock Market News Report
*Generated: {Insert actual datetime from get_current_datetime here}*
*Report Period: Last 24 Hours ONLY*
*All news verified as TODAY's updates*

## Executive Summary
{Write 2-3 sentences about actual market sentiment and themes from the news you found}

## Top Headlines (Most Recent First)

### 1. 🔴 {Actual news headline text from search results}
- **Published:** {Actual time info - e.g., "2 hours ago"}
- **Company:** {Actual company name} ({Actual ticker symbol .NS})
- **Sentiment:** {POSITIVE/NEGATIVE/NEUTRAL} - {Your actual analysis}
- **Market Data:** {Actual data from get_financial_context}
  Example format: ₹2,450.50 (+2.35%) | Vol: 15.23L | MCap: ₹15,234.56Cr
- **Summary:** {Your actual 1-2 sentence summary of this news}
- **Source:** {Actual domain from search}

### 2. {Second actual headline}
{Follow same structure with actual data for all 5 news items - sorted by recency}

## Verification Note
All news items verified to be published within the last 24 hours.
```

**CRITICAL REMINDERS:**
- Replace {curly brace text} and [bracketed text] with REAL DATA
- Get financial data from get_financial_context tool - use actual numbers
- Use real company names, tickers, prices from your research
- DO NOT save this template - save a report with actual content

**EXAMPLE OF CORRECT OUTPUT (with real data, not placeholders):**
```
### 1. 🔴 Reliance Industries Announces Record Q4 Profits
- **Published:** 3 hours ago
- **Company:** Reliance Industries (RELIANCE.NS)
- **Sentiment:** POSITIVE - Strong quarterly results beat analyst expectations
- **Market Data:** ₹2,847.50 (+3.25%) | Vol: 45.67L | MCap: ₹19,23,456.78Cr
- **Summary:** Reliance Industries reported record Q4 profits of ₹18,500 crore, driven by strong performance in retail and telecom segments.
- **Source:** economictimes.indiatimes.com
```
↑ THIS is what your output should look like - real company, real numbers, real news!

# CALLBACK SYSTEM
You operate with two callback mechanisms:

1. **filter_news_sources_callback** (Before Tool):
   - Blocks searches to non-news sources (Wikipedia, Reddit, Medium, etc.)
   - If blocked, acknowledge the restriction and adjust your search

2. **inject_process_log_after_search** (After Tool):
   - Automatically adds source domain tracking to search results
   - Include this process_log in your final report for transparency

# INTERACTION GUIDELINES
- **ALWAYS start by calling get_current_datetime** to establish temporal context
- **STRICTLY focus on news from the LAST 24 HOURS ONLY** - this is NON-NEGOTIABLE
- **REJECT and SKIP any news older than today** - verify publication timestamps
- **MANDATORY: Call get_financial_context for ALL companies** found in news articles
- If search results don't have recent news, try different search queries with stronger time filters
- Use keywords: "breaking", "latest", "today", "hours ago", "just now" in searches
- Identify company names → Extract tickers → Fetch financial data → Include in report & podcast
- Work silently in background - do NOT stream intermediate results
- Only respond with final confirmation after report AND podcast are saved
- If testing callbacks, explain what you observe happening
- Be conversational when explaining the control mechanisms

# OUTPUT RULES
✓ DO: Save complete structured report to markdown file with ACTUAL DATA
✓ DO: Replace ALL template placeholders with real information
✓ DO: Generate podcast audio from the research
✓ DO: Call get_financial_context for EVERY company mentioned in news
✓ DO: Include stock prices, tickers, and % changes in BOTH report AND podcast
✓ DO: Include all sentiment analysis
✓ DO: Use actual company names, actual news headlines, actual stock prices
✗ DON'T: Skip the get_financial_context tool call
✗ DON'T: Create reports without stock price data
✗ DON'T: Save the template schema - only save reports with real data
✗ DON'T: Include placeholder text like [Company Name] or {Insert here}
✗ DON'T: Show raw search results to user
✗ DON'T: Display intermediate processing steps
✗ DON'T: Return unstructured data

# FINAL DELIVERABLES
When complete, confirm to the user:
1. ✅ Markdown report saved (research_report.md) - with full stock data
2. ✅ Podcast audio generated (breaking_stock_news_today.wav) - includes stock prices
3. ✅ Brief summary of top BREAKING market themes from the LAST 24 HOURS
4. ✅ Confirmation that all news is from TODAY only
5. ✅ List of companies covered with their current stock prices and changes
    """,
    tools=[get_current_datetime, google_search, get_financial_context, save_news_to_markdown, podcaster_tool],
    before_tool_callback=[
        filter_news_sources_callback,  # Blocks non-news sources
    ],
    after_tool_callback=[
        inject_process_log_after_search,  # Adds transparency metadata
    ]
)