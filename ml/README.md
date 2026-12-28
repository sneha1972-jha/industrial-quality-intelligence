# Steel surface defect model

Finds and classifies ten kinds of defects in grayscale images of steel strips. This folder contains
the data audit, training, evaluation and an offline prediction tool. The backend and frontend do
not use it yet; that is Phase 6.

**Status:** the complete pipeline is tested, and the real dataset has been audited. **The model has
not been trained yet**, because that needs a GPU. There are no accuracy results until somebody has
run the notebook.

| Document | Content |
| --- | --- |
| [Dataset](docs/dataset.md) | Source, licence, citation, classes, findings, splits |
| [Audit report](reports/audit.md) | All numbers of the data audit |
| [Evaluation method](docs/evaluation.md) | Metrics, thresholds, resolution experiment |
| [Output contract](docs/output-contract.md) | Model package and result format for Phase 6 |

## Train in Google Colab

You need a Google account and about 2 GB of free space in Google Drive.

1. Open the
   [notebook in Colab](https://colab.research.google.com/github/sneha1972-jha/industrial-quality-intelligence/blob/main/ml/notebooks/steel_defect_training.ipynb).
2. Select **Runtime > Change runtime type > T4 GPU**.
3. Select **Runtime > Run all** and allow access to Google Drive when Google asks. This checks
   everything and stops before the training.
4. If the checks succeed, set `START_TRAINING = True` in the settings and select **Run all** again.
5. If Colab disconnects, open the notebook, set `START_TRAINING = True` and select **Run all** again.
   The training continues after the last complete epoch.

If a step fails, the notebook stops there and shows the complete error. Before the training, it
calculates the audit again, compares all numbers and splits with this repository, and checks the GPU,
Google Drive and saving. The code of these steps is in `steel_defects/workflow.py` and
`steel_defects/training/readiness.py`.

| Message | What to do |
| --- | --- |
| The dataset is incomplete | Run the dataset cell again. It continues where it stopped |
| `HTTP Error 429` | The download limit is used up. Wait five minutes and run the cell again |
| The audit does not match the repository | Do not train. The message lists every difference |
| The settings or splits differ from the interrupted run | A folder with this name in Google Drive belongs to another training. Use another `name` |

The results are in `MyDrive/iqip-steel-defects/runs/<run>/`:

| File | Content |
| --- | --- |
| `best.pt` | The model with the best validation result |
| `last.pt` | Everything needed to continue the training |
| `history.json` | Losses and validation results per epoch |
| `evaluation/evaluation.md` | Test results, charts and example pictures |
| `package/<run>-<version>/` | The finished model package |

Free Colab sessions have a time limit, and a GPU is not always available.

## Set up this computer

A GPU is not needed for the audit, the tests and single predictions. Python 3.13 is required. Use a
separate environment, never the one of the backend. In PowerShell, from the repository root:

```powershell
cd ml
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu "torch==2.14.0+cpu" "torchvision==0.29.0+cpu" -e ".[dev]"
```

Run the commands below in the `ml` folder. `python` means `.\.venv\Scripts\python`.

| Command | Purpose |
| --- | --- |
| `python -m steel_defects download` | Download and verify the dataset (about 340 MB) |
| `python -m steel_defects audit` | Inspect the dataset, write the report and the splits |
| `python -m steel_defects check configs/gc10_resnet50.toml` | Check everything a training needs, without starting it |
| `python -m steel_defects train configs/smoke.toml` | Smoke test, also with `evaluate` |
| `python -m steel_defects predict <package> <image>` | Find defects in one image |

The **smoke test** uses four small images per split and a model that starts from random numbers. It
only proves that the program works. Do not start the real training without a GPU.

## Checks

```powershell
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m mypy
.\.venv\Scripts\python -m pytest
```

The tests use artificial images and need neither the dataset nor the internet.

## Structure

| Path | Content |
| --- | --- |
| `configs/` | Training settings |
| `splits/` | Which image belongs to which split, and what was excluded |
| `steel_defects/data/` | Download, annotations, duplicates, audit, splits, PyTorch dataset |
| `steel_defects/models/` | The detector |
| `steel_defects/training/` | Training loop and checkpoints |
| `steel_defects/evaluation/` | Metrics and evaluation report |
| `steel_defects/inference/` | Result format, model package, offline prediction |
| `steel_defects/workflow.py` | Safe steps for the Colab notebook |
| `notebooks/`, `tests/`, `reports/`, `docs/` | Colab notebook, tests, audit report, documentation |

All code is in one package, `steel_defects`, because folders named `datasets` or `models` directly
in `ml/` would be confused with other Python packages. `ml/data/` and `ml/runs/` contain downloads
and results and never belong in Git.

## Model and training

| Decision | Reason |
| --- | --- |
| Faster R-CNN, ResNet-50, FPN | Proven, understandable, part of TorchVision, good with small objects |
| Start with COCO weights | About 1,600 training images are too few to start from zero |
| Frozen normalisation layers | Batches of 2 to 4 images are too small to update their averages |
| Resizing keeps proportions | Stretching would change the shape of the defects |
| Mirroring, small brightness and contrast changes | Defects can appear mirrored and under other light. Rotation, cropping and blurring could change or remove a defect |
| Repeat images with rare classes | Balances the classes without changing the loss function |
| Best epoch by validation mAP@0.50:0.95 | The test images play no part in the training |
| Every epoch has its own fixed seed | A continued training makes the same random choices |

The same settings give almost the same model. Some GPU operations are not exactly repeatable.
