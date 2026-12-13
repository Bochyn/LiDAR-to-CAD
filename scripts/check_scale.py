"""Compare a single scale fitted on selected distances against held-out checks."""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path


def positive(value, name):
    if type(value) not in (int, float, str):
        raise ValueError(f"{name} must be a positive finite number")
    v = float(value)
    if not math.isfinite(v) or v <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return v


def compare(path, sections=None):
    """Use each distance once. A missing scan value can come from a named section."""
    sections = sections or {}
    rows = []
    ids = set()
    with Path(path).open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src)
        if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
            raise ValueError("Duplicate CSV column")
        if not {"id", "role", "tape_mm", "scan_mm"} <= set(reader.fieldnames or []):
            raise ValueError("CSV needs id,role,tape_mm,scan_mm")
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(f"Bad field count at CSV line {reader.line_num}")
            row = {k: v.strip() for k, v in raw.items()}
            key = row["id"]
            if not key or key in ids or row["role"] not in ("fit", "check", "note"):
                raise ValueError(f"Use unique IDs and fit, check or note. See line {reader.line_num}")
            ids.add(key)
            if key in sections and row["scan_mm"]:
                raise ValueError(f"{key} has a section. Leave scan_mm blank.")
            measured = row["scan_mm"] or sections.get(key, {}).get("distance_mm")
            if row["role"] != "note" and not measured:
                raise ValueError(f"{key} needs scan_mm or a supported section")
            row["scan_mm"] = positive(measured, key) if measured else None
            row["tape_mm"] = positive(row["tape_mm"], key) if row["tape_mm"] else None
            if row["role"] != "note" and row["tape_mm"] is None:
                raise ValueError(f"{key} needs tape_mm")
            rows.append(row)

    fit = [r for r in rows if r["role"] == "fit"]
    checks = [r for r in rows if r["role"] == "check"]
    factor = None
    if fit:
        factor = sum(r["tape_mm"] * r["scan_mm"] for r in fit) / sum(r["scan_mm"] ** 2 for r in fit)
        positive(factor, "scale")
    for r in rows:
        t, s = r["tape_mm"], r["scan_mm"]
        r["delta_mm"] = s - t if t and s else None
        r["candidate_delta_mm"] = s * factor - t if factor and t and s else None

    def mae(key):
        return statistics.mean(abs(r[key]) for r in checks) if checks else None

    return {
        "fit_count": len(fit), "check_count": len(checks), "candidate": factor,
        "check_mae_mm": mae("delta_mm"),
        "candidate_check_mae_mm": mae("candidate_delta_mm") if factor else None,
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    try:
        print(json.dumps(compare(parser.parse_args().csv), indent=2, allow_nan=False))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
