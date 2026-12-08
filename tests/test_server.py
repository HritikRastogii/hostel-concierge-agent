import json

import pytest

from src import server


@pytest.fixture
def booking_file(tmp_path, monkeypatch):
    path = tmp_path / "bookings.json"
    records = [
        {
            "id": "BK1001",
            "name": "Alex Morgan",
            "room": "305",
            "check_in": "2026-12-07",
            "check_out": "2026-12-12",
            "status": "checked_in",
        },
        {
            "id": "BK1002",
            "name": "Jamie Wilson",
            "room": "306",
            "check_in": "2026-12-09",
            "check_out": "2026-12-13",
            "status": "booked",
        },
    ]
    path.write_text(json.dumps(records), encoding="utf-8")
    monkeypatch.setattr(server, "DATA_FILE", path)
    monkeypatch.setenv("HOSTEL_GUEST_ID", "BK1001")
    monkeypatch.setenv("HOSTEL_GUEST_ROOM", "305")
    return path


def test_lookup_returns_authenticated_guest_only(booking_file):
    result = server._lookup_booking()
    assert result["success"] is True
    assert result["booking"]["room"] == "305"
    assert result["booking"]["id"] == "BK1001"


def test_update_checkin_to_checkout(booking_file):
    result = server._update_booking_status("checked_out")
    assert result["success"] is True
    assert result["status"] == "checked_out"


def test_reject_invalid_status(booking_file):
    result = server._update_booking_status("cancelled")
    assert result["success"] is False


def test_reject_invalid_state_transition(booking_file):
    records = json.loads(booking_file.read_text())
    records[0]["status"] = "booked"
    booking_file.write_text(json.dumps(records))
    result = server._update_booking_status("checked_out")
    assert result["success"] is False


def test_room_context_scopes_lookup(booking_file, monkeypatch):
    monkeypatch.setenv("HOSTEL_GUEST_ID", "BK1002")
    monkeypatch.setenv("HOSTEL_GUEST_ROOM", "306")
    result = server._lookup_booking()
    assert result["booking"]["room"] == "306"
    assert result["booking"]["id"] == "BK1002"


def test_missing_guest_context_is_rejected(booking_file, monkeypatch):
    monkeypatch.delenv("HOSTEL_GUEST_ID", raising=False)
    monkeypatch.delenv("HOSTEL_GUEST_ROOM", raising=False)
    with pytest.raises(RuntimeError):
        server._lookup_booking()


def test_exactly_two_mcp_tools_registered():
    import asyncio
    tools = asyncio.run(server.server.list_tools())
    names = {tool.name for tool in tools}
    assert names == {"lookup_booking", "update_booking_status"}



def test_guest_id_and_room_must_both_match(booking_file, monkeypatch):
    monkeypatch.setenv("HOSTEL_GUEST_ID", "BK1002")
    monkeypatch.setenv("HOSTEL_GUEST_ROOM", "305")
    result = server._lookup_booking()
    assert result["success"] is False


def test_missing_guest_id_is_rejected(booking_file, monkeypatch):
    monkeypatch.delenv("HOSTEL_GUEST_ID", raising=False)
    with pytest.raises(RuntimeError):
        server._lookup_booking()
