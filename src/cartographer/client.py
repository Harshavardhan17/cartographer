import asyncio
import json
import os
import sys
from typing import Any

from mcp import Client

from cartographer import agent, probe, server
from cartographer.budget import METER

CHEAP = ("list_repo_files", "outline_python_file", "read_python_symbol", "read_repo_file")
MAX_TURNS = 10

ASKER = """You are answering a newcomer's question about a repository you cannot see.

The only things you know about it are the outline you have been given and whatever the
tools return, so call them before making any claim about the code. Answer with file paths
and the line numbers the tools returned. Where the repository does not answer the
question, say so; do not fill the gap.
"""


def function_schema(tool: Any) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.input_schema,
        },
    }


async def offered(client: Client) -> list[dict[str, Any]]:
    listed = probe.items(await client.list_tools(), "tools")
    return [function_schema(tool) for tool in listed if tool.name in CHEAP]


async def attachment(client: Client) -> agent.Message:
    outline = probe.text_of(await client.read_resource(server.OUTLINE_URI))
    return {
        "role": "user",
        "content": f"The outline of every Python symbol in the repository:\n\n{outline}",
    }


async def invoke(client: Client, name: str, raw: str) -> str:
    if name not in CHEAP:
        return f"error: there is no tool named {name!r}. Tools: {', '.join(CHEAP)}"
    try:
        arguments = json.loads(raw or "{}")
    except json.JSONDecodeError as error:
        return f"error: the arguments for {name} were not valid JSON: {error}"
    if not isinstance(arguments, dict):
        return f"error: the arguments for {name} must be a JSON object"
    try:
        return probe.text_of(await client.call_tool(name, arguments))
    except Exception as error:
        return f"error: {name} failed over the protocol: {type(error).__name__}: {error}"


async def answer(question: str, max_turns: int = MAX_TURNS) -> str:
    async with Client(server.mcp) as client:
        schemas = await offered(client)
        messages: list[agent.Message] = [
            {"role": "system", "content": ASKER},
            await attachment(client),
            {"role": "user", "content": question},
        ]
        for number in range(1, max_turns + 1):
            body = await asyncio.to_thread(agent.post, messages, tools=schemas)
            reply: agent.Message = body["choices"][0]["message"]
            calls = reply.get("tool_calls") or []

            sent: agent.Message = {"role": "assistant", "content": reply.get("content") or ""}
            if calls:
                sent["tool_calls"] = calls
            messages.append(sent)

            if not calls:
                return str(agent.conclusion(body)["content"])

            for call in calls:
                name = call["function"]["name"]
                raw = call["function"].get("arguments") or "{}"
                result = await invoke(client, name, raw)
                first = result.splitlines()[0] if result else "(empty)"
                print(f"turn {number:2}  {name}({raw[:70]})", file=sys.stderr)
                print(f"         -> {first[:88]}", file=sys.stderr)
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

        messages.append({"role": "user", "content": agent.OUT_OF_TURNS})
        body = await asyncio.to_thread(agent.post, messages, tools=schemas, tool_choice="none")
        return str(agent.conclusion(body)["content"])


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        sys.exit("usage: python -m cartographer.client QUESTION")
    if not os.environ.get("OPENROUTER_API_KEY"):
        sys.exit("OPENROUTER_API_KEY is not set in this shell")

    print(asyncio.run(answer(question)))
    print(f"[meter] {METER}", file=sys.stderr)


if __name__ == "__main__":
    main()
