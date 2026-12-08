"""An example of using the LangChain adapter to adapt MCP tools to LangChain tools.

This example uses Floo, a remote MCP server for building and running
production web apps: hosting, Postgres, auth, scheduled jobs and storage,
managed through MCP. See https://getfloo.com/docs/guides/mcp for details.

Set FLOO_KEY to your Floo API key (used as the Authorization Bearer header)
and ANTHROPIC_API_KEY for the model, e.g. in a .env file at the root of the
project.
"""

import os

# Import relevant functionality
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from mcpadapt.core import MCPAdapt
from mcpadapt.langchain_adapter import LangChainAdapter
from dotenv import load_dotenv

load_dotenv()
if not os.environ.get("ANTHROPIC_API_KEY"):
    raise ValueError(
        "ANTHROPIC_API_KEY is not set create a .env file at the root of the project with ANTHROPIC_API_KEY=<your-api-key>"
    )
if not os.environ.get("FLOO_KEY"):
    raise ValueError(
        "FLOO_KEY is not set create a .env file at the root of the project with FLOO_KEY=<your-floo-api-key>"
    )

# Floo is a remote Streamable HTTP MCP server, so MCPAdapt takes a dict of
# client parameters (like the SSE example in sse_usage.py) with the
# "streamable-http" transport instead of StdioServerParameters.
FLOO_SERVER = {
    "url": "https://api.getfloo.com/mcp",
    "transport": "streamable-http",
    "headers": {"Authorization": f"Bearer {os.environ['FLOO_KEY']}"},
}


def main():
    """Fully synchronous version example. Note that async is preferred (just below).
    As it doesnt rely on the hack with a separate thread running the MCP server.
    """
    with MCPAdapt(
        FLOO_SERVER,
        LangChainAdapter(),
    ) as tools:
        # Create the agent
        memory = MemorySaver()

        model = ChatAnthropic(
            model_name="claude-3-5-sonnet-20241022", max_tokens_to_sample=8192
        )
        agent_executor = create_react_agent(model, tools, checkpointer=memory)

        # Use the agent
        config = {"configurable": {"thread_id": "abc123"}}
        for chunk in agent_executor.stream(
            {
                "messages": [
                    HumanMessage(
                        content="List my Floo organizations and the apps in them."
                    )
                ]
            },
            config,
        ):
            print(chunk)
            print("----")


async def async_main():
    """Fully asynchronous version example."""
    async with MCPAdapt(
        FLOO_SERVER,
        LangChainAdapter(),
    ) as tools:
        # Create the agent
        memory = MemorySaver()

        model = ChatAnthropic(
            model_name="claude-3-5-sonnet-20241022", max_tokens_to_sample=8192
        )
        agent_executor = create_react_agent(model, tools, checkpointer=memory)

        # Use the agent
        config = {"configurable": {"thread_id": "abc123"}}
        async for event in agent_executor.astream(
            {
                "messages": [
                    HumanMessage(
                        content="List my Floo organizations and the apps in them."
                    )
                ]
            },
            config,
        ):
            print(event)
            print("----")


if __name__ == "__main__":
    import asyncio

    # run the sync version
    # main()

    # run the async version
    asyncio.run(async_main())
