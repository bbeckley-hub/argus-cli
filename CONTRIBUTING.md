# Contributing to ARGUS-CLI

Thanks for your interest in ARGUS-CLI. This document covers everything you need to know to contribute — from filing a good bug report to adding a new ESKAPE species.

ARGUS-CLI is a **thin orchestrator** over independent species CLIs (SAURUS, ECLIPSE, PSEUDA, ABYSS, …). It does not bundle data. That shapes what contributions look like here, so please read the [what goes where](#what-goes-where) section before opening a PR.

---

## Table of contents

- [Code of Conduct](#code-of-conduct)
- [What goes where](#what-goes-where)
- [Reporting bugs](#reporting-bugs)
- [Suggesting features](#suggesting-features)
- [Development setup](#development-setup)
- [Making changes](#making-changes)
- [Adding a new species](#adding-a-new-species)
- [Testing](#testing)
- [Coding style](#coding-style)
- [Commit messages](#commit-messages)
- [Pull request process](#pull-request-process)
- [Release process (maintainers)](#release-process-maintainers)

---

## Code of Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By participating, you agree to uphold its terms. Report unacceptable behaviour to **brownbeckley94@gmail.com**.

---

## What goes where

Before you file an issue or open a PR, figure out which repo it belongs in. ARGUS-CLI is only one piece.

| If you found a bug in… | File it here? | Or in the species repo? |
|---|---|---|
| `argus` command itself (dispatch, install, init, doctor, list) | ✅ this repo | |
| Species typo tolerance, flag promotion, installer detection | ✅ this repo | |
| Species registry (a species' name, distribution, console script) | ✅ this repo | |
| `eclipse --st 131 --count` returns the wrong number | | ✅ [eclipse-cli](https://github.com/bbeckley-hub/eclipse-cli) |
| `saurus` mis-parses an SCCmec type | | ✅ [saurus-cli](https://github.com/bbeckley-hub/saurus-cli) |
| `pseuda` gene filter matches the wrong alleles | | ✅ [pseuda-cli](https://github.com/bbeckley-hub/pseuda-cli) |
| Missing gene in a species catalogue | | ✅ species repo (it's a data-bundle issue) |
| The ECLIPSE data bundle is missing a genome | | ✅ [argus-data](https://github.com/bbeckley-hub/argus-data) |

**Rule of thumb:** if the problem survives when you bypass ARGUS and run `eclipse --st 131 --count` (or `saurus ...`) directly, it belongs in the species repo. If `argus eclipse --st 131 --count` behaves differently from `eclipse --st 131 --count`, it belongs here.

When in doubt, file it here and we'll help route it.

---

## Reporting bugs

Use the [issue tracker](https://github.com/bbeckley-hub/argus-cli/issues) with the **bug report** template. A good bug report includes:

1. **What you ran** — the exact `argus` command line
2. **What you expected** — one sentence
3. **What happened** — the actual output (paste, don't screenshot)
4. **`argus version`** — full output, so we know the ARGUS-CLI version and every installed species' version
5. **`argus doctor`** — full output, so we see your Python, installer, and per-species state
6. **Your environment** — OS and Python version

The `argus doctor` output answers most "is it installed correctly?" questions in one paste. If you skip it, we'll ask for it anyway — save the round-trip.

### Security

Do **not** file security issues as public GitHub issues. Email **brownbeckley94@gmail.com** with a description and reproduction; we'll respond within 72 hours.

### Minimal reproduction

If you can reproduce the bug in a fresh environment, that's worth ten times more than a well-written description. Try:

```bash
python -m venv /tmp/argus-bug-repro
source /tmp/argus-bug-repro/bin/activate
pip install argus-cli
argus install eclipse
# now run the failing command
```

If the bug only reproduces in your regular environment, mention what's different — pre-installed species, a custom `ECLIPSE_DATA_DIR`, a conda env vs pip, etc.

---

## Suggesting features

Open an issue with the **feature request** template. Describe:

1. **The use case** — what workflow are you trying to support?
2. **The proposed interface** — what would the command look like? (`argus <something> <args>`)
3. **Alternatives considered** — did you try doing it with existing flags?

We tend to accept features that:

- Add a **new species** (following the [adding-a-species](#adding-a-new-species) pattern)
- Extend an existing command in a **backwards-compatible** way
- Improve **diagnostics** (`doctor`, `list`, error messages)

We tend to decline features that:

- Bundle data into the argus-cli wheel (breaks the thin-orchestrator model)
- Duplicate functionality already in a species CLI
- Add network calls beyond `argus install` / `argus init`
- Hard-pin a species CLI to a specific version (breaks the independent-update model)

---

## Development setup

```bash
# Fork, clone
git clone https://github.com/<your-username>/argus-cli.git
cd argus-cli

# Editable install
pip install -e .

# Check it works
argus version
argus help
```

The editable install means changes to `argus_cli.py` take effect immediately — no reinstall needed.

### Optional: install species CLIs for integration testing

The ARGUS test suite has two parts:

- **Unit tests** — test the orchestrator's own logic (registry, dispatch, installer detection, typo tolerance, version comparison). These run without any species CLI installed
- **Integration tests** — dispatch a real command to a real species CLI and verify the answer. These need the species installed

For most work, unit tests are sufficient. If your change affects dispatch or species-version compatibility, install the affected species:

```bash
argus install eclipse                 # one species
argus install --all                   # all four released
```

---

## Making changes

### Workflow

1. **Open an issue first** for anything beyond a trivial fix. It saves you from writing 200 lines that get rejected for being out of scope
2. **Fork** the repo
3. **Branch** from `main`: `git checkout -b fix/sars-typo` or `feat/cross-species-query`
4. **Make changes** — small, focused commits
5. **Test** — see [Testing](#testing)
6. **Update the CHANGELOG** — add an entry under `[Unreleased]`
7. **Open a PR** — see [Pull request process](#pull-request-process)

### Small changes worth doing without an issue

- Typo fixes in `README.md`, `CHANGELOG.md`, or help text
- Adding a species typo alias to `SPECIES_ALIASES` (e.g. someone reported `argus sarrus`)
- Fixing a docstring typo
- Adding a `FUN_FACTS` entry or a quote

### Changes that need an issue first

- Anything that changes a command's output format (affects downstream parsers)
- Anything that changes how `argus install` / `argus init` behaves
- Adding a new top-level command
- Adding a species to `SPECIES_REGISTRY`
- Changing the `min_version` of any species

### Changes that need a design discussion before code

- Cross-species query mode (`argus --amr blaKPC --count` running across all installed species)
- Any change to the thin-orchestrator architecture (bundling data, bundling shared logic, etc.)
- Docker image strategy (bundled vs per-species vs dispatcher)

---

## Adding a new species

When a new species CLI is released (KLEOS, EMPIRE, ENTROPY, or an outside species), integrating it into ARGUS is a small, well-defined change:

### Step 1 — Add to `SPECIES_REGISTRY`

In `argus_cli.py`, add an entry to `SPECIES_REGISTRY`:

```python
"kleos": {
    "name": "KLEOS",
    "pathogen": "Klebsiella pneumoniae",
    "pathogen_short": "K. pneumoniae",
    "distribution": "kleos-cli",
    "console_script": "kleos",
    "emoji": "🏆",
    "status": "released",           # flip from "planned" when it ships
    "repo": "https://github.com/bbeckley-hub/kleos-cli",
    "web": "https://argus-db.org/kleos/",
    "min_version": "0.1.0",
},
```

### Step 2 — Add typo aliases

Add ~3–5 aliases to `SPECIES_ALIASES` for likely misspellings:

```python
"cleos": "kleos", "kleo": "kleos", "kleops": "kleos",
```

The `difflib` fuzzy matcher handles single-edit typos automatically; the alias table is for common multi-edit typos.

### Step 3 — Add to `SPECIES_WEB_MAP`

```python
"kleos": "https://argus-db.org/kleos/",
```

### Step 4 — Add to `EXAMPLES_GALLERY` (via `cmd_examples`)

In `cmd_examples()`, add a `KLEOS — K. pneumoniae` block to the gallery with 3–4 realistic example commands. Use the same formatting as the other species.

### Step 5 — Add to the species registry in the CHANGELOG

Under `[Unreleased]` → `### Planned`, remove the species from the planned list, and add an entry to `### Added` noting the integration. Commit the species version bump in the CHANGELOG.

### Step 6 — Test

```bash
# Install the species
argus install kleos

# Verify dispatch works
argus kleos --help
argus kleos <some-real-query> --count

# Verify typo tolerance
argus cleos <some-real-query> --count
```

### Step 7 — Update README

Change the species table row from "planned" to "released". Update the "four live species" → "five live species" headline.

---

## Testing

### What to test

Before opening a PR, run through these checks manually:

```bash
# 1. The module still imports
python3 -c 'import argus_cli; print("import OK")'

# 2. The bare command still works
argus --help
argus help

# 3. The commands you changed behave as expected
argus list
argus version
argus doctor

# 4. If you touched dispatch, test both a valid and invalid input
argus eclipse --st 131 --count      # valid dispatch
argus unknownspecies --st 131       # should error clearly
argus sars --st 5                   # should NOT resolve to saurus

# 5. If you touched version comparison
python3 -c '
import argus_cli
assert argus_cli._version_at_least("0.4.0", "0.4.1") is False
assert argus_cli._version_at_least("0.4.1", "0.4.1") is True
print("version compare OK")
'

# 6. If you touched installer detection
python3 -c 'import argus_cli; print("installer:", argus_cli._detect_installer())'
PIPX_HOME=/tmp/fake python3 -c 'import argus_cli; print("installer:", argus_cli._detect_installer())'
# Both should report the SAME installer (env var must not affect detection)
```

### Automated tests

The project's automated test suite is in `tests/`. Run it with:

```bash
pytest tests/ -v
```

New features should come with tests. Bug fixes should come with a test that would have caught the bug.

### If you're adding a species

Also run:

```bash
argus install <new-species>
argus <new-species> --help
argus <new-species> --version
argus list          # new species should show as installed
argus doctor        # should show correct data version + path
```

---

## Coding style

### General

- **Python 3.9+** — no 3.10+ syntax (`match/case`, `X | Y` type unions, `dict[str, int]` in runtime positions). Use `from typing import Optional`, `Dict`, `List`, `Tuple`
- **Two-space or four-space indentation** — match the file you're editing. `argus_cli.py` uses four spaces
- **Line length ≤ 100** — matches the other ARGUS projects
- **No external dependencies** — argus-cli depends on stdlib only. Do not add `requests`, `click`, `typer`, or any other package to `pyproject.toml` without a design discussion
- **No new imports without reason** — `difflib`, `re`, `os`, `sys`, `subprocess`, `argparse`, `json`, `shutil`, `pathlib`, `typing` are all already imported. Use them

### Naming

- **Commands** are `cmd_<name>` functions (e.g. `cmd_list`, `cmd_install`)
- **Helpers** are `_<name>` (e.g. `_resolve_species`, `_detect_installer`)
- **Constants** are `UPPER_SNAKE` (e.g. `SPECIES_REGISTRY`, `QUOTES`)
- **Logging** uses `log_ok`, `log_err`, `log_warn`, `log_info`, `log_section` — not `print` directly, unless it's stdout data

### Logging conventions

- **Diagnostic output** → `sys.stderr` (via `log_*`)
- **Data output** (`argus list --json`, `argus eclipse --st 131`) → `sys.stdout`
- **Bare `print()` calls** should only go to stdout for actual data the user asked for

This matters because `argus eclipse --st 131 | wc -l` must produce only the data, not log lines.

### Error handling

- **User errors** → `log_err("...")` and `return 1`
- **Unexpected errors** → let them propagate (traceback is informative for bug reports)
- **Never** use bare `except:` — use `except Exception:` (or a more specific exception) so `KeyboardInterrupt` and `SystemExit` still work

### Comments

Write comments that explain **why**, not **what**:

```python
# Bad: increment counter
n += 1

# Good: count only spa codes, not raw repeat patterns
# (Ridom dumps repeat strings in the same column, which would inflate the count)
if SPA_CODE_RE.match(v):
    n += 1
```

When you fix a bug, add a comment referencing the *symptom*, not just the fix:

```python
# Bug 2 — PIPX_HOME env no longer triggers pipx detection
# (a shell with PIPX_HOME set but a pip-managed install would have emitted
#  'pipx inject argus-cli <dist>', which fails when argus-cli isn't pipx-installed)
if ".local/pipx" in prefix or "pipx/venvs" in prefix:
    return "pipx"
```

Future maintainers will thank you.

### Docstrings

Public functions and commands should have short docstrings:

```python
def _resolve_species(name: str) -> Optional[str]:
    """Resolve a species name, tolerating typos."""
```

Private helpers with non-obvious behaviour should also get a docstring. Trivial one-liners don't need one.

---

## Commit messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>: <subject>

<optional body — why, not what>
```

Types:

- `feat:` — new command, new species, new flag
- `fix:` — bug fix
- `docs:` — README, CHANGELOG, help text
- `refactor:` — non-functional code change
- `test:` — test additions or changes
- `chore:` — dependency bumps, CI, `.gitignore`
- `release:` — release-prep commits (version bump + CHANGELOG `[X.Y.Z]`)

Examples:

```
fix: sars typo no longer matches saurus
fix: -o=file.txt no longer promoted to --o=file.txt
feat: argus doctor verifies data path exists
docs: add KLEOS to species registry
release: v0.1.1
```

Subject line ≤ 72 characters. Body wraps at 72.

**Why the body matters:** git log is a search interface. `fix: typo` is useless six months later; `fix: sars typo no longer matches saurus` tells the next developer *what* was fixed and *what the symptom was*.

---

## Pull request process

### Before you open the PR

- [ ] Rebased on `main` (`git fetch origin && git rebase origin/main`)
- [ ] Tests pass (`pytest tests/ -v`)
- [ ] CHANGELOG updated under `[Unreleased]`
- [ ] No unrelated changes bundled in (one PR = one change)

### PR title and description

- **Title** — same format as commit message (`fix: …`, `feat: …`, `docs: …`)
- **Description** — what, why, and how you tested. Include:
  - The bug symptom or feature motivation
  - Screenshots or terminal output if the change is visible
  - Any `--debug` output
  - Any edge cases you considered

### Review

- **One maintainer approval required**
- Address review comments with new commits — don't force-push during review, so reviewers can see what changed
- Final squash-merge on approval (maintainer will squash and write the merge commit message)

### Timeline

This is an unfunded, single-author project. Most PRs get a first response within **one week**. Trivial doc fixes often merge within a day. Larger PRs (new species, new command) may take several weeks if there's design discussion.

If your PR hasn't been reviewed in two weeks, ping with a comment on the PR or an issue — occasional delays are normal for single-author projects and a reminder is genuinely helpful.

---

## Release process (maintainers)

This section documents the release flow for future maintainers.

### Version bump

1. Update `__version__` in `argus_cli.py`
2. Update `version` in `pyproject.toml`
3. Add a new `[X.Y.Z] — YYYY-MM-DD` section to `CHANGELOG.md`
4. Move `[Unreleased]` items into the new version section
5. Commit: `release: v0.1.1`

### Build

```bash
rm -rf build dist *.egg-info
python -m build
twine check dist/*
```

Verify the wheel contains `argus_cli.py` and `argus_cli-0.1.1.dist-info/`:

```bash
unzip -l dist/argus_cli-0.1.1-py3-none-any.whl
```

### Smoke test

Install in a fresh venv, verify basic commands:

```bash
python -m venv /tmp/argus-release-test
/tmp/argus-release-test/bin/pip install dist/argus_cli-0.1.1-py3-none-any.whl
/tmp/argus-release-test/bin/argus version
/tmp/argus-release-test/bin/argus help
/tmp/argus-release-test/bin/argus list
```

Optional (slower): install all species and run a dispatch smoke test.

### Publish

```bash
twine upload dist/argus_cli-0.1.1-py3-none-any.whl dist/argus_cli-0.1.1.tar.gz
```

### GitHub release

```bash
git tag v0.1.1
git push origin v0.1.1
gh release create v0.1.1 \
    dist/argus_cli-0.1.1-py3-none-any.whl \
    dist/argus_cli-0.1.1.tar.gz \
    --title "ARGUS-CLI v0.1.1" \
    --notes-file release_notes_v0.1.1.md
```

Release notes = the `[X.Y.Z]` section from `CHANGELOG.md`, formatted as markdown.

---

## Questions?

- **Bugs:** [open an issue](https://github.com/bbeckley-hub/argus-cli/issues)
- **Discussions:** [GitHub Discussions](https://github.com/bbeckley-hub/argus-cli/discussions)
- **Email:** brownbeckley94@gmail.com

Thanks for contributing to ARGUS. 🦖🌑💧🌊

