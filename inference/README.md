# IQIP inference service

A small separate program that analyses one image at a time. It has its own Python environment, because
PyTorch is large and the backend does not need it.

```text
Backend ──image──► inference service ──► steel_defects (ml/) ──► model package
        ◄─result──
```

- It only listens on this computer and refuses requests from websites. Only the backend uses it.
- It has no access to the database or the image folder, and it deletes its temporary copy of an image.
- It loads and checks the model once at the start, then uses it for every image.
- It reports possible defects. It never decides about a part.

## Setup

In PowerShell, from `inference/`:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --extra-index-url https://download.pytorch.org/whl/cpu "torch==2.14.0+cpu" "torchvision==0.29.0+cpu" -e ../ml -e ".[dev]"
Copy-Item .env.example .env
```

## Run

```powershell
.\.venv\Scripts\python.exe -m iqip_inference
```

Check http://127.0.0.1:8100/health. Press `Ctrl+C` to stop.

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `INFERENCE_MODE` | `model` | `model` uses a trained model, `mock` invents results |
| `INFERENCE_MODEL_PACKAGE_DIR` | Empty | Folder of the model package. A relative path starts in `inference/`. |
| `INFERENCE_DEVICE` | `cpu` | `cpu`, `cuda` or `auto` |
| `INFERENCE_PORT` | `8100` | If you change it, also change `IQIP_INFERENCE_URL` of the backend |
| `INFERENCE_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |

`.env.example` selects `mock`, because the weights of the trained model are not in this repository.

**Mock mode invents its results.** They depend only on the checksum of the file, not on what the image
shows. They are marked as `mock` in the service, the database and the application, with a model name
and checksum that cannot belong to a real model. The service never switches to mock mode by itself:
without a usable model, it answers `503 model_unavailable`.

## Connect the trained model

The first trained model is `gc10-resnet50-1333` 1.0.0. The SHA-256 of its `model.pt` is
`0d77dd63afe527e4d367b77d2d2cd0416a54c32b502f11e85b39250947aa7bf6`. Read its
[results and limits](../ml/README.md#results-of-version-100) first.

1. Create the model package as described in the [training guide](../ml/README.md). It is a folder with
   `model.pt`, `model.json` and `MODEL_CARD.md`.
2. Download the complete folder to `data/models/` in the repository. Git ignores it. Never commit it.
   Only use packages that you created yourself.
3. In `inference/.env`, set:

   ```text
   INFERENCE_MODE=model
   INFERENCE_MODEL_PACKAGE_DIR=../data/models/<name of the folder>
   ```

4. Restart the service. Open http://127.0.0.1:8100/health and check that `status` is `ready`, `kind`
   is `model`, and name, version and SHA-256 match `model.json`. If the status is `unavailable`,
   `reason` explains the problem.
5. Analyse several images whose defects are known, in upright and turned form. Compare the boxes with
   the results of the `ml/` tools for the same files.
6. If a processor needs longer than five minutes per image, raise `IQIP_INFERENCE_TIMEOUT_SECONDS`.

Neither the backend, the database nor the frontend needs a change. Mock results can then be replaced on
the page of each inspection with **Replace test result**. After a change of the
model, repeat these steps.

## Interface

`GET /health` always answers 200 and contains `status`, `kind`, `model` and, if unavailable, `reason`.

`POST /v1/predictions` expects the bytes of one JPEG or PNG image and returns `kind`, `class_labels`
and `result`. The `result` follows the [output contract](../ml/docs/output-contract.md).

| Status | Code |
| --- | --- |
| 403 | `browser_not_allowed` |
| 413 | `image_too_large` |
| 422 | `invalid_image` |
| 500 | `prediction_failed` |
| 503 | `model_unavailable` |

## Checks

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
```

The tests build a small package with random weights to check the real loading and prediction code.
