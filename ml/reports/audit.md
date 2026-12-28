# GC10-DET audit

Created by `python -m steel_defects audit`. Do not edit by hand.

| Check | Result |
| --- | --- |
| Images | 2,294 |
| Boxes | 3,564 |
| Image sizes | 2048x1000 (2,294) |
| Colour modes | RGB (2,294) |
| Missing or unreadable images | 0 |
| Images without annotation | 2 |
| Sets of identical files | 0 |
| Near-duplicate pairs | 5, of which 4 from different coils |
| Near-duplicates annotated with different classes | 3 pairs |
| Steel coils | 467 |
| Groups that must stay together | 463, the largest with 202 images |
| Boxes clipped at the image edge | 0 |
| Excluded boxes | 0 |
| Class imbalance (most to least boxes) | 11.9 : 1 |

In the publisher's own division, 208 of 229 test images show a coil that is also in its training images. It is therefore not used.

## Classes and splits

| ID | Source name | Translation | Images | Boxes | Train / val / test | Test share |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `10_yaozhed` | Waist folding | 141 | 144 | 101 / 22 / 21 | 15% |
| 2 | `1_chongkong` | Punching hole | 329 | 329 | 230 / 49 / 50 | 15% |
| 3 | `2_hanfeng` | Weld line | 512 | 513 | 361 / 75 / 77 | 15% |
| 4 | `3_yueyawan` | Crescent gap | 264 | 265 | 185 / 40 / 40 | 15% |
| 5 | `4_shuiban` | Water spot | 310 | 354 | 240 / 53 / 61 | 17% |
| 6 | `5_youban` | Oil spot | 250 | 569 | 446 / 62 / 61 | 11% |
| 7 | `6_siban` | Silk spot | 734 | 884 | 619 / 135 / 130 | 15% |
| 8 | `7_yiwu` | Inclusion | 201 | 347 | 261 / 45 / 41 | 12% |
| 9 | `8_yahen` | Rolled pit | 46 | 85 | 66 / 11 / 8 | 9% |
| 10 | `9_zhehen` | Crease | 53 | 74 | 52 / 8 / 14 | 19% |

Images: train 1,551 (67.7%), val 378 (16.5%), test 363 (15.8%). No coil and no duplicate group is in more than one split.

![Classes](audit_classes.png)

## Box sizes

| Measure | Minimum | 5% | 25% | Median | 75% | 95% | Maximum |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Short side (px) | 14 | 41 | 68 | 127.5 | 285 | 672 | 975 |
| Long side / short side | 1 | 1.05 | 1.3 | 1.74 | 2.88 | 26.81 | 67.53 |

Boxes with a short side under 16 px after resizing the long image side: 47 at 1024 px, 10 at 1333 px, 1 at 2048 px.

![Box sizes](audit_box_sizes.png)

## Candidate box shapes

Mean best overlap (IoU) between the training boxes and the detector's candidate box shapes, at 1333 px.

| Class | TorchVision default | Used for training |
| --- | --- | --- |
| Waist folding | 0.62 | 0.63 |
| Punching hole | 0.70 | 0.71 |
| Weld line | 0.21 | 0.72 |
| Crescent gap | 0.71 | 0.72 |
| Water spot | 0.69 | 0.71 |
| Oil spot | 0.68 | 0.70 |
| Silk spot | 0.68 | 0.70 |
| Inclusion | 0.66 | 0.67 |
| Rolled pit | 0.67 | 0.70 |
| Crease | 0.49 | 0.63 |

## For a person to check

| Finding | Count |
| --- | --- |
| same defect marked twice | 1 |

These boxes are still used. `audit.json` lists each one.

## Excluded

- `train/img_02_4406772100_00175_jpg.rf.4c75e7bf704a3529367f44e6eefec6e6.jpg`: no usable annotation, and the source does not say that it is defect-free
- `train/img_06_3402617700_00988_jpg.rf.9b816d25b5ba976e0cac0a3a38e29455.jpg`: no usable annotation, and the source does not say that it is defect-free
