# agents/chat.py
"""
Chat agent for post-analysis conversation.
Uses function calling to query validation results.
"""
import os
import json
from typing import List, Dict, Any, Optional

# Load .env
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from .tools import ResultsTools


class Colors:
    """ANSI colors for terminal output."""
    CYAN = "\033[96m"
    YELLOW = "\033[93m"
    GREEN = "\033[92m"
    MAGENTA = "\033[95m"
    DIM = "\033[2m"
    RESET = "\033[0m"
    BOLD = "\033[1m"


class ChatAgent:
    """
    Chat agent that answers questions about validation results.
    
    Uses OpenRouter API with function calling.
    Falls back to CHAT_MODEL -> LLM_MODEL -> default.
    """
    
    OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
    DEFAULT_MODEL = "anthropic/claude-sonnet-4"
    
    def __init__(self, results: dict, schema: dict = None, data: list = None, verbose: bool = True):
        """
        Initialize chat agent.
        
        Args:
            results: Validation results from pipeline
            schema: Schema dict
            data: Original data rows
            verbose: Show tool call logging
        """
        self.tools = ResultsTools(results, schema, data)
        self.verbose = verbose
        
        # Get model from env (CHAT_MODEL -> LLM_MODEL -> default)
        self.model = os.getenv("CHAT_MODEL") or os.getenv("LLM_MODEL") or self.DEFAULT_MODEL
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not set in .env")
        
        # Conversation history
        self.messages: List[dict] = []
        
        # System prompt with context
        summary = self.tools.get_summary()
        self.system_prompt = f"""You are a data quality analyst assistant. You help users understand validation results and identify data quality issues.

## Validation Summary
- Total rows: {summary['total_rows']}
- Total issues: {summary['total_issues']}
- Issues by type: {json.dumps(summary['issues_by_type'])}
- Issues by field: {json.dumps(summary['issues_by_field'])}

## Tool Selection Guide
Use the RIGHT tool for each request:
- **get_summary()** - Overview of all issues
- **query_issues(field, issue_type)** - List issues matching filters
- **get_example_rows(issue_type, field, n)** - Get FULL ROW DATA with issues (use this when user asks to "show data", "see the row", "full details")
- **get_field_distribution(field)** - Stats for a field
- **get_schema_info(field)** - Schema constraints
- **explain_issue_type(type)** - What an issue means
- **get_worst_rows(n)** - Rows with most issues

IMPORTANT: When user asks to see "full data", "actual row", or "show me the row" - use get_example_rows, NOT query_issues.

## Guidelines
- Be concise but helpful
- Always use tools to get data, never guess
- Format results clearly with markdown
- Offer follow-up suggestions
"""
    
    def _log(self, message: str, color: str = Colors.DIM):
        """Print log message if verbose."""
        if self.verbose:
            print(f"{color}{message}{Colors.RESET}")
    
    def _call_api(self, messages: List[dict], tools: List[dict] = None) -> dict:
        """Call OpenRouter API."""
        import httpx
        
        payload = {
            "model": self.model,
            "messages": messages,
        }
        
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        
        response = httpx.post(
            self.OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=60.0
        )
        response.raise_for_status()
        return response.json()
    
    def _execute_tool_calls(self, tool_calls: List[dict]) -> List[dict]:
        """Execute tool calls and return results."""
        results = []
        
        for tc in tool_calls:
            func = tc.get("function", {})
            name = func.get("name", "")
            args_str = func.get("arguments", "{}")
            
            try:
                args = json.loads(args_str)
            except json.JSONDecodeError:
                args = {}
            
            self._log(f"  🔧 Tool: {name}({json.dumps(args)})", Colors.CYAN)
            
            result = self.tools.call_tool(name, args)
            
            # Truncate large results for logging
            result_str = json.dumps(result)
            if len(result_str) > 200:
                self._log(f"     → {result_str[:200]}...", Colors.DIM)
            else:
                self._log(f"     → {result_str}", Colors.DIM)
            
            results.append({
                "tool_call_id": tc.get("id", ""),
                "role": "tool",
                "content": json.dumps(result)
            })
        
        return results
    
    def chat(self, user_message: str) -> str:
        """
        Process a user message and return response.
        
        Args:
            user_message: User's question
            
        Returns:
            Agent's response
        """
        # Add user message to history
        self.messages.append({"role": "user", "content": user_message})
        
        # Build messages with system prompt
        api_messages = [
            {"role": "system", "content": self.system_prompt}
        ] + self.messages[-10:]  # Keep last 10 turns
        
        # Get tool definitions
        tools = self.tools.get_tool_definitions()
        
        # Call API
        self._log(f"\n📤 Calling {self.model}...", Colors.YELLOW)
        
        try:
            response = self._call_api(api_messages, tools)
        except Exception as e:
            return f"Error calling API: {str(e)}"
        
        choice = response.get("choices", [{}])[0]
        message = choice.get("message", {})
        
        # Handle tool calls (may need multiple rounds)
        max_iterations = 5
        iteration = 0
        
        while message.get("tool_calls") and iteration < max_iterations:
            iteration += 1
            self._log(f"\n🔄 Tool call round {iteration}", Colors.MAGENTA)
            
            # Execute tools
            tool_results = self._execute_tool_calls(message["tool_calls"])
            
            # Add assistant message with tool calls
            api_messages.append(message)
            
            # Add tool results
            api_messages.extend(tool_results)
            
            # Call API again
            self._log(f"\n📤 Calling {self.model} with tool results...", Colors.YELLOW)
            response = self._call_api(api_messages, tools)
            choice = response.get("choices", [{}])[0]
            message = choice.get("message", {})
        
        # Extract final response
        assistant_response = message.get("content", "I couldn't generate a response.")
        
        # Add to history
        self.messages.append({"role": "assistant", "content": assistant_response})
        
        self._log(f"\n✅ Response generated", Colors.GREEN)
        
        return assistant_response
    
    def run_interactive(self):
        """Run interactive chat loop."""
        print(f"\n{Colors.BOLD}{'='*60}{Colors.RESET}")
        print(f"{Colors.BOLD}Data Quality Chat{Colors.RESET}")
        print(f"{Colors.DIM}Model: {self.model}{Colors.RESET}")
        print(f"{Colors.DIM}Type 'exit' or 'quit' to end{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*60}{Colors.RESET}\n")
        
        # Show quick summary
        summary = self.tools.get_summary()
        print(f"{Colors.CYAN}📊 Quick Summary:{Colors.RESET}")
        print(f"   {summary['total_rows']} rows, {summary['total_issues']} issues")
        print(f"   Top issues: {', '.join(list(summary['issues_by_type'].keys())[:3])}")
        print()
        
        while True:
            try:
                user_input = input(f"{Colors.GREEN}You:{Colors.RESET} ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n\nGoodbye!")
                break
            
            if not user_input:
                continue
            
            if user_input.lower() in ("exit", "quit", "q"):
                print("\nGoodbye!")
                break
            
            response = self.chat(user_input)
            print(f"\n{Colors.CYAN}Agent:{Colors.RESET} {response}\n")
