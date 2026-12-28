import dataclasses
from pathlib import Path

import pytest
import torch
from torchvision.ops import FrozenBatchNorm2d

from steel_defects.config import ARCHITECTURES, Config
from steel_defects.models import detector
from steel_defects.models.detector import build_model, choose_device
from steel_defects.training.train import learning_rate_factor

CONFIG_FOLDER = Path(__file__).parents[1] / "configs"


@pytest.mark.parametrize("file", sorted(CONFIG_FOLDER.glob("*.toml")), ids=lambda f: f.stem)
def test_the_supplied_settings_are_valid(file: Path) -> None:
    config = Config.load(file)

    assert Config.from_dict(config.to_dict()) == config


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ({"architecture": "yolo"}, "architecture must be"),
        ({"epochs": 0}, "epochs must be greater"),
        ({"workers": -1}, "workers must not be negative"),
        ({"min_size": 200}, "min_size must not be greater"),
        ({"anchor_ratios": [0.0]}, "anchor_ratios"),
        ({"learning_rte": 1}, "Unknown settings: learning_rte"),
    ],
)
def test_refuses_wrong_settings(config: Config, setting: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Config.from_dict({**config.to_dict(), **setting})


def test_the_model_knows_ten_classes_and_the_background(config: Config) -> None:
    model = build_model(config)

    assert model.roi_heads.box_predictor.cls_score.out_features == 11
    assert model.roi_heads.box_predictor.bbox_pred.out_features == 44


def test_pretrained_models_are_rebuilt_with_frozen_parts(config: Config) -> None:
    # A model from a checkpoint must behave exactly like the one that was trained.
    model = build_model(dataclasses.replace(config, pretrained=True, frozen_layers=("0", "1")))

    kinds = {type(m) for m in model.modules()}
    assert FrozenBatchNorm2d in kinds
    assert torch.nn.BatchNorm2d not in kinds
    body = dict(model.backbone.body.named_parameters())
    frozen = {name.split(".")[0] for name, p in body.items() if not p.requires_grad}
    assert frozen == {"0", "1"}


@pytest.mark.parametrize("architecture", ARCHITECTURES)
def test_pretrained_weights_are_used_as_torchvision_intends(
    config: Config, architecture: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Random numbers replace the real weights, so that the test downloads nothing.
    build, weights, _ = detector.ARCHITECTURES[architecture]
    stand_in = build(weights=None, weights_backbone=None).state_dict()
    monkeypatch.setattr(type(weights), "get_state_dict", lambda self, **_: stand_in)
    official = build(weights=weights, min_size=64, max_size=128).eval()
    settings = dataclasses.replace(config, architecture=architecture, pretrained=True)

    ours = build_model(settings, download_weights=True).eval()

    image = torch.rand(1, 3, 64, 128)
    with torch.inference_mode():
        expected, features = official.backbone(image), ours.backbone(image)
        for name in expected:
            assert torch.equal(features[name], expected[name])
        first = [features["0"]]
        assert torch.equal(ours.rpn.head(first)[0][0], official.rpn.head(first)[0][0])


def test_boxes_are_returned_in_pixels_of_the_original_image(config: Config) -> None:
    # The model works on a smaller copy, so forgetting to convert back would give small boxes.
    torch.manual_seed(0)
    model = build_model(config).eval()
    with torch.inference_mode():
        boxes = model([torch.rand(3, 500, 1024)])[0]["boxes"]

    assert len(boxes)
    assert boxes[:, 2].max() > 128 and boxes[:, 2].max() <= 1024
    assert boxes[:, 3].max() <= 500


@pytest.mark.parametrize("empty", [False, True])
def test_can_learn_from_images_with_and_without_defects(config: Config, empty: bool) -> None:
    model = build_model(dataclasses.replace(config, anchor_ratios=(0.1, 1.0, 10.0))).train()
    boxes = torch.empty(0, 4) if empty else torch.tensor([[5.0, 5, 60, 40]])

    losses = model(
        [torch.rand(3, 64, 128)] * 2,
        [{"boxes": boxes, "labels": torch.ones(len(boxes), dtype=torch.int64)}] * 2,
    )
    total = torch.stack(list(losses.values())).sum()
    total.backward()  # type: ignore[no-untyped-call]

    assert torch.isfinite(total)
    assert model.roi_heads.box_predictor.cls_score.weight.grad is not None


def test_device_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)

    assert choose_device().type == "cpu"
    with pytest.raises(RuntimeError, match="No CUDA"):
        choose_device("cuda")


def test_learning_rate_rises_and_falls() -> None:
    values = [learning_rate_factor(step, warmup=10, total=100) for step in range(101)]

    assert values[0] < values[5] < values[10] == 1.0
    assert values[10] > values[50] > values[100] == pytest.approx(0.01)
