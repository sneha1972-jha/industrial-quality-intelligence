"""The GC10-DET classes, exactly as the dataset version we use defines them.

The category IDs come from the Roboflow export and are used as model labels without any change.
Careful: an ID does not match the number at the start of its name (ID 1 is "10_yaozhed").
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DefectClass:
    id: int
    name: str
    # Our translation for people. It is not part of the dataset.
    english: str


CLASSES = (
    DefectClass(1, "10_yaozhed", "Waist folding"),
    DefectClass(2, "1_chongkong", "Punching hole"),
    DefectClass(3, "2_hanfeng", "Weld line"),
    DefectClass(4, "3_yueyawan", "Crescent gap"),
    DefectClass(5, "4_shuiban", "Water spot"),
    DefectClass(6, "5_youban", "Oil spot"),
    DefectClass(7, "6_siban", "Silk spot"),
    DefectClass(8, "7_yiwu", "Inclusion"),
    DefectClass(9, "8_yahen", "Rolled pit"),
    DefectClass(10, "9_zhehen", "Crease"),
)
CLASS_BY_ID = {defect.id: defect for defect in CLASSES}

# The export also lists this parent category. It has no boxes, and label 0 means "background"
# in TorchVision, so it must never be used as a defect.
PLACEHOLDER_CATEGORY = (0, "defect")

# Ten defects plus the background.
NUM_LABELS = len(CLASSES) + 1


def check_categories(categories: list[dict]) -> None:
    """Refuse annotations whose categories differ from the ones above."""
    found = {(category["id"], category["name"]) for category in categories}
    expected = {(defect.id, defect.name) for defect in CLASSES}
    if found - {PLACEHOLDER_CATEGORY} != expected:
        raise ValueError(f"Unexpected dataset categories: {sorted(found)}")
