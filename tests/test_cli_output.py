"""Tests for how the command-line tools write to standard output."""

import os
import subprocess
import sys

from .base import from_subdir


def score_data_command(*args):
    return [sys.executable, "-m", "scorify.cli.score_data", *args]


def test_broken_pipe_is_quiet():
    # Like `score_data ... | head -0`: the reader is gone before we write
    command = score_data_command(
        from_subdir("input", "001_scoresheet.csv"),
        from_subdir("input", "001_data.csv"),
    )
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None
    assert proc.stderr is not None
    proc.stdout.close()
    stderr = proc.stderr.read().decode()
    proc.stderr.close()
    assert proc.wait() == 1
    assert "BrokenPipeError" not in stderr
    assert "Traceback" not in stderr


def test_stdout_is_utf8_whatever_the_console_encoding(tmp_path):
    scoresheet = tmp_path / "scoresheet.csv"
    scoresheet.write_text("layout,header\nlayout,data\nscore,name\n", encoding="utf-8")
    data = tmp_path / "data.csv"
    data.write_text("name\nZoë\n日本\n", encoding="utf-8")
    # cp1252 is a common Windows console encoding, and can't encode 日本
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    result = subprocess.run(
        score_data_command(str(scoresheet), str(data)),
        capture_output=True,
        env=env,
        check=True,
    )
    assert result.stdout == "name\r\nZoë\r\n日本\r\n".encode()
