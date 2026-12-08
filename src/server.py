import json
import os
import tempfile
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

server = MCPServer(
    name="Sunrise Hostel Booking Server",
    version="1.0.0",
    instructions="Provides authenticated guest booking lookup and booking status updates.",
)

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "bookings.json"


def _guest_context() -> tuple[str, str]:
    guest_id = os.getenv("HOSTEL_GUEST_ID", "").strip()
    room = os.getenv("HOSTEL_GUEST_ROOM", "").strip()
    if not guest_id or not room:
        raise RuntimeError("Authenticated guest context is missing")
    return guest_id, room


def _load_bookings() -> list[dict[str, Any]]:
    with DATA_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def _save_bookings(bookings: list[dict[str, Any]]) -> None:
    fd, temp_path = tempfile.mkstemp(
        dir=DATA_FILE.parent, prefix="bookings-", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(bookings, file, indent=2)
            file.write("\n")
        os.replace(temp_path, DATA_FILE)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def _lookup_booking() -> dict[str, Any]:
    guest_id, room = _guest_context()
    bookings = _load_bookings()
    booking = next(
        (b for b in bookings if b["id"] == guest_id and b["room"] == room),
        None,
    )

    if booking is None:
        return {"success": False, "message": "No booking found for the authenticated guest context."}

    return {
        "success": True,
        "booking": {
            "id": booking["id"],
            "name": booking["name"],
            "room": booking["room"],
            "check_in": booking["check_in"],
            "check_out": booking["check_out"],
            "status": booking["status"],
        },
    }


def _update_booking_status(new_status: str) -> dict[str, Any]:
    guest_id, room = _guest_context()
    target = new_status.strip().lower()

    if target not in {"checked_in", "checked_out"}:
        return {"success": False, "message": "Invalid booking status."}

    bookings = _load_bookings()
    booking = next(
        (b for b in bookings if b["id"] == guest_id and b["room"] == room),
        None,
    )

    if booking is None:
        return {"success": False, "message": "No booking found for the authenticated guest context."}

    current = booking["status"]

    if current == target:
        return {
            "success": True,
            "message": f"Your booking is already {target}.",
            "status": current,
        }

    allowed_transitions = {
        "booked": "checked_in",
        "checked_in": "checked_out",
    }

    if allowed_transitions.get(current) != target:
        return {
            "success": False,
            "message": f"Cannot change booking from {current} to {target}.",
            "status": current,
        }

    booking["status"] = target
    _save_bookings(bookings)

    return {
        "success": True,
        "message": f"Booking successfully updated to {target}.",
        "status": target,
    }


@server.tool(
    name="lookup_booking",
    description="Read the authenticated guest's own Sunrise Hostel booking. Guest ID and room are supplied by authenticated application context; neither is accepted as a tool argument.",
)
def lookup_booking() -> dict[str, Any]:
    try:
        return _lookup_booking()
    except Exception:
        return {"success": False, "message": "Booking lookup failed due to a server error."}


@server.tool(
    name="update_booking_status",
    description="Update the authenticated guest's booking status. The host application must obtain human approval before calling this tool.",
)
def update_booking_status(new_status: str) -> dict[str, Any]:
    try:
        return _update_booking_status(new_status)
    except Exception:
        return {"success": False, "message": "Booking update failed due to a server error."}


if __name__ == "__main__":
    server.run(transport="stdio")
