import json
import shutil
from pathlib import Path

from conftest import edit_annotations
from PIL import Image

from steel_defects.data.audit import audit, run_audit
from steel_defects.data.dataset import split_records
from steel_defects.data.duplicates import coil_of
from steel_defects.data.splits import SplitFile


def test_a_clean_dataset(audited: tuple[Path, dict, SplitFile]) -> None:
    _, report, splits = audited

    assert report["images"] == report["annotations"] == 60
    assert report["coils"] == 30
    assert report["unreadable_images"] == 0
    assert report["excluded_images"] == report["excluded_annotations"] == []
    assert sum(len(paths) for paths in splits.images.values()) == 60
    coils = [{coil_of(path) for path in paths} for paths in splits.images.values()]
    assert sum(map(len, coils)) == len(set.union(*coils))


def test_every_problem_is_reported_and_nothing_disappears(dataset: Path) -> None:
    content, file = edit_annotations(dataset)
    paths = [f"train/{image['file_name']}" for image in content["images"]]
    boxes = content["annotations"]
    (dataset / paths[0]).unlink()
    (dataset / paths[2]).write_bytes((dataset / paths[2]).read_bytes()[:300])
    Image.new("L", (50, 50)).save(dataset / paths[4])
    shutil.copyfile(dataset / paths[6], dataset / paths[8])
    boxes[10]["bbox"] = [10, 10, 0, 5]
    boxes[11]["bbox"] = [100, 10, 60, 20]
    boxes.append({**boxes[12], "id": 1000})
    boxes.append({**boxes[13], "id": 1001, "category_id": boxes[13]["category_id"] % 10 + 1})
    boxes[14]["bbox"] = [5, 5, 3, 40]
    del boxes[16]
    file.write_text(json.dumps(content))

    report, splits, _ = audit(dataset, seed=1)

    reasons = {item.item: item.reason for item in splits.excluded_images}
    assert reasons.pop(paths[0]) == "missing file"
    assert "cannot be read" in reasons.pop(paths[2])
    assert "not as annotated" in reasons.pop(paths[4])
    assert reasons.pop(paths[8]) == f"identical file to {paths[6]}"
    # One image never had a box, and the only box of the other one cannot be used.
    assert "no usable annotation" in reasons.pop(paths[16])
    assert "no usable annotation" in reasons.pop(paths[10])
    assert reasons == {}
    used = set(sum(splits.images.values(), []))
    assert len(used) + len(splits.excluded_images) == report["images"]
    assert not used & {item.item for item in splits.excluded_images}

    assert {item.item: item.reason for item in splits.excluded_annotations} == {
        "train:10": "no area",
        "train:1000": "exact copy of train:12",
    }
    assert splits.clipped_annotations == ["train:11"]
    kinds = {(item["kind"], tuple(item["items"])) for item in report["suspicious"]}
    assert ("two classes for one area", ("train:13", "train:1001")) in kinds
    assert ("very small box", ("train:14",)) in kinds

    # The training data follows these decisions.
    records = [r for split in splits.images for r in split_records(dataset, splits, split)]
    items = {a.id: a for r in records for a in r.annotations}
    assert "train:10" not in items and "train:1000" not in items
    assert items["train:11"].box == (100, 10, 128, 30)


def test_writes_reports_pictures_and_splits(dataset: Path, tmp_path: Path) -> None:
    run_audit(dataset, tmp_path / "splits.json", tmp_path / "reports", tmp_path / "previews", 1)

    text = (tmp_path / "reports" / "audit.md").read_text(encoding="utf-8")
    assert "| Images | 60 |" in text
    assert "`1_chongkong`" in text
    assert len(list((tmp_path / "previews").glob("class_*.png"))) == 10
    assert len(list((tmp_path / "reports").glob("*.png"))) == 2
    assert SplitFile.load(tmp_path / "splits.json").seed == 1
