# Shark — December WebGL build

Run `make` to install the pinned December 1, 2026 Unity build and start the
local server. Alternatively, from the project root:

```sh
python3 tools/fetch_build.py
python3 -m http.server 8001 --bind 127.0.0.1
```

Open http://127.0.0.1:8001/public/. Use a different port from your October
checkout to keep the two versions' browser saves separate. Export a backup
from the previous save manager before testing an import.

The installer needs Python 3 and curl. It checks SHA-256 hashes before using
the four files under `public/unity-20261201/` and skips downloads for matching
files. These generated files are excluded from Git. A static deployment needs
the installation step before serving `public/`.

Press **Shift+M → Cheats** for player speed. See [the inspection tools](tools/README.md)
for the build's method, field and scene indexes.
