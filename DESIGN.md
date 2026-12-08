# Design Note — Sunrise Hostel Concierge

The solution separates language understanding from booking access. A Python
concierge agent communicates with a dedicated MCP server over STDIO. The
server exposes exactly two tools: a read-only booking lookup and a booking
status update. This keeps the model's capabilities narrow and makes the
available actions explicit.

Guest identity is supplied by the host application through an environment
context passed to the MCP server subprocess. The guest does not provide a
booking ID or room number, and the server filters every operation using that
context. This is a mock authentication boundary for the assignment; a real
deployment would derive the context from a verified login session.

The write path is protected outside the model. When the model requests a
status update, the Python host displays the requested transition and requires
an explicit `yes` before calling the MCP write tool. The server independently
validates the target status and allowed state transition. This defense in
depth prevents a model response alone from changing booking data.

The implementation uses a local JSON file to keep the demonstration simple
and reproducible. Atomic replacement is used when saving updates. The agent
uses a bounded tool-processing loop and stores conversation history so that
a session can retain context. Unsupported requests are declined.

The main trade-off is simplicity versus production readiness. A JSON file and
environment-based demo identity are suitable for a small assignment but do
not provide the concurrency, auditability, or identity assurance expected in
a real hostel system. Those would be replaced by a transactional datastore,
verified application authentication, and structured audit records.
