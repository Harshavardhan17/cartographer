import json
import os
import pathlib
import sys
from typing import Any

import httpx

from cartographer import tracing
from cartographer.budget import METER
from cartographer.config import SAMPLING
from cartographer.records import (
    INSTRUCTION,
    REPAIR,
    RESPONSE_FORMAT,
    FileReport,
    InvalidReport,
    parse_report,
)
from cartographer.tools import TOOL_SCHEMAS

Message = dict[str, Any]

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = os.environ.get("CARTOGRAPHER_MODEL", "nvidia/nemotron-3.5-super-vl:free")
TRANSCRIPT = pathlib.Path("transcript.json")

SYSTEM = """You are mapping a repository you have never seen, one file at a time.

Where the file you have been shown does not answer a question, record that as a
finding with low confidence rather than guessing.
"""

EXPLORER = """You are mapping a repository you have never seen, using tools.

You cannot see the repository. The only things you know are what list_files and
read_file return, so call them before making any claim about the code. Work from
the outside in: list first, read the entry points, then follow what they import.

Never claim a file, symbol or line you have not read. When a tool returns an
error, read the message and try a different call rather than repeating it. When
you have enough to answer, stop calling tools and answer.
"""

OUT_OF_TURNS = """You have used the whole tool budget for this task.

Answer now from what you have already read, and say plainly which parts you did
not get to.
"""


def post(
    messages: list[Message],
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
) -> dict[str, Any]:
    payload: dict[str, Any] = {"model": MODEL, "messages": messages}
    payload.update(SAMPLING.payload())
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if response_format is not None:
        payload["response_format"] = response_format
    if tools is not None:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice
    with tracing.model_call(MODEL, len(messages)) as current:
        response = httpx.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json=payload,
            timeout=120.0,
        )
        response.raise_for_status()
        body: dict[str, Any] = response.json()
        METER.record(body.get("usage") or {})
        tracing.used(current, body)
    return body


def ask(messages: list[Message], response_format: dict[str, Any] | None = None) -> str:
    body = post(messages, response_format=response_format)
    return str(body["choices"][0]["message"]["content"])


def prompt_tokens(text: str) -> int:
    body = post([{"role": "user", "content": text}], max_tokens=1)
    return int(body["usage"]["prompt_tokens"])


def turn(
    messages: list[Message],
    content: str,
    response_format: dict[str, Any] | None = None,
) -> str:
    messages.append({"role": "user", "content": content})
    reply = ask(messages, response_format)
    messages.append({"role": "assistant", "content": reply})
    return reply


def describe_file(path: pathlib.Path, attempts: int = 3) -> FileReport:
    messages: list[Message] = [{"role": "system", "content": SYSTEM}]
    content = f"{INSTRUCTION}\n--- {path} ---\n{path.read_text()}"
    for attempt in range(1, attempts + 1):
        reply = turn(messages, content, RESPONSE_FORMAT)
        try:
            return parse_report(reply)
        except InvalidReport as error:
            print(f"[repair {attempt}/{attempts}] {error}", file=sys.stderr)
            if attempt == attempts:
                raise
            content = REPAIR.format(error=error)
    raise InvalidReport(f"attempts must be at least 1, got {attempts}")


def explore(task: str, max_turns: int = 12) -> list[Message]:
    messages: list[Message] = [
        {"role": "system", "content": EXPLORER},
        {"role": "user", "content": task},
    ]
    for number in range(1, max_turns + 1):
        body = post(messages, tools=TOOL_SCHEMAS)
        reply: Message = body["choices"][0]["message"]
        calls = reply.get("tool_calls") or []

        assistant: Message = {"role": "assistant", "content": reply.get("content") or ""}
        if calls:
            assistant["tool_calls"] = calls
        messages.append(assistant)

        if not calls:
            return messages

        for call in calls:
            name = call["function"]["name"]
            arguments = call["function"].get("arguments") or "{}"
            result = tracing.tool_call(name, arguments)
            first = result.splitlines()[0] if result else "(empty)"
            print(f"turn {number:2}  {name}({arguments[:80]})", file=sys.stderr)
            print(f"         -> {first[:90]}", file=sys.stderr)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

    messages.append({"role": "user", "content": OUT_OF_TURNS})
    body = post(messages, tools=TOOL_SCHEMAS, tool_choice="none")
    messages.append(
        {"role": "assistant", "content": body["choices"][0]["message"].get("content") or ""}
    )
    return messages


def main() -> None:
    task = " ".join(sys.argv[1:]).strip()
    if not task:
        sys.exit("usage: python -m cartographer.agent TASK")

    messages = explore(task)
    print(messages[-1]["content"])

    TRANSCRIPT.write_text(json.dumps(messages, indent=2))
    print(f"\n[meter] {METER}", file=sys.stderr)


if __name__ == "__main__":
    main()
