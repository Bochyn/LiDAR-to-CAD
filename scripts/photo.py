"""Make an upright, metadata-free photo copy for the room review."""
import argparse
from io import BytesIO
from pathlib import Path
try:
    from PIL import Image, ImageOps
    from pillow_heif import register_heif_opener
except ImportError as exc:
    raise SystemExit("Use a local interpreter with Pillow and pillow-heif to convert photos.") from exc

register_heif_opener()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
if args.source.is_symlink() or not args.source.is_file() or args.source.stat().st_size > 64_000_000:
    parser.error("Choose a local photo up to 64 MB")
if args.output.suffix.lower() not in {".jpg", ".jpeg"}:
    parser.error("Use a new JPEG path for the copy")
with Image.open(args.source, formats=("JPEG", "HEIF", "PNG")) as src:
    if src.width * src.height > 64_000_000:
        parser.error("Choose a photo up to 64 megapixels")
    upright = ImageOps.exif_transpose(src)
    upright.thumbnail((2500, 2500), Image.Resampling.LANCZOS)
    clean = Image.new("RGB", upright.size, "white")
    clean.paste(upright.convert("RGB"), mask=upright.getchannel("A") if "A" in upright.getbands() else None)
for quality in (92, 85, 75):
    buf = BytesIO()
    clean.save(buf, "JPEG", quality=quality, optimize=True)
    if buf.tell() <= 5_000_000:
        with args.output.open("xb") as file:
            file.write(buf.getvalue())
        print(f"{clean.width} x {clean.height} px, {buf.tell()} bytes")
        break
else:
    parser.error("Copy still exceeds 5 MB")
