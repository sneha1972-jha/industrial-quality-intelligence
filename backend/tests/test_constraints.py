"""Keeps constraints.txt complete, so that installs stay repeatable."""

from importlib.metadata import requires, version
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

CONSTRAINTS_FILE = Path(__file__).resolve().parents[1] / "constraints.txt"


def read_pinned_versions() -> dict[str, str]:
    lines = CONSTRAINTS_FILE.read_text(encoding="utf-8").splitlines()
    pins = (line.split("==") for line in lines if line and not line.startswith("#"))
    return {canonicalize_name(name): pinned_version for name, pinned_version in pins}


def find_dependencies(package: str, extra: str = "") -> set[str]:
    """Collect every direct and indirect dependency needed on this platform."""
    found: set[str] = set()
    visited: set[tuple[str, str]] = set()
    to_visit = [(package, extra)]
    while to_visit:
        current = to_visit.pop()
        if current in visited:
            continue
        visited.add(current)
        name, active_extra = current
        for line in requires(name) or []:
            requirement = Requirement(line)
            if requirement.marker and not requirement.marker.evaluate({"extra": active_extra}):
                continue
            dependency = canonicalize_name(requirement.name)
            found.add(dependency)
            # "psycopg[binary]" needs the package itself and what its "binary" extra adds.
            to_visit += [(dependency, wanted) for wanted in ("", *requirement.extras)]
    return found


def test_every_dependency_is_installed_at_its_pinned_version() -> None:
    dependencies = find_dependencies("iqip-backend", extra="dev")
    installed = {name: version(name) for name in dependencies}
    pins = read_pinned_versions()

    # Prove that indirect and optional dependencies are found.
    assert {"starlette", "psycopg-binary"} <= dependencies
    assert installed == {name: pins.get(name) for name in dependencies}
