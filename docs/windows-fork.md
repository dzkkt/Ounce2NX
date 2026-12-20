# The Windows fork

[dzkkt/Ounce2NX](https://github.com/dzkkt/Ounce2NX) is a fork of
[traumzip/Ounce2NX](https://github.com/traumzip/Ounce2NX). It keeps the
upstream runtime, games and tools, and adds a native Windows desktop build
plus fork-only shader-build performance work.

- Current base: upstream **v0.1.6.3** (which includes upstream **v0.1.6.1**
  and **v0.1.6.2**)
- Current Windows release: **v0.1.6.3-win**

Game and runtime behavior comes from upstream. Desktop app, Windows
packaging and shader-build tuning are where this fork differs. Fixes for
game behavior should go to upstream first; Windows build and packaging
issues belong here.

## What differs from upstream

### Native Windows build

Upstream builds a Linux AppImage (or runs it in WSL2). This fork adds a
portable Windows x86-64 build made by `scripts/build-windows.py`:

- `Ounce2NX.exe`: the borealis desktop app built with MSVC and SDL2
  (`src/gui/CMakeLists.txt`, `src/gui/ounce2nx.rc`,
  `src/gui/win_compat/`), with Windows path handling, UTF-8 environment
  values, and portable-mode data folders in `src/gui/engine.cpp`.
- A self-contained `python/` folder and bundled Windows tools: `o2n-uam.exe`,
  `hacbrewpack.exe`, `npdmtool.exe`, `nacptool.exe`, `o2n-mtp.exe`, and the
  self-contained `o2n_xlate.exe` with its .NET runtime.
- Portable mode: while `portable.txt` sits next to `Ounce2NX.exe`, settings,
  outputs, shader work files and temporary files live under `data/` beside
  the executable (`data/desktop.ini`, `data/work`, `data/output`,
  `data/tmp`), not under `%APPDATA%`/`%LOCALAPPDATA%`.
- `scripts/test-win-bundle.py` smoke-tests the portable bundle (tools,
  Python, xlate, uam, MTP helper, GUI launch, portable isolation and folder
  relocation). Windows CI builds and uploads the zip and toolkit.

### Windows USB copying (MTP)

Upstream's Linux build reaches the SD card over USB with `gio`. This fork
adds `src/mtp/` (`o2n-mtp.exe`, using Windows Portable Devices) and
`WinMtpCard` in `scripts/o2n_card.py`, so **USB cable** copies, including
**Remove…** and uninstalling a game, work on Windows too.

### Windows fixes in shared scripts

- `tools/engine/o2n_engine.py`: Windows helper processes start without
  console windows, UTF-8 is forced for tools that read or write files,
  `os.sync` is guarded, `.exe` tool names are found, MTP is reported in the
  doctor checks, merged update dumps are scanned properly, and card
  transfer temp files stay under `data/work` in portable mode.
- `tools/shaders/o2n_shbuild.py`: Windows `o2n-uam.exe` path, Windows crash
  return codes, available-memory reading, and UTF-8 file/subprocess handling.
- `scripts/pack-game.py`, `scripts/o2n_card.py`,
  `tools/host/o2n_movies.py`, `tools/host/o2n_shpack.py`, and
  `app/Makefile`: `.exe` tool lookup and UTF-8/no-console subprocess fixes.

These adaptations change only the platform layer; the upstream feature
logic and the Switch-side output stay the same.

### Shader-build optimizations (fork-only)

These are carried in every Windows build unless upstream adds the same
change (see "Updating from upstream" below):

- **One read and hash of each GLSL source, in parallel.** The build's
  compile/cache stages share the source hash instead of unpacking and
  hashing the same shader source up to three times. This came with release
  `v0.1.5-r1-win` and is in `tools/shaders/o2n_shbuild.py`.
- **mimalloc for the Windows shader compiler.** `o2n-uam.exe` links mimalloc
  2.5.5 statically through `tools/shaders/uam/o2n_mi_wrap.c` (MIT; see
  [docs/licences.md](licences.md)). It needs no extra DLL, and pointers
  allocated by the CRT are returned to the CRT allocator. Also from
  `v0.1.5-r1-win`; `scripts/build-windows.py --uam-mimalloc` and
  `scripts/bench-uam.py` support the comparison.
- **Chunked shader translation pipeline.** Each chunk of 300 shaders has
  its own worker task for writing inputs, running the translator,
  compressing its GLSL and deleting its inputs, so file work overlaps with
  other chunks' translators. A stopped pass still resumes from its last
  finished chunk. This came with `v0.1.5-r2-win` and is in
  `tools/shaders/o2n_shbuild.py`.

The shader optimizations were validated against identical compiled `.dksh`
output, return codes and translated output; a 305-shader real
translation/compile test finished with 305 ok and 0 failed. The Switch
runtime, shader compiler source (`tools/shaders/uam/o2n-uam.patch`) and
pack format are not changed by these optimizations.

### Release and build tooling

- `.github/workflows/release.yml` has a Windows job (`windows`) that builds
  the portable zip and toolkit beside the upstream Linux/AppImage jobs.
- `scripts/build-toolkit.py`, `scripts/collect-licenses.py`,
  `scripts/release-notes.sh`, `scripts/make-win-icon.py` and
  `third_party/licenses/` know about the Windows bundle, its bundled
  runtimes and mimalloc's licence.
- Design notes for the native Windows port:
  [specs/2026-12-07-windows-native-design.md](superpowers/specs/2026-12-07-windows-native-design.md)
  and
  [plans/2026-12-07-windows-native.md](superpowers/plans/2026-12-07-windows-native.md).

`git diff --name-status <upstream-tag> main` is the authoritative list of
files that differ from upstream for a given release.

## Release names

| Tag | Meaning |
|---|---|
| `v0.1.6.3-win` | Native Windows build synced with upstream `v0.1.6.3` |
| `v0.1.6.2-win` | Native Windows build synced with upstream `v0.1.6.2` (also includes `v0.1.6.1`) |
| `v0.1.6-win` | Native Windows build synced with upstream `v0.1.6` |
| `v0.1.5-r2-win` | Performance revision 2 of the Windows `v0.1.5` build |
| `v0.1.5-r1-win` | Performance revision 1 of the Windows `v0.1.5` build |
| `v0.1.5-win` | Native Windows build synced with upstream `v0.1.5` |

- Upstream tags are never renamed or moved; they are fetched from
  `upstream` to merge and compare against. Fork releases add `-win`.
- Performance revisions on top of a Windows sync add `-r1-win`, `-r2-win`,
  and so on; we do not use tags such as `v0.1.5.1-win`.
- Each fork release has a matching `## <version-without-v>` section at the
  top of [CHANGELOG.md](../CHANGELOG.md), for example `## 0.1.6.2-win`.
  `scripts/release-notes.sh` turns that section into the release notes.
- A pushed `v*-win` tag starts the release workflow. Its release job creates
  a **draft** release; it is published after checking that the uploaded
  assets match `SHA256SUMS` and the release notes are right.

## Replacing an older Windows install

The Windows zip is built to be extracted over the previous folder:

1. Download `Ounce2NX-windows-x86_64.zip` from the latest release.
2. Close `Ounce2NX.exe`.
3. Extract it one folder **above** the installation (for example
   `D:\Games\Ounce2NX\`), merging into the existing
   `Ounce2NX-windows-x86_64` folder. Do not extract inside the old folder,
   which would create `Ounce2NX-windows-x86_64\Ounce2NX-windows-x86_64`.
4. Start the new `Ounce2NX.exe`.

The zip contains no `data/`, `local.ini`, `copied.json` or game dumps, so
portable `data/` (titles, packs, work files, icons and `desktop.ini`), each
game's `local.ini` and `copied.json`, custom shaders and your keys/dumps are
preserved. Remove the old extracted folder only when you want to start
completely clean.

After an update, follow the release notes and the app's own step state:

- When upstream changes the Switch runtime (or NACP fields), rebuild each
  **Title (NSP)** in the app and install the new NSP on the console.
- When upstream changes the shader compiler, translator, or a game's
  shader/profile data, rebuild the affected **Shader pack**.
- Movie packs only need rebuilding when their encoder or movie settings
  change.

## Updating from upstream

The fork does not automatically sync with upstream; updates are merged
deliberately from the fork's checkout:

```bash
git fetch upstream --tags --prune
git branch backup/pre-<new-tag> main
git diff --name-only <old-tag> <new-tag>     # what upstream changed
git diff --name-only <old-tag> main          # what we changed on that base
git merge --no-ff --no-commit <new-tag>
```

Merge policy for overlapping changes:

- **Upstream now implements the same fix or optimization:** take upstream's
  version, retire the duplicated fork code (or keep only a real remaining
  advantage), rerun the checks and say so in the changelog.
- **Both sides changed the same lines for different reasons:** keep both.
  For example, upstream's v0.1.6 DLC extraction arguments and the fork's
  `-X utf8` were combined in `tools/engine/o2n_engine.py`, and both
  changelog sections were kept in `CHANGELOG.md`.
- **Upstream changes behavior in a way that needs a Windows adaptation:**
  keep upstream behavior and add a small `fix(windows): ...` change on top;
  do not revert upstream code to preserve a local workaround.
- **A clean automatic merge is not proof it is correct:** review
  `git diff <new-tag> -- <files changed by both sides>` and run the build
  and tests. If a merge goes wrong, `git merge --abort` or reset to the
  backup branch; no upstream commit is ever rewritten.

Checklist for a new upstream release:

1. Resolve conflicts (usually `CHANGELOG.md`; sometimes shared scripts).
2. Update the version resource in `src/gui/ounce2nx.rc` (`O2N_UI_VERSION`,
   `FILEVERSION`, `PRODUCTVERSION`) to the upstream version.
3. Add `## <version>-win` to the top of `CHANGELOG.md`, keeping the
   upstream release sections below it. If both v0.1.6.1 and v0.1.6.2 are
   folded into one sync, say so.
4. Verify:
   - `python -m unittest discover -s tests`
   - `python -m compileall -q scripts tools`
   - `python scripts/build-windows.py --all`
   - `python scripts/test-win-bundle.py dist\Ounce2NX-windows-x86_64.zip`
   - `bash scripts/check-public-tree.sh` (in MSYS2/Git Bash on Windows)
   - when scripts, profiles or shaders changed: build a shader test pack,
     pack a real NSP and check `state`/`doctor` for the configured games
5. Commit the merge, tag it `v<version>-win` (annotated, dzkkt), and push
   `main` plus the tag. In the GitHub Actions **release** run, check the
   draft release's notes and `SHA256SUMS`/asset digests, then publish it.

Do not use GitHub's **Discard commits** button to sync the fork: this branch
intentionally has its own commits. Fetch/merge as above, or use the web
sync only when it offers a merge that keeps the fork commits.

## Quick file map

- Windows app/build: `scripts/build-windows.py`, `scripts/test-win-bundle.py`,
  `src/gui/CMakeLists.txt`, `src/gui/ounce2nx.rc`, `src/gui/win_compat/`,
  `src/mtp/`, tests in `tests/test_win*.py`
- Windows shader tooling: `tools/shaders/uam/o2n_mi_wrap.c`,
  `tools/shaders/o2n_shbuild.py`, `scripts/bench-uam.py`
- Windows fixes in shared tools: `tools/engine/o2n_engine.py`,
  `scripts/o2n_card.py`, `scripts/pack-game.py`, `tools/host/o2n_movies.py`,
  `tools/host/o2n_shpack.py`, `app/Makefile`
- Release/build metadata: `.github/workflows/release.yml`,
  `scripts/build-toolkit.py`, `scripts/collect-licenses.py`,
  `scripts/release-notes.sh`, `third_party/licenses/mimalloc.txt`
