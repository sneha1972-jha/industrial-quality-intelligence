import json
import re
from pathlib import Path

ML = Path(__file__).parents[1]
NOTEBOOK = json.loads(
    (ML / "notebooks" / "steel_defect_training.ipynb").read_text(encoding="utf-8")
)
CODE = ["".join(cell["source"]) for cell in NOTEBOOK["cells"] if cell["cell_type"] == "code"]


def test_the_python_code_has_no_syntax_errors() -> None:
    for source in CODE:
        # Lines with "!" or "%" are commands for Colab, not Python.
        lines = [re.sub(r"^(\s*)[!%].*", r"\1pass", line) for line in source.splitlines()]
        compile("\n".join(lines), "notebook", "exec")


def test_the_notebook_was_saved_without_outputs() -> None:
    for cell in NOTEBOOK["cells"]:
        assert not cell.get("outputs")
        assert cell.get("execution_count") is None


def test_configurations_and_package_versions_exist() -> None:
    text = "\n".join(CODE)

    for name in re.findall(r'"(gc10_\w+|smoke)"', text):
        assert (ML / "configs" / f"{name}.toml").is_file()
    dependencies = (ML / "pyproject.toml").read_text()
    for package in ("torch", "torchvision"):
        version = re.search(rf'"{package}==([\d.]+)"', dependencies)
        assert version and f'"{package}=={version[1]}+cu126"' in text
