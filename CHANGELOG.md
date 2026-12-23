# Changelog

All notable changes to ARGUS-CLI are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Planned

- **KLEOS** (*Klebsiella pneumoniae*) — species CLI integration as 5th released species
- **EMPIRE** (*Enterococcus faecium*) — species CLI integration as 6th released species
- **ENTROPY** (*Enterobacter* spp.) — species CLI integration as 7th released species
- **Cross-species query mode** — `argus --amr blaKPC --count` running against all installed species in one call
- **`argus upgrade`** — self-update for ARGUS-CLI + all installed species CLIs
- **`argus uninstall <species>`** — clean removal of a species CLI
- **`argus data-status`** — quick view of all species' data versions vs the latest release
- **Bioconda publication** — submit `argus-cli` recipe once the species CLIs are on bioconda
- **Docker image** — bundled `bbeckleyhub/argus-cli:latest` with all four released species preinstalled

---

## [0.1.0] — 2026-12-DD

*Initial public release.*

### Added

#### Species registry

- Unified registry of **seven ESKAPE pathogens** — four live, three planned:
  - **SAURUS** (*S. aureus*, `saurus-cli`, `saurus`, released v0.4.1)
  - **ECLIPSE** (*E. coli*, `eclipse-cli`, `eclipse`, released v0.1.0)
  - **PSEUDA** (*P. aeruginosa*, `pseuda-cli`, `pseuda`, released v0.1.0)
  - **ABYSS** (*A. baumannii*, `abyss-db-cli`, `abyss`, released v0.1.0)
  - **KLEOS** (*K. pneumoniae*, planned)
  - **EMPIRE** (*E. faecium*, planned)
  - **ENTROPY** (*Enterobacter* spp., planned)

#### Commands

- `argus list` — tabular view of installed species, package versions, console-script presence, and data versions. Supports `--json` for machine-readable output
- `argus install <species>...` — install one or more species CLIs, detecting the installer that owns the current Python environment (`pip` / `pipx` / `uv` / `conda`) and emitting the correct command for it
- `argus install --all` — install all released species in one step
- `argus install --dry-run` — print commands without executing
- `argus init [<species>...]` — refresh data for the named species (or all installed if none named)
- `argus init --all` — same, explicit
- `argus init --force` — pass `--force` to every species `init`
- `argus init -v <VERSION>` — pin a specific data version (passed as `--version` to each species `init`)
- `argus init --dry-run` — print commands without executing
- `argus doctor` — diagnostic report: Python version, detected installer, per-species package + script + data + environment-variable status
- `argus version` — ARGUS-CLI version, affiliation, and every installed species' version and data version
- `argus about` — full about-text with citation, links, and a rotating ESKAPE fun fact
- `argus examples` — unified example gallery across all four live species
- `argus help` — full command reference

#### Species dispatch

- `argus <species> <args>...` — forward any flag to the species CLI unchanged. `argus eclipse --st 131 --count` runs `eclipse --st 131 --count` and streams its output verbatim
- **Typo tolerance** — single-edit fuzzy matching via `difflib.get_close_matches(cutoff=0.85)`: `argus sarus` → `saurus`, `argus ecplise` → `eclipse`, `argus pseud` → `pseuda`. Unrelated strings rejected: `argus sars` → error (does not silently match `saurus`)
- **Explicit alias table** — `sarus`, `sauros`, `eclips`, `pseud`, `abys`, `cleos`, `empir`, `entrop`, and ~20 more one-character transposition aliases
- **Flag promotion** (deprecated, kept for compatibility with early prototypes):
  - `-st 131` → `--st 131` (multi-letter flag promoted)
  - `st 131` (bare word) → `--st 131` (when followed by a value)
  - `-o path`, `-o=path` (single-letter flags) — **never** promoted
  - Any promotion emits a one-time deprecation warning so users learn the canonical `--flag` spelling

#### Diagnostics and safety

