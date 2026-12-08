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

Initial observation: **Needs final retest after prompt refinement**

The first live run suggested checkout based on the current checked-in state.
The system prompt was subsequently strengthened to require an explicit
check-in/check-out choice and prohibit inference from booking state. Retest
this scenario after the refinement before recording it as passed.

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

The implementation previously passed all nine automated tests. The schema
conversion test was updated to use the MCP SDK v2 `input_schema` property;
rerun the test suite after packaging and record the final result.

Do not include raw API keys, environment files, or unredacted session histories
in submitted traces.
