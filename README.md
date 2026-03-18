# RISC Nuke 15 Pipeline Tools

Starter pipeline toolkit for Nuke 15 with:
- shot context inference from script path
- versioned render path generation
- one-click pipeline Write node creation
- script publish/version helper

## Layout

- `init.py`: Nuke startup hook, adds `python/` to plugin path.
- `menu.py`: Registers Pipeline menu commands in Nuke.
- `python/pipeline_tools/`: Core Python package.

## Install

1. Place this folder somewhere shared (or in your user tools dir).
2. Add this repo root to `NUKE_PATH`.
3. Set environment variables as needed:
   - `RISC_SHOW_ROOT` (default: `P:/shows`)
   - `RISC_RENDER_ROOT` (default: `P:/renders`)
   - `RISC_PUBLISH_ROOT` (default: `P:/publish`)

Example (Windows):

```bat
set NUKE_PATH=%NUKE_PATH%;C:\path\to\risc-tools
set RISC_SHOW_ROOT=P:\shows
set RISC_RENDER_ROOT=P:\renders
set RISC_PUBLISH_ROOT=P:\publish
```

## Path assumptions

The default parser expects script paths that include:

`.../<show>/<sequence>/<shot>/...`

Example:

`P:/shows/SHOW01/SQ010/SH020/nuke/work/SHOW01_SQ010_SH020_comp_v003.nk`

## Menu tools

- `Pipeline/Create Write/Beauty`
- `Pipeline/Create Write/Matte`
- `Pipeline/Publish Script`
- `Pipeline/Create Node/Filter Switch`

## Utility scripts

- `tools/run_exr_to_png_gui.cmd`: GUI launcher for EXR to PNG conversion through Nuke.
- `tools/run_png_to_webp_prompt.cmd`: Prompt-based launcher for recursive PNG to WebP conversion.

PNG to WebP notes:
- Recursively processes all `.png` files from the source root.
- Writes `.webp` outputs into the destination root with matching subfolder structure.
- Optional quality, lossless, and overwrite flags are prompted by the launcher.

## Filter Switch rules

`Pipeline/Create Node/Filter Switch` creates a Group node with:
- Input `0`: default tree.
- Input `1`: filtered tree.
- Input `2`: optional `mask`.

UI is intentionally simple:
- `mask`: toggles masked blend behavior.
- `Add Filter`: prompt to add one filter line.
- `filters`: list of filter lines (first/any match switches to input `1`).
- Source text is read from upstream `file` path on input `0`.

Filter matching:
- Plain text line: case-insensitive substring match.
- `re:<regex>`: regex match.
- If no filter matches, input `0` is used.
- Changing a Read/DeepRead `file` path auto-refreshes all Filter Switch nodes.
- If you update tool code during an open Nuke session, reload module or restart Nuke once.

Example:

```text
beauty
re:.*crypto.*
```

## Extend

- Edit `python/pipeline_tools/config.py` for studio-specific root paths and naming.
- Add custom commands in `python/pipeline_tools/nuke_menu.py`.
