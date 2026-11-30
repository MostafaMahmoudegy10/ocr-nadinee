import argparse
import glob
import json
from pathlib import Path

import requests
from requests.exceptions import JSONDecodeError


def main() -> None:
    parser = argparse.ArgumentParser(description="Send local receipt images to the running OCR service.")
    parser.add_argument("images", nargs="+", help="Image paths or wildcard patterns")
    parser.add_argument("--url", default="http://localhost:8000/api/v1/ocr/receipts")
    args = parser.parse_args()

    for pattern in args.images:
        paths = [Path(path) for path in glob.glob(pattern)] or [Path(pattern)]
        for path in paths:
            with path.open("rb") as image_file:
                response = requests.post(
                    args.url,
                    files={"receipt": (path.name, image_file)},
                    timeout=(10, 600),
                )
            print(f"\n--- {path} (HTTP {response.status_code}) ---")
            try:
                print(json.dumps(response.json(), ensure_ascii=False, indent=2))
            except JSONDecodeError:
                print(response.text)


if __name__ == "__main__":
    main()
