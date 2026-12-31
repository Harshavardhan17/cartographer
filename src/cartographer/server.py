import sys

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from cartographer import tools

mcp = MCPServer("cartographer")


@mcp.tool()
def list_repo_files(pattern: str) -> str:
    """List files in the repository this server was started against, whose path matches
    a glob pattern such as '*.py' or 'src/**/*.py'. Paths come back relative to the
    repository root. Start here: it is the cheapest way to learn the shape of a
    repository you have not seen. Returns at most 200 paths, so narrow the pattern if
    you hit the cap.
    """
    try:
        return tools.list_files(pattern)
    except tools.ToolError as error:
        raise ToolError(str(error)) from error


def main() -> None:
    print(f"[cartographer] serving {tools.SANDBOX}", file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()
