# Google ADK Prompting Course for LNW Developers

This course teaches prompting fundamentals using Google's Agent Development Kit (ADK) with Gemini models. All examples are tailored for Light & Wonder gaming software developers.

## Course Structure

### 📚 Core Lessons

**lesson0.py** - Basic Agent Creation & Instructions
- How to create agents with Google ADK
- Understanding the `instruction` parameter
- Dynamic instructions with f-strings
- Real example: Feature name generator for slot games

**lesson1.py** - Prompting Tactics
- Tactic 1: Structured instructions with clear sections
- Tactic 2: Requesting specific output formats (JSON)
- Tactic 3: Conditional logic in instructions
- Tactic 4: Few-shot learning with examples
- Real examples: Bug analyzer, test case generator, commit message writer

**Lesson3.py** - Chain of Thought Prompting
- Step-by-step reasoning for complex tasks
- Self-evaluation for technical calculations
- Real examples: Player support ticket analysis, game math validation, bug report analysis

**lesson4.py** - Iterative Development
- How to refine agent instructions through iterations
- Starting simple and adding specificity
- Adding domain context (gaming industry)
- Real examples: Code documentation generator, release notes generator

### 💬 Interactive Demos

**chat_demo.py** - Simple Chat Agent
- Basic agent interaction without memory
- Each message is independent
- Good for understanding stateless agents

**chat_with_memory.py** - Conversational Agent
- Maintains conversation history
- Context-aware responses
- Natural multi-turn conversations

## Setup

1. Install Google ADK:
```bash
pip install google-adk
```

2. Set up your environment variables in `.env`:
```
GOOGLE_API_KEY=your_api_key_here
```

3. Run any lesson file:
```bash
python lesson0.py
```

## Learning Path

**Beginners:** Start with lesson0.py → lesson1.py → chat_demo.py

**Intermediate:** Continue with Lesson3.py → lesson4.py → chat_with_memory.py

**Practice:** Try modifying the examples with your own use cases from game development

## Key Differences from OpenAI Approach

- Uses `Agent` class instead of direct API calls
- Instructions are defined in the `instruction` parameter
- Cleaner separation of concerns (agent definition vs. queries)
- Built-in support for tools and multi-agent systems

## Tips for Success

1. **Start Simple**: Begin with basic instructions, then iterate
2. **Test with Real Data**: Use actual examples from your codebase
3. **Be Specific**: Clear instructions = better results
4. **Add Context**: Include gaming industry knowledge in your instructions
5. **Iterate**: Your first version won't be perfect - keep refining!

## Gaming-Specific Examples Covered

- Slot game feature generation
- Player support ticket analysis
- Bug report classification
- Game math validation
- Code documentation
- Release notes generation
- Test case creation
- Commit message formatting

---

**Questions?** Review the inline comments in each lesson file for detailed explanations!
