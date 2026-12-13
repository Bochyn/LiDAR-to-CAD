"""Shared scene loading, validation and safe file publishing (stdlib only).

Both CAD exporters import this module: the Rhino exporter runs it in a normal
Python interpreter and the Blender exporter runs it inside Blender's bundled
Python. It must therefore stay free of third-party dependencies.

Scene JSON (extra fields are ignored):

    {"schema": 1, "units": "mm", "review_id": "...",
     "objects": [{"id": "Wall-01", "layer": "Walls", "status": "measured",
                  "evidence": "...", "min": [x, y, z], "max": [x, y, z]}]}

Each object is a world axis-aligned box in millimetres.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

SCHEMA_VERSION = 1
UNITS = "mm"
STATUSES = ("measured", "inferred", "assumed")

# Sanity limits. Coordinates are local (not georeferenced), so anything beyond
# 1 km most likely means wrong units. Smaller boxes than 0.1 mm are not solids
# a CAD tolerance of 0.001-0.01 mm can represent reliably.
MAX_ABS_COORD_MM = 1_000_000.0
MIN_SIZE_MM = 0.1
# Blender limits ID names to 63 bytes; keep the same limit for Rhino.
MAX_NAME_BYTES = 63
MAX_TEXT_CHARS = 1000
NAME_PUNCTUATION = " ._-"


class SceneError(ValueError):
    """The scene file is not a valid exporter input."""


@dataclass(frozen=True)
class Box:
    id: str
    layer: str
    status: str
    evidence: str
    min: tuple[float, float, float]
    max: tuple[float, float, float]

    @property
    def size(self) -> tuple[float, float, float]:
        return tuple(hi - lo for lo, hi in zip(self.min, self.max))

    @property
    def center(self) -> tuple[float, float, float]:
        return tuple((lo + hi) / 2.0 for lo, hi in zip(self.min, self.max))


@dataclass(frozen=True)
class Scene:
    review_id: str
    objects: tuple[Box, ...]

    @property
    def layers(self) -> tuple[str, ...]:
        """Layer names in order of first use."""
        return tuple(dict.fromkeys(box.layer for box in self.objects))


def read_record(path: str | os.PathLike) -> dict:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SceneError(f"cannot read scene file: {exc}") from exc
    try:
        data = json.loads(
            text,
            parse_constant=_reject_constant,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except json.JSONDecodeError as exc:
        raise SceneError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SceneError(f"{Path(path).name} must be a JSON object")
    return data


def load_scene(path: str | os.PathLike) -> Scene:
    return validate_scene(read_record(path))


def validate_scene(data: object) -> Scene:
    if not isinstance(data, dict):
        raise SceneError("scene must be a JSON object")
    schema = data.get("schema")
    if type(schema) is not int or schema != SCHEMA_VERSION:
        raise SceneError(f"schema must be {SCHEMA_VERSION}, got {schema!r}")
    if data.get("units") != UNITS:
        raise SceneError(f"units must be {UNITS!r}, got {data.get('units')!r}")
    review_id = _text(data.get("review_id"), "review_id")

    objects = data.get("objects")
    if not isinstance(objects, list) or not objects:
        raise SceneError("objects must be a non-empty list")

    boxes = [_box(item, index) for index, item in enumerate(objects)]
    _check_unique([b.id for b in boxes], "object id")
    # Rhino compares layer names case-insensitively, so "Walls" and "walls"
    # would silently merge into one layer.
    _check_consistent_case([b.layer for b in boxes], "layer")
    return Scene(review_id=review_id, objects=tuple(boxes))


def _box(item: object, index: int) -> Box:
    where = f"objects[{index}]"
    if not isinstance(item, dict):
        raise SceneError(f"{where} must be a JSON object")
    box_id = _name(item.get("id"), f"{where}.id")
    where = f"object {box_id!r}"
    layer = _name(item.get("layer"), f"{where} layer")
    status = item.get("status")
    if status not in STATUSES:
        raise SceneError(f"{where} status must be one of {', '.join(STATUSES)}, got {status!r}")
    evidence = _text(item.get("evidence"), f"{where} evidence")
    lo = _point(item.get("min"), f"{where} min")
    hi = _point(item.get("max"), f"{where} max")
    for axis, a, b in zip("xyz", lo, hi):
        if b - a < MIN_SIZE_MM:
            raise SceneError(
                f"{where} max.{axis} must exceed min.{axis} by at least {MIN_SIZE_MM} mm "
                f"(min {a}, max {b})"
            )
    return Box(box_id, layer, status, evidence, lo, hi)


def _point(value: object, where: str) -> tuple[float, float, float]:
    if not isinstance(value, list) or len(value) != 3:
        raise SceneError(f"{where} must be a list of 3 numbers")
    out = []
    for coord in value:
        if type(coord) not in (int, float):
            raise SceneError(f"{where} must contain only numbers, got {coord!r}")
        try:
            coord = float(coord)
        except OverflowError:
            coord = math.inf
        if not math.isfinite(coord) or abs(coord) > MAX_ABS_COORD_MM:
            raise SceneError(f"{where} coordinates must be finite and within ±{MAX_ABS_COORD_MM:g} mm")
        out.append(coord)
    return tuple(out)


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SceneError(f"{where} must be a non-empty string")
    if len(value) > MAX_TEXT_CHARS:
        raise SceneError(f"{where} must be at most {MAX_TEXT_CHARS} characters")
    if any(ord(ch) < 32 and ch not in "\t\n" for ch in value):
        raise SceneError(f"{where} must not contain control characters")
    return value


def _name(value: object, where: str) -> str:
    """Names become CAD object and layer names, so keep them portable."""
    if not isinstance(value, str) or not value:
        raise SceneError(f"{where} must be a non-empty string")
    if not value[0].isalnum() or value != value.rstrip():
        raise SceneError(f"{where} must start with a letter or digit and not end with a space: {value!r}")
    if not all(ch.isalnum() or ch in NAME_PUNCTUATION for ch in value):
        raise SceneError(
            f"{where} may contain only letters, digits and {NAME_PUNCTUATION!r}: {value!r}"
        )
    if len(value.encode("utf-8")) > MAX_NAME_BYTES:
        raise SceneError(f"{where} must be at most {MAX_NAME_BYTES} UTF-8 bytes: {value!r}")
    return value


def _check_unique(values: list[str], what: str) -> None:
    seen: dict[str, str] = {}
    for value in values:
        key = value.casefold()
        if key in seen:
            raise SceneError(f"duplicate {what}: {value!r} (also {seen[key]!r}; names ignore case)")
        seen[key] = value


def _check_consistent_case(values: list[str], what: str) -> None:
    seen: dict[str, str] = {}
    for value in values:
        first = seen.setdefault(value.casefold(), value)
        if first != value:
            raise SceneError(f"{what} names differ only by case: {first!r} and {value!r}")


def _reject_constant(name: str) -> None:
    raise SceneError(f"non-finite number {name} is not allowed")


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise SceneError(f"duplicate JSON key: {key!r}")
        out[key] = value
    return out


def check_new_output(path: str | os.PathLike, suffix: str) -> Path:
    """Return an absolute output path that is safe to create, or raise."""
    out = Path(path).expanduser().absolute()
    if out.suffix.lower() != suffix:
        raise SceneError(f"output must end with {suffix}: {out.name}")
    if os.path.lexists(out):
        raise SceneError(f"refusing to overwrite existing file: {out}")
    if not out.parent.is_dir():
        raise SceneError(f"output folder does not exist: {out.parent}")
    return out


def publish_new_file(path: str | os.PathLike, suffix: str, write_and_check) -> Path:
    """Create a new file without ever overwriting one.

    write_and_check(tmp_path) must write the model to tmp_path, reopen it and
    raise on any mismatch. Only a model that passed that check is moved to the
    final path; a failed export leaves no output behind.
    """
    out = check_new_output(path, suffix)
    tmp_dir = tempfile.mkdtemp(prefix=".lidar-to-cad-", dir=out.parent)
    try:
        tmp = Path(tmp_dir) / ("model" + suffix)
        write_and_check(tmp)
        # O_EXCL reserves the name atomically, so a file that appeared while
        # we were exporting is never replaced.
        try:
            os.close(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644))
        except FileExistsError:
            raise SceneError(f"refusing to overwrite existing file: {out}") from None
        try:
            os.replace(tmp, out)
        except OSError:
            out.unlink(missing_ok=True)
            raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return out


def provenance(scene: Scene, box: Box) -> dict[str, str]:
    """Attributes stored on every exported object (identical in Rhino and Blender)."""
    return {
        "lidar_to_cad.id": box.id,
        "lidar_to_cad.layer": box.layer,
        "lidar_to_cad.status": box.status,
        "lidar_to_cad.evidence": box.evidence,
        "lidar_to_cad.review_id": scene.review_id,
        "lidar_to_cad.schema": str(SCHEMA_VERSION),
    }


def close_enough(actual: float, expected: float, tolerance: float) -> bool:
    return math.isfinite(actual) and abs(actual - expected) <= tolerance
