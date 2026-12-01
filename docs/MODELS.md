# Models: agents, presets and Kaggle models

This guide is for an owner who wants to change the agent or the model Pivotal uses, and to test the change without reading the code. It covers the agents that run on GitHub-hosted runners, how a preset names them, how to write your own preset, how to add and test an open model on Kaggle, and a test matrix.

What has run live is in [the Live record](engines.md#live-record), which is the source of truth. An item this guide calls measured is in that record. An item it calls **UNMEASURED** has not run. Nothing here was guessed from a vendor's documentation or from a test log.

Every command in this guide is checked by `test/test_docs.py`: the offline ones run there and print what the guide shows, and the live ones must parse with the real `piv` parser. A command that calls a provider or a Kaggle endpoint is marked **live**. Running one spends a call against your key or your quota.

## 1. The agents

The engine installs three agent CLIs on a GitHub-hosted runner. Each is pinned in `engine/setup/pins.json`. Four more are listed there under `unavailable`, each with the reason it has no pin, and one is refused outright.

| Agent | Vendor | Role in a shipped preset | Keys (the door's secret) | Installed on a hosted runner | Headless call in a hosted job |
|---|---|---|---|---|---|
| `claude` | anthropic | build (`claude-sub`) | `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` | measured 2026-11-11, pinned at 2.1.312 | **UNMEASURED** |
| `pi` | the vendor of the model it is given | build (`free-kaggle`, `free-api`) | `PIVOTAL_KAGGLE_KEY` for `kaggle/`, `GEMINI_API_KEY` for `google/` | measured 2026-11-11, pinned at 1.1.0 | measured through the Kaggle door (run 43279525237); through Google **UNMEASURED** |
| `omp` | the vendor of the model it is given | review (every shipped preset); build (`one-key`) | `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` or `PIVOTAL_KAGGLE_KEY` | measured 2026-11-14, pinned at 18.20.0 | measured as a reviewer for `groq/openai/gpt-oss-120b` and `google/gemini-3.6-flash` (run 43562562687); as a builder **UNMEASURED** |

The install measurements are the hosted installs in [Installed on a GitHub-hosted runner](engines.md#installed-on-a-github-hosted-runner-enginesetup). The headless flags for all three are `-p` and `--model`, read from each CLI's `--help` (the [headless flags table](engines.md#headless-flags-measured-local-from-each---help)).

### Not installed by the engine

| Agent | Status | Why |
|---|---|---|
| `agy` | refused | It has no headless path on a hosted runner. On 2026-11-11 its install script advertised no versioned download, so no pin is possible. `engine/route.py` does not know the name (`unknown worker 'agy'`), and `engine/setup/install.py` refuses any worker that `pins.json` does not list. No preset names it. |
| `codex` | unavailable | `pins.json` lists it under `unavailable`, with the reason "no pin: run the agent-install-probe workflow with agent codex, then paste its pin under workers and delete this line". The install prints `::warning::setup: codex not installed:` with that reason, and a chain that names it skips the entry with `not installed`. `piv preset check` refuses it with `unmeasured (T0 has not measured the codex CLI's flags: docs/engines.md)`. |
| `grok` | unavailable | The same as `codex`, with `grok` in place of `codex`. |
| `phi` | unavailable | The same as `codex`, with its own reason. [Candidate agents](#candidate-agents-phi-and-pi-go) says what it is. |
| `pi-go` | unavailable | The same as `codex`, with its own reason. [Candidate agents](#candidate-agents-phi-and-pi-go) says what it is. |

`engine/route.py` accepts `codex`, `grok`, `phi` and `pi-go` in a preset, so `--check` passes a preset that names them where the vendor rule allows. The install and the run do not: the entry is skipped and the chain goes on. `piv preset check` refuses each of them before any call.

### Measuring codex or grok, and adding it

The steps below are the owner's work, in this order. Step 1 is what the [agent-install-probe workflow](#the-agent-install-probe-workflow) does on a hosted runner, with no key. Step 2 needs a key and a real call, and nothing in the repo makes it:

1. Measure the install, with no credentials: `gh workflow run agent-install-probe.yml -f agent=codex`, then read its run. On a machine with the CLI on PATH, `bash spikes/headless_probe.sh codex <outdir>` does the local smoke instead: it writes the version, the `--help` text and the exit code of an unknown flag into `<outdir>`. Neither makes a model call, so neither shows the headless flags work.
2. Make one headless call in a GitHub-hosted job with a real key. The call must use the shape the engine sends: `<worker> -p --model <id> <prompt>` for codex and grok (`worker_argv` in `engine/route.py`, which reads `HEADLESS`).
3. Check the worker's entries in `engine/route.py`: its doors in `WORKER_DOORS`, its headless call in `HEADLESS` and its vendor in `WORKER_VENDOR`. All three are set for codex and grok today, as declared and not measured. `MEASURED_WORKERS` is read from `pins.json`, so step 4 is what measures a worker.
4. Move it from `unavailable` to `workers` in `engine/setup/pins.json`, with the same fields as the others: `npm` or `url`, `version`, `bin`, `platform`, and `sha256` for a URL install. The probe prints this entry, and `engine/setup/install.py` installs from it.
5. Give the review job a way to read its output. `engine/reviewjob.py` has one branch for pi and omp, and one for claude, that reads the verdict from the JSON reply. A new worker needs its own branch before a review can use it.
6. Record the probe and the hosted call as a row in [docs/engines.md](engines.md), and only then name the worker in a preset.

### The agent-install-probe workflow

The workflow is landed: `.github/workflows/agent-install-probe.yml`, a manual `workflow_dispatch` with one input, `agent`, which is one of `codex`, `grok`, `phi` or `pi-go`. It checks out this repository at the dispatched commit and runs `spikes/agent_install_probe.py` on a GitHub-hosted runner. It holds no secret, sends no provider key, and has only `contents: read`. It installs nothing on the host.

```bash
gh workflow run agent-install-probe.yml -f agent=phi
```

The probe takes the agent's source and asset pattern from `declared` in `engine/setup/pins.json`. It runs these steps in order, and a step that fails stops the run and names itself:

1. The latest release of the declared source, and exactly one asset that matches the declared `asset` pattern.
2. The download, its sha256, and the release's checksum file when it names the asset. The checksum file must name the same digest.
3. The CLI: the asset itself, or the one member the declared `archive` names.
4. The CLI's `--version` and `--help`.
5. The headless call from `HEADLESS` in `engine/route.py`. Each flag and subcommand it names must appear in the CLI's own `--help`.
6. The smoke of `spikes/headless_probe.sh`, run with no key and a scratch home directory. Only the downloaded CLI is executed.

When all six pass, the run prints a `pins.json entry:` block and writes its record to `result.json`. Paste the entry under `workers` and delete the agent's line under `unavailable`. The exit codes are 0 for a printed pin, 1 for a failed step, and 2 for a refusal before any download.

Today the workflow cannot measure any of the four, because the declared sources are not all set:

- `codex` and `grok` have source `UNVERIFIED`, so the run is refused before any download: `refused: codex: its official release source is UNVERIFIED in engine/setup/pins.json`. The owner sets `declared.codex.source` first.
- `phi` and `pi-go` have a source but no `asset` pattern, so the run lists the release's assets and stops: `failed: declared.phi.asset is not set`. The owner sets the pattern for the Linux build and runs it again.

The workflow does not make the headless call with a key. Step 2 of [Measuring codex or grok, and adding it](#measuring-codex-or-grok-and-adding-it) is still the owner's. Nothing has run live.

### Candidate agents: phi and pi-go

Two more Go agents are candidates. Both are listed in `engine/setup/pins.json` under `unavailable`, with the reason "no pin", and `engine/route.py` knows them: `WORKER_DOORS` gives `phi` the `anthropic`, `openai` and `google` doors, and `pi-go` the `openai` and `openrouter` doors. Neither is installed, pinned or measured. `pi-go` is a different project from `pi` above, and the two are not interchangeable in a preset.

The facts below are claims read from each project's repository on 2026-11-14, as the project's notes record them. They are not measured, and they are not in the Live record. Every one of them is **UNMEASURED** until a hosted run shows it.

| Agent | Repository (as the notes name it) | Language, licence | Status | Headless mode, as the repository states it |
|---|---|---|---|---|
| `phi` | `pulseaiclub/phi` | Go, MIT | **UNMEASURED**, not installed | `phi run -p PROMPT --jsonl --timeout --tools LIST`; exit codes 0, 1 and 3; any OpenAI-compatible endpoint through `base_url` or `PHI_BASE_URL` |
| `pi-go` | `dimetron/pi-go` | Go, MIT | **UNMEASURED**, not installed | print, JSON and RPC output modes; the provider is chosen by the model name's prefix |

Both publish release tarballs with checksums, so each would install from an archive: its pin carries `url`, `sha256`, `archive` and `member`, as the probe prints it. Neither install is measured.

To add either one, follow the six steps in [Measuring codex or grok, and adding it](#measuring-codex-or-grok-and-adding-it), with these differences:

1. **Probe it first**: `gh workflow run agent-install-probe.yml -f agent=phi`, or the same with `pi-go`. It stops at the missing asset pattern until the owner sets it in `declared` (see [the workflow](#the-agent-install-probe-workflow)). Locally, `bash spikes/headless_probe.sh phi <outdir>` makes no model call; without the CLI on PATH it prints `not installed`.
2. **Pin the install from the release, not from this guide.** The workflow reads the version, the URL and the `sha256` from the release and its checksum file, when it runs. The owner sets only the source and the asset pattern, from the release page. Do not copy a version or a checksum out of a guide, this one included.
3. **The call shape is declared, not measured.** `HEADLESS` in `engine/route.py` gives phi `run -p PROMPT` and pi-go `--print PROMPT`, each with `--model`, and `worker_argv` sends that shape. The `--model` flag for both, and the `--print` spelling, are UNVERIFIED. The workflow checks each flag and subcommand against the CLI's `--help`, and a flag the help does not name stops the pin. Read the real flags from the probe's `--help`, and do not assume them.
4. **Give the review its own reader.** `engine/reviewjob.py` reads the verdict from pi and omp output and from claude's JSON. A pinned phi or pi-go is refused in the review tier until its provider-error classifier exists: `REVIEW_ERROR_WORKERS` in `engine/route.py` lists only claude, pi and omp. The phi JSONL stream and the `pi-go` output each need their own branch before a review can use them.
5. **Choose the doors in code.** A worker may use only the doors `WORKER_DOORS` lists for it. The notes say phi reaches any OpenAI-compatible endpoint as well; `WORKER_DOORS` does not allow that. Changing the doors is a code decision, not made here.
6. **Record the probe and one hosted call** in [docs/engines.md](engines.md), and only then name the worker in a preset.

## 2. Choose a preset

The engine reads one preset per repo, from the repo variable `PIVOTAL_PRESET`. `piv init` sets it with `--preset NAME` and defaults to `free-kaggle`. To change it later:

```bash
piv preset you/my-app one-key
```

The command prints a warning for each secret the repo lacks, and sets the variable anyway. A missing key shows at the run: a build goes red, and a review falls through with a line in the report.

### The shipped presets

Each row is a file in `presets/`. Its entries are the strings in that file, in order.

| Preset | Build | Review, in order | Keys | Status |
|---|---|---|---|---|
| `free-kaggle` (default) | `pi:kaggle/qwen3.6-35b-a3b` | `omp:groq/openai/gpt-oss-120b`, `omp:google/gemini-3.6-flash`, `omp:google/gemini-3-flash-preview`, `omp:openrouter/google/gemini-3-flash-preview` | `PIVOTAL_KAGGLE_URL` and `PIVOTAL_KAGGLE_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | Build and the first two reviewers are measured in the Live record. The last two reviewers: see the note below the table. |
| `one-key` | `omp:openrouter/deepseek/deepseek-v4-flash` | `omp:openrouter/google/gemini-3-flash-preview` | `OPENROUTER_API_KEY` | **UNMEASURED**: omp as a builder has not run in a hosted job, and the OpenRouter review had no credits when it was tried. |
| `claude-sub` | `claude:anthropic/sonnet`, `claude:anthropic/opus` | `omp:google/gemini-3.6-flash`, `omp:openrouter/google/gemini-3-flash-preview` | `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | claude's headless call is **UNMEASURED**. The reviewers are the same as in `free-kaggle`. |
| `free-api` | `pi:google/gemini-3.6-flash` | `omp:groq/openai/gpt-oss-120b` | `GEMINI_API_KEY`, `GROQ_API_KEY` | **UNMEASURED**: both live runs were red (runs 46023438268 and 46030394525). |

**A conflict in the record.** [docs/engines.md](engines.md#open-models-first-what-each-shipped-entry-has-measured) marks `omp:google/gemini-3-flash-preview` and `omp:openrouter/google/gemini-3-flash-preview` as **UNMEASURED** through omp. Its Live record says run 43646262167 gave READY from the first of them. The two statements disagree. The maintainer decides which one stands. This guide does not pick.

### The fallback order

Each tier is walked in order, and the engine runs the first entry it can. An entry is skipped, with a reason, when its secret is not set (`missing secret`), its CLI is not installed (`not installed`), its Kaggle endpoint is down (`endpoint down`) or refused a push (`quota`), or, in review, a provider error was seen on an earlier attempt (`rate-limited`). Each skip prints one line:

```text
fell_back: <skipped entry> → <next entry> (<reason>)
```

Three rules decide the order and the falls:

1. **The same model through another door comes before a different model.** Entries are grouped by model, the group takes the place of its first entry, and the doors keep their listed order inside it. Run this offline, with no keys set:

   ```bash
   PIVOTAL_PRESET_JSON='{"name":"x","tiers":{"build":["pi:kaggle/qwen3.6-35b-a3b"],"review":["omp:groq/openai/gpt-oss-120b","omp:google/gemini-3.6-flash","omp:openrouter/openai/gpt-oss-120b"]}}' python3 -m engine.route --tier review
   ```

   ```text
   fell_back: omp:groq/openai/gpt-oss-120b → omp:openrouter/openai/gpt-oss-120b (missing secret)
   fell_back: omp:openrouter/openai/gpt-oss-120b → omp:google/gemini-3.6-flash (missing secret)
   fell_back: omp:google/gemini-3.6-flash → no_route (missing secret)
   failed: no_route
   ```

   The OpenRouter gpt-oss entry runs before Gemini, because it is the same model as the Groq entry.

2. **The build tier does not fall through on a missing key.** When the first build entry has no secret, the run is red, and no other entry is tried. That is on purpose: a preset that names a key you do not have is misconfigured, and must not degrade quietly. Offline, with no keys set:

   ```bash
   python3 -m engine.route presets/free-kaggle.json --tier build
   ```

   ```text
   red: first entry pi:kaggle/qwen3.6-35b-a3b has no secret: set PIVOTAL_KAGGLE_KEY
   ```

3. **A reviewer that fails on a provider error hands over to the next reviewer.** The review job reads the agent's JSON log. A provider error there, such as a 429 or another 4xx or 5xx status, skips the entry. The build job does not do this: an error from a build agent ends the build. The texts that would move a build to the next entry are not yet measured (`AGENT_SKIP_PATTERNS` in `engine/route.py` is empty).

### The vendor rule

A reviewer must be from a different vendor than the builder. Two checks enforce it:

- **Before a run**, `cross_vendor_problems` requires that every build entry has at least one review entry from another vendor. An entry whose vendor is unknown fails, because no reviewer can be shown to differ.
- **At review time**, the review tier drops every entry from the builder's vendor (`review_chain`), because the builder's own change is what gets reviewed.

A vendor is decided this way:

- `claude` is `anthropic`, always.
- `codex` is `openai`, and `grok` is `xai`.
- `pi` and `omp` take the vendor from the model id. A model id `vendor/model` takes `vendor` when `vendor` is a known one (`openai/gpt-oss-120b` is `openai`, `google/gemini-3.6-flash` is `google`). Otherwise the name's prefix decides: `qwen...` is `alibaba`, `gemma...` is `google`, `deepseek...` is `deepseek`.
- A derivative takes its base model's vendor. A ternary build of Qwen is `alibaba`, so it cannot review a Qwen builder's work.

A preset that breaks the rule fails `--check`:

```bash
PIVOTAL_PRESET_JSON='{"name":"x","tiers":{"build":["pi:kaggle/qwen3.6-35b-a3b"],"review":["omp:openrouter/qwen/qwen3.6-35b-a3b"]}}' python3 -m engine.route --check
```

```text
failed: no review entry outside alibaba for pi:kaggle/qwen3.6-35b-a3b
```

The review tier also drops the builder's vendor when you name one. Offline, with a Groq key set, the three Google entries of `free-kaggle` are dropped for a builder from google, and only the Groq entry is left:

```bash
python3 -m engine.route presets/free-kaggle.json --tier review --builder "omp:google/gemini-3.6-flash"
```

```text
ok: omp:groq/openai/gpt-oss-120b
```

### Check a preset before a run

There are three checks, and they answer different questions.

1. **Offline, the rules.** `python3 -m engine.route presets/free-kaggle.json --check` runs the cross-vendor rule. `python3 -m engine.route presets/free-kaggle.json --tier build` (or `--tier review`) routes the tier with the keys in your environment and prints each fall-through. It prints the secret names only, never a value. For your own preset, put its file in place of `presets/free-kaggle.json`, or set `PIVOTAL_PRESET_JSON` as section 3 shows. Run it from the repo root.
2. **Live, each entry.** `piv preset check NAME` runs the static checks on `presets/<name>.json`, then makes **one provider call per entry** with the one word `ok`. It uses your keys and spends a little of each quota. An answer is "exit 0 with output". The check cannot tell a real answer from an error body that exits 0, so `ok` means the call ran, not that the model is authenticated. An entry whose key is not set makes no call. With no keys set at all, the output is this:

   ```bash
   piv preset check free-kaggle
   ```

   ```text
   failed: pi:kaggle/qwen3.6-35b-a3b: missing secret (set PIVOTAL_KAGGLE_KEY)
   failed: omp:groq/openai/gpt-oss-120b: missing secret (set GROQ_API_KEY)
   failed: omp:google/gemini-3.6-flash: missing secret (set GEMINI_API_KEY)
   failed: omp:google/gemini-3-flash-preview: missing secret (set GEMINI_API_KEY)
   failed: omp:openrouter/google/gemini-3-flash-preview: missing secret (set OPENROUTER_API_KEY)
   failed: preset free-kaggle: 5 entries did not pass
   ```

   `piv preset check` reads `presets/` only. A preset in `PIVOTAL_PRESET_JSON` is checked with the first command.
3. **At the run.** `piv do you/my-app "fix the README typo"` is the only check that runs a build and a review. It is live. Read its report comment for the entries that ran and the fall-throughs.

## 3. Write your own preset

A custom preset is one JSON object in the repo variable `PIVOTAL_PRESET_JSON`. Set the variable and name the preset:

```bash
gh variable set PIVOTAL_PRESET_JSON --repo you/my-app < my-mix.json
piv preset you/my-app my-mix
```

The JSON's `name` must equal the name you set. If it does not, the engine reads `presets/<name>.json` instead, and fails when that file is not there. [docs/EXAMPLES.md](EXAMPLES.md#4-your-own-preset) shows the same flow.

### The schema

The engine refuses any key that is not in this table (`PRESET_KEYS` in `engine/route.py`).

| Key | Required | What it holds |
|---|---|---|
| `name` | yes | The preset's name. It must equal the name in `PIVOTAL_PRESET`. |
| `tiers` | yes | An object with `build` and `review`. Each is a non-empty list of entry strings. |
| `kaggle` | when a `kaggle` entry is used | `{"model": "<catalog model id>"}`. Every `kaggle` entry must name this model. |
| `summary` | no | One line for people. |
| `measured` | no | A list of entries that appear in a tier. It is read by `piv preset check` on shipped presets, and it changes nothing at run time. |
| `lines` | no | A repo's custom build lines. Only `PIVOTAL_PRESET_JSON` may carry them: a file in `presets/` is refused if it does. |

### The entry

An entry is `worker:door/model`, with an optional `@effort`:

```text
claude:anthropic/sonnet
pi:kaggle/qwen3.6-35b-a3b
omp:groq/openai/gpt-oss-120b@high
```

- **The worker** is the CLI: `claude`, `pi` or `omp` are installed. `codex`, `grok`, `phi` and `pi-go` parse, but are not installed. `agy` is refused.
- **The door** is where the call goes, and the secret it needs. A worker may use only the doors `WORKER_DOORS` gives it. `claude` uses `anthropic`, `codex` uses `openai`, `grok` uses `xai`, `phi` uses `anthropic`, `openai` and `google`, and `pi-go` uses `openai` and `openrouter`. `pi` and `omp` may use any door:

  | Door | Secret (any one of the names in the row) |
  |---|---|
  | `anthropic` | `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` |
  | `openai` | `OPENAI_API_KEY` |
  | `xai` | `XAI_API_KEY` |
  | `google` | `GEMINI_API_KEY` |
  | `openrouter` | `OPENROUTER_API_KEY` |
  | `groq` | `GROQ_API_KEY` |
  | `kaggle` | `PIVOTAL_KAGGLE_KEY` (and the endpoint in `PIVOTAL_KAGGLE_URL`) |

- **The model** is what the CLI is given. For `pi` and `omp` the door comes first, so `--model groq/openai/gpt-oss-120b`. For `claude` it is the alias, so `--model sonnet`. The model may use letters, digits and `. _ : / + -`, up to 100 characters.
- **The effort** after `@` is parsed and then not sent. No effort flag is measured for these CLIs, so `@high` changes nothing.

### A worked example per agent

Each example is a preset, with the offline check that proves its rules. Put the JSON in place of the one in the command to test your own.

**`claude` builds, Gemini reviews** (the `claude` row in section 1):

```bash
PIVOTAL_PRESET_JSON='{"name":"my-claude","tiers":{"build":["claude:anthropic/sonnet"],"review":["omp:google/gemini-3.6-flash"]}}' python3 -m engine.route --check
```

```text
ok: every build entry has a review entry from another vendor
```

**`pi` on the Kaggle door, `omp` reviews through Groq** (the measured Kaggle door):

```bash
PIVOTAL_PRESET_JSON='{"name":"my-kaggle","kaggle":{"model":"qwen3.6-35b-a3b"},"tiers":{"build":["pi:kaggle/qwen3.6-35b-a3b"],"review":["omp:groq/openai/gpt-oss-120b"]}}' python3 -m engine.route --check
```

```text
ok: every build entry has a review entry from another vendor
```

**`pi` through Google, `omp` reviews through OpenRouter** (the Google door is **UNMEASURED** for pi):

```bash
PIVOTAL_PRESET_JSON='{"name":"my-google","tiers":{"build":["pi:google/gemini-3.6-flash"],"review":["omp:openrouter/deepseek/deepseek-v4-flash"]}}' python3 -m engine.route --check
```

```text
ok: every build entry has a review entry from another vendor
```

**`omp` on the Kaggle door** (**UNMEASURED**: no job has called omp on the endpoint):

```bash
PIVOTAL_PRESET_JSON='{"name":"my-omp-kaggle","kaggle":{"model":"qwen3.6-35b-a3b"},"tiers":{"build":["omp:kaggle/qwen3.6-35b-a3b"],"review":["omp:groq/openai/gpt-oss-120b"]}}' python3 -m engine.route --check
```

```text
ok: every build entry has a review entry from another vendor
```

**`codex`** (unavailable): `--check` passes a `codex` entry, as shown in section 1, and the run skips it with `not installed`. Do not ship one until section 1's steps are done.

```bash
PIVOTAL_PRESET_JSON='{"name":"my-codex","tiers":{"build":["codex:openai/gpt-5"],"review":["omp:google/gemini-3.6-flash"]}}' python3 -m engine.route --check
```

```text
ok: every build entry has a review entry from another vendor
```

**Refusals the check makes**, each with the message it prints:

```bash
PIVOTAL_PRESET_JSON='{"name":"x","tiers":{"build":["agy:google/gemini-3.8-flash"],"review":["omp:groq/openai/gpt-oss-120b"]}}' python3 -m engine.route --check
```

```text
failed: bad preset: unknown worker 'agy' in 'agy:google/gemini-3.8-flash'
```

```bash
PIVOTAL_PRESET_JSON='{"name":"x","kaggle":{"model":"qwen3.6-35b-a3b"},"tiers":{"build":["pi:kaggle/gemma-4-26b-a4b"],"review":["omp:groq/openai/gpt-oss-120b"]}}' python3 -m engine.route --check
```

```text
failed: bad preset: pi:kaggle/gemma-4-26b-a4b is not the preset's kaggle.model 'qwen3.6-35b-a3b'
```

To use one, set it on the repo as section 3 shows, then run `piv do` on an issue. That run is the live check.

## 4. Kaggle models

The `kaggle` door serves one open model, on the two T4 GPUs of one Kaggle session, through an ngrok domain. The catalog says which models exist and what was measured. The serve notebook is rendered from it. Nothing here runs a model; the code that does is in `kaggle/` and `spikes/`.

### 4.1 The catalog

`kaggle/catalog.json` holds these sections. The section a candidate sits in is its shape.

| Section | What it holds | Can a preset name it? |
|---|---|---|
| `single_model_both_t4` | **split**: one model across both T4s. The served shape. | Yes, if its status is `partial` or `measured`. |
| `single_model_one_t4` | **single**: one model on one T4. Empty today. | No. The render refuses a single shape. |
| `two_small_models` | **duo**: two models, one per T4, behind a proxy. Candidate S, unmeasured. | No. No duo can be served. |
| `open_candidates` | Candidates D to G: ids only. Nothing was run, and no serve configuration exists. | No. |
| `probe_candidates` | Candidates P1 to P6, the probe order for the owner's runs. Unmeasured. | No, until a probe result exists and the model is in a served list. |
| `probes` | The probe results. Empty today. | No. A result backs a `measured` status; it is not a model. |

The served candidates today:

| Candidate | sysop id | Status | Served as |
|---|---|---|---|
| A | `qwen3.6-35b-a3b` | `partial` | 2 slots of 32768 tokens each |
| B | `qwen3.8-27b` | `partial` | 2 slots of 16384 tokens each |
| C | `gemma-4-26b-a4b` | `partial` | 2 slots of 16384 tokens each |

The probe candidates, as the catalog holds them:

| Probe | sysop id | Shape |
|---|---|---|
| P1 | `bonsai-2-27b` | single |
| P2 | `gemma-4-26b-a4b-ud-iq4-xs` | single |
| P3 | `mellum-2.1-12b-a2.5b-thinking-q4km` | single |
| P4 | `lfm2.5-24b-a2b-q4-0` | single |
| P5 | `laguna-xs-2.1-q4km` | split |
| P6 | `qwen3.8-27b-ud-iq4-xs` | split |

Every candidate is `unmeasured` except A, B and C, which are `partial`. The render reads the three served lists, and the `probes` list when a candidate is `measured`. The probe candidates are read by the probe.

### 4.2 The three shapes

- **split** (one model across both T4s) renders. It is the one shape the notebook serves.
- **single** (one model on one T4) is refused:

  ```text
  render: <id> has shape single: the serve notebook renders split candidates only (one model across both T4s)
  ```

- **duo** (two models, one per T4) is code only. Nothing is measured, and no preset can name one: a duo's model id is refused the same way, with `(a duo waits for kaggle-duo-serve)`. A duo renders only from a measured record in a `duo` list, which the catalog does not have yet. Asked for one, the render says:

  ```bash
  python3 kaggle/render.py --duo my-duo
  ```

  ```text
  render: my-duo is not in the catalog's duo records
  ```

### 4.3 How a preset names a Kaggle model

- A preset names one `kaggle.model`, and every `kaggle` entry must use it. A second model is refused (the message is in section 3).
- The id is lowercase letters, digits, `.`, `_` and `-`, up to 64 characters.
- `models-up` runs one Kaggle session for every repo that needs it, and pushes the notebook that `kaggle/render.py` renders for that model.

### 4.4 What MEASURED means before a preset may name a model

Two different things are called measured, and the code treats them differently.

- **The probe's MEASURED.** A candidate's status is `measured` only when a complete probe result for it exists, carries its Kaggle run id, and was made with the llama.cpp commit that `kaggle/pins.json` pins (`measured_problems` in `kaggle/probes.py`). Every field of the status must be filled: quant, context, VRAM, tok/s, time to healthy, the date and the vendor. A field is not filled from a guess.
- **What a preset may name.** The render takes the model from a served list, and it accepts `partial` and `measured`. It refuses `unmeasured` (`test/test_presets.py` holds the shipped presets to this). So **a preset can name a `partial` model today**. `free-kaggle` names candidate A, which is `partial`: its time to healthy was measured, its speed was not.

If you want the probe's MEASURED to be required before a preset may name a model, that is a change in `kaggle/render.py` (`spec_for`), not in this guide. This guide does not claim the stronger rule, because the code does not enforce it.

### 4.5 The render check

`kaggle/render.py` renders the serve notebook for one catalog model. It is the same notebook `models-up` pushes, so rendering is the check before a live run:

```bash
python3 kaggle/render.py --model qwen3.6-35b-a3b > serve.ipynb
```

It writes the notebook and exits 0. It refuses, with exit 2 and one line on stderr, when the model is not a served candidate:

```bash
python3 kaggle/render.py --model mellum-2.1-12b-a2.5b-thinking
```

```text
render: mellum-2.1-12b-a2.5b-thinking is not in the catalog's candidates (gemma-4-26b-a4b, qwen3.6-35b-a3b, qwen3.8-27b)
```

That list is the served set. A probe candidate and an open candidate are refused by the same line. A null pin refuses the render as well: the message names it, for example `pin model_revisions.<id> is null in kaggle/pins.json`. The shipped `kaggle/pins.json` has the revisions of the three served models, and null for the probe candidates.

### 4.6 Add and test a new open model

This is the walkthrough for a model that is not in the served set. You need, from the owner: the sysop id for the model, the Hugging Face repo and the GGUF file, the file's byte size, and the commit sha of the revision you will pin. Use only the id you were given. The steps are in order, and each names its check.

**Step 1: the probe candidate.** Add an object at the end of `probe_candidates` in `kaggle/catalog.json`. Use the next name (P7) and the next `order`:

```json
{
  "candidate": "P7",
  "order": 7,
  "model_id": "<sysop id from the owner>",
  "family": "<architecture and size, as the model card states them>",
  "vendor": "<vendor of the base model>",
  "vendor_source": "<where the vendor comes from>",
  "model": "<owner>/<repo>/<file>.gguf",
  "quant": "<quant, from the file name>",
  "bytes": 0,
  "shape": "<single or split>",
  "licence": "<licence, from the model card>",
  "status": "unmeasured",
  "kaggle_run_id": null,
  "revision_seen": {"repo": "<owner>/<repo>", "sha": "<40-character commit sha>", "read": "<date and where you read it>"},
  "notes": "<what the probe should watch>"
}
```

A derivative takes its base model's vendor, so a quantised build of a Qwen model is `alibaba`. `test/test_catalog.py` pins the six candidates by name, order, file and size. Adding P7 changes that module's expected values, so update them there in the same change.

**Step 2: the pin.** In `kaggle/pins.json`, add the id to `model_revisions` with the 40-character commit sha of the revision. The keys of `model_revisions` must equal the served ids and the probe ids, and `test/test_catalog.py` checks that.

**Step 3: the llama.cpp build.** The probe runs only on the pinned llama.cpp commit. The build below is the one the serve notebook makes (`kaggle/serve.ipynb.tmpl`), with the same cmake flags. The notebook fetches the archive itself; here it is a `curl` download:

```bash
curl -L -o llama.cpp.tar.gz https://github.com/ggml-org/llama.cpp/archive/8642541b255bfb5dc39cd351a178be09013a55d6.tar.gz
sha256sum llama.cpp.tar.gz
tar -xzf llama.cpp.tar.gz
cmake -S llama.cpp-8642541b255bfb5dc39cd351a178be09013a55d6 -B llama.cpp-8642541b255bfb5dc39cd351a178be09013a55d6/build -DGGML_CUDA=ON -DGGML_CUDA_NO_VMM=ON -DBUILD_SHARED_LIBS=OFF -DCMAKE_CUDA_ARCHITECTURES=75 -DLLAMA_CURL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs
cmake --build llama.cpp-8642541b255bfb5dc39cd351a178be09013a55d6/build --target llama-server -j 4
```

The hash the `sha256sum` line prints must equal `llama_cpp.sha256` in `kaggle/pins.json`. A different hash means the archive is not the pinned one, so do not build from it. The binary is `llama.cpp-8642541b255bfb5dc39cd351a178be09013a55d6/build/bin/llama-server`.

**Step 4: the file.** Download the GGUF at the revision you pinned, and check its size against the catalog's `bytes`. The probe refuses a file whose name or size differs from the catalog's:

```bash
stat -c %s <file>.gguf
```

**Step 5: the probe.** Run it in one Kaggle GPU session. The repo ships no probe notebook: the session is yours to start. The command is **live**, and it starts a server on the GPUs:

```bash
python3 spikes/kaggle_probe.py probe --candidate P7 --gguf <file>.gguf --llama-server llama.cpp-8642541b255bfb5dc39cd351a178be09013a55d6/build/bin/llama-server --run-id <kaggle run id> --out result.json
```

Its three outcomes are these, from `probe_main`:

```text
probe P7: complete, largest per-slot context <N>
```

Exit 0. The result is written to `result.json`.

```text
probe P7: failed at <step>
```

Exit 1, on stderr. `result.json` is still written, with `status` set to `failed` and the step named.

```text
probe stopped before a result was written: <reason>
```

Exit 2, on stderr. Nothing is written. A llama-server that is not the pinned build, a file that is not the catalog's, or a malformed run id stops the probe this way.

A complete result holds the time to healthy, the largest per-slot context that started, the VRAM each GPU peaked at, tok/s at 1, 2 and 4 concurrent requests, prompt tok/s at about 8192 and 32768 prompt tokens, one tool call, the engine's verdict format and a README edit. The probe writes no cost. [docs/engines.md](engines.md#how-the-probe-takes-the-numbers) has the owner's estimate of the GPU time one candidate takes.

**Step 6: the result.** Put the whole `result.json` in the `probes` list of `kaggle/catalog.json`. Then set P7's `status` to `measured` and its `kaggle_run_id` to the run id the result carries. `kaggle/probes.py` refuses `measured` without a complete result that has that run id and the pinned commit. Record the run in the Live record of [docs/engines.md](engines.md#live-record).

**Step 7: the served entry.** A probe candidate is not a served model. Add an entry to `single_model_both_t4` with `"shape": "split"`, the same `model` file, the sysop id, `vendor`, `family`, `status`, and a `serve` object:

```json
{
  "candidate": "<letter>",
  "shape": "split",
  "family": "<architecture and size>",
  "status": "<partial or measured>",
  "vendor": "<vendor>",
  "vendor_source": "<where the vendor comes from>",
  "model": "<owner>/<repo>/<file>.gguf",
  "quant": "<quant>",
  "context": null,
  "vram_gb": null,
  "tok_s": null,
  "time_to_healthy_s": null,
  "measured_on": "<YYYY-MM-DD>",
  "sysop_model_id": "<model id>",
  "notes": "<what was measured, and with which configuration>",
  "serve": {
    "slots": 2,
    "ctx": 32768,
    "flags": ["-ngl", "99", "--split-mode", "layer", "--flash-attn", "on", "-ctk", "q8_0", "-ctv", "q8_0"],
    "source": "<where these flags were measured>"
  }
}
```

Every `null` the status needs must be filled before the render passes. The rules `kaggle/render.py` applies to this entry:

- `serve.ctx` must be at least 16384 tokens per slot. Below that, the render refuses: the first agent request is about 1600 tokens of system prompt before the task.
- `serve.flags` may not set `-m`, `--host`, `--port`, `--parallel`, `-c`, `--api-key-file`, `--metrics`, `--jinja` and the other flags the notebook sets itself.
- `partial` needs `model`, `sysop_model_id`, `time_to_healthy_s`, `measured_on` and `vendor`. `measured` needs those and also `quant`, `context`, `vram_gb` and `tok_s`.
- `context`, when set, must equal `serve.ctx` times `serve.slots`.

**Step 8: the render check.** The model is now served, so the render must pass:

```bash
python3 kaggle/render.py --model qwen3.6-35b-a3b > serve.ipynb
```

It exits 0 and writes the notebook. Use the id of your own model in place of `qwen3.6-35b-a3b`. If it exits 2 with a line that names a null pin or a bad field, fix that field and render again.

**Step 9: a preset.** Name the model in a custom preset, with every Kaggle entry using the same id. The example below uses a served id, so it runs as written; put your own id in its place for your model:

```bash
PIVOTAL_PRESET_JSON='{"name":"my-new-model","kaggle":{"model":"qwen3.6-35b-a3b"},"tiers":{"build":["pi:kaggle/qwen3.6-35b-a3b"],"review":["omp:groq/openai/gpt-oss-120b"]}}' python3 -m engine.route --check
```

```text
ok: every build entry has a review entry from another vendor
```

Then set it on the repo and file a run on an issue you do not mind spending on. This is **live**: it starts the Kaggle session and spends your quota.

```bash
piv preset you/my-app my-new-model
piv do you/my-app "fix the README typo"
```

### 4.7 The six candidates, in probe order

Six open models are the candidates for the two T4s. The catalog holds them as probe candidates P1 to P6. Four of them are also open candidates: Mellum is D, LFM2.5 is E, Laguna is F and Bonsai is G. Gemma (P2) and Qwen3.8 (P6) are probe candidates only. Every value in the table is read from `kaggle/catalog.json`, and each candidate is **UNMEASURED**: its status is `unmeasured` and its `kaggle_run_id` is null, until a complete probe result for it is in the catalog's `probes`.

| Probe | sysop id | Vendor | File (Hugging Face repo and file) | Bytes | Shape | Licence | Status |
|---|---|---|---|---|---|---|---|
| P1 | `bonsai-2-27b` | alibaba | prism-ml/Ternary-Bonsai-2-27B-gguf/Ternary-Bonsai-2-27B-Q2_0.gguf | 7,626,008,928 | single | apache-2.0 | `unmeasured` |
| P2 | `gemma-4-26b-a4b-ud-iq4-xs` | google | unsloth/gemma-4-26B-A4B-it-GGUF/gemma-4-26B-A4B-it-UD-IQ4_XS.gguf | 13,597,177,568 | single | apache-2.0 | `unmeasured` |
| P3 | `mellum-2.1-12b-a2.5b-thinking-q4km` | jetbrains | JetBrains/Mellum2.1-12B-A2.5B-Thinking-GGUF/Mellum2.1-12B-A2.5B-Thinking-Q4_K_M.gguf | 8,071,295,264 | single | apache-2.0 | `unmeasured` |
| P4 | `lfm2.5-24b-a2b-q4-0` | liquid | LiquidAI/LFM2.5-24B-A2B-GGUF/LFM2.5-24B-A2B-Q4_0.gguf | 13,578,190,912 | single | other (LFM Open License 1.0, custom: read it before any commercial use) | `unmeasured` |
| P5 | `laguna-xs-2.1-q4km` | poolside | poolside/Laguna-XS-2.1-GGUF/Laguna-XS-2.1-Q4_K_M.gguf | 20,274,300,032 | split | openmdw-1.1 | `unmeasured` |
| P6 | `qwen3.8-27b-ud-iq4-xs` | alibaba | unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-IQ4_XS.gguf | 14,352,911,264 | split | apache-2.0 | `unmeasured` |

The bytes are the catalog's `bytes` field, the size of the file the probe refuses if it differs. The probe order is the table's order, which is the catalog's `order`: P1 first, then P2 to P6, one Kaggle session each. A **duo probe** comes after them, of the best measured pair. It is not built: `spikes/kaggle_probe.py probe` takes one `--candidate`, the catalog has no duo probe candidate, and the render refuses a duo (section 4.2).

The catalog's notes on each candidate, which the probe will test:

- **P1, Bonsai.** A ternary 2-bit build of Qwen3.8-27B. It needs llama.cpp b11556 or later for `Q2_0`; the pinned build b11960 is later. The vendor is alibaba because it is a quantised derivative (the vendor rule in section 2). The model card's quality claim is the vendor's, not ours.
- **P2, gemma.** 13.6 GB on a 16 GB T4 leaves little room for the KV cache, so the probe finds the largest context that starts. This is not the served candidate C, which is Google's QAT file.
- **P3, Mellum.** The architecture is named in b11960. Its thinking output makes the verdict-format test the one that matters most.
- **P4, LFM2.5.** The architectures `lfm2` and `lfm2moe` are in b11960. It is tight on one T4 at Q4_0. Read its licence before any commercial use.
- **P5, Laguna.** It is split across both T4s. Its size is 33B total, with the active count unconfirmed, and its training for agentic software engineering is a vendor claim. Its free OpenRouter ids ended on 2026-10-31.
- **P6, Qwen3.8 at IQ4_XS.** It is dense and slower, and split here to compare with P1. The served candidate B pins an older revision of the same repo, so the revision here is not the served one.

Each `revision_seen` sha in the catalog is what Hugging Face showed on 2026-11-24. It is for the owner to check, not a pin. The `model_revisions` for P1 to P6 in `kaggle/pins.json` are null, and a null pin refuses the render, so the live probe confirms each revision before it is pinned (section 4.6, step 2).

The duo pairings are two candidates on one T4 each, one building and one reviewing. Each pairing has two vendors, so the vendor rule holds in both directions:

| Pairing | Builds (one T4) | Reviews (one T4) | Vendors | Status |
|---|---|---|---|---|
| Bonsai and gemma | P1, `bonsai-2-27b` | P2, `gemma-4-26b-a4b-ud-iq4-xs` | alibaba and google | **UNMEASURED**; no duo is served |
| Mellum and LFM2.5 | P3, `mellum-2.1-12b-a2.5b-thinking-q4km` | P4, `lfm2.5-24b-a2b-q4-0` | jetbrains and liquid | **UNMEASURED**; no duo is served. Either order is possible. |

A duo cannot be written as a preset today. A preset names one `kaggle.model`, and every `kaggle` entry must name it (section 3). Two models on two T4s need a duo serve, which does not exist yet: the catalog's candidate S says so, and the render refuses a duo (section 4.2).

### 4.8 Newer models

> **Marked place: owner to supply.** The six candidates in section 4.7 are the list, and no id is asked for beyond it. A model that is not in the catalog is named by its owner: the sysop id, the Hugging Face repo and file, the byte size and the revision, then the steps in section 4.6. Nothing is added here until that id is supplied.

## 5. Test matrix

Each row is one agent, model and role, with one command, the result it should give, and where the result goes. The commands are real, and every one parses or runs under the docs gate. A row marked **live** spends a provider call or a Kaggle session.

The results go to the Live record of [docs/engines.md](engines.md#live-record) through the maintainer: send the run link or the `result.json` and the maintainer writes the row. A local check goes nowhere.

| Agent, model, role | Command | Expected result | Where the result goes |
|---|---|---|---|
| `pi`, `kaggle/qwen3.6-35b-a3b`, build (`free-kaggle`) | **live** `piv preset check free-kaggle` | the line `ok: pi:kaggle/qwen3.6-35b-a3b answered` | the free-kaggle build row |
| `omp`, `groq/openai/gpt-oss-120b`, review (`free-kaggle`) | **live** `piv preset check free-kaggle` | the line `ok: omp:groq/openai/gpt-oss-120b answered` | the free-kaggle review row |
| `omp`, `google/gemini-3.6-flash`, review (`free-kaggle`, `claude-sub`) | **live** `piv preset check free-kaggle` | the line `ok: omp:google/gemini-3.6-flash answered` | the review row for this model |
| `omp`, `google/gemini-3-flash-preview`, review (`free-kaggle`) | **live** `piv preset check free-kaggle` | the line `ok: omp:google/gemini-3-flash-preview answered` | the conflict note in section 2 |
| `omp`, `openrouter/google/gemini-3-flash-preview`, review (`one-key`, `free-kaggle`, `claude-sub`) | **live** `piv preset check one-key` | the line `ok: omp:openrouter/google/gemini-3-flash-preview answered` | the one-key review row |
| `omp`, `openrouter/deepseek/deepseek-v4-flash`, build (`one-key`) | **live** `piv do you/my-app "fix the README typo"` | a run that ends `ready for you`, `draft` or `failed`, with its report comment naming the build entry and any fall-through | the one-key build row, as a full run, whichever way it ended |
| `claude`, `sonnet`, build (`claude-sub`) | **live** `piv preset check claude-sub` | the line `ok: claude:anthropic/sonnet answered` | the claude-sub build row |
| `pi`, `google/gemini-3.6-flash`, build (`free-api`) | **live** `piv preset check free-api` | the line `ok: pi:google/gemini-3.6-flash answered` | the free-api build row |
| `omp`, `groq/openai/gpt-oss-120b`, review (`free-api`) | **live** `piv preset check free-api` | the line `ok: omp:groq/openai/gpt-oss-120b answered` | the free-api review row |
| every shipped preset, the rules | `python3 -m engine.route presets/free-api.json --check` (repeat for each preset) | `ok: every build entry has a review entry from another vendor`, exit 0 | nowhere: a local check |
| Kaggle, `qwen3.6-35b-a3b` (served), build | `python3 kaggle/render.py --model qwen3.6-35b-a3b > serve.ipynb` | exit 0, and the notebook written | nowhere: models-up pushes this notebook on a run |
| Kaggle, `P1` (`bonsai-2-27b`), probe | **live** `python3 spikes/kaggle_probe.py probe --candidate P1 --gguf <file>.gguf --llama-server <binary> --run-id <kaggle run id> --out result.json` | `probe P1: complete, largest per-slot context <N>`, exit 0 | the probe row, and `result.json` into the catalog |
| Kaggle, `P2` (`gemma-4-26b-a4b-ud-iq4-xs`), probe | **live** `python3 spikes/kaggle_probe.py probe --candidate P2 --gguf <file>.gguf --llama-server <binary> --run-id <kaggle run id> --out result.json` | `probe P2: complete, largest per-slot context <N>`, exit 0 | the probe row, and `result.json` into the catalog |
| Kaggle, `P3` (`mellum-2.1-12b-a2.5b-thinking-q4km`), probe | **live** `python3 spikes/kaggle_probe.py probe --candidate P3 --gguf <file>.gguf --llama-server <binary> --run-id <kaggle run id> --out result.json` | `probe P3: complete, largest per-slot context <N>`, exit 0 | the probe row, and `result.json` into the catalog |
| Kaggle, `P4` (`lfm2.5-24b-a2b-q4-0`), probe | **live** `python3 spikes/kaggle_probe.py probe --candidate P4 --gguf <file>.gguf --llama-server <binary> --run-id <kaggle run id> --out result.json` | `probe P4: complete, largest per-slot context <N>`, exit 0 | the probe row, and `result.json` into the catalog |
| Kaggle, `P5` (`laguna-xs-2.1-q4km`), probe | **live** `python3 spikes/kaggle_probe.py probe --candidate P5 --gguf <file>.gguf --llama-server <binary> --run-id <kaggle run id> --out result.json` | `probe P5: complete, largest per-slot context <N>`, exit 0 | the probe row, and `result.json` into the catalog |
| Kaggle, `P6` (`qwen3.8-27b-ud-iq4-xs`), probe | **live** `python3 spikes/kaggle_probe.py probe --candidate P6 --gguf <file>.gguf --llama-server <binary> --run-id <kaggle run id> --out result.json` | `probe P6: complete, largest per-slot context <N>`, exit 0 | the probe row, and `result.json` into the catalog |
| phi, `pulseaiclub/phi`, not installed (section 1) | `bash spikes/headless_probe.sh phi <outdir>` | with `phi` on PATH: `phi binary=<path>`, and `<outdir>` holds its version, `--help` text and unknown-flag output. Without it: `phi: not installed`, exit 0 | the phi row in docs/engines.md, after the probe and one hosted call |

A `piv preset check` row needs the keys of every entry in that preset, or its missing ones fail with `missing secret`. A live row that fails on a missing secret has not tested the model.

## 6. What is UNMEASURED today

Each item is a real gap in the record, not a guess. The last column is the one command that measures it.

| Item | Why it is UNMEASURED | The one-line way to measure it |
|---|---|---|
| omp as a builder (`one-key`) | omp has run only as a reviewer in a hosted job. A build changes files. | **live** `piv preset you/my-app one-key`, then `piv do you/my-app "fix the README typo"` |
| omp on the Kaggle door | no job has called omp on the endpoint | **live** set a custom preset with `omp:kaggle/qwen3.6-35b-a3b` (section 3), then `piv do` |
| claude's headless call in a hosted job | the install is measured; the call is not | **live** `piv preset check claude-sub` |
| pi through Google (`free-api`) | both live runs were red | **live** `piv preset check free-api`, then `piv do` |
| one-key review through OpenRouter | no OpenRouter credits when it was tried | **live** `piv preset check one-key` |
| the served speed of candidates A, B and C | the tok/s figures are sysop's from 2026-10-06, not from this repo's probe | add the same model file as a probe candidate (section 4.6), then run the probe |
| a duo of two models on two T4s | code only; no probe runs two models | none: a duo probe is not built, and the render refuses a duo until a measured record exists |
| the six candidates, P1 to P6 (section 4.7) | none is measured; none of the six revisions is pinned (`model_revisions` is null) | one live probe each: the `P1` to `P6` rows of section 5 |
| codex and grok | not measured (section 1) | the steps in section 1 |
| phi and pi-go (section 1, candidate agents) | not installed, no pin in `workers`, no hosted call | the agent-install-probe workflow once its asset pattern is set, then the steps in section 1, candidate agents |
| the effort after `@` | parsed, never sent: no effort flag is measured | none: it is not sent, so there is nothing to measure |

## Related

- [docs/engines.md](engines.md): the Live record, the install measurements and the candidates. The source of truth.
- [docs/QUICKSTART.md](QUICKSTART.md): the first run, with the free preset.
- [docs/ARCHITECTURE.md](ARCHITECTURE.md#add-a-preset): the short form of "add a preset" and "add an agent".
- [docs/EXAMPLES.md](EXAMPLES.md#4-your-own-preset): your own preset, with a Claude reviewer.
- [docs/SECURITY.md](SECURITY.md#secrets): which secrets go on which repo.
