# Lesson 0: Basic Agent Creation and Prompting with Google ADK
# Course for Light & Wonder (LNW) Software Developers

import os
from dotenv import load_dotenv
from google.adk.agents import Agent

# Load environment variables from .env file
load_dotenv()

# BASIC CONCEPT: In Google ADK, you create an Agent with:
# - name: Identifier for your agent
# - model: The Gemini model to use (e.g., "gemini-2.5-flash")
# - instruction: Your prompt/instructions for the agent
# - tools: Optional list of tools the agent can use

# Example 1: Simple Code Review Assistant
# This agent helps review code snippets for common issues

root_agent = Agent(
    name="code_reviewer",
    model="gemini-2.5-flash",
    instruction="You are a code reviewer for a gaming company. Review code for bugs, performance issues, and best practices."
)

# # Test the agent
# code_snippet = """
# def get_player_balance(player_id):
#     balance = db.query(f"SELECT balance FROM players WHERE id = {player_id}")
#     return balance
# """

# response = code_review_agent.query(code_snippet)
# print(response)


# Example 2: Using Variables in Instructions (Interpolation)
# You can customize agent instructions based on context

# game_name = "Rainbow Riches"
# platform = "mobile"

# game_helper_agent = Agent(
#     name="game_helper",
#     model="gemini-2.5-flash",
#     instruction=f"""You are a helpful assistant for the {game_name} game on {platform}.
#     Answer player questions about game features, rules, and gameplay.
#     Be friendly and concise."""
# )

# response = game_helper_agent.query("How do I trigger the bonus round?")
# print(response)


# Example 3: Documentation Generator Agent
# Real-world use case: Generate documentation for game APIs

# doc_agent = Agent(
#     name="doc_generator",
#     model="gemini-2.5-flash",
#     instruction="""You are a technical writer for a gaming company.
#     Generate clear, concise API documentation with examples.
#     Include: endpoint description, parameters, response format, and example code."""
# )

# api_info = """
# Endpoint: GET /api/v1/player/achievements
# Returns list of player achievements with unlock dates
# Parameters: player_id (required), game_id (optional)
# """

# response = doc_agent.query(f"Generate documentation for: {api_info}")
# print(response)


# Practical Example: Feature Name Generator for Slot Games
# Use case: Marketing team needs creative names for new game features

# feature_generator = Agent(
#     name="feature_name_generator",
#     model="gemini-2.5-flash",
#     instruction="""You are a creative game designer specializing in slot game features.
#     Generate catchy, memorable names for game features that appeal to casino players.
#     Names should be exciting and hint at the feature's benefit.
#     Provide 3-5 options with brief explanations."""
# )

# Test it with a feature description
# feature_description = """
# A bonus feature where players can win extra spins if they collect 3 golden coins
# during a regular spin. The feature can retrigger unlimited times.
# """

# print("=== Feature Name Generator ===")
# print(f"Feature Description: {feature_description.strip()}")
# print("\nGenerated Names:")
# response = feature_generator.query(f"Generate creative names for this slot game feature: {feature_description}")
# print(response)


# KEY TAKEAWAYS:
# 1. Google ADK uses Agent class with clear separation of concerns
# 2. The 'instruction' parameter is where your prompt goes
# 3. You can use Python f-strings to create dynamic instructions
# 4. Keep instructions clear and specific to the agent's purpose
# 5. Test your agent with realistic inputs from your domain
