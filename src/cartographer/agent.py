import json
import os
import pathlib
import sys
from typing import Any

import httpx

from cartographer import boundary, guards, spending, tools, tracing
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
MODEL = spending.named("CARTOGRAPHER_MODEL", spending.OUR_MODEL)
EXPLORE_MODEL = spending.named("CARTOGRAPHER_EXPLORE_MODEL", MODEL)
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


def explained(response: httpx.Response, model: str) -> None:
    """An error status, with the reason that the provider gave. It is easy to lose."""
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        said = " ".join(response.text.split())[:400] or "no reason given"
        raise httpx.HTTPStatusError(
            f"{response.status_code} for {model}: {said}", request=error.request, response=response
        ) from None


def post(
    messages: list[Message],
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
    model: str | None = None,
) -> dict[str, Any]:
    chosen = MODEL if model is None else model
    payload: dict[str, Any] = {"model": chosen, "messages": messages}
    payload.update(SAMPLING.payload())
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if response_format is not None:
        payload["response_format"] = response_format
    if tools is not None:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice
    reserved = spending.WALLET.reserve(chosen, payload)
    with tracing.model_call(chosen, len(messages)) as current:
        response = httpx.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json=payload,
            timeout=120.0,
        )
        explained(response, chosen)
        body: dict[str, Any] = response.json()
        usage = body.get("usage") or {}
        METER.record(usage, str(body.get("model") or chosen))
        tracing.used(current, body)
    spending.WALLET.settle(chosen, reserved, usage)
    return body


def ask(messages: list[Message], response_format: dict[str, Any] | None = None) -> str:
    body = guards.whole(post(messages, response_format=response_format))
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
    repairs = guards.Repairs()
    for attempt in range(1, attempts + 1):
        reply = turn(messages, content, RESPONSE_FORMAT)
        try:
            return parse_report(reply)
        except InvalidReport as error:
            print(f"[repair {attempt}/{attempts}] {error}", file=sys.stderr)
            if attempt == attempts:
                raise
            repairs.failed(error)
            content = REPAIR.format(error=error)
    raise InvalidReport(f"attempts must be at least 1, got {attempts}")


def explore(task: str, max_turns: int = 12) -> list[Message]:
    messages: list[Message] = [
        {"role": "system", "content": EXPLORER},
        {"role": "user", "content": task},
    ]
    for number in range(1, max_turns + 1):
        body = post(messages, tools=TOOL_SCHEMAS, model=EXPLORE_MODEL)
        reply: Message = body["choices"][0]["message"]
        calls = reply.get("tool_calls") or []

        if not calls:
            messages.append(conclusion(body))
            return messages

        messages.append(
            {"role": "assistant", "content": reply.get("content") or "", "tool_calls": calls}
        )
        messages += run_calls(number, calls)
        if guards.was_cut(body):
            guards.report(f"turn {number} was cut off at the reply limit; the model is told")
            messages.append({"role": "user", "content": guards.CUT_REPLY})

    messages.append({"role": "user", "content": OUT_OF_TURNS})
    body = post(messages, tools=TOOL_SCHEMAS, tool_choice="none", model=EXPLORE_MODEL)
    messages.append(conclusion(body))
    return messages


def conclusion(body: dict[str, Any]) -> Message:
    """What the exploration ends with. If it is not whole, it says so to whoever reads it."""
    content = str(body["choices"][0]["message"].get("content") or "")
    if guards.was_cut(body):
        guards.report("the conclusion was cut off at the reply limit; it is marked")
        content = f"{content}\n\n{guards.CUT_ANSWER}"
    return {"role": "assistant", "content": content}


def run_calls(number: int, calls: list[dict[str, Any]]) -> list[Message]:
    """One result for each call. After many refusals in a row, the rest are answered and not run."""
    refusals = guards.Refusals()
    results: list[Message] = []
    for call in calls:
        name = call["function"]["name"]
        arguments = call["function"].get("arguments") or "{}"
        result = refusals.instead()
        if result is None:
            result = tracing.tool_call(name, arguments)
            refusals.saw(result)
            first = result.splitlines()[0] if result else "(empty)"
            print(f"turn {number:2}  {name}({arguments[:80]})", file=sys.stderr)
            print(f"         -> {first[:90]}", file=sys.stderr)
        results.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    if refusals.skipped:
        guards.report(
            f"turn {number}: {refusals.skipped} calls not run, after {refusals.row} refusals"
        )
    return results


def main() -> None:
    task = " ".join(sys.argv[1:]).strip()
    if not task:
        sys.exit("usage: python -m cartographer.agent TASK")
    try:
        boundary.keep_out(tools.SANDBOX, [TRANSCRIPT], "Start from another folder.")
    except boundary.BoundaryError as error:
        sys.exit(str(error))

    messages = explore(task)
    print(messages[-1]["content"])

    TRANSCRIPT.write_text(json.dumps(messages, indent=2))
    print(f"\n[meter] {METER}", file=sys.stderr)


if __name__ == "__main__":
    main()
