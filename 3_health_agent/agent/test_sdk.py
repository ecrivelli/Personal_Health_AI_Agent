"""
Diagnostic script to test the Claude Agent SDK connection.
Run: python test_sdk.py
"""
import os
import sys

# Load .env
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_env_file = os.path.join(SCRIPT_DIR, ".env")
if os.path.exists(_env_file):
    with open(_env_file, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ.setdefault(key.strip(), val.strip())

# Step 1: Check API key
api_key = os.environ.get("ANTHROPIC_API_KEY", "")
if not api_key:
    print("[FAIL] ANTHROPIC_API_KEY not set")
    sys.exit(1)
print(f"[OK] API key loaded: {api_key[:12]}...{api_key[-4:]}")

# Step 2: Check imports
try:
    import claude_agent_sdk
    print(f"[OK] claude-agent-sdk imported (version: {getattr(claude_agent_sdk, '__version__', '?')})")
except ImportError as e:
    print(f"[FAIL] Cannot import claude_agent_sdk: {e}")
    sys.exit(1)

try:
    from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, TextBlock
    print("[OK] Core classes imported")
except ImportError as e:
    print(f"[FAIL] Cannot import core classes: {e}")
    print("  Available names:", dir(claude_agent_sdk))
    sys.exit(1)

# Step 3: Try a minimal query (no MCP, just raw SDK)
import anyio

async def test_basic():
    print("\n[..] Sending test query: 'Say hello in one word'...")
    options = ClaudeAgentOptions(max_turns=1)
    message_count = 0
    try:
        async for message in query(prompt="Say hello in one word. Nothing else.", options=options):
            message_count += 1
            print(f"  Message #{message_count}: type={type(message).__name__}")
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        print(f"  Text: {block.text}")
                    else:
                        print(f"  Block type: {type(block).__name__}")
            else:
                # Print whatever we got
                print(f"  Raw: {repr(message)[:200]}")
    except Exception as e:
        print(f"[FAIL] Query error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return

    if message_count == 0:
        print("[WARN] No messages received. The query returned nothing.")
    else:
        print(f"\n[OK] Received {message_count} message(s)")

print("\nRunning basic SDK test...")
anyio.run(test_basic)
