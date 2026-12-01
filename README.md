# Pivotal ⚡

Label an issue. Free open models on Kaggle build it, a model from another vendor reviews it, your tests gate it, and you say "land". No server, no database, nothing to run on your computer.

## Use this template

[Use this template](https://github.com/0xctx/pivotal-starter) gives you a repo with the caller, an issue form and a check. Setup is in the browser, except one terminal command for a second repo that shares a Kaggle account. That path is by inspection, not yet run live: [the Quickstart](docs/QUICKSTART.md#the-browser-first-path-no-terminal-step) has the steps.

## Try it

```bash
gh extension install 0xctx/gh-piv
piv init you/my-app --check 'npm test'   # once per repo
piv do you/my-app "add CSV export"       # or label any issue `pivotal`
piv land you/my-app                      # or comment /pivotal land
piv now --owner you                      # what is running, ready and landed today
```

## Free, and the catch

You need a GitHub repo with Actions on. The free path uses a Kaggle GPU for building and free reviewer keys (Groq, Gemini). Open models come first; Claude is optional and paid. There is also a one-key path through OpenRouter, with no Kaggle.

- **Your Kaggle keys stay on your repos.** Pivotal leaves them off a repo you do not own, unless you pass a flag to override that ([Security](docs/SECURITY.md)).
- **Free tiers rate-limit.** A limited review falls through to the next reviewer. With none left, the run stops and nothing lands.
- **Free reviewers may see your code.** Google may use what Gemini's free tier receives to improve its products, and people may read it. Groq's data policy is not confirmed yet ([the model table](docs/engines.md)).

## Status

Version 1. Proven live on the free-kaggle preset: run 43711778363 built a labelled issue on a Kaggle GPU, reviewed it with a free reviewer, and published a ready pull request with its check passing. `piv land` then merged it.

Not proven live yet: landing after the base moved, the incident and event triggers, the self-hosted runners, and a review run on the one-key preset. The run ids are in [the live record](docs/engines.md#live-record).

## Badge

Paste this into your README, with `OWNER/REPO` replaced by yours:

```markdown
![landed by Pivotal](https://img.shields.io/github/issues-search/OWNER/REPO?query=label%3Apivotal%3Alanded&label=landed%20by%20Pivotal)
```

## Docs

[Walkthrough](docs/WALKTHROUGH.md) · [Quickstart](docs/QUICKSTART.md) · [Models](docs/MODELS.md) · [Concepts](docs/CONCEPTS.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Reference](docs/REFERENCE.md) · [Security](docs/SECURITY.md) · [Agent](docs/AGENT.md)
