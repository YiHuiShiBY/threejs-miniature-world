#!/usr/bin/env python3
"""
Self-contained Bilibili Toy static preflight validator and POSIX ZIP packager.
Uses only the Python 3 standard library (zero external dependencies).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import struct
import sys
import zipfile
from typing import Dict, Iterable, List, Optional, Tuple

MAX_INDEX_HTML_BYTES = 1 * 1024 * 1024  # 1 MB hard platform cap
MAX_ICON_BYTES = 512 * 1024             # 512 KB icon cap
MAX_ICON_DIM = 1024

ALLOWED_EXTENSIONS = {
    ".html", ".htm", ".css", ".js", ".mjs", ".json", ".wasm", ".data", ".txt",
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".ico", ".avif",
    ".mp3", ".wav", ".ogg", ".m4a", ".aac", ".mp4", ".webm",
    ".woff2", ".woff", ".ttf", ".otf",
}

FORBIDDEN_NAMES = {".ds_store", "thumbs.db", "toy.yaml", "toy.yml"}
FORBIDDEN_PREFIXES = ("__macosx/", "node_modules/", ".git/")

HTML_ROOT_URL_RE = re.compile(
    r"""(?i)\b(?:src|href|poster|action)\s*=\s*["'](/(?!/)[A-Za-z0-9_.\-~%/]+)["']"""
)
CSS_ROOT_URL_RE = re.compile(
    r"""(?i)url\(\s*["']?(/(?!/)[A-Za-z0-9_.\-~%/]+)["']?\s*\)"""
)
JS_ROOT_ASSET_RE = re.compile(
    r"""["'](/(?:assets|demos|works|images|img|textures|audio|music|sfx|models|data|public)/[^"'\s]+)["']"""
)
HASHED_ASSET_RE = re.compile(r"[-_.][A-Za-z0-9_-]{6,}\.[A-Za-z0-9]+$")
SLUG_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def read_image_dimensions(path: pathlib.Path) -> Tuple[str, int, int]:
    """Parse PNG or JPEG dimensions using stdlib struct (no Pillow required)."""
    data = path.read_bytes()
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        width, height = struct.unpack(">II", data[16:24])
        return "png", int(width), int(height)

    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        length = len(data)
        sof_markers = {
            0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
            0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
        }
        while idx + 4 <= length:
            if data[idx] != 0xFF:
                idx += 1
                continue
            while idx < length and data[idx] == 0xFF:
                idx += 1
            if idx >= length:
                break
            marker = data[idx]
            idx += 1
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                continue
            if idx + 2 > length:
                break
            seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
            if seg_len < 2 or idx + seg_len > length:
                break
            if marker in sof_markers and idx + 7 <= length:
                height, width = struct.unpack(">HH", data[idx + 3 : idx + 7])
                return "jpeg", int(width), int(height)
            idx += seg_len

    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", 0, 0

    return "unknown", 0, 0


def pack_directory_to_zip(src_dir: pathlib.Path, out_zip: pathlib.Path) -> int:
    """Create a POSIX forward-slash Deflate ZIP from a build directory."""
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    out_resolved = out_zip.resolve()
    count = 0
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for item in sorted(src_dir.rglob("*")):
            if not item.is_file() or item.resolve() == out_resolved:
                continue
            rel_posix = item.relative_to(src_dir).as_posix()
            lower_rel = rel_posix.lower()
            if item.name.lower() in FORBIDDEN_NAMES:
                continue
            if any(lower_rel.startswith(p) for p in FORBIDDEN_PREFIXES):
                continue
            zf.write(item, arcname=rel_posix)
            count += 1
    return count


