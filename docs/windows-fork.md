# The Windows fork

[dzkkt/Ounce2NX](https://github.com/dzkkt/Ounce2NX) is a fork of
[traumzip/Ounce2NX](https://github.com/traumzip/Ounce2NX). It follows
upstream releases with `-win` tags.

- Current base: upstream **v0.1.7**
- Current fork release: **v0.1.7-win**

## What changed in v0.1.7-win

Upstream v0.1.7 now ships its own native **Windows 10/11** desktop app and a
macOS Apple-silicon app, and it includes the shader-build optimizations this
fork previously carried. This fork now uses upstream's tree and release
pipeline, and keeps only a small fork layer:

- `README.md`: the Windows fork notice.
- `docs/windows-fork.md`: this file.
- `.gitignore`: ignores local `.tmp/`, `.tools/` and `dist/` folders.
- `.github/workflows/release.yml`: accepts the fork's `v<version>-win` tag
  and uses its `CHANGELOG.md` section for release notes.
- `CHANGELOG.md`: the fork's `## <version>-win` section and history.

The fork's earlier native-Windows port (MSVC `Ounce2NX.exe`, `portable.txt`,
`data/` beside the app, `scripts/build-windows.py`, `scripts/test-win-bundle.py`,
custom MTP helper and Windows compatibility patches) is retired. Upstream's
MinGW-built app replaces it.

### Upstream work that supersedes fork changes

- **v0.1.5-r1-win** (parallel GLSL read/hash; mimalloc-powered Windows
  `o2n-uam.exe`): upstream v0.1.7 reads and hashes each GLSL source once in
  parallel, and builds `o2n-uam` with mimalloc 2.5.5 on every platform through
  `tools/shaders/uam/o2n_alloc.c` and `scripts/build-shader-tools.sh`.
- **v0.1.5-r2-win** (chunked translation overlapping file work): upstream
  v0.1.7 translates 300-shader chunks in worker tasks with file work
  overlapped, deduplicates identical translator inputs, compresses caches and
  schedules work under a memory budget.
- **Native Windows app**: upstream v0.1.7 builds a Windows app in CI and tests
  it on Windows (`scripts/build-windows.sh`, `scripts/test-windows.sh`,
  `.github/workflows/release.yml`). It also adds macOS support.

The fork's old optimizations remain in git history (tags `v0.1.5-r1-win`,
`v0.1.5-r2-win`) but are no longer applied as separate patches.

## Release names

| Tag | Meaning |
|---|---|
| `v0.1.7-win` | Fork release synced with upstream `v0.1.7` |
| `v0.1.6.3-win` | Last release with the fork's own Windows port |
| `v0.1.6.2-win`, `v0.1.6.1` | Earlier upstream syncs / fixes |
| `v0.1.5-r2-win`, `v0.1.5-r1-win` | Windows performance revisions of `v0.1.5` |

- Upstream tags are never moved. Fork releases add `-win` to the upstream
  version (for example `v0.1.7-win`).
- A release's notes come from the matching `## <tag-without-v>` section of
  [CHANGELOG.md](../CHANGELOG.md); for `v0.1.7-win` that is
  `## 0.1.7-win`.
- Release assets are built by the upstream-compatible release workflow:
  `Ounce2NX-windows-x86_64.zip`, `Ounce2NX-x86_64.AppImage`,
  `Ounce2NX-macos-arm64-beta.zip`, `Ounce2NX.nro` (the console settings app),
  toolkits for Linux/Windows/macOS, source archives and `SHA256SUMS`.
- A pushed `v*-win` tag starts the workflow. It creates a **draft** release;
  the draft is published after the assets and `SHA256SUMS` are checked.

## Updating from an earlier fork build

Upstream v0.1.7 uses a new layout and its own app data folders. It is **not**
an in-place update over the old `Ounce2NX-windows-x86_64` folder.

1. Download `Ounce2NX-windows-x86_64.zip` from the latest `-win` release.
2. Unpack it into a new folder. The zip contains one folder named `Ounce2NX`;
   start `Ounce2NX\Ounce2NX.exe` from inside it. On first start the app
   installs its payload under `%LOCALAPPDATA%\Ounce2NX`; settings are in
   `%APPDATA%\Ounce2NX\desktop.ini`.
3. In the app, choose your keys and dump folders, and copy the new settings
   app (`Ounce2NX.nro`) to the console.
4. Build the titles and shader packs again for v0.1.7 (the changelog says to
   build games and shader packs again; the compiler, translator and pack
   layout changed). The app also guides the movie/picture and install steps.
5. After the new setup works, the old `Ounce2NX-windows-x86_64` folder can be
   deleted. Keys, dumps and your Switch saves are outside it and stay as they
   are; old titles, packs, `data/` work folders and `local.ini` paths are not
   reused by the new app.

The old layout was: `Ounce2NX-windows-x86_64\Ounce2NX.exe` with
`data\desktop.ini`, `data\output`, `data\work` and `checkout\games\<game>\
local.ini`. Do not extract the v0.1.7 zip inside that folder: it would create
an `Ounce2NX` subfolder and leave the old app in place.

## Updating from upstream

The fork does not sync automatically. Fetch upstream tags, merge with
upstream preferred where it already covers a fork change, and keep fork-only
docs/workflow conventions on top:

```bash
git fetch upstream --tags --prune
git branch backup/pre-<new-tag> main
git diff --name-only <old-tag> <new-tag>
git diff --name-only <old-tag> main
git merge --no-ff --no-commit <new-tag>
```

Merge policy:

- **Upstream includes a fork feature or fix:** use upstream's version and
  retire the duplicate fork code (as with the shader optimizations in
  v0.1.7).
- **Both sides changed the same lines independently:** keep both, and prefer
  upstream behavior for game/runtime code.
- **A clean auto-merge still needs testing:** review the overlapping files and
  run the build/tests before tagging.
- If a merge goes wrong, `git merge --abort` or reset to the backup branch.
  Do not use GitHub's **Discard commits** action on the fork.

For the release checklist, follow the upstream workflow: update
`include/o2n/version.h` and `src/gui/o2n-gui.rc.in` (via the version header),
add `## <upstream-version>-win` at the top of `CHANGELOG.md`, commit, tag
`v<upstream-version>-win`, push `main` and the tag, wait for the workflow
(all platforms and Windows tests), check `SHA256SUMS`, and publish the draft
release.

Useful checks before pushing:

- `python -m compileall -q scripts tools`
- `bash scripts/check-public-tree.sh` (MSYS2/Git Bash)
- `bash scripts/release-notes.sh <version>-win`
- if the Windows app/packaging changed, download the workflow's
  `Ounce2NX-windows-x86_64.zip` and run `scripts/test-windows.sh <zip>` on
  Windows.

## Fork file map

Run `git diff --name-status <upstream-tag> main` for the exact list; normally
it contains only:

- `README.md` (this fork notice and documentation link)
- `docs/windows-fork.md`
- `.gitignore` (local `.tmp/`, `.tools/` and `dist/` folders)
- `CHANGELOG.md` (fork `-win` notes and history)
- `.github/workflows/release.yml` (`-win` tag and release-notes support)

Everything else comes from the synchronized upstream tag.
