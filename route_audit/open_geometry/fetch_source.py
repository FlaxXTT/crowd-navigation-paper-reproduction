"""Fetch and check the MIT-licensed upstream subset used by funnel_driver.cpp."""
from hashlib import sha1
from pathlib import Path
from urllib.request import urlopen

COMMIT = "fee9944c600952eaf5f973a08c216c48feaae8fe"
BASE = f"https://raw.githubusercontent.com/alexshafranov/corridormap/{COMMIT}/"
ROOT = Path(__file__).resolve().parent / "corridormap"
BLOBS = {
    "LICENSE": "98574cd1a559bb8a19315c05434ecee003e1e0a5",
    "source/shortest_path.cpp": "80c5cbbf33a8aea10cbd8b3c0b6b934de7ce8278",
    "include/corridormap/assert.h": "9b2235a960124777083e0f6830230b93efe06e5e",
    "include/corridormap/vec2.h": "637ecbf50ffd456ef3733347eab14c54a62dd6c6",
    "include/corridormap/runtime.h": "bd7e8eb41a74bdb053ef26c642a1ade2d5e77517",
    "include/corridormap/runtime_types.h": "7150a1f3837478f1fba183f9b20d4f9dbf177134",
    "include/corridormap/runtime.inl": "d0d7207a0bcb32d6dd1402a5cd453f36a812b344",
    "include/corridormap/pool.h": "b6780235c0c6dfda7dc6735deeec5a51683f2260",
}


def check(data, blob):
    return sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob


if __name__ == "__main__":
    for name, blob in BLOBS.items():
        dest = ROOT / name
        if dest.exists() and check(dest.read_bytes(), blob):
            continue
        with urlopen(BASE + name, timeout=40) as response:
            data = response.read()
        if not check(data, blob):
            raise ValueError(f"Git blob mismatch for {name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    print(f"{len(BLOBS)} upstream Git blobs verified for {COMMIT}")
