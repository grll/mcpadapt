"""Regression tests for issues 09 and 10.

- 09: non-text MCP content (image/audio/embedded resource) must not raise
  ``AttributeError`` in LangChainAdapter / CrewAIAdapter, and mixed content must
  not silently drop blocks or expose a Python list repr to the agent.
- 10: CrewAIAdapter must surface ``CallToolResult.isError=True`` instead of
  returning the error text as a successful result.
"""

import asyncio
import base64

import mcp.types as types
import pytest
from pydantic import ValidationError

from mcpadapt.crewai_adapter import CrewAIAdapter
from mcpadapt.langchain_adapter import LangChainAdapter

PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\nfake-png").decode()
PNG_URL = f"data:image/png;base64,{PNG_B64}"
WAV_B64 = base64.b64encode(b"RIFF....WAVEfmt ").decode()
WAV_URL = f"data:audio/wav;base64,{WAV_B64}"


def _tool(name="grab", prop="url"):
    return types.Tool(
        name=name,
        description="Synthetic tool.",
        inputSchema={
            "type": "object",
            "properties": {prop: {"type": "string"}},
            "required": [prop],
        },
    )


def _stub(result):
    return lambda arguments: result


def _result(*content, is_error=False):
    return types.CallToolResult(content=list(content), isError=is_error)


def _image():
    return types.ImageContent(type="image", data=PNG_B64, mimeType="image/png")


def _audio():
    return types.AudioContent(type="audio", data=WAV_B64, mimeType="audio/wav")


def _text(value):
    return types.TextContent(type="text", text=value)


# --------------------------------------------------------------------------
# Plain text keeps its existing behaviour
# --------------------------------------------------------------------------
def test_single_text_content_is_unchanged_for_both_adapters():
    result = _result(_text("hello"))

    lc_tool = LangChainAdapter().adapt(_stub(result), _tool())
    assert lc_tool.invoke({"url": "u"}) == "hello"

    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool())
    assert crewai_tool._run(url="u") == "hello"


# --------------------------------------------------------------------------
# Issue 09: non-text content
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("block", "expected"),
    [(_image(), PNG_URL), (_audio(), WAV_URL)],
    ids=["image", "audio"],
)
def test_single_non_text_block_returns_data_url(block, expected):
    result = _result(block)

    lc_tool = LangChainAdapter().adapt(_stub(result), _tool())
    assert lc_tool.invoke({"url": "u"}) == expected

    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool())
    assert crewai_tool._run(url="u") == expected


def test_mixed_text_and_image_joins_both_parts():
    result = _result(_text("caption"), _image())

    lc_tool = LangChainAdapter().adapt(_stub(result), _tool())
    assert lc_tool.invoke({"url": "u"}) == f"caption\n{PNG_URL}"

    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool())
    assert crewai_tool._run(url="u") == f"caption\n{PNG_URL}"


def test_embedded_text_resource_returns_its_text():
    result = _result(
        types.EmbeddedResource(
            type="resource",
            resource=types.TextResourceContents(
                uri="file:///report.txt", mimeType="text/plain", text="report text"
            ),
        )
    )

    lc_tool = LangChainAdapter().adapt(_stub(result), _tool())
    assert lc_tool.invoke({"url": "u"}) == "report text"

    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool())
    assert crewai_tool._run(url="u") == "report text"


def test_embedded_blob_resource_returns_data_url():
    blob = base64.b64encode(b"\x01\x02\x03").decode()
    result = _result(
        types.EmbeddedResource(
            type="resource",
            resource=types.BlobResourceContents(
                uri="file:///blob.bin",
                mimeType="application/octet-stream",
                blob=blob,
            ),
        )
    )
    expected = f"data:application/octet-stream;base64,{blob}"

    lc_tool = LangChainAdapter().adapt(_stub(result), _tool())
    assert lc_tool.invoke({"url": "u"}) == expected

    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool())
    assert crewai_tool._run(url="u") == expected


def test_async_langchain_adapter_handles_non_text_result():
    result = _result(_image())

    async def afunc(arguments):
        return result

    async def run():
        tool = LangChainAdapter().async_adapt(afunc, _tool())
        return await tool.ainvoke({"url": "u"})

    assert asyncio.run(run()) == PNG_URL


def test_crewai_required_with_default_does_not_accept_null():
    tool = types.Tool(
        name="list_items",
        description="List items.",
        inputSchema={
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 10}},
            "required": ["limit"],
        },
    )
    crewai_tool = CrewAIAdapter().adapt(
        _stub(_result(_text("ok"))), tool
    )

    with pytest.raises(ValidationError):
        crewai_tool.args_schema.model_validate({"limit": None})
    with pytest.raises(ValidationError):
        crewai_tool.args_schema.model_validate({})


# --------------------------------------------------------------------------
# Issue 10: isError must not be returned as a successful result
# --------------------------------------------------------------------------
def test_crewai_adapter_raises_on_is_error_with_text():
    result = _result(_text("permission denied"), is_error=True)
    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool("delete_file"))

    with pytest.raises(ValueError, match="permission denied"):
        crewai_tool._run(url="u")


def test_crewai_adapter_raises_on_is_error_with_empty_content():
    result = _result(is_error=True)
    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool("delete_file"))

    with pytest.raises(ValueError, match="no error details"):
        crewai_tool._run(url="u")


def test_crewai_adapter_success_result_is_not_treated_as_error():
    result = _result(_text("hello"))
    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool("ok_tool"))

    assert crewai_tool._run(url="u") == "hello"


def test_crewai_adapter_multiple_text_blocks_keep_existing_repr():
    """Existing behaviour (tests/test_crewai_adapter.py) is preserved: several
    text-only blocks are returned as the string repr of the text list."""
    result = _result(_text("First response"), _text("Second response"))
    crewai_tool = CrewAIAdapter().adapt(_stub(result), _tool("multiple"))

    assert crewai_tool._run(url="u") == str(["First response", "Second response"])
