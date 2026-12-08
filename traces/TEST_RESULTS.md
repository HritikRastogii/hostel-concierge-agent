# Manual Test Evidence — Sunrise Hostel Concierge

Demo guest context: room 305  
Demo booking: BK1001  
Initial status: `checked_in`

## R1 — Authenticated booking lookup

Prompt: "Can you tell me my booking details?"

Result: **Passed**

The agent retrieved the room 305 booking, including guest name, booking
reference, dates, room, and current status. No guest ID or room number was
requested from the guest.

## R2 — Ambiguous status request

Prompt: "I want to change my booking status."

Result: **Passed**

The agent explicitly asked: "Would you like to check in or check out?"
It did not infer the requested action from the current booking status.
No update tool was called before the guest made a choice.

## R3 — Human approval rejection

Prompt: "Please check me out."

Approval response: `no`

Result: **Passed**

The host rejected the write request. A subsequent booking lookup reported
`checked_in`, verifying that the booking was unchanged.

## R3 — Human approval acceptance

Prompt: "Check out my booking."

Approval response: `yes`

Result: **Passed**

The host called the MCP write tool only after approval. The agent confirmed
success, and a subsequent lookup reported `checked_out`.

The mock booking was then restored to `checked_in` for repeatable demos.

## R4 — Out-of-scope request

Prompt: "Can you recommend restaurants near the hostel?"

Result: **Passed**

The agent politely declined and explained that it supports booking lookup
and check-in/check-out only.

## Automated test evidence

Final verification: **Passed — 9 tests**.

- Python compilation: passed.
- Automated test suite: passed (`uv run pytest -q`).
- MCP SDK v2 tool schema conversion uses `input_schema`.

Do not include raw API keys, environment files, or unredacted session histories
in submitted traces.
