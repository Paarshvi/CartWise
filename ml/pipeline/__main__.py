import argparse

from ml.pipeline.runner import run_pipeline


def main():
    parser = argparse.ArgumentParser(
        description="CartWise Universal Data Pipeline"
    )

    parser.add_argument(
        "--source",
        required=True,
        help="Source ID defined in config/data_sources",
    )

    args = parser.parse_args()

    run_pipeline(args.source)


if __name__ == "__main__":
    main()