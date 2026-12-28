# Dataset: GC10-DET

## Source and licence

| Property | Value |
| --- | --- |
| Published project | [Roboflow Universe, gc10-det-zukta](https://universe.roboflow.com/nanjing-university-of-information-science-and-technology/gc10-det-zukta) |
| Version | 5, "2023-12-03 6:05pm", no preprocessing, no augmentation |
| Content | 2,294 images, 2048 x 1000 pixels, 3,564 bounding boxes, 10 classes |
| Licence | CC BY 4.0, stated on the project page and inside the exported annotation files |
| Download | [Public copy on Hugging Face](https://huggingface.co/datasets/lzhzj/gc10-det/tree/f02fd37e11b3989e313638e2a8bb49571688b34b), fixed to one revision |

Roboflow serves downloads only to signed-in users. The public copy says that it is version 5 of the
same project. Its annotation files name version 5, and the number of images, the classes and the
licence match the project page. The program checks the SHA-256 checksum of the complete file list and
of every image. The images cannot be compared with Roboflow's own download without an account.

### What is not certain

The authors of the original dataset publish it in a
[GitHub repository](https://github.com/lvxiaoming2019/GC10-DET-Metallic-Surface-Defect-Datasets).
They invite others to use it and ask for a citation, but **state no licence**. The CC BY 4.0 licence
was stated by the Roboflow publisher, and we cannot verify that the authors agreed to it. Research
and development with attribution fits both sources. **Ask the authors for written permission before any
commercial use.** This is not legal advice.

The images are not part of this repository.

### Citation

> Lv, X.; Duan, F.; Jiang, J.-J.; Fu, X.; Gan, L. Deep Metallic Surface Defect Detection: The New
> Benchmark and Detection Network. *Sensors* 2020, 20(6), 1562. https://doi.org/10.3390/s20061562

Changes made for training: boxes are converted to corner coordinates, images are resized and
mirrored in memory, and the images are divided into new splits.

### Pretrained weights

The training starts with TorchVision's `FasterRCNN_ResNet50_FPN_Weights.COCO_V1`. TorchVision's code
uses the BSD 3-Clause licence. For the weights, TorchVision states that they may have terms that come
from their training data, and that users must check whether they may use them. The training data is
[COCO](https://cocodataset.org/#termsofuse), whose photos come from Flickr users. TorchVision publishes
the weights for transfer learning, which is what we do. Read the terms of COCO before any commercial
use. To train without these weights, set `pretrained = false`.

The Severstal data from Kaggle is not used, because its rules limit it to the competition.

## Classes

The IDs and names are exactly those of the source. The translations are ours. **The ID does not match
the number in the name**, because the export sorted the names as text.

| ID | Source name | Translation |
| --- | --- | --- |
| 1 | `10_yaozhed` | Waist folding |
| 2 | `1_chongkong` | Punching hole |
| 3 | `2_hanfeng` | Weld line |
| 4 | `3_yueyawan` | Crescent gap |
| 5 | `4_shuiban` | Water spot |
| 6 | `5_youban` | Oil spot |
| 7 | `6_siban` | Silk spot |
| 8 | `7_yiwu` | Inclusion |
| 9 | `8_yahen` | Rolled pit |
| 10 | `9_zhehen` | Crease |

The export also has category 0, `defect`. It has no boxes and is not used. Weld lines and punching
holes are normal steps of production. The dataset marks them because they must be found, not because
they are damage.

## Findings

All numbers are in the [audit report](../reports/audit.md).

- **The files are clean.** Every image can be read, no two files are identical, and no box is invalid
  or outside its image.
- **The published train/test division leaks.** The file names contain camera, coil and frame number.
  208 of the 229 published test images show a steel coil that is also in the training images. We do
  not use this division.
- **Classes are unbalanced.** Silk spots have 884 boxes, creases 74 and rolled pits 85.
- **Weld lines are extremely thin**, typically 23 times as wide as high. TorchVision's default
  candidate boxes fit them badly, so the configuration contains wider ones.
- **Two images have no box.** Both show faint marks, and the source does not say that they are free
  of defects. They are excluded. The dataset therefore has **no confirmed defect-free images**.
- **Some annotations are ambiguous.** In a sample of about 50 images we saw faint spots without a box,
  box edges that are a matter of opinion for waist folding and silk spots, and one water spot that
  is marked twice. These images are used unchanged, because we cannot decide better than the source.

The program can find unusual boxes, but not every missing annotation. That needs a steel expert.

## Splits

| Rule | Reason |
| --- | --- |
| All images of one coil stay together | Neighbouring frames and cameras show the same steel, often the same defect |
| Similar images from different coils stay together | A careful choice: in this dataset they show different steel in the same position |
| About 70/15/15 for the images and for every class | The best of 300 attempts with a fixed seed |

The result is [`splits/gc10-det-v5.json`](../splits/gc10-det-v5.json). It also lists every excluded
image and box with the reason. The shares are not exact, because whole coils cannot be divided:
one coil has 202 images. Rolled pits and creases have only 7 or 8 images each in the validation and
test splits, so their results will be uncertain.

To look at examples, run `python -m steel_defects audit`. The pictures are saved in
`ml/runs/audit-previews/`.
