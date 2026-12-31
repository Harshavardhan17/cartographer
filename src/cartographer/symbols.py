import ast
from collections.abc import Iterator
from dataclasses import dataclass

Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


@dataclass(frozen=True)
class Span:
    name: str
    kind: str
    start: int
    end: int

    @property
    def length(self) -> int:
        return self.end - self.start + 1


def definition(node: ast.AST) -> Definition | None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node
    return None


def span_of(node: Definition, name: str) -> Span:
    start = min([node.lineno] + [marker.lineno for marker in node.decorator_list])
    kind = "class" if isinstance(node, ast.ClassDef) else "function"
    return Span(name=name, kind=kind, start=start, end=node.end_lineno or node.lineno)


def bound_names(node: ast.stmt) -> list[str]:
    if isinstance(node, ast.AnnAssign):
        return [node.target.id] if isinstance(node.target, ast.Name) else []
    if isinstance(node, ast.Assign):
        return [target.id for target in node.targets if isinstance(target, ast.Name)]
    return []


def definitions(tree: ast.Module) -> Iterator[tuple[Definition, str]]:
    for node in tree.body:
        found = definition(node)
        if found is None:
            continue
        yield found, found.name
        if isinstance(found, ast.ClassDef):
            for child in found.body:
                member = definition(child)
                if member is not None:
                    yield member, f"{found.name}.{member.name}"


def index(source: str) -> list[Span]:
    tree = ast.parse(source)
    spans = [span_of(node, name) for node, name in definitions(tree)]
    for node in tree.body:
        end = node.end_lineno or node.lineno
        spans += [
            Span(name=name, kind="constant", start=node.lineno, end=end)
            for name in bound_names(node)
        ]
    return sorted(spans, key=lambda span: (span.start, span.name))


def render(spans: list[Span]) -> str:
    return "\n".join(
        f"lines {span.start:>5}-{span.end:<5} {span.kind:8} {span.name}" for span in spans
    )


def matches(spans: list[Span], name: str) -> list[Span]:
    exact = [span for span in spans if span.name == name]
    return exact or [span for span in spans if span.name.endswith(f".{name}")]


def numbered(source: str, start: int, end: int) -> str:
    window = source.splitlines()[start - 1 : end]
    return "\n".join(f"{start + offset:5}  {line}" for offset, line in enumerate(window))
