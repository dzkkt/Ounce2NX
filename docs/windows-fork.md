# The Windows fork (archived)

[dzkkt/Ounce2NX](https://github.com/dzkkt/Ounce2NX) is a fork of
[traumzip/Ounce2NX](https://github.com/traumzip/Ounce2NX). It is archived and
no longer publishes builds. Please follow upstream for new releases, source
and issue reports.

## Why this fork is archived

Upstream v0.1.7 made this fork redundant:

- **Official Windows and macOS apps.** Upstream now builds and ships native
  Windows 10/11 and Apple-silicon macOS apps, with a Windows build and
  end-to-end Windows test in CI. Upstream's MinGW-w64 build
  (`scripts/build-windows.sh`, `scripts/test-windows.sh`) replaces this
  fork's earlier MSVC port (`scripts/build-windows.py`, portable `data/`
  layout, separate MTP helper and Windows compatibility patches).
- **Fork optimizations are in upstream.** The work from
  `v0.1.5-r1-win` and `v0.1.5-r2-win` is now part of upstream's shader build:
  - each GLSL source is read and hashed once in parallel and the hash is
    passed to the cache and compile stages (`tools/shaders/o2n_shbuild.py`);
  - shader translation runs in overlapping 300-shader chunks with file work
    in each worker (`translate()` / `translate_chunk()`), and upstream adds
    same-input deduplication, compressed caches and memory-aware scheduling;
  - `o2n-uam` links mimalloc 2.5.5 through `tools/shaders/uam/o2n_alloc.c`
    and `scripts/build-shader-tools.sh` on every platform, including Windows.
- **No fork-only work remains.** The fork's remaining differences were only
  documentation and a `-win` release-workflow tweak. Separate releases would
  duplicate upstream assets and split downloads, updates and issue reports.

The fork's last planned sync, `v0.1.7-win`, was withdrawn before publication.

## Earlier Windows releases

Older releases in this repository (`v0.1.6.3-win` and earlier) are kept as
history only and are no longer maintained. They used a different layout:
`Ounce2NX-windows-x86_64\Ounce2NX.exe` with `data\` beside it.

Upstream v0.1.7 uses a new layout: the zip contains an `Ounce2NX` folder,
starts its own payload on first launch, and stores app data under
`%LOCALAPPDATA%\Ounce2NX` with settings in `%APPDATA%\Ounce2NX`. Old fork
titles, shader packs, work folders and `local.ini` paths are not reused;
switch to upstream, choose your keys and dump folders again, and rebuild the
titles and shader packs as upstream directs. Keys, dumps and console saves
remain outside the old folder.

## Contributing ideas

If you have a new shader-build optimization, Windows fix or game profile
improvement, send a small focused pull request to
[traumzip/Ounce2NX](https://github.com/traumzip/Ounce2NX). The earlier shader
speedup PR from this fork was closed after upstream included the changes in
v0.1.7.

## History

| Tag | Meaning |
|---|---|
| `v0.1.5-r1-win` | Windows performance revision: parallel GLSL read/hash, mimalloc uam |
| `v0.1.5-r2-win` | Windows performance revision: chunk-overlapped shader translation |
| `v0.1.5-win`, `v0.1.6-win` | Earlier Windows syncs of upstream releases |
| `v0.1.6.2-win`, `v0.1.6.3-win` | Last fork releases with the fork's own Windows port |
