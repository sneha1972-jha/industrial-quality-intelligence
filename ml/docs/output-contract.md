# Output contract for Phase 6

## Model package

`python -m steel_defects package <config> --version 1.0.0` creates a folder:

| File | Content |
| --- | --- |
| `model.pt` | Weights only, loaded with `weights_only=True` so that the file cannot run code |
| `model.json` | Version, architecture, SHA-256 of the weights, classes, input requirements, preprocessing, output schema, confidence threshold, training settings, all metrics, dataset and licence |
| `MODEL_CARD.md` | Purpose, results and limitations for people |

A version never changes: an existing package is not overwritten. Packages from a smoke test must have
a version such as `0.0.0-smoke`.

## Use

```python
from pathlib import Path

from steel_defects.inference.predictor import InvalidImageError, Predictor

predictor = Predictor(Path("path/to/package"))  # load once, then reuse
result = predictor.predict(Path("steel.jpg"))
```

`Predictor` refuses a package whose checksum, classes or output version do not match. `predict`
raises `InvalidImageError` for an unusable image: not JPEG or PNG, damaged, a side under 32 pixels, or
over 25 megapixels. These are the limits of the backend.

## Result

The values in this example are invented to show the format:

```json
{
  "schema_version": "1.0",
  "model": { "name": "gc10-resnet50-1333", "version": "1.0.0", "sha256": "<64 characters>" },
  "image": {
    "width": 2048,
    "height": 1000,
    "coordinates": "original_image_pixels_origin_top_left"
  },
  "confidence_threshold": 0.5,
  "detections": [
    { "class_id": 3, "class_name": "2_hanfeng", "confidence": 0.93, "box": [1.0, 187.0, 2046.0, 260.0] }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `box` | `[x1, y1, x2, y2]` in pixels of the original image: left, top, right, bottom. `x2` and `y2` are the outer edge, so the width is `x2 - x1` |
| `image` | Size after applying the EXIF rotation of phone photos. The boxes refer to this upright image |
| `class_id`, `class_name` | Exactly as in the dataset. **The ID differs from the number in the name** |
| `confidence` | 0 to 1, best first. A score for sorting, not a probability |
| `detections` | Empty if nothing reaches the threshold. This does not prove that the steel is free of defects |

The complete JSON Schema is `OUTPUT_SCHEMA` in
[`contract.py`](../steel_defects/inference/contract.py) and in every `model.json`. New versions with
the same first number stay readable for existing programs.

## Notes for Phase 6

- Run the model in its own service with this package's environment. Do not add PyTorch to the
  backend.
- Store the model version and checksum with every result, so that it can be explained later.
- Show the English class names from `model.json` to users.
- For phone photos, the backend stores the width and height before rotation, and these boxes use the
  upright image. Compare the two before drawing.
- Only photographs of steel surfaces match the training data. Do not send weld,
  casting or radiographic images to this model.
