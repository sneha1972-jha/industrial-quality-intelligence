import json
import math
from pathlib import Path

import pytest
from conftest import edit_annotations

from steel_defects.classes import CLASS_BY_ID, CLASSES, NUM_LABELS
from steel_defects.data.annotations import box_problem, clip_box, load_records, to_corners


def test_the_class_ids_are_the_ones_of_the_source() -> None:
    # The ID and the number in the name differ. Mixing them up would swap the defects.
    assert CLASS_BY_ID[1].name == "10_yaozhed"
    assert CLASS_BY_ID[2].name == "1_chongkong"
    assert CLASS_BY_ID[10].name == "9_zhehen"
    assert [c.id for c in CLASSES] == list(range(1, 11))
    assert NUM_LABELS == 11


def test_loads_images_of_both_folders_with_corner_boxes(dataset: Path) -> None:
    records = load_records(dataset)

    assert len(records) == 60
    assert {record.path.split("/")[0] for record in records} == {"train", "test"}
    first = next(record for record in records if "_1000_00001_" in record.path)
    assert first.annotations[0].box == (10, 8, 50, 38)
    assert first.annotations[0].class_id == 1


def test_annotation_ids_stay_unique_when_both_folders_are_joined(dataset: Path) -> None:
    ids = [item.id for record in load_records(dataset) for item in record.annotations]

    assert len(set(ids)) == len(ids)


@pytest.mark.parametrize(
    ("class_id", "box", "problem"),
    [
        (1, (0, 0, 200, 100), None),
        (1, (0, 0, 0, 10), "no area"),
        (1, (50, 10, 40, 20), "no area"),
        (1, (math.nan, 0, 10, 10), "not a number"),
        (1, (200, 0, 210, 10), "outside the image"),
        (1, (-5, 0, 10, 10), "partly outside the image"),
        (1, (190, 90, 201, 100), "partly outside the image"),
        (0, (0, 0, 10, 10), "unknown class"),
        (11, (0, 0, 10, 10), "unknown class"),
    ],
)
def test_box_problems(class_id: int, box: tuple, problem: str | None) -> None:
    assert box_problem(class_id, box, 200, 100) == problem


def test_converts_and_clips_boxes() -> None:
    assert to_corners([1930, 414, 109, 85]) == (1930, 414, 2039, 499)
    assert clip_box((-5, 10, 210, 50), 200, 100) == (0, 10, 200, 50)


def test_refuses_changed_categories(dataset: Path) -> None:
    content, file = edit_annotations(dataset)
    content["categories"][1]["name"] = "1_chongkong"
    file.write_text(json.dumps(content))

    with pytest.raises(ValueError, match="Unexpected dataset categories"):
        load_records(dataset)


def test_refuses_an_annotation_of_an_unknown_image(dataset: Path) -> None:
    content, file = edit_annotations(dataset)
    content["annotations"][0]["image_id"] = 9999
    file.write_text(json.dumps(content))

    with pytest.raises(ValueError, match="unknown image"):
        load_records(dataset)


def test_refuses_an_incomplete_box(dataset: Path) -> None:
    content, file = edit_annotations(dataset)
    content["annotations"][0]["bbox"] = [1, 2, 3]
    file.write_text(json.dumps(content))

    with pytest.raises(ValueError, match="four numbers"):
        load_records(dataset)


def test_explains_a_missing_dataset(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Download the dataset first"):
        load_records(tmp_path)
