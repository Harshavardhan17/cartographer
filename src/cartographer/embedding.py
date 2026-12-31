import hashlib
import os
import pathlib

from cartographer import checkpoints, tools

NAME = "minishlab/potion-base-8M@bf8b056651a2c21b8d2565580b8569da283cab23"
FOLDER = pathlib.Path(
    os.environ.get("CARTOGRAPHER_EMBEDDER", checkpoints.DATABASE.with_name("potion-base-8M"))
)
PINNED = {
    "model.safetensors": "f65d0f325faadc1e121c319e2faa41170d3fa07d8c89abd48ca5358d9a223de2",
    "tokenizer.json": "e67e803f624fb4d67dea1c730d06e1067e1b14d830e2c2202569e3ef0f70bb50",
    "config.json": "2a6ac0e9aaa356a68a5688070db78fc3a464fefe85d2f06a1905ce3718687553",
}


def verified(folder: pathlib.Path) -> pathlib.Path:
    """The model's own files, unchanged. Nothing here ever downloads one."""
    for name, expected in PINNED.items():
        file = folder / name
        if not file.is_file():
            raise tools.ToolError(
                f"search_code needs the embedding model and {name} is not in {folder}. "
                f"Use search_text, or see docs/retrieval.md"
            )
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise tools.ToolError(f"{file} is not the pinned file; search_code will not load it")
    return folder.absolute()


def embed(texts: list[str]) -> list[list[float]]:
    """The one place that knows about a model. Tests put a stand-in here."""
    folder = verified(FOLDER)
    os.environ["HF_HUB_OFFLINE"] = "1"
    from model2vec import StaticModel  # type: ignore[import-not-found]

    vectors: list[list[float]] = StaticModel.from_pretrained(folder).encode(texts).tolist()
    return vectors
