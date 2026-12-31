"""Build a reproducible installation ZIP or the component-only HACS asset."""

import argparse
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "mempool"


def build(output: Path, version: str | None = None, layout: str = "config") -> None:
    """Include runtime files and license, never caches, tests or symlinks."""
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    version = (version or manifest["version"]).removeprefix("v")
    if not re.fullmatch(
        r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?",
        version,
    ):
        raise ValueError("Invalid release version")
    manifest["version"] = version
    files = {}
    prefix = "custom_components/mempool/" if layout == "config" else ""
    for path in sorted(COMPONENT.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlinks are not allowed in releases")
        if path.is_file() and path.suffix in {".py", ".json", ".png"}:
            relative = path.relative_to(COMPONENT).as_posix()
            files[prefix + relative] = path.read_bytes()
    files[prefix + "manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    files[prefix + "LICENSE"] = (ROOT / "LICENSE").read_bytes()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 31, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version")
    parser.add_argument("--layout", choices=("config", "component"), default="config")
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "mempool.zip")
    args = parser.parse_args()
    build(args.output, args.version, args.layout)
