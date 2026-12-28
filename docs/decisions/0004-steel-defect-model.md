# 0004: Steel defect model

- Status: accepted. The model still has to be trained on a GPU.
- Date: 2026-12-28

## Context

Phase 5 needs a detector for steel surface defects that can be trained again and judged fairly. The
development computer has no suitable GPU.

## Decisions

| Decision | Reason |
| --- | --- |
| Own folder and Python environment in `ml/` | PyTorch is large, and the backend does not need it. |
| GC10-DET, Roboflow version 5 | Real production images with boxes. See the [licence notes](../../ml/docs/dataset.md). |
| Splits by steel coil | The published division has the same coils in training and test. |
| Faster R-CNN with ResNet-50 and FPN from TorchVision | Proven and well documented. The simpler first version works with the small batches of one GPU. |
| Wider candidate boxes | Weld lines are about 23 times as wide as high. |
| Training in Google Colab, checkpoints in Google Drive | Free GPU, and an interrupted training continues. |
| Official COCO tool for average precision | Results can be checked and compared. |
| Model package with checksum and output schema | Phase 6 can use a model without knowing how it was trained. |

## Consequences

- Results will look lower than many published ones, because those often use random splits.
- The dataset has no confirmed defect-free images. The rate of false alarms must be measured with
  real production images before any use in a factory.
- The original authors state no licence. Commercial use needs their permission.
- A model may be used in Phase 6 only after its evaluation report has been reviewed.
