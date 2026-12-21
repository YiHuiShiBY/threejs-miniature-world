#!/usr/bin/env python3
"""
Standalone Skill Release Packager & Auditor (zero external dependencies).

Validates the root skill repository against Agent Skills publishing rules:
  1. UTF-8 (no BOM) + LF normalization + YAML frontmatter (`name`, `description`, allowed keys).
  2. Internal Markdown link integrity across SKILL.md and references/*.md.
  3. Privacy & portability check (zero hardcoded local machine paths or junk files).
  4. Emits deterministic Deflate archives into `dist/`:
       - threejs-miniature-world.skill  (Codex / Claude uploadable bundle)
       - threejs-miniature-world.zip    (Standard directory-rooted zip for Releases / manual install)
       - SHA256SUMS.txt                 (Release checksum manifest)
"""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import sys
import zipfile
from typing import Dict, List, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_SKILL_DIR = REPO_ROOT
DEFAULT_DIST_DIR = REPO_ROOT / "dist"

ALLOWED_FRONTMATTER_KEYS = {"name", "description", "license", "allowed-tools", "metadata"}
TEXT_EXTENSIONS = {".md", ".yaml", ".yml", ".py", ".mjs", ".js", ".json", ".txt", ""}
EXCLUDED_FILENAMES = {".ds_store", "thumbs.db", ".gitignore", "readme.md"}
EXCLUDED_REL_PATHS = {"scripts/package_skill.py"}
EXCLUDED_DIRS = {"__pycache__", ".git", "node_modules", "dist"}

PRIVACY_PATTERNS = [
    re.compile(r"[A-Za-z]:" + r"\\[A-Za-z0-9_.\-\\]+"),  # Windows drive path
    re.compile(r"(?i)/(?:users|home)/[a-z0-9_.\-]+/"),   # User home directory path
]

MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def parse_simple_frontmatter(text: str) -> Tuple[Dict[str, object], str]:
    """Minimal zero-dependency YAML frontmatter parser for SKILL.md validation."""
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must begin with YAML frontmatter ('---\\n').")
    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        raise ValueError("SKILL.md YAML frontmatter closing '---' not found.")

    raw_fm = text[4:end_idx]
    body = text[end_idx + 5 :]
    lines = raw_fm.splitlines()

    data: Dict[str, object] = {}
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip() or line.lstrip().startswith("#"):
            idx += 1
            continue
        if line.startswith(" ") or line.startswith("\t"):
            raise ValueError(f"Unexpected indentation at frontmatter line: {line}")
        if ":" not in line:
            raise ValueError(f"Invalid frontmatter line: {line}")

        key, rest = line.split(":", 1)
        key = key.strip()
        val = rest.strip()
        idx += 1

        if val in (">-", ">", "|-", "|"):
            block_parts: List[str] = []
            while idx < len(lines) and (lines[idx].startswith("  ") or not lines[idx].strip()):
                block_parts.append(lines[idx].strip())
                idx += 1
            joiner = " " if val.startswith(">") else "\n"
            data[key] = joiner.join(p for p in block_parts if p).strip()
        elif val == "":
            nested: Dict[str, str] = {}
            while idx < len(lines) and (lines[idx].startswith("  ") or not lines[idx].strip()):
                sub = lines[idx].strip()
                if sub and not sub.startswith("#"):
                    if ":" not in sub:
                        raise ValueError(f"Invalid nested frontmatter line: {lines[idx]}")
                    sk, sv = sub.split(":", 1)
                    nested[sk.strip()] = sv.strip().strip('"').strip("'")
                idx += 1
            data[key] = nested
        else:
            data[key] = val.strip('"').strip("'")

    return data, body


