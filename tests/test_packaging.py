"""Check version input, layout, reproducibility and exclusions."""

import hashlib
import json
import zipfile

import pytest

from scripts.build_release import build


def test_installation_layout_and_reproducibility(tmp_path):
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    build(first)
    build(second)
    assert (
        hashlib.sha256(first.read_bytes()).digest() == hashlib.sha256(second.read_bytes()).digest()
    )
    with zipfile.ZipFile(first) as archive:
        assert archive.testzip() is None
        assert "custom_components/mempool/__init__.py" in archive.namelist()
        assert "custom_components/mempool/LICENSE" in archive.namelist()
        assert "custom_components/mempool/translations/fr.json" in archive.namelist()
        assert all(
            "__pycache__" not in name and not name.endswith(".pyc") for name in archive.namelist()
        )
        assert (
            json.loads(archive.read("custom_components/mempool/manifest.json"))["version"]
            == "1.0.4+security.1"
        )


def test_hacs_asset_has_component_files_at_root(tmp_path):
    manual = tmp_path / "install.zip"
    hacs = tmp_path / "mempool.zip"
    build(manual)
    build(hacs, layout="component")
    with zipfile.ZipFile(manual) as expected, zipfile.ZipFile(hacs) as actual:
        assert actual.testzip() is None
        assert "manifest.json" in actual.namelist()
        assert "__init__.py" in actual.namelist()
        for name in actual.namelist():
            assert not name.startswith("custom_components/")
            assert actual.read(name) == expected.read("custom_components/mempool/" + name)


@pytest.mark.parametrize("version", ["bad", "1.0.0;echo bad", "$(echo bad)", "1.0.0\n"])
def test_release_version_is_data(tmp_path, version):
    with pytest.raises(ValueError):
        build(tmp_path / "bad.zip", version=version)
