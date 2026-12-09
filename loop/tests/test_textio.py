import io
import os
import sys

import pytest

from dele.textio import child_env, ensure_utf8_stdio

SMILE = "\U0001f642"  # cp932 で表せない文字


def test_ensure_utf8_stdio_switches_cp932_streams_to_utf8(monkeypatch: pytest.MonkeyPatch) -> None:
    out_buffer = io.BytesIO()
    err_buffer = io.BytesIO()
    out = io.TextIOWrapper(out_buffer, encoding="cp932", errors="strict")
    err = io.TextIOWrapper(err_buffer, encoding="cp932", errors="backslashreplace")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)

    ensure_utf8_stdio()

    assert out.encoding == "utf-8"
    assert err.encoding == "utf-8"
    out.write(SMILE)
    err.write(SMILE)
    out.flush()
    err.flush()
    assert out_buffer.getvalue() == SMILE.encode("utf-8")
    assert err_buffer.getvalue() == SMILE.encode("utf-8")


def test_ensure_utf8_stdio_keeps_error_handlers(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp932", errors="strict")
    err = io.TextIOWrapper(io.BytesIO(), encoding="cp932", errors="backslashreplace")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)

    ensure_utf8_stdio()

    assert out.errors == "strict"
    assert err.errors == "backslashreplace"


def test_ensure_utf8_stdio_leaves_other_streams_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.StringIO()
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)

    ensure_utf8_stdio()

    assert sys.stdout is out
    assert sys.stderr is err


def test_child_env_adds_utf8_settings_without_changing_base() -> None:
    base = {"KEEP": "1", "PYTHONUTF8": "0"}

    env = child_env(base)

    assert env["PYTHONUTF8"] == "1"
    assert env["PYTHONIOENCODING"] == "utf-8"
    assert env["KEEP"] == "1"
    assert base == {"KEEP": "1", "PYTHONUTF8": "0"}


def test_child_env_copies_os_environ_without_changing_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PYTHONUTF8", raising=False)
    monkeypatch.delenv("PYTHONIOENCODING", raising=False)
    monkeypatch.setenv("DELE_TEST_MARKER", "present")

    env = child_env()

    assert env["DELE_TEST_MARKER"] == "present"
    assert env["PYTHONUTF8"] == "1"
    assert env["PYTHONIOENCODING"] == "utf-8"
    assert "PYTHONUTF8" not in os.environ
    assert "PYTHONIOENCODING" not in os.environ
