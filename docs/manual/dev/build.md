# Building the downloads

Two downloads are built, both into `build/` (not tracked by git).

## The toolbox

```
$env:PYTHONPATH = "src"; .venv\Scripts\python.exe -m streamer_toolbox.devtools.package
```

Gives `build/streamer-toolbox.zip`: the toolbox, its own Python and every library from `requirements.txt`,
two start scripts, the short guide as `README.md`. Nothing has to be installed on the other PC (Windows,
64 bit).

Only files git tracks go in, and of those only the code, the plugins, the example settings and the listed
docs. The `config/` folder (settings, logins, flows) can't get in.

`crazy-streamer-toolbox.exe`, the start program to double-click, is compiled from
`devtools/package/windows_launcher.c` if the PC that builds has MinGW's gcc (GitHub's Windows runner has it;
on Linux: `x86_64-w64-mingw32-gcc`). Without one the archive has only the `.bat` files, and the build says so.
The program is not signed.

### One download per system (the releases)

```
$env:PYTHONPATH = "src"; .venv\Scripts\python.exe -m streamer_toolbox.devtools.package windows
$env:PYTHONPATH = "src"; .venv\Scripts\python.exe -m streamer_toolbox.devtools.package linux
```

Give `build/crazy-streamer-toolbox-windows.zip` (the two `.bat` start scripts) and
`build/crazy-streamer-toolbox-linux.tar.gz` (the two `.sh` start scripts). Each has its own Python and every
library, so nothing is installed on the other PC.

- The Windows one can be built on Linux as well: the libraries are then taken as ready-made Windows packages.
- The Linux one is built on Linux only, with a C compiler there (`gcc`): its Python (a ready-made one from the
  python-build-standalone project, which runs from any folder) installs the libraries itself, and one of them
  is compiled while doing so. The download runs on a Linux at least as new as the one it was built on.

GitHub builds both (`.github/workflows/ci.yml`), each on its own system:

| When | What runs |
|---|---|
| a push or merge to `main` or to a branch named `test/<something>` | the tests (on Linux and on Windows) and both downloads (kept two weeks with the run) |
| a version tag (`v1.2.3`) | both downloads, and a release with them on the repository's Releases page |
| any other branch | nothing |

The README's download links point at the newest release.

Making a release: put a tag with a message on the commit of `main` and push the tag. The message becomes the
release's text (first line, empty line, then the rest).

```
git tag -a v0.1.0 -m "First test release" -m "What is new, what to try."
git push origin v0.1.0
```

The tag's run does not run the tests: tag a commit whose run on `main` was green.


## Licences

Every download has `THIRD-PARTY-LICENSES.txt` at its top: each library with its version, licence, source and where
its licence text is. The build makes it and **stops** when a library has no licence file or a text is missing.

What the libraries' own packages leave out is kept in `licenses/`: the web libraries inside NiceGUI, the Rust
libraries compiled into four packages, the Linux Python's parts and a few others. When NiceGUI or cryptography (pinned)
changes, the build stops and asks for this; a library that came along with another one only gets a warning:

```
$env:PYTHONPATH = "src"; .venv\Scripts\python.exe -m streamer_toolbox.devtools.licences <site-packages of a build> <unpacked Linux wheels>
```

## The docs

```
.venv\Scripts\python.exe -m pip install -r requirements-docs.txt
$env:PYTHONPATH = "src"; .venv\Scripts\python.exe -m streamer_toolbox.devtools.package docs
```

Gives `build/streamer-toolbox-docs.zip`:

- `manual/`: this manual as web pages. Open `manual/index.html`.
- `for-ai/`: `llms.txt` and the small Markdown files it leads to, for AI agents.

The manual's source is `docs/manual/`. Most pages take their text from the Markdown files in `docs/`
(`USER_GUIDE.md`, `WIDGETS.md`, `PLUGINS.md`, `ARCHITECTURE.md`, `docs/ai/`), so a text is changed in one
place. A page that takes one section of `USER_GUIDE.md` names the headings it starts and ends at: when you
rename a heading there, the docs build fails and names the page.

Sphinx and its theme are only needed for building the docs. They are in `requirements-docs.txt`, not in
`requirements.txt`, so they don't end up in the toolbox download.
