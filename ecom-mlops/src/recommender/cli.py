"""Explicit offline operations: extract, train, promote and serve."""

import argparse
import json
import os
from pathlib import Path

from recommender.infrastructure.artifacts import ArtifactStore


def main() -> None:
    parser = argparse.ArgumentParser(prog="ecom-mlops")
    subcommands = parser.add_subparsers(dest="command", required=True)
    extract = subcommands.add_parser("extract", help="Create an immutable database snapshot")
    extract.add_argument("--output", required=True, type=Path)
    extract.add_argument("--lookback-days", default=180, type=int)
    train = subcommands.add_parser("train", help="Build and evaluate an immutable candidate")
    train.add_argument("--dataset", required=True, type=Path)
    train.add_argument("--version", required=True)
    train.add_argument("--max-features", default=30_000, type=int)
    train.add_argument("--k", default=10, type=int)
    train.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI"))
    promote = subcommands.add_parser("promote", help="Select a candidate or roll back a deployment")
    promote.add_argument("--version", required=True)
    promote.add_argument("--allow-unvalidated", action="store_true")
    serve = subcommands.add_parser("serve", help="Start the internal inference HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8001, type=int)
    for command in (train, promote):
        command.add_argument(
            "--artifact-dir",
            type=Path,
            default=Path(os.getenv("RECOMMENDER_ARTIFACT_DIR", "artifacts")),
        )
    args = parser.parse_args()
    try:
        if args.command == "extract":
            from recommender.infrastructure.datasets import save_dataset
            from recommender.infrastructure.postgres import extract_dataset

            url = os.getenv("RECOMMENDER_DATABASE_URL")
            if not url:
                parser.error("RECOMMENDER_DATABASE_URL is required for extract")
            dataset = extract_dataset(url, lookback_days=args.lookback_days)
            save_dataset(dataset, args.output)
            print(
                json.dumps(
                    {"products": len(dataset.products), "interactions": len(dataset.interactions)}
                )
            )
        elif args.command == "train":
            from functools import partial

            from recommender.infrastructure.datasets import load_dataset
            from recommender.infrastructure.tracking import track_training
            from recommender.pipeline import train

            tracker = partial(track_training, args.tracking_uri) if args.tracking_uri else None
            print(
                json.dumps(
                    train(
                        load_dataset(args.dataset),
                        ArtifactStore(args.artifact_dir),
                        args.version,
                        max_features=args.max_features,
                        k=args.k,
                        tracker=tracker,
                    ),
                    indent=2,
                )
            )
        elif args.command == "promote":
            from recommender.pipeline import promote

            promote(
                ArtifactStore(args.artifact_dir),
                args.version,
                allow_unvalidated=args.allow_unvalidated,
            )
            print("Deployment pointer updated; restart serving workers to activate")
        elif args.command == "serve":
            import uvicorn

            uvicorn.run("recommender.api:create_app", factory=True, host=args.host, port=args.port)
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
