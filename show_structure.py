from pathlib import Path

EXCLUDE = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".idea",
    ".vscode",
    "node_modules",
    ".pytest_cache",
    "dist",
    "build",
    "data"
}


def show_tree(directory, prefix=""):
    items = sorted(
        [
            item for item in directory.iterdir()
            if item.name not in EXCLUDE
        ],
        key=lambda item: (
            not item.is_dir(),
            item.name.lower()
        )
    )

    for index, item in enumerate(items):
        is_last = index == len(items) - 1
        connector = "└── " if is_last else "├── "

        print(prefix + connector + item.name)

        if item.is_dir():
            extension = "    " if is_last else "│   "
            show_tree(item, prefix + extension)


root = Path(__file__).resolve().parent

print(root.name + "/")
show_tree(root)