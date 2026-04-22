#!/usr/bin/env python3
"""
Health Agent — Standalone CLI Application

An interactive CLI agent that uses the Health MCP Server to answer
clinical health questions about Eduardo's data. Built on the Claude
Agent SDK.

Usage:
    # Interactive mode
    python standalone_agent.py

    # Single question mode
    python standalone_agent.py "How is my weight trending?"

    # Physician mode (technical output for Dra. Mariza)
    python standalone_agent.py --physician "What are the latest lab flags?"

Environment:
    ANTHROPIC_API_KEY  — Required. Set in .env file or as environment variable.

Prerequisites:
    pip install claude-agent-sdk python-dotenv
    The Health MCP Server must be available at ../mcp_server/server.py
"""

import argparse
import os
import sys

# ---------------------------------------------------------------------------
# Load .env file (API key)
# ---------------------------------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_env_file = os.path.join(SCRIPT_DIR, ".env")
if os.path.exists(_env_file):
    try:
        from dotenv import load_dotenv
        load_dotenv(_env_file)
    except ImportError:
        # Fallback: parse .env manually if python-dotenv not installed
        with open(_env_file, "r") as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith("#") and "=" in _line:
                    _key, _val = _line.split("=", 1)
                    os.environ.setdefault(_key.strip(), _val.strip())

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

AGENT_ROOT = os.path.dirname(SCRIPT_DIR)  # 3_health_agent/
MCP_SERVER = os.path.join(AGENT_ROOT, "mcp_server", "server.py")
SYSTEM_PROMPT_PATH = os.path.join(AGENT_ROOT, "prompts", "system_prompt.md")

# ---------------------------------------------------------------------------
# System prompt loading
# ---------------------------------------------------------------------------

PHYSICIAN_ADDENDUM = """

## Physician Mode (active)

You are now in physician mode. Adjust your output as follows:
- Use technical medical language; omit lay explanations.
- Include raw values with SI units and reference ranges.
- Reference PMIDs inline (e.g., "consistent with PMID:38908268").
- Include the knowledge graph path when reasoning about mechanisms.
- Structure as: Assessment -> Data -> Mechanism -> Evidence -> Recommendation.
- This output is intended for Dra. Mariza Matheus Crivelli's review.
"""


def load_system_prompt(physician_mode=False):
    """Load the system prompt from the prompts directory."""
    if not os.path.exists(SYSTEM_PROMPT_PATH):
        print(f"Warning: System prompt not found at {SYSTEM_PROMPT_PATH}")
        print("Using minimal fallback prompt.")
        prompt = (
            "You are a clinical health analytics agent for Eduardo Crivelli. "
            "Use the available MCP tools to query his health data and provide "
            "evidence-based clinical reasoning."
        )
    else:
        with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as f:
            prompt = f.read()

    if physician_mode:
        prompt += PHYSICIAN_ADDENDUM

    return prompt


# ---------------------------------------------------------------------------
# Agent runner
# ---------------------------------------------------------------------------

async def run_agent_interactive(system_prompt):
    """Run the agent in interactive CLI mode."""
    try:
        from claude_agent_sdk import (
            ClaudeSDKClient, ClaudeAgentOptions,
            AssistantMessage, TextBlock,
        )
    except ImportError:
        print("Error: claude-agent-sdk not installed.")
        print("Install it with: pip install claude-agent-sdk")
        sys.exit(1)

    options = ClaudeAgentOptions(
        system_prompt=system_prompt,
        cwd=os.path.join(AGENT_ROOT, ".."),  # project root
        mcp_servers={
            "health": {
                "type": "stdio",
                "command": "python",
                "args": [MCP_SERVER],
            }
        },
        allowed_tools=["mcp__health__*"],
    )

    print("=" * 60)
    print("  Health Agent — Clinical Analytics for Eduardo Crivelli")
    print("=" * 60)
    print()
    print("Type your health question, or 'quit' to exit.")
    print("The agent has access to your health database, knowledge")
    print("graph, lab results, CPAP data, and PubMed evidence.")
    print()

    async with ClaudeSDKClient(options=options) as client:
        while True:
            try:
                question = input("Health> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                break

            if not question:
                continue
            if question.lower() in ("quit", "exit", "q"):
                print("Goodbye!")
                break

            try:
                await client.query(question)
                print()
                async for message in client.receive_response():
                    if isinstance(message, AssistantMessage):
                        for block in message.content:
                            if isinstance(block, TextBlock):
                                print(block.text, end="", flush=True)
                print("\n")
            except Exception as e:
                print(f"\nError: {e}\n")


async def run_agent_single(question, system_prompt):
    """Run the agent with a single question and exit."""
    try:
        from claude_agent_sdk import (
            query, ClaudeAgentOptions,
            AssistantMessage, TextBlock,
        )
    except ImportError:
        print("Error: claude-agent-sdk not installed.")
        print("Install it with: pip install claude-agent-sdk")
        sys.exit(1)

    options = ClaudeAgentOptions(
        system_prompt=system_prompt,
        cwd=os.path.join(AGENT_ROOT, ".."),  # project root
        mcp_servers={
            "health": {
                "type": "stdio",
                "command": "python",
                "args": [MCP_SERVER],
            }
        },
        allowed_tools=["mcp__health__*"],
    )

    try:
        async for message in query(prompt=question, options=options):
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        print(block.text, end="", flush=True)
        print()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Health Agent — Clinical Analytics CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python standalone_agent.py                          # Interactive mode
  python standalone_agent.py "How is my weight?"      # Single question
  python standalone_agent.py --physician "Lab flags"  # Physician mode
        """,
    )
    parser.add_argument(
        "question",
        nargs="?",
        help="A single health question to answer (omit for interactive mode).",
    )
    parser.add_argument(
        "--physician",
        action="store_true",
        help="Enable physician mode: technical language, raw values, PMID citations.",
    )

    args = parser.parse_args()

    # Check API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY not found.")
        print("Create a .env file in this directory with:")
        print("  ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)

    # Check MCP server exists
    if not os.path.exists(MCP_SERVER):
        print(f"Error: MCP server not found at {MCP_SERVER}")
        print("Make sure you're running from the agent/ directory.")
        sys.exit(1)

    system_prompt = load_system_prompt(physician_mode=args.physician)

    import anyio
    if args.question:
        anyio.run(run_agent_single, args.question, system_prompt)
    else:
        anyio.run(run_agent_interactive, system_prompt)


if __name__ == "__main__":
    main()
