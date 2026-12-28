"""Command line: python -m steel_defects <command>"""

import argparse
import json
from pathlib import Path

from steel_defects.config import Config
from steel_defects.data.splits import SplitFile

ML_FOLDER = Path(__file__).resolve().parents[1]


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="steel_defects", description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ML_FOLDER / "data" / "gc10-det-v5")
    parser.add_argument("--runs", type=Path, default=ML_FOLDER / "runs", help="result folder")
    parser.add_argument(
        "--splits", type=Path, default=ML_FOLDER / "splits" / "gc10-det-v5.json", help="split file"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("download", help="download and verify GC10-DET")
    audit = commands.add_parser("audit", help="inspect the dataset and create the splits")
    audit.add_argument("--reports", type=Path, default=ML_FOLDER / "reports")
    audit.add_argument("--seed", type=int, default=2026)
    for name, text in (
        ("check", "check everything a training needs, without starting it"),
        ("train", "train, or continue an interrupted training"),
        ("evaluate", "evaluate the best model on the test images"),
        ("package", "create the model package"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("config", type=Path)
        if name == "package":
            command.add_argument("--version", required=True)
        elif name != "check":
            command.add_argument("--device", default="auto")
    compare = commands.add_parser("compare", help="compare runs by their validation results")
    compare.add_argument("names", nargs="+")
    predict = commands.add_parser("predict", help="find defects in one image")
    predict.add_argument("package", type=Path)
    predict.add_argument("image", type=Path)
    predict.add_argument("--confidence", type=float)
    predict.add_argument("--device", default="auto")
    options = parser.parse_args(arguments)

    # PyTorch needs seconds to load, so only the chosen command imports what it needs.
    if options.command == "download":
        from steel_defects.data.download import download_dataset

        download_dataset(options.dataset)
    elif options.command == "audit":
        from steel_defects.data.audit import run_audit

        run_audit(
            options.dataset,
            options.splits,
            options.reports,
            options.runs / "audit-previews",
            options.seed,
        )
    elif options.command == "predict":
        from steel_defects.inference.predictor import Predictor

        predictor = Predictor(options.package, options.device)
        print(json.dumps(predictor.predict(options.image, options.confidence), indent=2))
    elif options.command == "compare":
        from steel_defects.evaluation.report import compare as compare_runs

        print(compare_runs([options.runs / name for name in options.names]))
    else:
        config = Config.load(options.config)
        run = options.runs / config.name
        if options.command == "package":
            from steel_defects.inference.package import create_package

            metrics = run / "evaluation" / "metrics.json"
            print(create_package(run / "best.pt", metrics, options.version, run / "package"))
            return
        if options.command == "check":
            from steel_defects.training.readiness import check

            if not check(config, SplitFile.load(options.splits), options.dataset, run):
                raise SystemExit(1)
            return
        from steel_defects.models.detector import choose_device

        device = choose_device(options.device)
        splits = SplitFile.load(options.splits)
        print(f"Device: {device}")
        if options.command == "train":
            from steel_defects.training.train import train

            print(f"Best model: {train(config, splits, options.dataset, run, device)}")
        else:
            from steel_defects.evaluation.report import evaluate

            output = run / "evaluation"
            metrics = evaluate(run / "best.pt", splits, options.dataset, output, device)
            print(f"mAP@0.50 {metrics['map_50']:.3f}, report: {output / 'evaluation.md'}")


if __name__ == "__main__":
    main()
