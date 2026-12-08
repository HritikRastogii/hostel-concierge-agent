import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

PROJECT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = PROJECT_DIR.parent
ENV_FILE = WORKSPACE_DIR / ".env"
HISTORY_FILE = PROJECT_DIR / "traces" / "session_history.json"
SERVER_FILE = PROJECT_DIR / "src" / "server.py"

load_dotenv(ENV_FILE)

MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
MAX_TOOL_ITERATIONS = 5
GUEST_ID = os.getenv("HOSTEL_GUEST_ID", "BK1001")
GUEST_ROOM = os.getenv("HOSTEL_GUEST_ROOM", "305")

SYSTEM_PROMPT = """
You are the Sunrise Hostel Concierge Agent.

Help the currently authenticated guest with their own booking only.
Use the lookup_booking tool to retrieve booking information.
Never ask the guest for a booking ID, guest ID, or room number.
Never attempt to access another guest's booking.

You may help with booking lookup and check-in/check-out only.
Politely decline requests outside these capabilities.

If the guest asks to change their booking status without explicitly saying
check-in or check-out, you MUST ask: "Would you like to check in or check out?"
Do not infer the requested action from the current booking status, dates, or
previous suggestions. Do not call the update tool until the guest explicitly
chooses one of those actions.

If the guest requests checkout at a future date or time, explain that
future checkout scheduling is not supported. Ask whether they want to check
out immediately instead. Do not call the update tool unless they explicitly
confirm immediate checkout.

Before requesting an update, make sure the guest clearly requested the action.
The host application enforces human approval separately. Never claim an update
has succeeded unless the update tool returns success=true.

Explain booking state restrictions clearly. Do not invent booking details.
Keep responses concise, friendly, and professional.
"""

def load_history() -> list[dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_history(history: list[dict[str, Any]]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(
        json.dumps(history, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def approval_decision(answer: str) -> bool:
    return answer.strip().lower() == "yes"


def contains_future_schedule_request(text: str) -> bool:
    patterns = (
        r"\btomorrow\b",
        r"\bthe day after tomorrow\b",
        r"\bnext week\b",
        r"\bin\s+\d+\s+(?:days?|weeks?)\b",
    )
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def mcp_tools_to_openai(tools: list[Any]) -> list[dict[str, Any]]:
    converted = []
    for tool in tools:
        converted.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        })
    return converted


def result_to_text(result: Any) -> str:
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return json.dumps(structured, ensure_ascii=False, default=str)

    content = getattr(result, "content", []) or []
    parts = []
    for item in content:
        text = getattr(item, "text", None)
        if text:
            parts.append(text)

    if parts:
        return "\n".join(parts)

    return json.dumps(
        result.model_dump(exclude_none=True)
        if hasattr(result, "model_dump") else str(result),
        ensure_ascii=False,
        default=str,
    )


async def run_agent_turn(
    session: ClientSession,
    client: AsyncOpenAI,
    history: list[dict[str, Any]],
    user_text: str,
) -> str:
    tools_result = await session.list_tools()
    tools = mcp_tools_to_openai(tools_result.tools)

    history.append({"role": "user", "content": user_text})
    save_history(history)

    for iteration in range(MAX_TOOL_ITERATIONS):
        response = await client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, *history],
            tools=tools,
            tool_choice="auto",
            temperature=0.2,
        )

        message = response.choices[0].message
        tool_calls = message.tool_calls or []

        if not tool_calls:
            answer = message.content or "I couldn't generate a response."
            history.append({"role": "assistant", "content": answer})
            save_history(history)
            return answer

        history.append(message.model_dump(exclude_none=True))
        save_history(history)

        for tool_call in tool_calls:
            tool_name = tool_call.function.name

            try:
                arguments = json.loads(tool_call.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = {}

            if tool_name == "update_booking_status":
                requested_status = arguments.get("new_status", "")

                if contains_future_schedule_request(user_text):
                    tool_output = {
                        "success": False,
                        "message": (
                            "Future checkout scheduling is not supported. "
                            "Do not update the booking. Ask the guest whether "
                            "they explicitly want to check out immediately."
                        ),
                    }
                    print(
                        "Future checkout request detected. No update was made; "
                        "the guest must confirm immediate checkout."
                    )
                else:
                    print("\nHUMAN APPROVAL REQUIRED")
                    print(f"Requested booking action: {requested_status}")
                    print("This will update the authenticated guest's booking.")
                    answer = input("Approve this action? Type 'yes' to approve: ")

                    if not approval_decision(answer):
                        tool_output = {
                            "success": False,
                            "message": "Human approval was not granted. No booking change was made.",
                        }
                        print("Update rejected. No booking change was made.")
                    else:
                        result = await session.call_tool(
                            tool_name,
                            arguments={"new_status": requested_status},
                        )
                        tool_output = result_to_text(result)

            elif tool_name == "lookup_booking":
                result = await session.call_tool(
                    tool_name,
                    arguments={},
                )
                tool_output = result_to_text(result)

            else:
                tool_output = json.dumps({
                    "success": False,
                    "message": "Tool is not permitted by this application.",
                })

            if not isinstance(tool_output, str):
                tool_output = json.dumps(tool_output, ensure_ascii=False)

            history.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": tool_output,
            })
            save_history(history)

    stop_message = (
        "I've reached the maximum of five tool-processing rounds for this "
        "request. To avoid taking unintended actions, I've stopped. "
        "Please try a simpler request."
    )
    history.append({"role": "assistant", "content": stop_message})
    save_history(history)
    return stop_message


async def main() -> None:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError(
            f"OPENROUTER_API_KEY is missing. Expected it in {ENV_FILE}"
        )

    print("Sunrise Hostel Concierge")
    print(f"Demo authenticated guest context: guest {GUEST_ID}, room {GUEST_ROOM}")
    print(f"Model route: {MODEL} (free-only configuration)")
    print("Type 'quit' to exit.\n")

    server_env = os.environ.copy()
    server_env["HOSTEL_GUEST_ID"] = GUEST_ID
    server_env["HOSTEL_GUEST_ROOM"] = GUEST_ROOM

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_FILE)],
        cwd=str(PROJECT_DIR),
        env=server_env,
    )

    client = AsyncOpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        default_headers={
            "HTTP-Referer": "https://localhost",
            "X-Title": "Sunrise Hostel Concierge",
        },
    )

    history = load_history()

    try:
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                available = await session.list_tools()
                names = {tool.name for tool in available.tools}
                expected = {"lookup_booking", "update_booking_status"}
                if names != expected:
                    raise RuntimeError(
                        f"Unexpected MCP tools registered: {sorted(names)}"
                    )

                print("MCP server connected. Both expected tools are available.\n")

                while True:
                    try:
                        user_text = input("Guest: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print("\nGoodbye.")
                        break

                    if user_text.lower() in {"quit", "exit"}:
                        print("Goodbye.")
                        break
                    if not user_text:
                        continue

                    try:
                        answer = await run_agent_turn(
                            session, client, history, user_text
                        )
                        print(f"\nConcierge: {answer}\n")
                    except Exception as exc:
                        print(
                            "\nConcierge error: The request could not be "
                            f"completed ({type(exc).__name__}). "
                            "Please try again.\n"
                        )
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
