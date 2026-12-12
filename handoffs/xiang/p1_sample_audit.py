"""Reproduce the Phase 1 aggregate experiment on a bounded local line window."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from gpsrefine.cleaning import CleaningConfig, segment_and_clean
from gpsrefine.io import read_rome_taxi


def audit_counts(audit):
    return {
        f"{action}/{reason}": int(count)
        for (action, reason), count in audit.groupby(["action", "reason"], sort=True).size().items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-rows", type=int, default=20_000)
    parser.add_argument("--start-line", type=int, default=1, help="first physical line (one-based)")
    parser.add_argument("--max-gap-s", type=float, default=120.0)
    parser.add_argument("--max-speed-m-s", type=float, default=55.0)
    parser.add_argument("--speed-action", choices=("flag", "drop"), default="flag")
    args = parser.parse_args()
    data_dir = os.environ.get("GPSREFINE_DATA_DIR")
    if not data_dir:
        parser.error("Set GPSREFINE_DATA_DIR to the local directory containing taxi_february.txt")

    config = CleaningConfig(args.max_gap_s, args.max_speed_m_s, args.speed_action)
    started = perf_counter()
    ingested = read_rome_taxi(
        Path(data_dir) / "taxi_february.txt", max_rows=args.max_rows, start_line=args.start_line,
    )
    parsed_seconds = perf_counter() - started
    cleaned = segment_and_clean(ingested.points, config)
    cleanup_seconds = perf_counter() - started - parsed_seconds

    assert ingested.lines_read == len(ingested.points) + len(ingested.audit)
    assert len(ingested.points) == len(cleaned.points) + cleaned.audit["action"].eq("drop").sum()
    assert len(cleaned.points) - cleaned.points["segment_id"].nunique() == cleaned.points["speed_m_s"].count()
    print(json.dumps({
        "start_line": args.start_line,
        "max_rows": args.max_rows,
        "max_gap_s": config.max_gap_s,
        "max_speed_m_s": config.max_speed_m_s,
        "speed_action": config.speed_action,
        "lines_read": ingested.lines_read,
        "parsed_points": len(ingested.points),
        "rejected_input": audit_counts(ingested.audit),
        "retained_points": len(cleaned.points),
        "vehicle_count": int(cleaned.points["vehicle_id"].nunique()),
        "segment_count": int(cleaned.points["segment_id"].nunique()),
        "segments_with_one_point": int(cleaned.points.groupby("segment_id").size().eq(1).sum()),
        "flagged_retained_points": int(cleaned.points["is_flagged"].sum()),
        "cleaning_audit": audit_counts(cleaned.audit),
        "parse_seconds": round(parsed_seconds, 3),
        "cleaning_seconds": round(cleanup_seconds, 3),
    }, indent=2))


if __name__ == "__main__":
    main()
