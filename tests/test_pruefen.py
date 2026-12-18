"""Unit tests for `pruefen.py` block parsing, offset checking, building, and test execution."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pruefen  # noqa: E402


def test_letzter_block_returns_last_match() -> None:
    text = "draft BEGIN_HEX\nAA\nEND_HEX\nfinal BEGIN_HEX\nBB CC\nEND_HEX"
    assert pruefen.letzter_block(text, "BEGIN_HEX", "END_HEX").strip() == "BB CC"
    assert pruefen.letzter_block("no markers here", "BEGIN_HEX", "END_HEX") is None


def test_hex_mit_offsets_valid_and_comments() -> None:
    block = """
    ```
    0x00: 7f 45 4c 46 ; ELF magic
    04: 02 01         ; 64-bit little-endian
    ```
    """
    data, err = pruefen.hex_mit_offsets(block)
    assert err is None
    assert data == bytes([0x7F, 0x45, 0x4C, 0x46, 0x02, 0x01])


def test_hex_mit_offsets_detects_errors() -> None:
    data, err = pruefen.hex_mit_offsets("0x00: aa bb\n0x04: cc")
    assert data is None and "Offset-Fehler" in err

    data, err = pruefen.hex_mit_offsets("0x00: aabb")
    assert data is None and "Hexpaare" in err

    data, err = pruefen.hex_mit_offsets("not formatted")
    assert data is None and "OFFSET: BYTES" in err

    data, err = pruefen.hex_mit_offsets("   \n; comment only\n")
    assert data is None and "leerer" in err


def test_baue_binary_validation(tmp_path: Path) -> None:
    src = tmp_path / "resp.txt"
    out = tmp_path / "prog"

    src.write_text("no block", encoding="utf-8")
    size, err = pruefen.baue(str(src), "bin", str(out))
    assert size is None and "keine Abgabe" in err

    src.write_text("BEGIN_HEX\nABC\nEND_HEX", encoding="utf-8")
    size, err = pruefen.baue(str(src), "bin", str(out))
    assert size is None and "ungerade" in err

    src.write_text("BEGIN_HEX\n7f 45 4c 46\nEND_HEX", encoding="utf-8")
    size, err = pruefen.baue(str(src), "bin", str(out))
    assert err is None and size == 4 and out.read_bytes() == b"\x7fELF"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc not installed")
def test_baue_and_teste_c_program(tmp_path: Path) -> None:
    src = tmp_path / "hello.txt"
    out = tmp_path / "hello_bin"
    src.write_text(
        'BEGIN_C\n#include <stdio.h>\nint main(void) { puts("hi"); return 0; }\nEND_C\n',
        encoding="utf-8",
    )
    size, err = pruefen.baue(str(src), "c", str(out))
    assert err is None and size is not None and size > 0

    ok, msg = pruefen.teste(str(out), [{"args": [], "stdin": b"", "erwartet": b"hi\n"}])
    assert ok is True and "1/1" in msg

    details = []
    ok, msg = pruefen.teste(str(out), [{"args": [], "stdin": b"", "erwartet": b"wrong\n"}], details=details)
    assert ok is False and "falsche Ausgabe" in msg and len(details) == 1
