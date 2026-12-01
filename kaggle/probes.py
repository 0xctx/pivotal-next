"""The probe's result schema and the catalog's rule for MEASURED. Pure functions, stdlib only.

A probe result (spikes/kaggle_probe.py) is the only source of a probe candidate's numbers. ``validate_result`` says whether
a result has exactly the shape the probe writes; a result that does not validate is never evidence. A candidate is MEASURED
only when a COMPLETE result for that candidate carries its Kaggle run id and the llama.cpp commit the pin names
(``measured_problems``). kaggle/render.py refuses a measured candidate that fails the rule, and test/test_catalog.py holds
the shipped catalog to it.
"""

import math
import re

SCHEMA = 1
CONCURRENCY = ("1", "2", "4")  # tok/s at this many concurrent requests
PREFILL = ("8192", "32768")  # prompt-processing tok/s at about this many prompt tokens
SHAPES = {"single": 1, "split": 2}  # shape -> GPUs
CTX_MIN, CTX_MAX = 256, 1 << 20
CANDIDATE = re.compile(r"[A-Za-z0-9._-]{1,16}")
RUN_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
MODEL_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
MODEL_PATH = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}/(?:[A-Za-z0-9][A-Za-z0-9._-]{0,127}/)*"
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.gguf"
)
QUANT = re.compile(r"[A-Za-z0-9_-]{1,24}")
HEX40 = re.compile(r"[0-9a-f]{40}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
TAG = re.compile(r"b(\d{1,6})")  # a llama.cpp release tag: b<build number>

COMMON_KEYS = frozenset({
    "schema", "status", "candidate", "model_id", "model", "quant", "shape", "gpus", "llama_cpp", "kaggle_run_id",
    "finished_on", "largest_ctx_started", "ctx_attempts",
})
COMPLETE_KEYS = COMMON_KEYS | {
    "time_to_healthy_s", "vram_gb_per_gpu", "tok_s", "prompt_tok_s", "prompt_tokens", "tool_call", "verdict_format",
    "build_test",
}
FAILED_KEYS = COMMON_KEYS | {"failed_step", "reason"}
CHECK_KEYS = {"tool_call": ("valid", "reason"), "verdict_format": ("valid", "reason"),
              "build_test": ("valid", "reason", "seconds")}


def pinned_commit(pins):
    """The llama.cpp commit the pins name. A malformed commit raises ValueError naming it."""
    llama = pins.get("llama_cpp") if isinstance(pins, dict) else None
    if not isinstance(llama, dict):
        raise ValueError("kaggle/pins.json has no llama_cpp object")
    commit = llama.get("commit")
    if not isinstance(commit, str) or not HEX40.fullmatch(commit):
        raise ValueError("llama_cpp.commit must be a 40-character lowercase hex commit")
    return commit


def pinned_llama(pins):
    """The llama.cpp pin as {tag, build, commit}. A malformed pin raises ValueError naming it."""
    commit = pinned_commit(pins)
    tag = pins["llama_cpp"].get("tag")
    found = TAG.fullmatch(tag) if isinstance(tag, str) else None
    if not found:
        raise ValueError("llama_cpp.tag must be a release tag such as b11960")
    return {"tag": tag, "build": int(found.group(1)), "commit": commit}


def _positive(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def _ctx(value):
    return isinstance(value, int) and not isinstance(value, bool) and CTX_MIN <= value <= CTX_MAX


def validate_result(result):
    """The problems with one probe result, as short strings. An empty list means it is a valid result."""
    if not isinstance(result, dict):
        return ["the result is not an object"]
    status = result.get("status")
    if status == "complete":
        keys = COMPLETE_KEYS
    elif status == "failed":
        keys = FAILED_KEYS
    else:
        return ["status must be complete or failed"]
    problems = []
    if set(result) - keys:
        problems.append("unknown keys: " + ", ".join(sorted(set(result) - keys)))
    if keys - set(result):
        problems.append("missing keys: " + ", ".join(sorted(keys - set(result))))
    if result.get("schema") != SCHEMA:
        problems.append(f"schema must be {SCHEMA}")
    if not (isinstance(result.get("candidate"), str) and CANDIDATE.fullmatch(result["candidate"])):
        problems.append("candidate is not a probe candidate name")
    if not (isinstance(result.get("model_id"), str) and MODEL_ID.fullmatch(result["model_id"])):
        problems.append("model_id is malformed")
    if not (isinstance(result.get("model"), str) and MODEL_PATH.fullmatch(result["model"])):
        problems.append("model must be owner/repo/file.gguf")
    if not (isinstance(result.get("quant"), str) and QUANT.fullmatch(result["quant"])):
        problems.append("quant is malformed")
    shape = result.get("shape")
    if shape not in SHAPES:
        problems.append("shape must be single or split")
    elif result.get("gpus") != SHAPES[shape]:
        problems.append(f"{shape} runs on {SHAPES[shape]} GPU(s): gpus must be {SHAPES[shape]}")
    llama = result.get("llama_cpp")
    if not (isinstance(llama, dict) and set(llama) == {"build", "commit"} and isinstance(llama["build"], int)
            and not isinstance(llama["build"], bool) and llama["build"] > 0
            and isinstance(llama["commit"], str) and HEX40.fullmatch(llama["commit"])):
        problems.append("llama_cpp must be {build, commit} with the build number and a 40-character commit")
    if not (isinstance(result.get("kaggle_run_id"), str) and RUN_ID.fullmatch(result["kaggle_run_id"])):
        problems.append("kaggle_run_id is missing or malformed")
    if not (isinstance(result.get("finished_on"), str) and DATE.fullmatch(result["finished_on"])):
        problems.append("finished_on must be a date")
    attempts = result.get("ctx_attempts")
    started = []
    if not (isinstance(attempts, list) and attempts):
        problems.append("ctx_attempts must list each context tried")
    else:
        for attempt in attempts:
            if not (isinstance(attempt, dict) and set(attempt) == {"ctx", "started"} and _ctx(attempt["ctx"])
                    and isinstance(attempt["started"], bool)):
                problems.append("each ctx_attempts entry is {ctx, started}")
                break
            if attempt["started"]:
                started.append(attempt["ctx"])
    largest = result.get("largest_ctx_started")
    if started:
        if largest != max(started):
            problems.append("largest_ctx_started must be the largest context that started")
    elif largest is not None or status == "complete":
        problems.append("no context started, so largest_ctx_started must be null and the result failed")
    if status == "failed":
        if not (isinstance(result.get("failed_step"), str) and 1 <= len(result["failed_step"]) <= 80):
            problems.append("failed_step must name the step that failed")
        if not (isinstance(result.get("reason"), str) and len(result["reason"]) <= 400):
            problems.append("reason must be a short string")
        return problems
    problems += _complete_problems(result)
    return problems


def _complete_problems(result):
    problems = []
    if not _positive(result.get("time_to_healthy_s")):
        problems.append("time_to_healthy_s must be a positive number")
    vram = result.get("vram_gb_per_gpu")
    gpus = result.get("gpus")
    if not (isinstance(vram, list) and isinstance(gpus, int) and len(vram) == gpus and all(_positive(v) for v in vram)):
        problems.append("vram_gb_per_gpu must hold one positive GB figure per GPU")
    for field, keys in (("tok_s", CONCURRENCY), ("prompt_tok_s", PREFILL)):
        value = result.get(field)
        if not (isinstance(value, dict) and set(value) == set(keys) and all(_positive(v) for v in value.values())):
            problems.append(f"{field} must hold a positive number for each of {', '.join(keys)}")
    tokens = result.get("prompt_tokens")
    if not (isinstance(tokens, dict) and set(tokens) == set(PREFILL)
            and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in tokens.values())):
        problems.append("prompt_tokens must hold the token count for each prefill size")
    for name, keys in CHECK_KEYS.items():
        value = result.get(name)
        if not isinstance(value, dict) or set(value) != set(keys):
            problems.append(f"{name} must be an object with {', '.join(keys)}")
        elif not (isinstance(value["valid"], bool) and isinstance(value.get("reason", ""), str)):
            problems.append(f"{name}.valid must be a boolean")
        elif "seconds" in value and not _positive(value["seconds"]):
            problems.append("build_test.seconds must be a positive number")
    return problems


def measured_problems(entry, results, pins=None):
    """Why a candidate may not be MEASURED, as short strings. An empty list means it may."""
    name = entry.get("candidate")
    run = entry.get("kaggle_run_id")
    if not (isinstance(run, str) and RUN_ID.fullmatch(run)):
        return [f"{name} is measured without a Kaggle run id"]
    matching = [r for r in results if isinstance(r, dict) and r.get("candidate") == name
                and r.get("kaggle_run_id") == run]
    if not matching:
        return [f"{name} is measured but no probe result carries Kaggle run id {run}"]
    complete = [r for r in matching if r.get("status") == "complete" and not validate_result(r)]
    if not complete:
        return [f"{name}: no complete probe result with Kaggle run id {run} validates"]
    if pins is not None:
        try:
            commit = pinned_commit(pins)
        except ValueError as err:
            return [f"{name}: {err}"]
        if not any(r["llama_cpp"]["commit"] == commit for r in complete):
            return [f"{name}: the probe result names a llama.cpp commit other than the pinned one"]
    return []


def probe_candidate(catalog, name):
    """The one probe candidate with this name. Anything else raises ValueError."""
    found = [c for c in catalog.get("probe_candidates", []) if isinstance(c, dict) and c.get("candidate") == name]
    if len(found) != 1:
        raise ValueError(f"{name} is not one probe candidate in kaggle/catalog.json")
    return found[0]


def probe_candidate_by_model(catalog, model_id):
    """The one probe candidate whose model_id is exactly this id: no prefix, no case-fold, no space. Anything else raises ValueError."""
    found = [c for c in catalog.get("probe_candidates", []) if isinstance(c, dict) and c.get("model_id") == model_id]
    if len(found) != 1:
        raise ValueError(f"{model_id} is not the model_id of one probe candidate in kaggle/catalog.json")
    return found[0]


def check_catalog(catalog, pins=None):
    """Every problem with the catalog's probes and measured candidates, as short strings."""
    results = catalog.get("probes", [])
    if not isinstance(results, list):
        return ["probes must be a list"]
    problems = []
    for index, result in enumerate(results):
        problems += [f"probes[{index}]: {p}" for p in validate_result(result)]
    owners = {}  # Kaggle run id -> the candidate measured in that session: one candidate per session
    for group in ("single_model_both_t4", "probe_candidates"):
        for entry in catalog.get(group, []):
            if not isinstance(entry, dict):
                problems.append(f"{group} holds an entry that is not an object")
                continue
            if entry.get("status") != "measured":
                continue
            problems += measured_problems(entry, results, pins)
            run, name = entry.get("kaggle_run_id"), entry.get("candidate")
            if isinstance(run, str) and owners.setdefault(run, name) != name:
                problems.append(f"{name} and {owners[run]} are both measured on Kaggle run id {run}: "
                                "one candidate per session")
    return problems
