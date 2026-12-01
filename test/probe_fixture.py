"""Shared fixtures for the probe tests: an executable fake llama-server, a candidate, and a complete result.

Not a test module (no test_ prefix). The fake is test/fake_llama_server.py, run through a wrapper whose shebang is this
interpreter, so the probe starts it exactly as it would start llama-server.
"""

import pathlib
import sys

TEST = pathlib.Path(__file__).resolve().parent
FAKE = TEST / "fake_llama_server.py"
PINNED_COMMIT = "8642541b255bfb5dc39cd351a178be09013a55d6"  # the commit of the pinned release (kaggle/pins.json)


def make_llama(directory, name="llama-server"):
    """An executable that runs the fake llama-server with this interpreter. Returns its path."""
    path = pathlib.Path(directory) / name
    path.write_text(f"#!{sys.executable}\nimport runpy\nrunpy.run_path({str(FAKE)!r}, run_name='__main__')\n",
                    encoding="utf-8")
    path.chmod(0o755)
    return path


def make_gguf(directory, name="Fake-Probe-Q2_0.gguf", size=1024):
    """A small regular file standing in for the GGUF. The probe checks its name and size against the catalog."""
    path = pathlib.Path(directory) / name
    path.write_bytes(b"GGUF" + bytes(size - 4))
    return path


def candidate(size=1024, shape="single", name="Fake-Probe-Q2_0.gguf"):
    """A probe candidate in the catalog's shape, for a fake GGUF of ``size`` bytes."""
    return {
        "candidate": "T1", "model_id": "fake-probe-model", "model": f"owner/repo/{name}", "quant": "Q2_0",
        "shape": shape, "bytes": size, "vendor": "alibaba", "status": "unmeasured", "kaggle_run_id": None,
    }


def complete_result(candidate_id="A", run_id="123456", commit=PINNED_COMMIT, **changes):
    """A complete probe result that validates, for tests that need one. ``changes`` are merged at the top level."""
    result = {
        "schema": 1, "status": "complete", "candidate": candidate_id, "model_id": "fake-probe-model",
        "model": "owner/repo/Fake-Probe-Q2_0.gguf", "quant": "Q2_0", "shape": "single", "gpus": 1,
        "llama_cpp": {"build": 11960, "commit": commit}, "kaggle_run_id": run_id, "finished_on": "2026-11-24",
        "time_to_healthy_s": 95.2, "largest_ctx_started": 32768,
        "ctx_attempts": [{"ctx": 65536, "started": False}, {"ctx": 32768, "started": True}],
        "vram_gb_per_gpu": [13.4], "tok_s": {"1": 30.5, "2": 41.0, "4": 52.3},
        "prompt_tok_s": {"8192": 610.2, "32768": 402.9},
        "prompt_tokens": {"8192": 7936, "32768": 32512},
        "tool_call": {"valid": True, "reason": ""}, "verdict_format": {"valid": True, "reason": ""},
        "build_test": {"valid": True, "reason": "", "seconds": 4.2},
    }
    result.update(changes)
    return result
