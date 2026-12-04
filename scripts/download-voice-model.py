"""Download model weights explicitly before using Jarvis offline."""
import argparse
from pathlib import Path

from faster_whisper.utils import download_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="base", choices=["tiny", "base", "small", "medium"])
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    path = download_model(args.model, output_dir=str(args.output.expanduser().resolve()))
    print(path)


if __name__ == "__main__":
    main()
