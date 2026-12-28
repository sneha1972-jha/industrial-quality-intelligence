"""Faster R-CNN with a feature pyramid, adapted to the steel defect classes."""

import torch
from torch import nn
from torchvision.models.detection import (
    FasterRCNN,
    FasterRCNN_MobileNet_V3_Large_FPN_Weights,
    FasterRCNN_ResNet50_FPN_Weights,
    fasterrcnn_mobilenet_v3_large_fpn,
    fasterrcnn_resnet50_fpn,
)
from torchvision.models.detection.anchor_utils import AnchorGenerator
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchvision.models.detection.rpn import RPNHead
from torchvision.ops import FrozenBatchNorm2d

from steel_defects.classes import NUM_LABELS
from steel_defects.config import Config

# Per architecture: the builder, the official COCO weights by TorchVision, and the small number
# those weights expect in their normalisation layers. See docs/dataset.md for the weights' terms.
ARCHITECTURES = {
    "fasterrcnn_resnet50_fpn": (
        fasterrcnn_resnet50_fpn,
        FasterRCNN_ResNet50_FPN_Weights.COCO_V1,
        0.0,
    ),
    "fasterrcnn_mobilenet_v3_large_fpn": (
        fasterrcnn_mobilenet_v3_large_fpn,
        FasterRCNN_MobileNet_V3_Large_FPN_Weights.COCO_V1,
        1e-5,
    ),
}
DEFAULT_ANCHOR_RATIOS = (0.5, 1.0, 2.0)
# Low, so that the evaluation sees the whole precision-recall curve. The confidence threshold
# for real use is chosen later on the validation set.
MIN_SCORE = 0.01


def _freeze_normalisation(module: nn.Module, eps: float) -> None:
    """Keep the pretrained averages. Batches of a few images are too small to update them."""
    for name, child in module.named_children():
        if isinstance(child, nn.BatchNorm2d):
            setattr(module, name, FrozenBatchNorm2d(child.num_features, eps=eps))
        else:
            _freeze_normalisation(child, eps)


def build_model(config: Config, download_weights: bool = False) -> FasterRCNN:
    """Create the detector.

    `download_weights` is only for the start of a training. A saved model is rebuilt without it,
    and then has exactly the same structure.
    """
    build, weights, eps = ARCHITECTURES[config.architecture]
    model: FasterRCNN = build(
        weights=None,
        weights_backbone=None,
        min_size=config.min_size,
        max_size=config.max_size,
        box_score_thresh=MIN_SCORE,
    )
    if config.pretrained:
        _freeze_normalisation(model.backbone, eps)
        if download_weights:
            model.load_state_dict(weights.get_state_dict(progress=False, check_hash=True))
        for name, parameter in model.backbone.body.named_parameters():
            if name.split(".")[0] in config.frozen_layers:
                parameter.requires_grad = False
    if config.anchor_ratios != DEFAULT_ANCHOR_RATIOS:
        # Other shapes need a new last layer in the region proposal network. Its shared
        # convolution keeps the pretrained weights.
        sizes = model.rpn.anchor_generator.sizes
        anchors = AnchorGenerator(sizes, (config.anchor_ratios,) * len(sizes))
        head = RPNHead(model.backbone.out_channels, anchors.num_anchors_per_location()[0])
        head.conv.load_state_dict(model.rpn.head.conv.state_dict())
        model.rpn.anchor_generator, model.rpn.head = anchors, head
    features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(features, NUM_LABELS)
    return model


def choose_device(name: str = "auto") -> torch.device:
    if name == "auto":
        name = "cuda" if torch.cuda.is_available() else "cpu"
    if name.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("No CUDA graphics card is available. Use --device cpu for small tests.")
    return torch.device(name)
