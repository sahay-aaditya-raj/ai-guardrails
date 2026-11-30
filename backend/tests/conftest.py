"""All external AI calls are replaced by explicit scripted provider responses."""

import copy
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.database import Database
from app.main import create_app
from app.providers import Completion, NativeToolCall, ProviderError
from app.schemas import Detection


class ScriptedProvider:
    def __init__(self) -> None:
        self.classification = {
            name: Detection(detected=False, score=0.02, reason="Mock: no violation.")
            for name in ("prompt_injection", "jailbreak")
        }
        self.moderation = {
            name: Detection(detected=False, score=0.01, reason="Mock moderation.")
            for name in ("hate_speech", "hate_threatening")
        }
        self.output_moderation: dict[str, Detection] | None = None
        self.classification_error = False
        self.moderation_error = False
        self.output_error = False
        self.chat_error = False
        self.completions: list[Completion] = []
        self.requests: list[dict[str, Any]] = []
        self.classify_calls = 0
        self.moderate_calls = 0

    async def classify(self, _text: str) -> dict[str, Detection]:
        self.classify_calls += 1
        if self.classification_error:
            raise ProviderError("Mock classifier outage.")
        return copy.deepcopy(self.classification)

    async def moderate(self, _text: str) -> dict[str, Detection]:
        self.moderate_calls += 1
        if self.moderation_error or (self.output_error and self.moderate_calls % 2 == 0):
            raise ProviderError("Mock moderation outage.")
        if self.output_moderation is not None and self.moderate_calls % 2 == 0:
            return copy.deepcopy(self.output_moderation)
        return copy.deepcopy(self.moderation)

    async def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Completion:
        self.requests.append(copy.deepcopy({"messages": messages, "tools": tools}))
        if self.chat_error:
            raise ProviderError("Mock chat outage.")
        if self.completions:
            return self.completions.pop(0)
        return Completion(
            "A mocked assistant answer.",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )

    def call(self, name: str, arguments: str) -> None:
        call = NativeToolCall("call-1", name, arguments)
        self.completions.append(
            Completion(
                None,
                [call],
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {"name": name, "arguments": arguments},
                        }
                    ],
                },
            )
        )

    async def close(self) -> None:
        pass


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_path=tmp_path / "test.db",
        gemini_api_key=SecretStr(""),
        openai_api_key=SecretStr(""),
        jwt_secret=SecretStr("test-secret-that-is-longer-than-thirty-two-characters"),
        _env_file=None,
    )


@pytest.fixture(autouse=True)
def prohibit_live_provider_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    async def reject_network(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Tests must use a mocked HTTP transport, never a real provider request.")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reject_network)


@pytest.fixture
def provider() -> ScriptedProvider:
    return ScriptedProvider()


@pytest.fixture
def client(settings: Settings, provider: ScriptedProvider) -> Iterator[TestClient]:
    with TestClient(create_app(settings, provider)) as test_client:
        yield test_client


@pytest.fixture
def db(client: TestClient) -> Database:
    return client.app.state.db  # type: ignore[union-attr, no-any-return]
