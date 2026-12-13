#!/usr/bin/env python3
"""tidy-folder: organize a cluttered folder safely.

Sorts files into category subfolders (or by date). Dry-run by default:
nothing moves until you pass --apply. Every applied run writes an undo
manifest so --undo can put everything back.
"""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime

UNDO_FILE = ".tidy-undo.json"

CATEGORIES = {
    "images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tif", ".tiff"},
    "documents": {".pdf", ".doc", ".docx", ".odt", ".txt", ".md", ".rtf", ".xls", ".xlsx",
                  ".csv", ".ppt", ".pptx", ".epub"},
    "audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"},
    "video": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"},
    "archives": {".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar"},
    "code": {".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".sh", ".c", ".cpp",
             ".h", ".java", ".go", ".rs"},
}
EXT_TO_CATEGORY = {ext: cat for cat, exts in CATEGORIES.items() for ext in exts}

RESERVED_DIRS = {os.path.abspath(os.sep), os.path.abspath(os.path.expanduser("~"))}


class PlanError(Exception):
    pass


def category_for(filename):
    ext = os.path.splitext(filename)[1].lower()
    return EXT_TO_CATEGORY.get(ext, "other")


def date_folder(path):
    stamp = os.path.getmtime(path)
    return datetime.fromtimestamp(stamp).strftime("%Y-%m")


def plan_moves(root, mode="category", recursive=False):
    """Return a list of (src_relpath, dest_relpath) for files in root."""
    if os.path.abspath(root) in RESERVED_DIRS:
        raise PlanError("refusing to tidy a home directory or filesystem root")
    moves = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir == ".":
            pass
        elif not recursive:
            dirnames[:] = []
            break
        elif os.path.basename(dirpath).startswith("."):
            dirnames[:] = []
            continue
        for name in filenames:
            if name == UNDO_FILE or name.startswith("."):
                continue
            src = os.path.join(rel_dir, name) if rel_dir != "." else name
            full = os.path.join(dirpath, name)
            target_dir = date_folder(full) if mode == "date" else category_for(name)
            if rel_dir != "." and os.path.basename(rel_dir) == target_dir and not recursive:
                continue
            if rel_dir.split(os.sep)[0] == target_dir:
                continue  # already inside the right bucket
            dest = os.path.join(target_dir, name)
            moves.append((src, dest))
    return moves


def _dedupe(dest_abs, taken):
    """Return a destination path that collides with nothing on disk or planned."""
    if dest_abs not in taken and not os.path.exists(dest_abs):
        taken.add(dest_abs)
        return dest_abs
    base, ext = os.path.splitext(dest_abs)
    n = 2
    while True:
        cand = "%s-%d%s" % (base, n, ext)
        if cand not in taken and not os.path.exists(cand):
            taken.add(cand)
            return cand
        n += 1


def apply_moves(root, moves):
    """Execute moves, returning the undo manifest entries."""
    taken = set()
    manifest = []
    for src_rel, dest_rel in moves:
        src_abs = os.path.join(root, src_rel)
        dest_abs = _dedupe(os.path.join(root, dest_rel), taken)
        os.makedirs(os.path.dirname(dest_abs), exist_ok=True)
        shutil.move(src_abs, dest_abs)
        manifest.append({
            "src": os.path.relpath(src_abs, root),
            "dest": os.path.relpath(dest_abs, root),
        })
    with open(os.path.join(root, UNDO_FILE), "w", encoding="utf-8") as fh:
        json.dump({"root": os.path.abspath(root), "moves": manifest}, fh,
                  ensure_ascii=False, indent=2)
    return manifest


def undo(root):
    path = os.path.join(root, UNDO_FILE)
    if not os.path.exists(path):
        raise PlanError("no undo manifest found (%s)" % UNDO_FILE)
    with open(path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    restored = 0
    for entry in reversed(manifest["moves"]):
        dest_abs = os.path.join(root, entry["dest"])
        src_abs = os.path.join(root, entry["src"])
        if not os.path.exists(dest_abs):
            print("skip (missing): %s" % entry["dest"])
            continue
        if os.path.exists(src_abs):
            print("skip (occupied): %s" % entry["src"])
            continue
        os.makedirs(os.path.dirname(src_abs) or root, exist_ok=True)
        shutil.move(dest_abs, src_abs)
        restored += 1
    os.unlink(path)
    return restored


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Organize a folder into category or date subfolders. "
                    "Dry-run unless --apply is given.")
    parser.add_argument("folder")
    parser.add_argument("--mode", choices=["category", "date"], default="category")
    parser.add_argument("--recursive", action="store_true",
                        help="also tidy files already in subfolders")
    parser.add_argument("--apply", action="store_true", help="actually move files")
    parser.add_argument("--undo", action="store_true",
                        help="restore files from the last applied run")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.folder)

    if not os.path.isdir(root):
        print("not a directory: %s" % root, file=sys.stderr)
        return 2

    try:
        if args.undo:
            count = undo(root)
            print("restored %d file(s)" % count)
            return 0
        moves = plan_moves(root, mode=args.mode, recursive=args.recursive)
        if not moves:
            print("nothing to move")
            return 0
        for src, dest in moves:
            print("%s -> %s" % (src, dest))
        if not args.apply:
            print("\ndry run: %d file(s) would move. Re-run with --apply to do it." % len(moves))
            return 0
        manifest = apply_moves(root, moves)
        print("moved %d file(s). Undo with: python3 %s %s --undo"
              % (len(manifest), os.path.basename(__file__), root))
        return 0
    except PlanError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
