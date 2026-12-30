# MPKG-to-Mp4
Extract wallpaper.mp4, preview.gif, and project files from Wallpaper Engine .mpkg (PKGM0014) archives. Pure Python standard library, zero dependencies.
# mpkg-to-mp4

**Extract `wallpaper.mp4` and all other files from Wallpaper Engine `.mpkg` archives.**

`mpkg-to-mp4` is a small, dependency-free Python script that unpacks Wallpaper Engine `.mpkg` (PKGM0014) containers. It is **not** a video transcoder — an `.mpkg` is a custom archive format that happens to contain an `mp4` file inside it, along with configuration files and a preview GIF. This tool parses the archive structure and writes every embedded file back to disk, intact.

## Why

Wallpaper Engine can export a subscribed wallpaper as an `.mpkg` file (right-click the wallpaper → **Send to Mobile Device** → **Export .mpkg**, then choose pre-rendered). That `.mpkg` is a container, not a video. To get the actual `wallpaper.mp4` — or the `project.json`, `scene.json`, and `preview.gif` inside — you need to unpack it. `mpkg-to-mp4` does exactly that, in one step.

## Features

- **Zero dependencies** — uses only the Python standard library.
- **Batch processing** — scans the current directory and unpacks every `.mpkg` file it finds.
- **Preserves directory structure** — files are extracted into a folder named after the archive.
- **Path traversal protection** — entry names are sanitized before writing.
- **Cross-platform** — works on Windows, macOS, and Linux.

## Requirements

- Python 3.8 or newer.

No `pip install` is needed.

## Usage

1. Place `mpkg_unpacker.py` in the same directory as your `.mpkg` files.
2. Open a terminal in that directory.
3. Run:

```bash
python mpkg_unpacker.py
```

That's it. Every `xxx.mpkg` in the current directory is unpacked into a folder named `xxx/`, and the script reports how many files were extracted from each archive.

### Example

```text
$ python mpkg_unpacker.py

Found 2 .mpkg files.

[1/2] wallpaper_123456.mpkg
  -> wallpaper_123456/  (4/4 files)

[2/2] wallpaper_789012.mpkg
  -> wallpaper_789012/  (4/4 files)

Done. Succeeded: 2, Failed: 0
```

### What gets extracted

Depending on the archive, you will typically find:

| File | Description |
|---|---|
| `wallpaper.mp4` | The video wallpaper itself |
| `preview.gif` | Preview animation |
| `project.json` | Wallpaper project metadata |
| `scene.json` | Scene configuration (for scene-type wallpapers) |

## Archive format (for reference)

An `.mpkg` file with the `PKGM0014` signature is laid out as follows:

| Field | Length | Description |
|---|---|---|
| Magic length | 4 bytes | Little-endian `uint32` (typically `8`) |
| Magic | variable | ASCII signature, e.g. `PKGM0014` |
| File count | 4 bytes | Little-endian `uint32` |
| File entries × N | variable | `name length (4) + name + offset (4) + size (4)`; **offset is relative to the start of the data section** |
| Data section | variable | File contents stored consecutively |

The critical detail is that `offset` is **not** an absolute file offset. It is measured from the byte immediately after the entry table. The script computes the data-section start point and adds each relative offset to it.

## How it works

The script reads the header, parses the entry table, and then extracts each entry by seeking to `data_section_start + offset` and reading `size` bytes. Entry names are sanitized to prevent directory traversal, and every file is written under the archive's dedicated output folder.

## Limitations

- `.tex` texture files are extracted as-is and are **not** converted to images.
- Only the `PKGM` container family is supported. Other archive formats are rejected with a clear error message.
- The script currently processes `.mpkg` files in the **current directory only**; it does not recurse into subdirectories. You can change this by replacing `os.listdir(".")` with `os.walk(".")` if needed.

## License

This project is released under the MIT License. See [LICENSE](LICENSE) for details.
