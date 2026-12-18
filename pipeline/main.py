"""Command-line entry point for historical CSV and simulated readings."""
import argparse
import json
import logging
import shutil
from contextlib import nullcontext
from pathlib import Path
from uuid import uuid4

from pipeline import config
from pipeline.extract import fetch_api, next_cursor, read_csv
from pipeline.validate import validate

LOG = logging.getLogger("industrialflow")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True), encoding="utf-8")


def run(args):
    run_id = uuid4()
    context = nullcontext(None)
    if not args.dry_run:
        from pipeline.load import database_run
        context = database_run(run_id, args.source)
    reports = {}
    with context as db:
        sources = ("historical", "simulated") if args.source == "all" else (args.source,)
        batches = {}
        cursor = None
        for source in sources:
            LOG.info("stage=extract source=%s run_id=%s", source, run_id)
            if source == "historical":
                path = args.csv_path or (config.FIXTURE if args.dry_run else config.CSV)
                raw_dir = config.DATA / "raw"
                if path.is_file() and path.resolve() != config.FIXTURE and path.resolve().parent != raw_dir:
                    archive = raw_dir / f"historical_{run_id}.csv"
                    archive.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, archive)
                    path = archive
                records = read_csv(path)
            elif args.dry_run:
                records = json.loads(config.SAMPLE.read_text(encoding="utf-8"))
            else:
                previous = db.checkpoint()
                records = fetch_api(args.api_url, previous, config.DATA / "raw")
                cursor = next_cursor(records, previous) if records else None
            batch = validate(records, source)
            batches[source] = batch
            reports[source] = batch.report
            LOG.info("stage=validate source=%s counts=%s", source, json.dumps(batch.report))
        rejects = [r for batch in batches.values() for r in batch.rejected]
        write_json(config.DATA / "rejected" / f"{run_id}.json", rejects)
        loaded = db.load(batches, cursor) if db else 0
        report = {"run_id": str(run_id), "dry_run": args.dry_run, "sources": reports,
                  "loaded": loaded}
        report_path = config.DATA / "reports" / f"{run_id}.json"
    # Publish the loaded count only after the database context commits.
    write_json(report_path, report)
    LOG.info("stage=complete run_id=%s loaded=%d report=%s", run_id, loaded, report_path)
    print(json.dumps(report, indent=2))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", choices=["historical", "simulated", "all"], default="all")
    parser.add_argument("--csv-path", type=Path)
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/readings")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s level=%(levelname)s %(message)s")
    try:
        run(parser.parse_args(argv))
    except Exception as exc:
        LOG.error("stage=failed error=%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