- **Installer detection** — inspects `sys.prefix` only (not env vars), so a shell with `PIPX_HOME` set still correctly reports `pip` for a pip-managed install
- **Minimum-version enforcement** — `argus <species>` warns if the installed species version is below the `min_version` in the registry (e.g. SAURUS < v0.4.1)
- **Data path verification** — `argus doctor` marks data paths with `✓` / `✗` and suggests `argus init <species>` if the directory is missing
- **Accurate version parsing** — `_parse_data_version` distinguishes a filesystem path (e.g. `/home/user/.eclipse/data`) from a genome count (e.g. `59,409 genomes` in PSEUDA's `--version` output). Genome count is stored separately in `data_genomes` so `argus list` and `argus doctor` display each correctly

#### Presentation

- ANSI-coloured banner, quotes, and help text (auto-disabled via `NO_COLOR`, auto-enabled via `FORCE_COLOR`, on-TTY detection)
- ARGUS ASCII art banner on `argus` bare invocation
- 14 rotating ESKAPE quotes on banner (Sally Davies, Pasteur, Fleming, Feynman, Sagan, Boorstin, Beckley)
- 10 rotating ESKAPE fun facts (ESKAPE etymology, Argus Panoptes, ST131 history, USA300 spread, MRSA origins, CC398 livestock-associated MRSA, ABYSS international clones, PSEUDA blaOXA-50 note, and more)
- `argus quote` / `argus fact` subcommands to print a single quote or fact

### Fixed

*Seven issues were caught during pre-release testing and fixed before v0.1.0 shipped:*

- **Flag promotion mangled `-o=file.txt`** — the single-dash promotion logic was promoting any token longer than 2 characters, turning `-o=file.txt` into `--o=file.txt` (which is an ambiguous option on `eclipse` — `--o-type` vs `--output`). Fix: only promote when the flag *name* (before `=`) is more than one character. `-o path` and `-o=path` now pass through unchanged; `-st=131` and `-st 131` still promote
- **`_detect_installer` false-positived on `PIPX_HOME`** — the environment variable being set said nothing about the current Python environment. Fix: use `sys.prefix` only. A shell with `PIPX_HOME` set but a pip-managed install now correctly reports `pip`
- **`_resolve_species("sars")` returned `saurus`** — the vowel-stripping typo fallback (`"sars"` → `"srs"` = `"saurus"` → `"srs"`) matched SARS-like typos to *S. aureus*. Fix: switched to `difflib.get_close_matches(cutoff=0.85)` — `sarus` → `saurus` (ratio 0.91), `sars` → no match (ratio 0.80, below cutoff)
- **`min_version` in the species registry was never enforced** — SAURUS's `min_version: "0.4.1"` was declared but no code read it. Fix: added `_parse_version_tuple` + `_version_at_least` helpers and a compat warning in `cmd_dispatch`
- **`argus doctor` printed data paths without checking existence** — `Data path: /home/user/.eclipse/data` was shown even when the directory didn't exist. Fix: `os.path.exists()` check + `✓`/`✗` mark + `argus init <species>` hint
- **`argus init --version` passed `-v`** (short form) — potential collision if a species CLI uses `-v` for its own `--version`. Fix: pass `--version` (long form) so the intent is unambiguous
- **`_parse_data_version` stored PSEUDA's `"59,409 genomes"` in the location slot** — the parens after `Data version: X` hold a path in some species and a genome count in others. Fix: distinguish by shape (integer + optional `genomes` suffix → count; absolute path / existing dir → path); genome count stored in `data_genomes`

### Deprecated

- **Bare-word flag promotion** (`argus saurus st 5`) — works today, warns on first use, will be removed in a future major release. Use `--st 5` in all new code
- **Single-dash flag promotion** (`argus eclipse -st 131`) — same status; use `--st 131`

### Known limitations

- **Conda/bioconda** — `argus-cli` is not on bioconda yet, and neither are the species CLIs. Inside a conda environment, use `pip install argus-cli` to install (documented in the README)
- **`argus install` requires network** — pip downloads from PyPI; offline installs use the species CLI directly (`pip install <wheel>`) or the species' own `init --from-file`
- **No `uninstall` or `upgrade` commands yet** — use `pip uninstall <distribution>` or re-run `argus install <species>`
- **Docker image not yet published** — the individual species images exist (`bbeckleyhub/{saurus,eclipse,pseuda}-cli`), but a bundled `bbeckleyhub/argus-cli:latest` is planned for the next release
- **`min_version` check is a warning, not a block** — an older species CLI is still callable; ARGUS just flags the risk

---

## Versioning

ARGUS-CLI follows [Semantic Versioning](https://semver.org/):

- **MAJOR** — breaking changes to the command surface or species dispatch contract
- **MINOR** — new species integration, new commands, new flags on ARGUS itself
- **PATCH** — bug fixes and internal improvements that don't change the CLI surface

**Species independence:** Each species CLI (SAURUS, ECLIPSE, PSEUDA, ABYSS) follows its own Semantic Versioning and its own data-release cadence. ARGUS-CLI's `min_version` field per species documents the minimum compatible species version. ARGUS never hard-pins to a species version — you can run ARGUS-CLI with any compatible species release, and species updates are independent.

---

## Data releases

ARGUS-CLI does **not** bundle data. Each species' data bundle lives at [`bbeckley-hub/argus-data`](https://github.com/bbeckley-hub/argus-data) under its own tag prefix:

| Species | Data tag prefix | Latest |
|---|---|---|
| SAURUS | `saurus-data-*` | `saurus-data-v1.1.0` |
| ECLIPSE | `eclipse-data-*` | `eclipse-data-v1.0.0` |
| PSEUDA | `pseuda-data-*` | `pseuda-data-v1.1.0` |
| ABYSS | `abyss-data-*` | `abyss-data-v1.0.0` |

Species data releases are documented in each species CLI's own changelog, not here. See `argus <species> --about` for provenance of a given species' data.

---

## Links

- **Source:** https://github.com/bbeckley-hub/argus-cli
- **Issues:** https://github.com/bbeckley-hub/argus-cli/issues
- **PyPI:** https://pypi.org/project/argus-db-cli/
- **ARGUS umbrella:** https://argus-db.org/
- **Data releases:** https://github.com/bbeckley-hub/argus-data
- **Species CLI repos:**
  - SAURUS: https://github.com/bbeckley-hub/saurus-cli
  - ECLIPSE: https://github.com/bbeckley-hub/eclipse-cli
  - PSEUDA: https://github.com/bbeckley-hub/pseuda-cli
  - ABYSS: https://github.com/bbeckley-hub/abyss-db-cli

---

## Contributing

Bug reports, feature requests, and pull requests are welcome at https://github.com/bbeckley-hub/argus-cli/issues.

When reporting an issue, please include:
- Output of `argus version` and `argus doctor`
- The exact command you ran
- Expected vs. actual output
- Your Python version and OS

---

*Changelog format: [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).*
*Versioning: [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).*
