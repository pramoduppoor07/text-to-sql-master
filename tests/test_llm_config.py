"""Unit tests for Groq configuration and LLM initialization."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.agent import nodes
from app.config import Settings


def test_settings_loads_groq_defaults_and_api_key(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TEXT2SQL_MODEL=groq:openai/gpt-oss-120b\n"
        "GROQ_API_KEY=gsk_test_from_dotenv\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("TEXT2SQL_GROQ_API_KEY", raising=False)
    monkeypatch.delenv("TEXT2SQL_MODEL", raising=False)

    cfg = Settings(_env_file=env_file)
    assert cfg.model == "groq:openai/gpt-oss-120b"
    assert cfg.groq_api_key == "gsk_test_from_dotenv"
    assert cfg.groq_base_url == "https://api.groq.com/openai/v1"


def test_get_llm_uses_langchain_groq_when_available(monkeypatch):
    nodes.get_llm.cache_clear()
    sentinel = object()
    mock_init = MagicMock(return_value=sentinel)

    monkeypatch.setattr(nodes, "init_chat_model", mock_init)
    monkeypatch.setattr(nodes.settings, "model", "groq:llama-3.3-70b-versatile")
    monkeypatch.setattr(nodes.settings, "temperature", 0.0)
    monkeypatch.setattr(nodes.settings, "groq_api_key", "gsk_secret")

    try:
        assert nodes.get_llm() is sentinel
        mock_init.assert_called_once_with(
            "groq:llama-3.3-70b-versatile",
            temperature=0.0,
            api_key="gsk_secret",
        )
    finally:
        nodes.get_llm.cache_clear()


def test_get_llm_falls_back_to_openai_compatible_groq_endpoint(monkeypatch):
    nodes.get_llm.cache_clear()
    sentinel = object()

    def fake_init(model, **kwargs):
        if model.startswith("groq:"):
            raise ImportError("No module named 'langchain_groq'")
        return sentinel

    mock_init = MagicMock(side_effect=fake_init)
    monkeypatch.setattr(nodes, "init_chat_model", mock_init)
    monkeypatch.setattr(nodes.settings, "model", "groq:openai/gpt-oss-20b")
    monkeypatch.setattr(nodes.settings, "temperature", 0.1)
    monkeypatch.setattr(nodes.settings, "groq_api_key", "gsk_secret")
    monkeypatch.setattr(nodes.settings, "groq_base_url", "https://api.groq.com/openai/v1")

    try:
        assert nodes.get_llm() is sentinel
        assert mock_init.call_count == 2
        mock_init.assert_any_call(
            "openai:openai/gpt-oss-20b",
            base_url="https://api.groq.com/openai/v1",
            temperature=0.1,
            api_key="gsk_secret",
        )
    finally:
        nodes.get_llm.cache_clear()


def test_get_llm_raises_helpful_error_when_neither_provider_installed(monkeypatch):
    nodes.get_llm.cache_clear()
    monkeypatch.setattr(
        nodes,
        "init_chat_model",
        MagicMock(side_effect=ImportError("missing provider")),
    )
    monkeypatch.setattr(nodes.settings, "model", "groq:llama-3.3-70b-versatile")
    monkeypatch.setattr(nodes.settings, "groq_api_key", "gsk_secret")

    try:
        with pytest.raises(RuntimeError, match="langchain-groq"):
            nodes.get_llm()
    finally:
        nodes.get_llm.cache_clear()


def test_get_llm_supports_bare_model_name_with_groq_key(monkeypatch):
    nodes.get_llm.cache_clear()
    sentinel = object()
    mock_init = MagicMock(return_value=sentinel)

    monkeypatch.setattr(nodes, "init_chat_model", mock_init)
    monkeypatch.setattr(nodes.settings, "model", "llama-3.1-8b-instant")
    monkeypatch.setattr(nodes.settings, "temperature", 0.0)
    monkeypatch.setattr(nodes.settings, "groq_api_key", "gsk_secret")

    try:
        assert nodes.get_llm() is sentinel
        mock_init.assert_called_once_with(
            "groq:llama-3.1-8b-instant",
            temperature=0.0,
            api_key="gsk_secret",
        )
    finally:
        nodes.get_llm.cache_clear()
