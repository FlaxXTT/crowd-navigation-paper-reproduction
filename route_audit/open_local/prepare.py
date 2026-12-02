"""Extract only the build inputs for the immutable UMANS 2019 audit."""
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
COMMIT = "a4c3ec8cf11115865fbd46b65e3950856649a644"
ARCHIVE = ROOT / "umans-a4c3ec8.tar.gz"
DIGEST = "59e2d12f6f31b39bb7d9f4e38f2b15e3fe4c392ad960399ef9505b84373cd117"
BUILD = ROOT / "build"
ENGINE_COMMIT = "6ac29c7a195e0a0df2ad12963a6065c4bdb6cad4"
ENGINE_DIGEST = "30edcc9fbabfa0a3fb1d735cde28b7508d1a847803c2fd27599964da2637c856"
LEGACY_FILES = {"src/core/costFunction.cpp", "src/core/agent.cpp", "include/core/worldBase.h",
                "src/CostFunctions/VanToll.cpp", "include/CostFunctions/VanToll.h",
                "include/tools/vector2D.h", "src/tools/vector2D.cpp", "COPYING"}
ENGINE_FILES = {"core/costFunction.cpp", "core/worldBase.h", "CostFunctions/VanToll.cpp",
                "CostFunctions/VanToll.h", "tools/vector2D.h"}


def prepare():
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == DIGEST
    manifest = {}
    with tarfile.open(ARCHIVE) as bundle:
        for item in bundle:
            prefix = f"UMANS-{COMMIT}-{COMMIT}/"
            if not item.isfile() or not item.name.startswith(prefix):
                continue
            path = item.name[len(prefix):]
            if path not in LEGACY_FILES:
                continue
            content = bundle.extractfile(item).read()
            dest = BUILD / "upstream" / path
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(content)
            manifest[path] = hashlib.sha256(content).hexdigest()
    assert set(manifest) == LEGACY_FILES
    (ROOT / "source_manifest.json").write_text(json.dumps({
        "commit": COMMIT, "archive_sha256": DIGEST,
        "url": f"https://gitlab.inria.fr/api/v4/projects/7842/repository/archive.tar.gz?sha={COMMIT}",
        "files_sha256": manifest}, indent=2) + "\n", encoding="utf-8")
    archive = ROOT / "umans-6ac29c7-engine.tar.gz"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ENGINE_DIGEST
    files = {}
    with tarfile.open(archive) as bundle:
        for item in bundle:
            prefix = f"UMANS-{ENGINE_COMMIT}-{ENGINE_COMMIT}-src-Engine/src/Engine/"
            if not item.isfile() or not item.name.startswith(prefix):
                continue
            path = item.name[len(prefix):]
            if path not in ENGINE_FILES:
                continue
            content = bundle.extractfile(item).read()
            dest = BUILD / "engine" / path
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(content)
            files[path] = hashlib.sha256(content).hexdigest()
    assert set(files) == ENGINE_FILES
    (ROOT / "engine_manifest.json").write_text(json.dumps({
        "commit": ENGINE_COMMIT, "archive_sha256": ENGINE_DIGEST,
        "url": f"https://gitlab.inria.fr/api/v4/projects/7842/repository/archive.tar.gz?sha={ENGINE_COMMIT}&path=src/Engine",
        "files_sha256": files}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    prepare()
