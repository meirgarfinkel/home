# SPDX-License-Identifier: AGPL-3.0-or-later
# Where homepix finds its own files: in the repo when run from source, beside the program in a built download.
import sys
import tomllib
from pathlib import Path

import homepix_server
from homepix_server import bundle
from homepix_server.media import exiftool

SERVER = Path(__file__).resolve().parents[1]


def test_version_matches_pyproject():
    with open(SERVER / "pyproject.toml", "rb") as f:
        declared = tomllib.load(f)["project"]["version"]
    assert homepix_server.__version__ == declared == "0.1.0"


def test_web_dir_from_source():
    assert bundle.web_dir().parts[-3:] == ("homepix", "web", "dist")


def frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "HomePix"))
    monkeypatch.delenv("HOMEPIX_EXIFTOOL", raising=False)


def test_frozen_places(monkeypatch, tmp_path):
    frozen(monkeypatch, tmp_path)
    assert bundle.root() == tmp_path
    assert bundle.web_dir() == tmp_path / "web"


def test_bundled_exiftool_on_windows_is_its_exe(monkeypatch, tmp_path):
    frozen(monkeypatch, tmp_path)
    (tmp_path / "exiftool").mkdir()
    (tmp_path / "exiftool" / "exiftool.exe").write_text("")
    assert exiftool.command() == [str(tmp_path / "exiftool" / "exiftool.exe")]


def test_bundled_exiftool_on_linux_runs_on_its_own_perl(monkeypatch, tmp_path):
    frozen(monkeypatch, tmp_path)
    (tmp_path / "exiftool" / "perl" / "bin").mkdir(parents=True)
    (tmp_path / "exiftool" / "perl" / "bin" / "perl").write_text("")
    (tmp_path / "exiftool" / "run.pl").write_text("")
    here = tmp_path / "exiftool"
    assert exiftool.command() == [str(here / "perl" / "bin" / "perl"), str(here / "run.pl")]
    env = exiftool.environment({"PERL5LIB": "/x", "HOME": "/home/ann"})
    assert env["LD_LIBRARY_PATH"] == str(tmp_path / "exiftool" / "perl" / "so") and "PERL5LIB" not in env


def test_frozen_without_a_bundled_exiftool_uses_the_path(monkeypatch, tmp_path):
    frozen(monkeypatch, tmp_path)
    monkeypatch.setattr(exiftool.shutil, "which", lambda _: "/usr/bin/exiftool")
    assert exiftool.command() == ["/usr/bin/exiftool"]


def test_env_exiftool_wins(monkeypatch, tmp_path):
    frozen(monkeypatch, tmp_path)
    (tmp_path / "exiftool").mkdir()
    (tmp_path / "exiftool" / "exiftool.exe").write_text("")
    monkeypatch.setenv("HOMEPIX_EXIFTOOL", "/opt/mine/exiftool")
    assert exiftool.command() == ["/opt/mine/exiftool"]


def test_without_a_console_output_goes_to_a_log_file(tmp_path, monkeypatch):
    """A built Windows program has no console (sys.stdout and sys.stderr are None): uvicorn's logging would fail
    on them, so they go to homepix.log in the data folder."""
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    bundle.give_output_a_place(tmp_path)
    try:
        assert sys.stdout.isatty() is False and sys.stderr is sys.stdout
        print("hello", flush=True)
        assert (tmp_path / "homepix.log").read_text() == "hello\n"
    finally:
        sys.stdout.close()


def test_with_a_console_output_stays_there(tmp_path, monkeypatch):
    out, err = sys.stdout, sys.stderr
    bundle.give_output_a_place(tmp_path)
    assert (sys.stdout, sys.stderr) == (out, err) and not (tmp_path / "homepix.log").exists()
