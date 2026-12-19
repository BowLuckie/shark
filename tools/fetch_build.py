"""Install the matching December Unity files locally, verifying uncompressed bytes."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

DEST = Path(__file__).resolve().parents[1] / "public/unity-20261201"
SOURCE = "https://app-569232.cdn.games.yandex.net/569232/jtj4p7s13xju8v7m1n2gdsfd52xgrjt5/Build/"
HASHES = {
    "loader.js": "86ea62283e54262ba471d7fccfd1af877ef7a09ec4d047afbd9ddbb6d315d169",
    "framework.js": "0e09a83f947bc5f4205f2ac82c670b01ca26263fac0b0f0919e82310adf88a4d",
    "data": "7318b2a8c6f3544a1da95d9caa260573ee964b9e5448ea045110f9eb412ac608",
    "wasm": "a8d863b8cae86129dc3ff29ff2ee489b0c49836386f2f77eeafb917d8fe0f6dd",
}


def valid(path, suffix):
    return path.is_file() and sha256(path.read_bytes()).hexdigest() == HASHES[suffix]


def install():
    DEST.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DEST.parent) as staging:
        def fetch(suffix):
            name = "ShrekNeighbor." + suffix
            if valid(DEST / name, suffix):
                return
            url = SOURCE + name + ("" if suffix == "loader.js" else ".gz")
            target = Path(staging) / name
            subprocess.run(["curl", "--compressed", "-fsSL", "--retry", "2",
                            "--max-time", "180", "-o", str(target), url], check=True)
            if not valid(target, suffix):
                raise ValueError(f"Unexpected SHA-256 for {name}; cancelled update")

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(fetch, HASHES))
        for file in Path(staging).iterdir():
            file.replace(DEST / file.name)
    print(f"Verified all four Unity files in {DEST}")


if __name__ == "__main__":
    install()