def iter_target_entries(target: pathlib.Path) -> Tuple[int, Iterable[Tuple[str, bytes]]]:
    """Return (package_bytes_on_disk, iterable of (posix_rel_path, raw_bytes))."""
    if target.is_file() and target.suffix.lower() == ".zip":
        pkg_bytes = target.stat().st_size

        def _zip_iter() -> Iterable[Tuple[str, bytes]]:
            with zipfile.ZipFile(target, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    yield info.filename, zf.read(info.filename)

        return pkg_bytes, _zip_iter()

    if target.is_dir():
        total_disk = sum(p.stat().st_size for p in target.rglob("*") if p.is_file())

        def _dir_iter() -> Iterable[Tuple[str, bytes]]:
            for p in sorted(target.rglob("*")):
                if p.is_file():
                    yield p.relative_to(target).as_posix(), p.read_bytes()

        return total_disk, _dir_iter()

    raise ValueError(f"Unsupported target (expected directory or .zip): {target}")


def validate_poster_or_icon(
    path: pathlib.Path,
    kind: str,
    errors: List[str],
    warnings: List[str],
) -> Optional[Dict[str, object]]:
    if not path.is_file():
        errors.append(f"[{kind}] File does not exist: {path}")
        return None

    ext = path.suffix.lower()
    size_bytes = path.stat().st_size
    fmt, width, height = read_image_dimensions(path)

    if ext == ".webp" or fmt == "webp":
        errors.append(f"[{kind}] WebP is rejected by Bilibili Toy cover/icon upload; use .jpg/.jpeg/.png ({path.name}).")
        return {"path": str(path), "format": fmt, "bytes": size_bytes}

    if ext not in {".jpg", ".jpeg", ".png"} or fmt not in {"jpeg", "png"}:
        errors.append(f"[{kind}] Only .jpg/.jpeg/.png images are supported (got ext={ext}, header={fmt}).")
        return {"path": str(path), "format": fmt, "bytes": size_bytes}

    if width <= 0 or height <= 0:
        errors.append(f"[{kind}] Could not parse valid image dimensions from {path.name}.")
        return {"path": str(path), "format": fmt, "bytes": size_bytes}

    if kind == "cover":
        ratio = width / height
        if abs(ratio - (4.0 / 3.0)) > 0.02:
            errors.append(
                f"[cover] Aspect ratio must be 4:3 (~1.333, recommended 1200x900); got {width}x{height} ({ratio:.3f})."
            )
        elif (width, height) != (1200, 900) and width < 800:
            warnings.append(f"[cover] Resolution {width}x{height} is low; recommended 1200x900 (4:3).")
    elif kind == "icon":
        if width != height:
            errors.append(f"[icon] Aspect ratio must be 1:1 square (recommended 500x500); got {width}x{height}.")
        if width > MAX_ICON_DIM or height > MAX_ICON_DIM:
            errors.append(f"[icon] Dimensions {width}x{height} exceed {MAX_ICON_DIM}x{MAX_ICON_DIM} limit.")
        if size_bytes > MAX_ICON_BYTES:
            errors.append(
                f"[icon] File size {size_bytes / 1024:.1f} KB exceeds 512 KB limit ({path.name})."
            )

    return {
        "path": str(path),
        "format": fmt,
        "width": width,
        "height": height,
        "bytes": size_bytes,
    }


def run_preflight(args: argparse.Namespace) -> Dict[str, object]:
    errors: List[str] = []
    warnings: List[str] = []
    input_path = pathlib.Path(args.target).resolve()

    if not input_path.exists():
        return {
            "ok": False,
            "error_count": 1,
            "warn_count": 0,
            "errors": [f"Target does not exist: {input_path}"],
            "warnings": [],
        }

    packed_zip_path: Optional[pathlib.Path] = None
    if args.pack_zip:
        if not input_path.is_dir():
            errors.append("--pack-zip requires target to be a build directory.")
        else:
            packed_zip_path = pathlib.Path(args.pack_zip).resolve()
            pack_directory_to_zip(input_path, packed_zip_path)
            input_path = packed_zip_path

    if args.slug:
        if not SLUG_RE.match(args.slug):
            errors.append(
                f"[slug] Invalid slug '{args.slug}': must match [A-Za-z0-9_-]{{1,64}}."
            )

    disk_bytes, entries = iter_target_entries(input_path)
    max_total_bytes = int(args.max_total_mb * 1024 * 1024)

    file_count = 0
    uncompressed_bytes = 0
    has_root_index = False
    nested_index_candidates: List[str] = []
    unhashed_assets: List[str] = []

    for raw_name, payload in entries:
        file_count += 1
        size = len(payload)
        uncompressed_bytes += size

        if "\\" in raw_name:
            errors.append(f"[zip-path] Backslash path separator forbidden in archive: {raw_name}")
        norm_name = raw_name.replace("\\", "/")
        lower_name = norm_name.lower()
        parts = norm_name.split("/")

        if any(p == ".." for p in parts) or norm_name.startswith("/"):
            errors.append(f"[path] Unsafe relative path in package: {raw_name}")

        if parts[-1].lower() in FORBIDDEN_NAMES or any(lower_name.startswith(p) for p in FORBIDDEN_PREFIXES):
            errors.append(f"[junk] Forbidden file or metadata directory included: {norm_name}")
            continue

        ext = pathlib.Path(parts[-1]).suffix.lower()
        if ext == ".map":
            warnings.append(f"[sourcemap] Source map wastes package budget and leaks sources: {norm_name}")
        elif ext == ".bin":
            errors.append(
                f"[extension] '{norm_name}' uses '.bin'; rename prebaked binary assets to '.data' in Vite assetFileNames."
            )
        elif ext not in ALLOWED_EXTENSIONS:
            errors.append(f"[extension] '{norm_name}' uses non-whitelisted extension '{ext or '(none)'}'.")

        if norm_name == "index.html":
            has_root_index = True
            if size > MAX_INDEX_HTML_BYTES:
                errors.append(
                    f"[index.html] Root index.html is {size / 1024:.1f} KB (> 1024 KB limit); do not inline heavy assets."
                )
        elif parts[-1].lower() == "index.html":
            nested_index_candidates.append(norm_name)

        if len(parts) >= 2 and parts[0] == "assets" and ext in {".js", ".mjs", ".css", ".data"}:
            if not HASHED_ASSET_RE.search(parts[-1]):
                unhashed_assets.append(norm_name)

        if ext in {".html", ".htm"}:
            text = payload.decode("utf-8", errors="replace")
            for m in HTML_ROOT_URL_RE.finditer(text):
                errors.append(
                    f"[subpath-404] Root-relative attribute URL '{m.group(1)}' in {norm_name} will 404 under /toy/<slug>/."
                )
            for m in CSS_ROOT_URL_RE.finditer(text):
                errors.append(
                    f"[subpath-404] Root-relative CSS url('{m.group(1)}') in {norm_name} will 404 under /toy/<slug>/."
                )
        elif ext == ".css":
            text = payload.decode("utf-8", errors="replace")
            for m in CSS_ROOT_URL_RE.finditer(text):
                errors.append(
                    f"[subpath-404] Root-relative CSS url('{m.group(1)}') in {norm_name} will 404 under /toy/<slug>/."
                )
        elif ext in {".js", ".mjs"} and not parts[-1].startswith("three-"):
            text = payload.decode("utf-8", errors="replace")
            for m in JS_ROOT_ASSET_RE.finditer(text):
                errors.append(
                    f"[subpath-404] Root-relative JS path literal '{m.group(1)}' in {norm_name} will break under /toy/<slug>/."
                )

    if not has_root_index:
        hint = f" (found nested: {', '.join(nested_index_candidates[:3])})" if nested_index_candidates else ""
        errors.append(f"[index.html] Missing 'index.html' at package root{hint}.")

    if disk_bytes > max_total_bytes:
        errors.append(
            f"[size] Package on-disk size {disk_bytes / (1024 * 1024):.2f} MB exceeds {args.max_total_mb:.1f} MB limit."
        )
    if uncompressed_bytes > max_total_bytes:
        warnings.append(
            f"[size] Total uncompressed payload is {uncompressed_bytes / (1024 * 1024):.2f} MB (> {args.max_total_mb:.1f} MB); check platform quota."
        )

    if unhashed_assets:
        sample = ", ".join(unhashed_assets[:4])
        warnings.append(
            f"[cache] {len(unhashed_assets)} asset(s) under assets/ lack contenthash ({sample}); enable [hash] for CDN reuse."
        )

    cover_meta = None
    if args.cover:
        cover_meta = validate_poster_or_icon(pathlib.Path(args.cover).resolve(), "cover", errors, warnings)
    elif args.require_media:
        errors.append("[cover] Missing required 4:3 cover image (--cover).")

    icon_meta = None
    if args.icon:
        icon_meta = validate_poster_or_icon(pathlib.Path(args.icon).resolve(), "icon", errors, warnings)
    elif args.require_media:
        errors.append("[icon] Missing required 1:1 icon image (--icon).")

    ok = len(errors) == 0 and (len(warnings) == 0 if args.strict else True)
    return {
        "ok": ok,
        "target": str(input_path),
        "packed_zip": str(packed_zip_path) if packed_zip_path else None,
        "slug": args.slug,
        "file_count": file_count,
        "disk_mb": round(disk_bytes / (1024 * 1024), 3),
        "uncompressed_mb": round(uncompressed_bytes / (1024 * 1024), 3),
        "cover": cover_meta,
        "icon": icon_meta,
        "error_count": len(errors),
        "warn_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Standalone Bilibili Toy preflight checker and POSIX Deflate ZIP packager."
    )
    parser.add_argument("target", help="Path to dist-toy directory or built .zip archive")
    parser.add_argument("--pack-zip", help="Pack target directory into this .zip path before validating")
    parser.add_argument("--cover", help="Path to 4:3 cover image (.jpg/.jpeg/.png, recommended 1200x900)")
    parser.add_argument("--icon", help="Path to 1:1 icon image (.jpg/.jpeg/.png, <= 512 KB, recommended 500x500)")
    parser.add_argument("--require-media", action="store_true", help="Fail if --cover or --icon is omitted")
    parser.add_argument("--slug", help="Planned Toy URL slug ([A-Za-z0-9_-]{1,64}; immutable once published)")
    parser.add_argument("--max-total-mb", type=float, default=50.0, help="Package size limit in MB (default: 50)")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as non-zero exit failures")
    parser.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = parser.parse_args()

    report = run_preflight(args)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(
            f"[toy_preflight] {status} | files={report.get('file_count', 0)} "
            f"| disk={report.get('disk_mb', 0):.2f} MB "
            f"| uncompressed={report.get('uncompressed_mb', 0):.2f} MB "
            f"| {report['error_count']} ERROR / {report['warn_count']} WARN"
        )
        if report.get("cover") and "width" in report["cover"]:
            c = report["cover"]
            print(f"  cover: {c['width']}x{c['height']} ({c['format']}, {c['bytes'] / 1024:.1f} KB)")
        if report.get("icon") and "width" in report["icon"]:
            ic = report["icon"]
            print(f"  icon : {ic['width']}x{ic['height']} ({ic['format']}, {ic['bytes'] / 1024:.1f} KB)")
        for err in report["errors"]:
            print(f"  ERROR: {err}")
        for warn in report["warnings"]:
            print(f"  WARN : {warn}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
