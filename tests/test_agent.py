from src.agent import (approval_decision, contains_future_schedule_request, mcp_tools_to_openai)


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


def test_agent_stops_after_maximum_tool_iterations(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace

    import src.agent as agent

    monkeypatch.setattr(agent, "HISTORY_FILE", tmp_path / "history.json")

    class FakeTool:
        name = "lookup_booking"
        description = "Read authenticated booking"
        input_schema = {"type": "object", "properties": {}}

    class FakeSession:
        def __init__(self):
            self.calls = 0

        async def list_tools(self):
            return SimpleNamespace(tools=[FakeTool()])

        async def call_tool(self, name, arguments):
            self.calls += 1
            return SimpleNamespace(
                structuredContent={"success": True, "message": "Lookup complete"}
            )

    class FakeClient:
        def __init__(self):
            self.calls = 0
            self.chat = SimpleNamespace(completions=self)

        async def create(self, **kwargs):
            self.calls += 1
            tool_call = SimpleNamespace(
                id=f"call-{self.calls}",
                function=SimpleNamespace(
                    name="lookup_booking",
                    arguments="{}",
                ),
            )
            message = SimpleNamespace(
                tool_calls=[tool_call],
                content=None,
                model_dump=lambda **kwargs: {
                    "role": "assistant",
                    "tool_calls": [{
                        "id": f"call-{self.calls}",
                        "type": "function",
                        "function": {
                            "name": "lookup_booking",
                            "arguments": "{}",
                        },
                    }],
                },
            )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=message)]
            )

    session = FakeSession()
    client = FakeClient()
    history = []

    answer = asyncio.run(
        agent.run_agent_turn(
            session,
            client,
            history,
            "Keep looking up my booking.",
        )
    )

    assert client.calls == agent.MAX_TOOL_ITERATIONS == 5
    assert session.calls == 5
    assert "maximum of five" in answer
    assert history[-1]["role"] == "assistant"


def test_future_checkout_never_calls_update_tool(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace

    import src.agent as agent

    monkeypatch.setattr(agent, "HISTORY_FILE", tmp_path / "history.json")
    monkeypatch.setattr("builtins.input", lambda prompt="": "yes")

    class FakeTool:
        name = "update_booking_status"
        description = "Update authenticated booking"
        input_schema = {
            "type": "object",
            "properties": {
                "new_status": {"type": "string"}
            },
        }

    class FakeSession:
        def __init__(self):
            self.update_calls = 0

        async def list_tools(self):
            return SimpleNamespace(tools=[FakeTool()])

        async def call_tool(self, name, arguments):
            self.update_calls += 1
            return SimpleNamespace(
                structuredContent={"success": True}
            )

    class FakeClient:
        def __init__(self):
            self.calls = 0
            self.chat = SimpleNamespace(completions=self)

        async def create(self, **kwargs):
            self.calls += 1

            if self.calls == 1:
                tool_call = SimpleNamespace(
                    id="future-checkout-call",
                    function=SimpleNamespace(
                        name="update_booking_status",
                        arguments='{"new_status":"checked_out"}',
                    ),
                )
                message = SimpleNamespace(
                    tool_calls=[tool_call],
                    content=None,
                    model_dump=lambda **kwargs: {
                        "role": "assistant",
                        "tool_calls": [{
                            "id": "future-checkout-call",
                            "type": "function",
                            "function": {
                                "name": "update_booking_status",
                                "arguments": '{"new_status":"checked_out"}',
                            },
                        }],
                    },
                )
            else:
                message = SimpleNamespace(
                    tool_calls=[],
                    content="I cannot schedule a future checkout. Would you like to check out now?",
                )

            return SimpleNamespace(
                choices=[SimpleNamespace(message=message)]
            )

    session = FakeSession()
    client = FakeClient()

    answer = asyncio.run(
        agent.run_agent_turn(
            session,
            client,
            [],
            "Check me out tomorrow at 7 am.",
        )
    )

    assert session.update_calls == 0
    assert "check out now" in answer.lower()



def test_future_checkout_requests_are_detected():
    assert contains_future_schedule_request("Check me out tomorrow at 7 am.")
    assert contains_future_schedule_request("Please check me out next week.")
    assert contains_future_schedule_request("Check me out in 2 days.")
    assert not contains_future_schedule_request("Please check me out now.")
    assert not contains_future_schedule_request("I want to check out.")
