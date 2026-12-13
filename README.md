# tidy-folder

Organize a cluttered folder (Downloads, Desktop, a shared drive) into
category subfolders. Built to be safe to run on real directories:

- **Dry-run by default.** It prints the full move plan and changes
  nothing until you pass `--apply`.
- **Undo.** Every applied run writes a `.tidy-undo.json` manifest;
  `--undo` puts every file back where it was.
- **No overwrites.** Name collisions get a `-2`, `-3`, ... suffix
  instead of clobbering an existing file.
- **Refuses risky targets.** It will not run on your home directory or
  the filesystem root.
- Skips hidden files and never touches anything outside the folder you
  point it at.

No dependencies beyond Python 3.8+.

## Usage

```sh
# See what would happen (moves nothing)
python3 tidy_folder.py ~/Downloads

# Do it
python3 tidy_folder.py ~/Downloads --apply

# Put everything back
python3 tidy_folder.py ~/Downloads --undo

# Group by modification month (YYYY-MM) instead of category
python3 tidy_folder.py ~/Pictures --mode date --apply

# Also sweep files already inside subfolders
python3 tidy_folder.py ~/Downloads --recursive --apply
```

## Categories

| Folder | Extensions |
| --- | --- |
| images | jpg, png, gif, webp, svg, heic, tif, ... |
| documents | pdf, docx, odt, txt, md, xlsx, csv, pptx, epub, ... |
| audio | mp3, wav, flac, aac, ogg, m4a |
| video | mp4, mkv, mov, avi, webm |
| archives | zip, tar, gz, 7z, rar, ... |
| code | py, js, html, css, json, sh, go, rs, ... |
| other | everything else |

Edit the `CATEGORIES` table at the top of `tidy_folder.py` to adjust
them.

## Development

```sh
python3 -m unittest test_tidy_folder -v
```

## Status

Initial release.

## License

MIT. See LICENSE.
