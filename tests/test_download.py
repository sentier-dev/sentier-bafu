import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from bafu_community_fixes import download
from bafu_community_fixes.cli import main

REPO = Path(__file__).parents[1]


@pytest.fixture
def release(tmp_path, monkeypatch):
    """A local zip 'release' and an empty cache."""
    archive = tmp_path / "release-v1.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("release-v1/a.xml", "<ecoSpold/>")
        zf.writestr("release-v1/b.xml", "<ecoSpold/>")
    url = archive.as_uri()
    monkeypatch.setattr(download, "cache_dir", lambda: tmp_path / "cache")
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    monkeypatch.setitem(download.CHECKSUMS, url, checksum)
    return url


def test_download_extract_and_cache(release, tmp_path):
    stages = []
    folder = download.latest_release(lambda p: stages.append(p.stage), url=release)
    assert folder == tmp_path / "cache" / "release-v1" / "release-v1"
    assert sorted(p.name for p in folder.iterdir()) == ["a.xml", "b.xml"]
    assert "Downloading the latest BAFU release" in stages
    assert download.is_cached(release)

    stages.clear()
    assert download.latest_release(lambda p: stages.append(p.stage), url=release) == folder
    assert stages == []  # served from the cache


def test_checksum_mismatch(release, monkeypatch):
    monkeypatch.setitem(download.CHECKSUMS, release, "0" * 64)
    with pytest.raises(OSError, match="SHA-256 mismatch"):
        download.latest_release(url=release)
    assert not download.is_cached(release)


def test_the_tool_and_the_site_list_the_same_releases():
    """The ids, names and archive checksums of the tool's releases are those of
    `site/config.json`. The site may list an older release the tool doesn't know."""
    site = json.loads((REPO / "site" / "config.json").read_text())["releases"]
    listed = [(r["id"], r["name"], r["archive_sha256"]) for r in site if "archive_sha256" in r]
    assert listed == [(r.id, r.name, r.archive_sha256) for r in download.RELEASES.values()]


def test_a_release_without_an_address_is_not_what_latest_downloads():
    newest = list(download.RELEASES.values())[-1]
    assert (newest.url is None) == (newest in download.newer_releases())
    assert all(release.url is None for release in download.newer_releases())
    assert download.identify(newest.fingerprint) is newest
    assert download.identify("0" * 64) is None


def test_the_command_line_says_where_a_release_it_cannot_download_comes_from(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["run", "2026-v2", str(tmp_path / "out")])
    assert download.NEXUS in capsys.readouterr().err
