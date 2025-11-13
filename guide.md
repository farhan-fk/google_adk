# Google ADK Agent - Quick Start Cheat Sheet 🚀

## 📁 Folder Structure

```
GOOGLE_ADK/                          # Root project folder
├── .venv/                           # Virtual environment
├── app_01/                          # Your agent folder
│   ├── __pycache__/                 # Python cache (auto-generated)
│   ├── __init__.py                  # Makes it a Python package
│   ├── .env                         # API keys (don't commit!)
│   ├── agent.py                     # Your agent code
│   └── guide.md                     # This cheat sheet!
└── .gitignore                       # Git ignore file (recommended)
```

---

## 🛠️ Initial Setup (One-time)

### 1. Install Google ADK
```bash
pip install google-adk
```

### 2. Install python-dotenv (for environment variables)
```bash
pip install python-dotenv
```

### 3. Get your Gemini API Key
- Go to: https://aistudio.google.com/app/apikey
- Create/copy your API key

---

## 🎯 Creating Your First Agent

### Step 1: Create Agent Folder (Already Done!)
Your folder structure is already set up correctly with `app_01/`

If you want to create another agent folder:
```bash
# From your project root (GOOGLE_ADK)
adk create --type=code my_new_agent --model gemini-2.0-flash-live-001
```

### Step 2: Create `.env` file in `app_01/`
```env
GEMINI_API_KEY=your_actual_api_key_here
```

### Step 3: Write your `agent.py` in `app_01/`
```python
import os
from dotenv import load_dotenv
from google.adk.agents import Agent

# Load environment variables from .env file
load_dotenv()

root_agent = Agent(
    name="ai_news_agent_simple",
    model="gemini-2.0-flash-live-001",
    instruction="You are an AI News Assistant.",
)
```

---

## 🚀 Running Your Agent

### Start the ADK Web Server

**From project root directory:**
```bash
cd GOOGLE_ADK
adk web --host 127.0.0.1 --port 8001
```

**Or from agent directory:**
```bash
cd app_01
adk web --host 127.0.0.1 --port 8001
```

### Access in Browser
Open: **http://127.0.0.1:8001**

---

## 🔑 Key Components Explained

### Agent Structure
```python
Agent(
    name="unique_agent_name",           # Unique identifier
    model="gemini-2.0-flash-live-001",  # LLM model to use
    instruction="System prompt here",   # Agent's role/behavior
)
```

### Available Models
- `gemini-2.0-flash-live-001` - For real-time voice interaction
- `gemini-2.0-flash` - Fast, efficient model
- `gemini-1.5-pro` - More powerful, slower

---

## 📝 Common Commands

### Create new agent
```bash
adk create --type=code <agent_name> --model <model_name>
```

### Run web UI
```bash
adk web --host 127.0.0.1 --port 8001
```

### Run web UI with specific agent
```bash
adk web --host 127.0.0.1 --port 8001 --agent agent:root_agent
```

### Get help
```bash
adk --help
adk create --help
adk web --help
```

---

## ⚠️ Common Issues & Fixes

### ❌ "No agents found"
**Problem:** Running from wrong directory  
**Fix:** Run from parent directory or specify agent path
```bash
cd GOOGLE_ADK
adk web --host 127.0.0.1 --port 8001
```

### ❌ "No module named 'helper'"
**Problem:** Import issues  
**Fix:** Put code directly in `agent.py` (see template above)

### ❌ API Key not working
**Problem:** `.env` file not loading  
**Fix:** 
1. Check `.env` is in same folder as `agent.py`
2. Verify `load_dotenv()` is called
3. Check API key is valid

### ❌ Port already in use
**Problem:** Another service using port 8001  
**Fix:** Use a different port
```bash
adk web --host 127.0.0.1 --port 8002
```

---

## 🔒 Security Best Practices

### Create `.gitignore` in GOOGLE_ADK folder
```bash
# Navigate to project root
cd GOOGLE_ADK

# Create .gitignore file
echo ".env" >> .gitignore
echo ".venv/" >> .gitignore
echo "__pycache__/" >> .gitignore
echo "*.pyc" >> .gitignore
```

Or create a `.gitignore` file manually with this content:
```
.env
.venv/
__pycache__/
*.pyc
```

**Never commit:**
- `.env` files (contains API keys)
- `.venv/` folder (virtual environment)
- `__pycache__/` folders (Python cache)

---

## 📚 Next Steps - Adding Tools

### Agent with Web Search Tool

Edit your `app_01/agent.py`:

```python
import os
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.tools import WebSearch

load_dotenv()

root_agent = Agent(
    name="ai_news_agent_with_tools",
    model="gemini-2.0-flash-live-001",
    instruction="You are an AI News Assistant with web search capabilities.",
    tools=[WebSearch()],  # Add tools here
)
```

### Multiple Tools Example

```python
from google.adk.tools import WebSearch, Calculator

root_agent = Agent(
    name="multi_tool_agent",
    model="gemini-2.0-flash-live-001",
    instruction="You are a helpful assistant with multiple tools.",
    tools=[
        WebSearch(),
        Calculator(),
    ],
)
```

### Creating Additional Agents

If you want multiple agents, create new folders:

```bash
cd GOOGLE_ADK
adk create --type=code news_agent --model gemini-2.0-flash-live-001
adk create --type=code research_agent --model gemini-2.0-flash-live-001
```

Then run from root to see all agents:
```bash
adk web --host 127.0.0.1 --port 8001
```

---

---

## 💡 Quick Tips

✅ **Always run from project root** to see all agents  
✅ **Use descriptive agent names** for easy identification  
✅ **Test API key** before building complex agents  
✅ **Check terminal logs** for error messages  
✅ **Use CTRL+C** to stop the server  
✅ **Restart server** after changing `agent.py`  
✅ **Keep `.env` secure** - never share or commit  

---

## 🐛 Debugging Checklist

When something doesn't work, check:

1. ✓ Are you in the correct directory?
2. ✓ Is `.env` file in the same folder as `agent.py`?
3. ✓ Did you call `load_dotenv()` in your code?
4. ✓ Is your API key valid and correct?
5. ✓ Did you restart the server after changes?
6. ✓ Are there any error messages in the terminal?
7. ✓ Is `python-dotenv` installed?
8. ✓ Is the variable named `root_agent` (not `agent`)?

---

## 📖 Additional Resources

- **Official Documentation:** https://docs.google.com/adk
- **API Keys:** https://aistudio.google.com/app/apikey
- **GitHub Repository:** https://github.com/google/adk

---

## 🎉 You're Ready!

Your agent is now running at **http://127.0.0.1:8001**

Start chatting with your AI agent and explore its capabilities!

---

*Last Updated: October 2025*