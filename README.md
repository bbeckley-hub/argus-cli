# ARGUS-CLI

**One CLI for the ESKAPE pathogens — 600,000+ genome accessions across four released species.**

[![PyPI](https://img.shields.io/pypi/v/argus-db-cli.svg)](https://pypi.org/project/argus-db-cli/)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://pypi.org/project/argus-db-cli/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/bbeckley-hub/argus-cli/blob/main/LICENSE)

ARGUS-CLI is the unified orchestrator for the [ARGUS initiative](https://argus-db.org/): a family of independent, species-optimised command-line interfaces covering the WHO priority ESKAPE pathogens.

It does **not** bundle data of its own. Instead it dispatches to the individual species CLIs (SAURUS, ECLIPSE, PSEUDA, ABYSS, …), each of which manages its own bundled dataset and `init` refresh path. Every species CLI keeps the same flag grammar, so once you learn one, you can use them all — one installation, one command family, seven pathogens.

---

## Four live species, three planned

| Species | Pathogen | Distribution | CLI | Data | Status |
|---|---|---|---|---|---|
| 🦖 **SAURUS** | *Staphylococcus aureus* | `saurus-cli` | `saurus` | bundled, refreshable | **released v0.4.1** |
| 🌑 **ECLIPSE** | *Escherichia coli* | `eclipse-cli` | `eclipse` | bundled, refreshable | **released v0.1.0** |
| 💧 **PSEUDA** | *Pseudomonas aeruginosa* | `pseuda-cli` | `pseuda` | bundled, refreshable | **released v0.1.0** |
| 🌊 **ABYSS** | *Acinetobacter baumannii* | `abyss-db-cli` | `abyss` | bundled, refreshable | **released v0.1.0** |
| 🏆 KLEOS | *Klebsiella pneumoniae* | `kleos-cli` | `kleos` | — | planned |
| 👑 EMPIRE | *Enterococcus faecium* | `empire-cli` | `empire` | — | planned |
| 🌀 ENTROPY | *Enterobacter* spp. | `entropy-cli` | `entropy` | — | planned |

Each species CLI is also a standalone package with its own website, data releases, and citation. ARGUS just saves you from remembering four different invocation paths and four different data-refresh commands.

---

## Installation

### pip

```bash
pip install argus-db-cli
```

### uv

```bash
uv tool install argus-db-cli
```

### pipx

```bash
pipx install argus-db-cli
```

### conda

`argus-cli` is not on bioconda yet, and neither are the species CLIs (their recipes are pending). Inside a conda environment, install them via pip:

```bash
pip install argus-db-cli
pip install saurus-cli eclipse-cli pseuda-cli abyss-db-cli
```

### Verify

```bash
argus version
```

`argus version` reports the ARGUS-CLI version plus every installed species' version and data version.

---

## Quick start

```bash
# What's installed?
argus list

# Install all four released species
argus install --all

# Refresh data for all installed species
argus init --all

# Query each species — the flag grammar is identical
argus saurus  --st 5   --count          # USA100 MLST ST5
argus eclipse --st 131 --count          # ST131 pandemic clone: 4,650
argus pseuda  --st 235 --count          # high-risk clone: 3,674
argus abyss   --ic IC2 --count          # Global Clone 2
```

Four commands. Four species. Same flag grammar throughout.

---

## Commands

### `argus list`

Shows the installed species and the data version each one has loaded.

```bash
$ argus list

  Species    Pathogen               Package      CLI    Data         State
  ──────────────────────────────────────────────────────────────────────────────────────────
  saurus     S. aureus              0.4.1        ✓      v1.1.0       installed
  eclipse    E. coli                0.1.0        ✓      v1.0.0       installed
  pseuda     P. aeruginosa          0.1.0        ✓      v1.1.0       installed
  abyss      A. baumannii           0.1.0        ✓      v1.0.0       installed
  kleos      K. pneumoniae          —            —      —            planned
  empire     E. faecium             —            —      —            planned
  entropy    Enterobacter           —            —      —            planned

  ✓ All 4 released species installed.
```

Add `--json` for machine-readable output.

### `argus install <species>...`

Install one or more species CLIs. ARGUS detects the installer that owns the current Python environment and runs the right command for it:

| Detected installer | Command emitted |
|---|---|
| `pip` / `conda` | `pip install --upgrade <distribution>` |
| `pipx` | `pipx inject argus-db-cli <distribution>` |
| `uv` | `uv tool install --with <distribution> argus-cli` |

```bash
argus install eclipse                 # one species
argus install saurus eclipse pseuda   # several
argus install --all                   # all released species
argus install --all --dry-run         # show commands, don't execute
```

### `argus init [<species>...]`

Run `<species> init` for every installed species (or the named ones). This refreshes the data bundle from the species' own release channel on [`argus-data`](https://github.com/bbeckley-hub/argus-data), SHA-256 verified.

```bash
argus init                    # all installed species
argus init --all              # same, explicit
argus init eclipse            # only ECLIPSE
argus init --force            # pass --force to every species init
argus init -v 1.0.0           # pin a specific data version (passed as --version)
argus init --all --dry-run    # show commands, don't execute
```

### `argus doctor`

Diagnostic report. Prints your Python version, the detected installer, and for each species: install status, package version, console-script path, data version, data location (with an existence check), and any relevant environment variables.

```bash
argus doctor
```

### `argus version`

ARGUS-CLI version, affiliation, and every installed species' package + data version.

### `argus about`

Citation, links, and a rotating ESKAPE fun fact.

### `argus examples`

Unified example gallery covering all four live species with copy-pasteable commands.

### `argus help`

Full command reference.

---

## Species dispatch

The most common ARGUS command is really just forwarding to a species CLI:

```bash
argus <species> <species-args>...
```

Any flag the species CLI accepts works unchanged. `argus eclipse --st 131 --count` runs `eclipse --st 131 --count` and prints the count. `argus saurus --lineage USA300 --format sra -o usa300_runs` writes the SRA run list straight to `usa300_runs_sra_runs.txt`.

### Typos are tolerated

```bash
argus sarus   --st 5   --count   # → saurus (single-edit fuzzy match)
argus ecplise --st 131 --count   # → eclipse
argus pseud   --st 235 --count   # → pseuda
```

Typos that don't fuzzy-match a known species are rejected:

```bash
argus sars --st 5
# error: unknown species 'sars'
#   Species: saurus, eclipse, pseuda, abyss, kleos, empire, entropy
```

### Flag promotion (deprecated, but kept for compatibility)

The canonical flag spelling is always `--flag value`. For backward compatibility with early prototypes, ARGUS still promotes:

| Input | Promoted to | Warning |
|---|---|---|
| `-st 131` | `--st 131` | one-time deprecation notice |
| `st 131` (bare word) | `--st 131` | one-time deprecation notice |
| `-o path` | `-o path` (unchanged) | none |
| `-o=path` | `-o=path` (unchanged) | none — single-letter flags are never promoted |

Use `--flag value` in any script you write. The promotion exists only to smooth over early typos and will be removed in a future major release.

---

## Unified example gallery

### 🦖 *Staphylococcus aureus* — SAURUS

```bash
argus saurus --st 5 --count
argus saurus --lineage USA300 --count
argus saurus --lineage USA100 --country USA --source blood --count
argus saurus --mrsa --country Ghana --count
argus saurus --amr mecA --count
argus saurus --lineage USA300 --format sra -o usa300_runs
```

### 🌑 *Escherichia coli* — ECLIPSE

```bash
argus eclipse --st 131 --count
argus eclipse --serotype O25:H4 --count
argus eclipse --phylogroup B2 --count
argus eclipse --amr blaCTX-M-15 --count
argus eclipse --crab --count
argus eclipse --country "United States" --source blood -o ecoli_blood.txt
```

### 💧 *Pseudomonas aeruginosa* — PSEUDA

```bash
argus pseuda --st 235 --count
argus pseuda --serotype O11 --count
argus pseuda --crab --continent Europe --count
argus pseuda --amr blaVIM --country Germany --count
argus pseuda --st 235 --serotype O11 --count
```

### 🌊 *Acinetobacter baumannii* — ABYSS

```bash
argus abyss --ic IC2 --count
argus abyss --kl KL2 --count
argus abyss --amr blaOXA-23 --count
argus abyss --crab --continent Europe --count
```

### Cross-species query

When you need "which of my four species of interest carry blaKPC?":

```bash
for sp in saurus eclipse pseuda abyss; do
    echo "=== $sp ==="
    argus $sp --amr blaKPC --count 2>/dev/null || true
done
```

### Per-species help

Each species CLI has its own full manual, examples gallery, and about page. Ask the species directly:

```bash
argus saurus --examples
argus eclipse --help
argus pseuda --about
argus abyss --examples
```

---

## Reproducibility

For a query to reproduce byte-for-byte across machines you need three things pinned:

1. **ARGUS-CLI version** — `pip install argus-db-cli==0.1.0`
2. **Species CLI version** — `argus install eclipse` tracks the latest; pin with `pip install eclipse-cli==0.1.0`
3. **Data version** — `argus init eclipse -v 1.0.0`

Then save the query itself as a JSON config (species CLIs all support `--config`):

```bash
argus eclipse --config st131_surveillance.json
```

The full chain — orchestrator, species CLI, data bundle, query config — is then reproducible.

---

## How ARGUS differs from each species CLI

| | Species CLI (`eclipse`, `saurus`, …) | ARGUS-CLI (`argus`) |
|---|---|---|
| Data | Bundled in the wheel | Not bundled — dispatches |
| Install | `pip install eclipse-cli` | `pip install argus-db-cli` + `argus install eclipse` |
| Query | `eclipse --st 131 --count` | `argus eclipse --st 131 --count` |
| Refresh | `eclipse init` | `argus init eclipse` |
| When to use | You work on one species | You need multiple species in one script |

Both hit the same data, in the same layout, with the same flags. The `argus` prefix is a convenience — nothing stops you from calling species CLIs directly.

---

## Part of ARGUS

**ARGUS** — *Antimicrobial Resistance Genomic Unified Surveillance* — is the family umbrella. Each species has its own repository, website, and data release stream.

- **Umbrella:** https://argus-db.org/
- **SAURUS** — [saurus-db.org](https://saurus-db.org/) · [github.com/bbeckley-hub/saurus-cli](https://github.com/bbeckley-hub/saurus-cli)
- **ECLIPSE** — [argus-db.org/eclipse/](https://argus-db.org/eclipse/) · [github.com/bbeckley-hub/eclipse-cli](https://github.com/bbeckley-hub/eclipse-cli)
- **PSEUDA** — [argus-db.org/pseuda/](https://argus-db.org/pseuda/) · [github.com/bbeckley-hub/pseuda-cli](https://github.com/bbeckley-hub/pseuda-cli)
- **ABYSS** — [argus-db.org/abyss/](https://argus-db.org/abyss/) · [github.com/bbeckley-hub/abyss-db-cli](https://github.com/bbeckley-hub/abyss-db-cli)
- **Data releases (all species):** https://github.com/bbeckley-hub/argus-data

---

## Citation

If you use ARGUS in your research, please cite:

- **ARGUS-CLI:** Beckley B. *ARGUS-CLI: unified ESKAPE pathogen surveillance from the terminal* (Version 0.1.0). https://github.com/bbeckley-hub/argus-cli
- **Each species CLI you use** — see `argus <species> --about` for that species' full citation block (typing pipeline, gene dataset, and data bundle DOIs)
- **The underlying pipelines and datasets** — every species CLI's `--about` covers the provenance of its typing data and gene annotations

---

## Contributing

Bug reports and feature requests: https://github.com/bbeckley-hub/argus-cli/issues

---

## License

MIT License. See [LICENSE](LICENSE) for details.

---

**Author:** Brown Beckley, University of Ghana Medical School, Accra, Ghana.
