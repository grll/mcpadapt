"""Helpers for converting MCP ``CallToolResult`` content into plain text.

LangChain and CrewAI tools are exposed as string-returning callables.  MCP tool
results are richer than a single text block, so converting them must not assume
``content[0].text`` exists or silently drop non-text blocks.
"""

from __future__ import annotations

import mcp.types as types


def _data_url(mime_type: str | None, data: str) -> str:
    """Return a base64 data URL so binary payloads survive the conversion."""
    return f"data:{mime_type or 'application/octet-stream'};base64,{data}"


def content_block_to_text(content: types.ContentBlock) -> str:
    """Convert one MCP content block to text.

    - ``TextContent`` and text ``EmbeddedResource`` return their text verbatim.
    - ``ImageContent`` / ``AudioContent`` / blob resources are rendered as
      data URLs instead of being dropped or raising ``AttributeError``.
    - ``ResourceLink`` returns its URI.
    - Unknown block types raise a clear ``ValueError`` (never ``AttributeError``).
    """
    if isinstance(content, types.TextContent):
        return content.text
    if isinstance(content, types.ImageContent):
        return _data_url(content.mimeType, content.data)
    if isinstance(content, types.AudioContent):
        return _data_url(content.mimeType, content.data)
    if isinstance(content, types.ResourceLink):
        return str(content.uri)
    if isinstance(content, types.EmbeddedResource):
        resource = content.resource
        if isinstance(resource, types.TextResourceContents):
            return resource.text
        if isinstance(resource, types.BlobResourceContents):
            return _data_url(resource.mimeType, resource.blob)
        raise ValueError(
            f"Unsupported embedded resource type: {type(resource).__name__}"
        )
    raise ValueError(f"Unsupported MCP content type: {type(content).__name__}")


def call_tool_result_to_text(result: types.CallToolResult) -> str:
    """Convert every content block of a ``CallToolResult`` into one string.

    A single text block returns exactly its text (unchanged behaviour).  Multiple
    blocks are joined with newlines, preserving non-text blocks as data URLs
    instead of discarding them.  Empty content returns an empty string.
    """
    return "\n".join(content_block_to_text(block) for block in result.content)
