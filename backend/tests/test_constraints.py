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
    to_visit = [(package, extra)]
    while to_visit:
        name, active_extra = to_visit.pop()
        for line in requires(name) or []:
            requirement = Requirement(line)
            if requirement.marker and not requirement.marker.evaluate({"extra": active_extra}):
                continue
            dependency = canonicalize_name(requirement.name)
            if dependency not in found:
                found.add(dependency)
                to_visit.append((dependency, ""))
    return found


def test_every_dependency_is_installed_at_its_pinned_version() -> None:
    dependencies = find_dependencies("iqip-backend", extra="dev")
    installed = {name: version(name) for name in dependencies}
    pins = read_pinned_versions()

    assert "starlette" in dependencies  # proves that indirect dependencies are found
    assert installed == {name: pins.get(name) for name in dependencies}
