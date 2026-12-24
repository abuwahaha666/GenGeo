from dataclasses import replace

import httpx
import pytest

from gengeo import llm
from gengeo.config import OPENAI_BASE_URL


def test_hosted_endpoint_requires_opt_in_and_scopes_credentials(monkeypatch):
    monkeypatch.delenv("GENGEO_LLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(llm, "settings", replace(llm.settings, llm_base_url="", llm_model="gpt-5.4-mini"))

    with pytest.raises(llm.ModelConfigurationError, match="GENGEO_LLM_BASE_URL"):
        llm.OpenAICompatibleChat()
    with pytest.raises(llm.ModelConfigurationError, match="OPENAI_API_KEY"):
        llm.OpenAICompatibleChat(base_url=OPENAI_BASE_URL)

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def post(url, *, headers, json, timeout):
        assert url == f"{OPENAI_BASE_URL}/chat/completions"
        assert headers == {"Authorization": "Bearer test-key"}
        assert json["model"] == "gpt-5.4-mini"
        assert json["store"] is False
        return httpx.Response(200, json={"choices": [{"message": {"content": "response"}}]},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(llm.httpx, "post", post)
    client = llm.OpenAICompatibleChat(base_url=OPENAI_BASE_URL)
    assert client.chat([{"role": "user", "content": "Test"}]) == "response"
    assert llm.OpenAICompatibleChat(base_url="https://other.example/v1").headers == {}
