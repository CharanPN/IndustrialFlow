"""Download UCI's original historical CSV without rewriting its contents."""
import csv
import io
import sys
import zipfile
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests

URL = "https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip"
DEST = Path(__file__).resolve().parents[1] / "data/raw/ai4i2020.csv"


def main():
    temp = None
    try:
        response = requests.get(URL, timeout=45)
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            content = archive.read("ai4i2020.csv")
        header = next(csv.reader(io.StringIO(content.decode("utf-8-sig"))), [])
        if header[:2] != ["UDI", "Product ID"]:
            raise ValueError("Unexpected CSV header")
        DEST.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=DEST.parent, delete=False) as output:
            temp = Path(output.name)
            output.write(content)
        temp.replace(DEST)
        print(f"Downloaded historical CSV to {DEST}")
        return 0
    except (requests.RequestException, OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        print(f"UCI download failed: {exc}. For offline fixtures run python -m pipeline.main --dry-run.",
              file=sys.stderr)
        return 1
    finally:
        if temp:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