def collect_and_audit_files(skill_dir: pathlib.Path) -> Tuple[str, List[Tuple[str, bytes, bool]]]:
    """Return (skill_name, list of (rel_posix_path, normalized_bytes, is_executable))."""
    if not skill_dir.is_dir():
        raise FileNotFoundError(f"Skill directory not found: {skill_dir}")

    skill_md_path = skill_dir / "SKILL.md"
    if not skill_md_path.is_file():
        raise FileNotFoundError(f"Missing SKILL.md in {skill_dir}")

    entries: List[Tuple[str, bytes, bool]] = []
    errors: List[str] = []

    for path in sorted(skill_dir.rglob("*")):
        rel_parts = path.relative_to(skill_dir).parts
        if any(p.lower() in EXCLUDED_DIRS for p in rel_parts):
            continue
        if path.is_dir():
            continue
        rel_posix = path.relative_to(skill_dir).as_posix()
        raw = path.read_bytes()

        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"[utf8-bom] Remove UTF-8 BOM from {rel_posix}")
            raw = raw[3:]

        ext = path.suffix.lower()
        if ext in TEXT_EXTENSIONS:
            text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            normalized_bytes = text.encode("utf-8")
            if normalized_bytes != path.read_bytes():
                path.write_bytes(normalized_bytes)
            raw = normalized_bytes

            for pat in PRIVACY_PATTERNS:
                m = pat.search(text)
                if m:
                    errors.append(f"[privacy] Local path/identifier '{m.group(0)}' leaked in {rel_posix}")

            if ext == ".md":
                for link_match in MD_LINK_RE.finditer(text):
                    target = link_match.group(1).strip()
                    if target.startswith(("http://", "https://", "mailto:", "#")):
                        continue
                    clean_target = target.split("#", 1)[0].split("?", 1)[0]
                    if not clean_target:
                        continue
                    resolved = (path.parent / clean_target).resolve()
                    try:
                        resolved.relative_to(skill_dir.resolve())
                    except ValueError:
                        errors.append(f"[link] '{target}' in {rel_posix} escapes skill package boundary.")
                        continue
                    if not resolved.exists():
                        errors.append(f"[link] Broken relative link '{target}' in {rel_posix}.")

        if (
            path.name.lower() in EXCLUDED_FILENAMES
            or rel_posix in EXCLUDED_REL_PATHS
            or ext in {".pyc", ".pyo"}
        ):
            continue

        is_exec = rel_posix.startswith("scripts/") and ext in {".py", ".mjs", ".sh"}
        entries.append((rel_posix, raw, is_exec))

    skill_text = skill_md_path.read_text(encoding="utf-8")
    try:
        fm, body = parse_simple_frontmatter(skill_text)
    except ValueError as exc:
        errors.append(f"[frontmatter] {exc}")
        fm, body = {}, ""

    skill_name = str(fm.get("name", "")).strip() if fm else ""
    if fm:
        unexpected = set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS
        if unexpected:
            errors.append(f"[frontmatter] Unexpected keys: {', '.join(sorted(unexpected))}")
        desc = str(fm.get("description", "")).strip()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", skill_name) or len(skill_name) > 64:
            errors.append(f"[frontmatter] Invalid skill name '{skill_name}'.")
        if not desc:
            errors.append("[frontmatter] Missing non-empty 'description'.")
        if "<" in desc or ">" in desc:
            errors.append("[frontmatter] 'description' must not contain '<' or '>'.")
        if len(desc) > 1024:
            errors.append(f"[frontmatter] 'description' length ({len(desc)}) exceeds 1024 chars.")
        if "[TODO:" in desc or "[TODO:" in body:
            errors.append("[todo] Unfinished [TODO:...] placeholder found in SKILL.md.")

    if errors:
        msg = "\n".join(f"  - {e}" for e in errors)
        raise RuntimeError(f"Skill audit failed with {len(errors)} error(s):\n{msg}")

    return skill_name, entries


def write_deterministic_zip(
    out_path: pathlib.Path,
    entries: List[Tuple[str, bytes, bool]],
    prefix: str,
) -> Tuple[int, str]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fixed_dt = (2026, 1, 1, 0, 0, 0)

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel_posix, payload, is_exec in entries:
            arcname = f"{prefix}/{rel_posix}" if prefix else rel_posix
            info = zipfile.ZipInfo(filename=arcname, date_time=fixed_dt)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            mode = 0o100755 if is_exec else 0o100644
            info.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(info, payload)

    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    return out_path.stat().st_size, digest


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and package standalone Agent Skill for release.")
    parser.add_argument("--skill-dir", default=str(DEFAULT_SKILL_DIR), help="Path to skill repo folder")
    parser.add_argument("--out-dir", default=str(DEFAULT_DIST_DIR), help="Output dist directory")
    parser.add_argument("--with-flat", action="store_true", help="Also emit <name>-flat.zip")
    args = parser.parse_args()

    skill_dir = pathlib.Path(args.skill_dir).resolve()
    out_dir = pathlib.Path(args.out_dir).resolve()

    skill_name, entries = collect_and_audit_files(skill_dir)

    artifacts: List[Tuple[str, int, str]] = []
    skill_bundle = out_dir / f"{skill_name}.skill"
    sz, sha = write_deterministic_zip(skill_bundle, entries, prefix=skill_name)
    artifacts.append((skill_bundle.name, sz, sha))

    zip_bundle = out_dir / f"{skill_name}.zip"
    sz, sha = write_deterministic_zip(zip_bundle, entries, prefix=skill_name)
    artifacts.append((zip_bundle.name, sz, sha))

    if args.with_flat:
        flat_bundle = out_dir / f"{skill_name}-flat.zip"
        sz, sha = write_deterministic_zip(flat_bundle, entries, prefix="")
        artifacts.append((flat_bundle.name, sz, sha))

    sums_lines = [f"{sha}  {name}" for name, _, sha in artifacts]
    (out_dir / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    print(f"[package_skill] PASS | audited {len(entries)} packaged files for '{skill_name}'")
    for name, size_b, sha in artifacts:
        print(f"  -> {out_dir / name} ({size_b / 1024:.1f} KB | sha256={sha[:16]}...)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[package_skill] FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
