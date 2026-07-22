#!/usr/bin/env python3
import os
import argparse
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(
        description="Batch rename files in a directory with tools like lowercasing and string replacements."
    )
    parser.add_argument(
        "directory",
        type=str,
        help="Path to the target directory containing files to rename",
    )
    parser.add_argument(
        "-l",
        "--lowercase",
        action="store_true",
        help="Convert filenames to lowercase",
    )
    parser.add_argument(
        "-r",
        "--replace",
        nargs=2,
        action="append",
        metavar=("OLD", "NEW"),
        help="Replace string/character OLD with NEW. Can be specified multiple times.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes to the disk. Without this flag, a dry run (preview) is executed.",
    )
    return parser.parse_args()


def get_renamed_filename(filename: str, lowercase: bool, replacements: list) -> str:
    """Transform filename based on options while preserving extension separation logic if needed,
    or applying transformations to the full filename."""
    name, ext = os.path.splitext(filename)
    
    # Apply replacements
    if replacements:
        for old_str, new_str in replacements:
            name = name.replace(old_str, new_str)
            ext = ext.replace(old_str, new_str)

    # Apply lowercasing
    if lowercase:
        name = name.lower()
        ext = ext.lower()

    return name + ext


def main():
    args = parse_args()
    dir_path = Path(args.directory).resolve()

    if not dir_path.exists() or not dir_path.is_dir():
        print(f"Error: Directory '{dir_path}' does not exist or is not a directory.")
        return

    files = [f for f in dir_path.iterdir() if f.is_file()]
    if not files:
        print(f"No files found in '{dir_path}'.")
        return

    print(f"Found {len(files)} file(s) in '{dir_path}'")
    if not args.lowercase and not args.replace:
        print("Warning: No transformation tools requested (--lowercase or --replace).")
        print("Listing files without changes:\n")

    changes = []
    for file_path in sorted(files, key=lambda p: p.name):
        original_name = file_path.name
        new_name = get_renamed_filename(original_name, args.lowercase, args.replace or [])
        if original_name != new_name:
            changes.append((file_path, original_name, new_name))

    if not changes:
        print("No files require renaming based on the specified criteria.")
        return

    is_dry_run = not args.apply
    mode_str = "[DRY RUN / PREVIEW MODE]" if is_dry_run else "[APPLYING CHANGES]"
    print(f"\n{mode_str}")
    print("=" * 60)

    for file_path, orig, new in changes:
        print(f"  {orig}")
        print(f"  -> {new}\n")

    print("=" * 60)
    print(f"Total files to rename: {len(changes)}")

    if is_dry_run:
        print("\nNote: No changes were written to disk. Pass '--apply' to perform the actual renames.")
    else:
        renamed_count = 0
        for file_path, orig, new in changes:
            target_path = file_path.parent / new
            if target_path.exists() and target_path != file_path:
                print(f"Error: Cannot rename '{orig}' to '{new}' because destination already exists. Skipping.")
                continue
            file_path.rename(target_path)
            renamed_count += 1
        print(f"Successfully renamed {renamed_count} file(s).")


if __name__ == "__main__":
    main()
