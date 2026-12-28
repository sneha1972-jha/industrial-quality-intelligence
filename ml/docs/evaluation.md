# Evaluation method

## Rules

1. **Training images** teach the model.
2. **Validation images** choose the best epoch, the image resolution and the confidence threshold.
3. **Test images** are used once, for the chosen model. Nothing is adjusted afterwards. If you change
   the model because of a test result, that result is no longer independent.

## Metrics

| Metric | Meaning |
| --- | --- |
| IoU | Overlap of two boxes, from 0 (none) to 1 (identical) |
| AP@0.50 | Quality of one class over all confidence values. A detection is right from IoU 0.50 |
| AP@0.50:0.95 | The same, as the mean of ten IoU limits. It rewards exact boxes |
| mAP | Mean of the AP values of all classes |
| Precision | Share of the detections that are right |
| Recall | Share of the defects that are found |

The official COCO tool (`pycocotools`) calculates AP. Precision, recall, wrong and missed detections
and the confusion matrix use IoU 0.50 and one confidence threshold: the one with the best F1 score on
the validation images. It applies to all classes, because rare classes have too few validation
images for their own.

The report also shows the recall for small defects (short side under 32 px), long and thin defects
(5:1 or more) and very large ones. For latency, the time from the decoded image to the boxes is
measured with single images. Reading the file is not included.

## Effect of the image resolution

Both configurations use the original proportions:

| Configuration | Long side | Purpose |
| --- | --- | --- |
| `gc10_resnet50.toml` | 1333 px | Default; faster and needs less memory |
| `gc10_resnet50_full_resolution.toml` | 2048 px | Keeps every detail of the original image |

Set `RUN_FULL_RESOLUTION = True` in the notebook to train both. Compare them by their validation
results. The [audit](../reports/audit.md) shows how many defects become very small at each size.

## How to read the results

- Rare classes have few test images, so one image can change their AP noticeably.
- Many GC10-DET defects have no clear edge. Then even a sensible box can miss IoU 0.50.
- The split keeps every steel coil in one set. Published results often use random splits, where
  neighbouring images of one coil are in both training and test. Such results are usually higher and
  **cannot be compared** with ours.
- Good results on this public benchmark do not prove that the model is ready for a factory. That
  needs a test with labelled images from the actual production line, including defect-free steel.
