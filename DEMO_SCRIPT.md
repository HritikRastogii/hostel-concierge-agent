# Demo Script (2–3 minutes)

## 1. Introduction (15 seconds)

"This is the Sunrise Hostel Concierge. It uses a Python agent and an MCP
server. The guest identity is supplied by the host application, and the agent
can access only two booking tools."

## 2. Start the application (15 seconds)

```bash
uv run python -m src.agent
```

Show that the MCP server connects and exactly the expected tools are available.

## 3. Booking lookup (25 seconds)

Prompt:

"Can you tell me my booking details?"

Show the room 305 booking returned by the lookup tool.

## 4. Clarification (20 seconds)

Prompt:

"I want to change my booking status."

Expected: the agent asks whether the guest means check-in or check-out. It
must not infer the action from the current status.

## 5. Human approval (40 seconds)

Prompt:

"Please check me out."

At the approval prompt, enter `no`. Show that no change is made.

Repeat the request in a clean session and enter `yes`. Show the successful
update, then ask for the current booking status to verify persistence.

## 6. Out-of-scope request (20 seconds)

Prompt:

"Can you recommend restaurants near the hostel?"

Show the polite refusal and explanation of supported capabilities.

## 7. Close (10 seconds)

"The agent uses a narrow MCP tool surface, server-side state validation,
host-enforced human approval, and a bounded tool loop."
