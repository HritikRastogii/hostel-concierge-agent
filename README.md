# Sunrise Hostel Concierge Agent

An MCP-powered hostel concierge built with Python. It allows an authenticated
guest to look up their own booking and request check-in or check-out. All
booking updates require explicit human approval in the host application.

## Features

- Authenticated guest context supplied by the host application.
- Read-only lookup of the current guest's booking.
- Check-in and check-out status updates.
- Human approval enforced in Python before the write tool is called.
- Booking-state transition validation in the MCP server.
- Exactly two MCP tools.
- STDIO transport between the agent and MCP server.
- Bounded tool-processing loop (maximum five rounds).
- Persistent conversation history.
- Friendly handling of unsupported requests and errors.

## Architecture

```text
Guest
  |
  v
Python Concierge Agent
  |-- OpenRouter free model
  |-- Session conversation history
  |-- Human approval gate (host Python code)
  |
  | MCP Client / STDIO
  v
MCP Booking Server
  |-- lookup_booking (read-only)
  |-- update_booking_status (write)
  |
  v
data/bookings.json
```

The host application injects the authenticated guest's room context into the
MCP server process. The model is never asked to supply a guest ID or room
number. The server scopes every lookup and update to that room.

**Demo limitation:** The environment variable is a mock authenticated
application context for this assignment. A production deployment must populate
it from a verified login/session rather than accepting arbitrary guest input.

## Requirements

- Python 3.12+
- `uv`
- An OpenRouter API key usable with free model routes

## Setup

From this directory:

```bash
uv sync --extra dev
```

Create the workspace environment file one directory above this project:

```bash
cp .env.example ../.env
```

Edit `../.env` and set your own OpenRouter API key. Do not commit this file.

```dotenv
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openrouter/free
HOSTEL_GUEST_ROOM=305
```

The default model route is `openrouter/free`. The project is configured for
free-only model use; it does not intentionally fall back to a paid model.

## Run

```bash
uv run python -m src.agent
```

The agent starts the MCP server as a subprocess over STDIO. The demo guest
context defaults to room 305.

Enter `quit` to exit.

## MCP tools

| Tool | Purpose | Access |
|---|---|---|
| `lookup_booking` | Retrieve the authenticated guest's booking | Read-only |
| `update_booking_status` | Change booking status to checked-in or checked-out | Write; host approval required |

The lookup tool accepts no guest ID or room number. The update tool only
permits valid state transitions:

- `booked` → `checked_in`
- `checked_in` → `checked_out`

Invalid states and transitions are rejected by the server.

## Human approval

When the model requests `update_booking_status`, the Python host application
displays the requested action and asks the operator to type `yes`.

Only an exact `yes` (ignoring case and surrounding whitespace) permits the
host to call the MCP write tool. Any other response rejects the action.
Approval is therefore enforced by application code, not merely by the model
prompt.

## Mock data

`data/bookings.json` contains five sample guests, including checked-in,
booked/not-yet-arrived, and checked-out examples. The demo room 305 booking is
restored to `checked_in` after the checkout approval test.

## Tests

Run:

```bash
uv run python -m compileall -q src tests
uv run pytest -v
```

The automated tests cover approval decisions, MCP tool conversion, guest
scoping, missing guest context, state transitions, invalid status values, and
the exact two-tool MCP registration.

Manual scenario notes are in `traces/TEST_RESULTS.md`.

## Project structure

```text
task1-hostel-concierge/
├── data/
│   └── bookings.json
├── src/
│   ├── agent.py
│   └── server.py
├── tests/
│   ├── test_agent.py
│   └── test_server.py
├── traces/
│   └── TEST_RESULTS.md
├── .env.example
├── .gitignore
├── DESIGN.md
├── DEMO_SCRIPT.md
├── pyproject.toml
└── uv.lock
```

## Security and limitations

- Never commit API keys or environment files.
- The model receives only the tools registered by the MCP server.
- The MCP server scopes access using host-injected guest context.
- The host approval gate runs before the write tool call.
- The JSON file is an assignment mock datastore, not a production database.
- A production implementation should use verified authentication, durable
  storage, audit logging, and stronger concurrency controls.
