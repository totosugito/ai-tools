# file_renamer.py Specification

## Overview
`file_renamer.py` is a command-line utility for batch renaming files in a specified target directory. It provides safe file renaming tools including lowercasing and chaining multiple string/character replacements, with a default dry-run preview mode.

## Dependencies
- Standard Library: `os`, `sys`, `argparse`, `pathlib.Path`

## Command-Line Arguments
- `directory` (str): Path to the target directory containing files to rename.
- `-l`, `--lowercase` (bool): Convert filenames (both name and extension) to lowercase.
- `-r`, `--replace` (OLD NEW, tuple of 2 strings): Replace occurrences of string/character `OLD` with `NEW`. This option can be specified multiple times.
- `--apply` (bool): Commit renaming changes directly to the file system. Without this flag, the script performs a preview (dry run) without modifying any files.

## Core Logic & Workflow
1. **Argument Parsing & Path Validation**: Resolves the target directory path using `pathlib.Path.resolve()` and verifies its existence.
2. **File Listing**: Scans and filters for files directly under the specified target directory.
3. **Transformation Pipeline**:
   - For each file, separates filename into base name and extension using `os.path.splitext()`.
   - Sequential string replacement: Applies each provided `-r OLD NEW` pair in the order specified across both base name and extension.
   - Case transformation: Converts base name and extension to lowercase if `-l` / `--lowercase` flag is set.
   - Recombines base name and extension.
4. **Dry Run vs. Apply Execution**:
   - Collects all files where `original_name != new_name`.
   - **Dry Run Mode** (default, when `--apply` is omitted): Displays a formatted side-by-side list of `original_name -> new_name` transformations and exits cleanly without altering files.
   - **Apply Mode** (`--apply` passed): Iterates through changes and renames each file via `Path.rename()`. Checks for destination collisions to prevent overwriting existing files.

## Usage Examples

```bash
# Preview lowercasing and replacing spaces with underscores
uv run src/file_renamer.py /path/to/dir -l -r " " "_"

# Apply multiple replacements: remove "(soal)", convert " pembahasan" to "_pembahasan", and lowercase
uv run src/file_renamer.py /path/to/dir -l -r " (soal)" "" -r " pembahasan" "_pembahasan" -r " " "_" --apply

# sample command
uv run src/file_renamer.py DIR_LOCATION -l -r " " "_" -r "(" "" -r ")" "" -r "__" "_" --apply
```
