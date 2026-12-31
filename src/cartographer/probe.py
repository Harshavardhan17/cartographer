import asyncio
from typing import Any

from mcp import Client

from cartographer import server, tools


def items(result: Any, *fields: str) -> list[Any]:
    for field in fields:
        listed = getattr(result, field, None)
        if listed is not None:
            return list(listed)
    return list(result)


def attribute(value: Any, *names: str) -> str:
    for name in names:
        found = getattr(value, name, None)
        if found is not None:
            return str(found)
    return ""


def text_of(result: Any) -> str:
    blocks = items(result, "content", "contents")
    return "\n".join(attribute(block, "text") for block in blocks).strip()


def failed(result: Any) -> bool:
    return bool(getattr(result, "is_error", False) or getattr(result, "isError", False))


def prompt_text(result: Any) -> str:
    rendered: list[str] = []
    for message in items(result, "messages"):
        content = getattr(message, "content", message)
        rendered.append(attribute(content, "text") or str(content))
    return "\n".join(rendered).strip()


async def describe() -> str:
    lines = [f"root     {tools.SANDBOX}"]
    async with Client(server.mcp) as client:
        for tool in items(await client.list_tools(), "tools"):
            lines.append(f"tool     {tool.name}")
        for resource in items(await client.list_resources(), "resources"):
            lines.append(f"resource {attribute(resource, 'uri')}")
        templates = await client.list_resource_templates()
        for template in items(templates, "resource_templates", "resourceTemplates"):
            lines.append(f"template {attribute(template, 'uri_template', 'uriTemplate')}")
        for prompt in items(await client.list_prompts(), "prompts"):
            lines.append(f"prompt   {prompt.name}")
        result = await client.call_tool("list_repo_files", {"pattern": "*.py"})
        lines.append(f"call     list_repo_files('*.py')  failed={failed(result)}")
        lines.append(text_of(result))
    return "\n".join(lines)


def main() -> None:
    print(asyncio.run(describe()))


if __name__ == "__main__":
    main()
