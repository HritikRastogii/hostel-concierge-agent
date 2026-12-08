from src.agent import approval_decision, mcp_tools_to_openai


def test_approval_requires_exact_yes():
    assert approval_decision("yes") is True
    assert approval_decision(" YES ") is True
    assert approval_decision("no") is False
    assert approval_decision("y") is False
    assert approval_decision("") is False


def test_mcp_tools_are_converted():
    class FakeTool:
        def __init__(self, name):
            self.name = name
            self.description = "test description"
            self.input_schema = {"type": "object", "properties": {}}

    converted = mcp_tools_to_openai([
        FakeTool("lookup_booking"),
        FakeTool("update_booking_status"),
    ])

    assert len(converted) == 2
    assert converted[0]["function"]["name"] == "lookup_booking"
    assert converted[1]["function"]["name"] == "update_booking_status"
