import numpy as np
import pytest
from conftest import record

from steel_defects.data.annotations import Annotation
from steel_defects.evaluation.metrics import (
    average_precision,
    box_groups,
    choose_confidence,
    confusion_matrix,
    iou_matrix,
    match,
    precision_recall,
    recall_by_group,
)
from steel_defects.evaluation.predict import Detections

A = (10.0, 10.0, 50.0, 50.0)
B = (100.0, 10.0, 140.0, 50.0)


def found(*items: tuple[int, float, tuple[float, float, float, float]]) -> Detections:
    ordered = sorted(items, key=lambda item: -item[1])
    return Detections(
        np.array([box for _, _, box in ordered], np.float64).reshape(-1, 4),
        np.array([score for _, score, _ in ordered], np.float64),
        np.array([class_id for class_id, _, _ in ordered], np.int64),
    )


def test_overlap_of_boxes() -> None:
    boxes = np.array([[0, 0, 10, 10], [5, 0, 15, 10], [20, 20, 30, 30]], np.float64)

    assert iou_matrix(boxes[:1], boxes)[0].tolist() == pytest.approx([1, 1 / 3, 0])
    assert iou_matrix(np.empty((0, 4)), boxes).shape == (0, 3)


def test_perfect_detections_score_one() -> None:
    records = [record((1, A), (2, B)), record((1, B))]

    result = average_precision(records, [found((1, 0.9, A), (2, 0.8, B)), found((1, 0.7, B))])

    assert result["map"] == pytest.approx(1)
    assert result["map_50"] == pytest.approx(1)
    assert result["per_class"][1] == {"ap": pytest.approx(1), "ap_50": pytest.approx(1)}
    # No defect of class 3 exists here, so no value can be given.
    assert result["per_class"][3] == {"ap": None, "ap_50": None}


def test_average_precision_of_a_known_example() -> None:
    # Two defects: the best detection is wrong, the second is right, one defect is missed.
    # Precision is 1/2 up to a recall of 1/2 and then 0. COCO samples 101 recall values, of
    # which 51 are at most 1/2.
    detections = [found((1, 0.9, (150, 60, 190, 90)), (1, 0.8, A))]

    result = average_precision([record((1, A), (1, B))], detections)

    assert result["map_50"] == pytest.approx(0.5 * 51 / 101)


def test_a_box_that_fits_badly_counts_only_at_low_overlap() -> None:
    # This detection overlaps the defect by 0.75, so it is right at 6 of the 10 thresholds.
    result = average_precision([record((1, A))], [found((1, 0.9, (10, 10, 40, 50)))])

    assert result["map_50"] == pytest.approx(1)
    assert result["map"] == pytest.approx(0.6)


def test_no_detections_and_no_defects() -> None:
    nothing = average_precision([record((1, A))], [found()])
    assert nothing["map"] == 0
    assert nothing["per_class"][1]["ap"] == 0
    assert nothing["per_class"][2]["ap"] is None
    assert average_precision([record()], [found((1, 0.9, A))])["map"] == 0
    with pytest.raises(ValueError, match="exactly one"):
        average_precision([record()], [])


def test_each_defect_can_be_found_only_once() -> None:
    annotations = record((1, A), (2, B)).annotations

    assert match(annotations, found((1, 0.9, A), (1, 0.8, A), (1, 0.7, B))) == [0, None, None]
    assert match(annotations, found((1, 0.7, B)), same_class=False) == [1]
    assert match([], found((1, 0.9, A))) == [None]


def test_counts_correct_wrong_and_missed_detections() -> None:
    records = [record((1, A), (2, B)), record()]
    detections = [found((1, 0.9, A), (1, 0.8, B), (2, 0.3, B)), found((1, 0.9, A))]

    result = precision_recall(records, detections, confidence=0.5)

    assert result["overall"]["true_positives"] == 1
    assert result["overall"]["false_positives"] == 2
    assert result["overall"]["false_negatives"] == 1
    assert result["overall"]["precision"] == pytest.approx(1 / 3)
    assert result["overall"]["recall"] == pytest.approx(1 / 2)
    assert result["overall"]["f1"] == pytest.approx(2 / 5)
    assert result["per_class"][2]["precision"] is None
    assert result["per_class"][2]["recall"] == 0
    assert result["per_class"][3]["recall"] is None


def test_chooses_the_confidence_with_the_best_f1() -> None:
    records = [record((1, A), (1, B))]
    detections = [found((1, 0.9, A), (1, 0.62, B), (1, 0.4, (150, 60, 190, 90)))]

    choice = choose_confidence(records, detections)

    assert choice == {"confidence": 0.45, "f1": 1.0}


def test_confusion_matrix() -> None:
    records = [record((1, A), (2, B))]
    detections = [found((3, 0.9, A), (1, 0.8, (150, 60, 190, 90)))]

    matrix = confusion_matrix(records, detections, 0.5)

    assert matrix[1][3] == 1  # class 1 was taken for class 3
    assert matrix[2][0] == 1  # class 2 was missed
    assert matrix[0][1] == 1  # class 1 was reported where nothing is
    assert sum(map(sum, matrix)) == 3


def test_recall_of_difficult_defects() -> None:
    thin = (0.0, 60.0, 190.0, 70.0)
    assert box_groups(Annotation("1", 1, thin), 200, 100) == [
        "small (short side under 32 px)",
        "long and thin (5:1 or more)",
    ]
    assert box_groups(Annotation("1", 1, A), 200, 100) == ["other"]
    assert box_groups(Annotation("1", 1, (0, 0, 100, 50)), 200, 100) == [
        "very large (a quarter of the image or more)"
    ]

    result = recall_by_group([record((1, A), (3, thin))], [found((1, 0.9, A))], 0.5)

    assert result["other"] == {"defects": 1, "found": 1, "recall": 1.0}
    assert result["long and thin (5:1 or more)"]["recall"] == 0
