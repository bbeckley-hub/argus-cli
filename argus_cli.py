#!/usr/bin/env python3
"""
argus_cli.py — ARGUS-CLI, the unified orchestrator for ESKAPE pathogen CLIs.

Unified CLI to query 1M+ NCBI genome accessions across the seven ESKAPE
pathogens via ARGUS — https://argus-db.org

ARGUS-CLI is a thin coordinator that dispatches to the individual species CLIs
(SAURUS, ECLIPSE, PSEUDA, ABYSS, ...). It does NOT bundle data of its own —
each species CLI manages its own data (bundled in the wheel + refreshable via
its `init` command).

Usage:
    argus list                       show installed species + data status
    argus install <species>...       pip install one or more species CLIs
    argus install --all              install all released species CLIs
    argus init [<species>...]        refresh data (all installed if no args)
    argus doctor                     diagnostic: check installs, data, versions
    argus examples                   unified example gallery
    argus version                    ARGUS + species versions
    argus about                      citation + links
    argus <species> <args>           forward args to that species CLI

Author: Brown Beckley <brownbeckley94@gmail.com>
"""

import argparse
import importlib.metadata
import json
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

__version__ = "0.1.0"
__author__ = "Brown Beckley"
__affiliation__ = "University of Ghana Medical School, Accra, Ghana"
__license__ = "MIT"

WEB_URL = "https://argus-db.org/"
GITHUB_URL = "https://github.com/bbeckley-hub/argus-cli"
GITHUB_ISSUES = GITHUB_URL + "/issues"
DATA_URL = "https://github.com/bbeckley-hub/argus-data"


# ═══════════════════════════════════════════════════════════════════════════
# Species registry — the single source of truth
# ═══════════════════════════════════════════════════════════════════════════
SPECIES_REGISTRY = {
    "saurus": {
        "name": "SAURUS", "pathogen": "Staphylococcus aureus",
        "pathogen_short": "S. aureus", "distribution": "saurus-cli",
        "console_script": "saurus", "emoji": "🦖", "status": "released",
        "repo": "https://github.com/bbeckley-hub/saurus-cli",
        "web": "https://saurus-db.org/", "min_version": "0.4.1",
    },
    "eclipse": {
        "name": "ECLIPSE", "pathogen": "Escherichia coli",
        "pathogen_short": "E. coli", "distribution": "eclipse-cli",
        "console_script": "eclipse", "emoji": "🌑", "status": "released",
        "repo": "https://github.com/bbeckley-hub/eclipse-cli",
        "web": "https://argus-db.org/eclipse/", "min_version": "0.1.0",
    },
    "pseuda": {
        "name": "PSEUDA", "pathogen": "Pseudomonas aeruginosa",
        "pathogen_short": "P. aeruginosa", "distribution": "pseuda-cli",
        "console_script": "pseuda", "emoji": "💧", "status": "released",
        "repo": "https://github.com/bbeckley-hub/pseuda-cli",
        "web": "https://argus-db.org/pseuda/", "min_version": "0.1.0",
    },
    "abyss": {
        "name": "ABYSS", "pathogen": "Acinetobacter baumannii",
        "pathogen_short": "A. baumannii", "distribution": "abyss-db-cli",
        "console_script": "abyss", "emoji": "🌊", "status": "released",
        "repo": "https://github.com/bbeckley-hub/abyss-db-cli",
        "web": "https://argus-db.org/abyss/", "min_version": "0.1.0",
    },
    "kleos": {
        "name": "KLEOS", "pathogen": "Klebsiella pneumoniae",
        "pathogen_short": "K. pneumoniae", "distribution": "kleos-cli",
        "console_script": "kleos", "emoji": "🏆", "status": "planned",
        "repo": "", "web": "https://argus-db.org/kleos/", "min_version": None,
    },
    "empire": {
        "name": "EMPIRE", "pathogen": "Enterococcus faecium",
        "pathogen_short": "E. faecium", "distribution": "empire-cli",
        "console_script": "empire", "emoji": "👑", "status": "planned",
        "repo": "", "web": "https://argus-db.org/empire/", "min_version": None,
    },
    "entropy": {
        "name": "ENTROPY", "pathogen": "Enterobacter spp.",
        "pathogen_short": "Enterobacter", "distribution": "entropy-cli",
        "console_script": "entropy", "emoji": "🌀", "status": "planned",
        "repo": "", "web": "https://argus-db.org/entropy/", "min_version": None,
    },
}

# Common typo aliases — argus tolerates misspellings
SPECIES_ALIASES = {
    "sarus": "saurus", "sauros": "saurus", "saur": "saurus", "saurs": "saurus",
    "eclips": "eclipse", "eclpse": "eclipse", "ecplise": "eclipse",
    "pseud": "pseuda", "pseudda": "pseuda", "pseuda": "pseuda",
    "abys": "abyss", "abis": "abyss", "abiss": "abyss",
    "cleos": "kleos", "kleo": "kleos",
    "empir": "empire", "emprie": "empire",
    "entrop": "entropy", "entrophy": "entropy",
}


# ═══════════════════════════════════════════════════════════════════════════
# Color support
# ═══════════════════════════════════════════════════════════════════════════
def _supports_color(stream):
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    try:
        return stream.isatty()
    except (AttributeError, ValueError):
        return False


class _Palette:
    CODES = {
        "RESET": "\033[0m", "BOLD": "\033[1m", "DIM": "\033[2m",
        "ITALIC": "\033[3m", "UNDER": "\033[4m",
        "RED": "\033[91m", "GREEN": "\033[92m", "YELLOW": "\033[93m",
        "BLUE": "\033[94m", "MAGENTA": "\033[95m", "CYAN": "\033[96m",
        "WHITE": "\033[97m", "GOLD": "\033[33m", "GRAY": "\033[90m",
    }
    def __init__(self, enabled):
        self._on = enabled
    def __getattr__(self, name):
        return self.CODES.get(name, "") if self._on else ""


C = _Palette(_supports_color(sys.stderr))
CO = _Palette(_supports_color(sys.stdout))


# ═══════════════════════════════════════════════════════════════════════════
# Banner + rotating quotes + fun facts
# ═══════════════════════════════════════════════════════════════════════════
ARGUS_ASCII = r"""
    _    ____   ____ _   _ ____
   / \  |  _ \ / ___| | | / ___|
  / _ \ | |_) | |  _| | | \___ \
 / ___ \|  _ <| |_| | |_| |___) |
/_/   \_\_| \_\\____|\___/|____/
"""

QUOTES = [
    ("Antimicrobial resistance is a slow-moving pandemic — but it is moving.", "Sally Davies"),
    ("Nothing in biology makes sense except in the light of evolution.", "Theodosius Dobzhansky"),
    ("In the fields of observation chance favors only the prepared mind.", "Louis Pasteur"),
    ("The microbe is nothing; the terrain is everything.", "Louis Pasteur"),
    ("Gentlemen, it is the microbes who will have the last word.", "Louis Pasteur"),
    ("One sometimes finds what one is not looking for.", "Alexander Fleming"),
    ("The first principle is that you must not fool yourself — and you are the easiest person to fool.", "Richard Feynman"),
    ("Somewhere, something incredible is waiting to be known.", "Carl Sagan"),
    ("The greatest obstacle to discovery is not ignorance — it is the illusion of knowledge.", "Daniel Boorstin"),
    ("Argus Panoptes never slept. Neither should surveillance.", "Brown Beckley"),
    ("One pathogen at a time is how surveillance fails. Seven at once is how it works.", "Brown Beckley"),
    ("Open data saves lives. Surveillance belongs to everyone.", "Brown Beckley"),
    ("Where a pathogen comes from is half the story of where it goes next.", "Brown Beckley"),
    ("Every genome is a story. ARGUS helps you read all seven at once.", "Brown Beckley"),
]

FUN_FACTS = [
    "ESKAPE = Enterococcus faecium, Staphylococcus aureus, Klebsiella pneumoniae, "
    "Acinetobacter baumannii, Pseudomonas aeruginosa, and Enterobacter spp. "
    "— the six pathogens WHO flagged for their resistance + virulence (the \"E\" in "
    "ESKAPE is sometimes split into Enterococcus + Enterobacter to make seven).",

    "The ARGUS name comes from Argus Panoptes, the hundred-eyed giant of Greek "
    "mythology — a fitting guardian for surveillance across seven pathogens.",

    "ST131 in E. coli was first recognised in the early 2000s. It is now the "
    "dominant extraintestinal pathogenic clone worldwide — nearly 9% of all "
    "ST-typed E. coli in ARGUS.",

    "USA300 (ST8, spa t008) is the pandemic MRSA clone of the community — its "
    "spread across every inhabited continent was first traced through spa typing.",

    "MRSA was described in 1961 — just two years after methicillin entered "
    "clinical use. Within a generation it was on every continent.",

    "CC398 in S. aureus is the classic livestock-associated MRSA lineage. "
    "It jumped from pigs to humans on a scale that surprised epidemiologists.",

    "A. baumannii's \"international clones\" (IC1–IC9) are so conserved that "
    "they are recognised by capsule type alone — Kaptive can assign a clone "
    "from a single locus.",

    "P. aeruginosa's intrinsic blaOXA-50 is *not* a carbapenemase in the "
    "clinical sense — but it is a great marker for tracing the species. That "
    "is why PSEUDA's --crab filter excludes it.",

    "The seven ESKAPE pathogens together cause the majority of healthcare-"
    "associated multidrug-resistant infections worldwide — and yet the "
    "genomic data are public and queryable today.",

    "One genome download via `datasets download genome accession --inputfile "
    "list.txt` takes seconds — the hard part is choosing which of the million "
    "you want. That is ARGUS's job.",
]

SPECIES_WEB_MAP = {
    "saurus":  "https://saurus-db.org/",
    "eclipse": "https://argus-db.org/eclipse/",
    "pseuda":  "https://argus-db.org/pseuda/",
    "abyss":   "https://argus-db.org/abyss/",
    "kleos":   "https://argus-db.org/kleos/",
    "empire":  "https://argus-db.org/empire/",
    "entropy": "https://argus-db.org/entropy/",
}


def print_banner(quiet=False, show_quote=True):
    if quiet:
        return
    if _supports_color(sys.stderr):
        print(f"{C.GOLD}{C.BOLD}{ARGUS_ASCII}{C.RESET}", file=sys.stderr)
        print(f"{C.CYAN}  ARGUS-CLI  ·  ESKAPE pathogen surveillance  ·  v{__version__}{C.RESET}",
              file=sys.stderr)
        print(f"{C.DIM}  {__affiliation__}  ·  MIT License{C.RESET}", file=sys.stderr)
    else:
        print("ARGUS-CLI v" + __version__, file=sys.stderr)

    if show_quote:
        quote, author = random.choice(QUOTES)
        if _supports_color(sys.stderr):
            print(f"\n{C.ITALIC}{C.GOLD}  💭  \"{quote}\"{C.RESET}", file=sys.stderr)
            print(f"{C.DIM}        — {author}{C.RESET}", file=sys.stderr)
        else:
            print(f'  "{quote}" — {author}', file=sys.stderr)
    print("", file=sys.stderr)


def print_fun_fact():
    fact = random.choice(FUN_FACTS)
    if _supports_color(sys.stderr):
        print(f"\n{C.CYAN}  🧠  Fun fact{C.RESET}", file=sys.stderr)
        print(f"{C.GRAY}  {fact}{C.RESET}", file=sys.stderr)
    else:
        print(f"\n  Fun fact: {fact}", file=sys.stderr)


# ═══════════════════════════════════════════════════════════════════════════
# Discovery
# ═══════════════════════════════════════════════════════════════════════════
def _package_version(distribution: str) -> Optional[str]:
    try:
        return importlib.metadata.version(distribution)
    except Exception:
        return None


def _find_console_script(name: str) -> Optional[str]:
    path = shutil.which(name)
    if path:
        return path
    candidate = Path(sys.executable).parent / name
    if candidate.is_file():
        return str(candidate)
    return None


def _parse_data_version(script_path: str) -> dict:
    """Run `<script> --version` and extract the data version, path, count.

    Returns:
        {"version": "1.0.0" | None,
         "location": "/path/to/data" | "",
         "genomes": 59409 | None}

    The parens after "Data version: X" carry a filesystem path in some
    species (eclipse, saurus) and a genome count in others (pseuda:
    "59,409 genomes"). We distinguish by shape:
      * matches "^[\d,]+\s+genomes?$" → count
      * starts with / ~ or drive letter → path
      * os.path.isdir(paren) → path
      * otherwise → discard
    A "Data path: <path>" line, if present anywhere in the output, is
    preferred over the parens.
    """
    try:
        r = subprocess.run(
            [script_path, "--version"],
            capture_output=True, text=True, timeout=15,
        )
        out = (r.stdout or "") + "\n" + (r.stderr or "")

        # Prefer explicit "Data path: <path>" (eclipse format)
        dp = re.search(r"Data path:\s*(\S+)", out, re.IGNORECASE)

        m = re.search(
            r"Data version:\s*v?([^\s()]+)(?:\s*\(([^)]+)\))?",
            out, re.IGNORECASE,
        )
        if not m:
            return {"version": None, "location": "", "genomes": None}

        version = m.group(1).strip()
        if version.lower().startswith("v"):
            version = version[1:]

        paren = (m.group(2) or "").strip()
        location = ""
        genomes = None

        if dp:
            location = dp.group(1).strip()
        elif paren:
            # genome count like "59,409 genomes"
            if re.match(r"^[\d,]+\s+genomes?$", paren):
                n = re.sub(r"[^\d]", "", paren.split()[0])
                if n:
                    try:
                        genomes = int(n)
                    except ValueError:
                        pass
            # absolute path
            elif paren.startswith("/") or paren.startswith("~") or \
                 re.match(r"^[A-Za-z]:[\\/]", paren):
                location = paren
            # relative path that actually resolves to a directory
            else:
                try:
                    expanded = os.path.expanduser(paren)
                    if os.path.isdir(expanded):
                        location = expanded
                except Exception:
                    pass

        return {"version": version, "location": location, "genomes": genomes}
    except Exception:
        pass
    return {"version": None, "location": "", "genomes": None}


def get_species_status() -> dict:
    status = {}
    for key, spec in SPECIES_REGISTRY.items():
        pkg_ver = _package_version(spec["distribution"])
        script = _find_console_script(spec["console_script"])
        installed = pkg_ver is not None and script is not None
        data = (_parse_data_version(script) if installed
                else {"version": None, "location": "", "genomes": None})
        status[key] = {
            **spec,
            "installed": installed,
            "package_version": pkg_ver,
            "script_path": script,
            "data_version": data["version"],
            "data_location": data["location"],
            "data_genomes": data.get("genomes"),
        }
    return status


def _detect_installer() -> str:
    """Detect the installer that owns this Python environment.

    Only the sys.prefix path is a reliable signal — env vars like PIPX_HOME
    or UV_TOOL_DIR are set at the shell level and don't indicate whether
    THIS Python was installed via pipx / uv / conda.
    """
    prefix = sys.prefix.replace("\\", "/")
    if ".local/pipx" in prefix or "pipx/venvs" in prefix:
        return "pipx"
    if "/uv/tools/" in prefix:
        return "uv"
    if any(k in prefix for k in ("conda", "anaconda", "miniconda")):
        return "conda"
    return "pip"


def _pip_install_command(distribution: str) -> list:
    installer = _detect_installer()
    if installer == "pipx":
        return ["pipx", "inject", "argus-db-cli", distribution]
    if installer == "uv":
        return ["uv", "tool", "install", "--with", distribution, "argus-db-cli"]
    if installer == "conda":
        return ["pip", "install", "--upgrade", distribution]
    return [sys.executable, "-m", "pip", "install", "--upgrade", distribution]


def _parse_version_tuple(v):
    """Parse a version string like '0.4.1' or 'v1.2.3' into (0, 4, 1).

    Returns None if the string cannot be parsed. Non-numeric suffixes
    ('0.4.1rc1') are truncated to the leading integer at that component.
    """
    if not v:
        return None
    v = str(v).strip().lstrip("vV")
    if not v:
        return None
    parts = []
    for piece in v.split("."):
        m = re.match(r"^(\d+)", piece)
        if not m:
            break
        parts.append(int(m.group(1)))
    return tuple(parts) if parts else None


def _version_at_least(current: Optional[str], required: Optional[str]) -> bool:
    """True if current >= required. Missing/unknown required is always OK."""
    if not required:
        return True
    if not current:
        return True   # can't tell; don't block
    cur = _parse_version_tuple(current)
    need = _parse_version_tuple(required)
    if cur is None or need is None:
        return True
    return cur >= need


def _resolve_species(name: str) -> Optional[str]:
    """Resolve a species name, tolerating typos.

    Order:
      1. Exact match in SPECIES_REGISTRY
      2. Explicit alias (SPECIES_ALIASES)
      3. Fuzzy match via difflib with cutoff=0.85 — catches `sarus` → `saurus`
         but rejects unrelated short strings (e.g. `sars` stays unresolved)
    """
    from difflib import get_close_matches

    key = name.strip().lower()
    if key in SPECIES_REGISTRY:
        return key
    if key in SPECIES_ALIASES:
        return SPECIES_ALIASES[key]
    close = get_close_matches(key, SPECIES_REGISTRY.keys(), n=1, cutoff=0.85)
    return close[0] if close else None


# ═══════════════════════════════════════════════════════════════════════════
# Logging helpers
# ═══════════════════════════════════════════════════════════════════════════
def log_ok(msg):    print(f"{C.GREEN}✓{C.RESET}  {msg}", file=sys.stderr)
def log_err(msg):   print(f"{C.RED}✗{C.RESET}  {msg}", file=sys.stderr)
def log_warn(msg):  print(f"{C.YELLOW}⚠{C.RESET}  {msg}", file=sys.stderr)
def log_info(msg):  print(f"{C.CYAN}ℹ{C.RESET}  {msg}", file=sys.stderr)
def log_section(msg):
    print(f"\n{C.GOLD}{C.BOLD}══ {msg} ══{C.RESET}", file=sys.stderr)


# ═══════════════════════════════════════════════════════════════════════════
# Commands
# ═══════════════════════════════════════════════════════════════════════════
def cmd_list(args) -> int:
    status = get_species_status()
    installed = [k for k, s in status.items() if s["installed"]]
    released = [k for k, s in status.items() if s["status"] == "released"]

    print()
    print(f"  {C.BOLD}{'Species':<10} {'Pathogen':<22} {'Package':<12} "
          f"{'CLI':<6} {'Data':<12} {'State':<12}{C.RESET}")
    print("  " + "─" * 90)
    for key in SPECIES_REGISTRY:
        s = status[key]
        if s["installed"]:
            if s["data_version"]:
                data_str = "v" + s["data_version"]
            else:
                data_str = "—"
            print(f"  {key:<10} {s['pathogen_short']:<22} "
                  f"{s['package_version'] or '—':<12} "
                  f"{'✓':<6} {data_str:<12} {C.GREEN}installed{C.RESET}")
        elif s["status"] == "planned":
            print(f"  {key:<10} {s['pathogen_short']:<22} {'—':<12} "
                  f"{'—':<6} {'—':<12} {C.GRAY}planned{C.RESET}")
        else:
            print(f"  {key:<10} {s['pathogen_short']:<22} {'—':<12} "
                  f"{'—':<6} {'—':<12} {C.GRAY}not installed{C.RESET}")

    print()
    missing = [k for k in released if k not in installed]
    if not missing:
        print(f"  {C.GREEN}✓ All {len(released)} released species installed.{C.RESET}")
    else:
        print(f"  {len(installed)} of {len(released)} released species installed.")
        print(f"  {C.CYAN}Install missing: argus install {' '.join(missing)}{C.RESET}")
    print()

    if getattr(args, "json", False):
        json.dump({k: {kk: vv for kk, vv in v.items() if kk != "script_path"}
                   for k, v in status.items()}, sys.stdout, indent=2, default=str)
        print()
    return 0


def cmd_install(args) -> int:
    if args.all and args.species:
        log_err("Can't use --all together with specific species. Pick one.")
        return 1

    if args.all:
        targets = [k for k, s in SPECIES_REGISTRY.items() if s["status"] == "released"]
    elif args.species:
        targets = []
        for sp in args.species:
            key = _resolve_species(sp)
            if not key:
                log_err(f"Unknown species '{sp}'.")
                print(f"  Species: {', '.join(SPECIES_REGISTRY)}", file=sys.stderr)
                return 1
            targets.append(key)
    else:
        log_err("Usage: argus install <species>... or --all")
        return 1

    installer = _detect_installer()
    log_info(f"Detected installer: {installer}")
    failed = []
    for key in targets:
        spec = SPECIES_REGISTRY[key]
        dist = spec["distribution"]
        cmd = _pip_install_command(dist)
        log_section(f"Installing {spec['name']} — {dist}")
        print(f"  $ {' '.join(cmd)}", file=sys.stderr)
        if args.dry_run:
            log_info("(dry run — command not executed)")
            continue
        rc = subprocess.call(cmd)
        if rc != 0:
            log_err(f"Failed to install {dist} (exit {rc})")
            failed.append(key)
        else:
            log_ok(f"{spec['name']} installed")

    if failed:
        log_err(f"Failed: {', '.join(failed)}")
        return 1
    return 0


def cmd_init(args) -> int:
    if args.all and args.species:
        log_err("Can't use --all together with specific species. Pick one.")
        return 1

    if args.all or not args.species:
        targets = [k for k, s in get_species_status().items() if s["installed"]]
    else:
        targets = []
        for sp in args.species:
            key = _resolve_species(sp)
            if not key:
                log_err(f"Unknown species '{sp}'")
                return 1
            targets.append(key)

    if not targets:
        log_err("No species CLIs installed. Run 'argus install --all' first.")
        return 1

    passthrough = []
    if args.force:
        passthrough.append("--force")
    if args.version:
        # Pass the long form --version (not -v). All species accept -v,
        # but --version is the canonical, unambiguous spelling that won't
        # collide with a species' own --version flag (some CLIs add it).
        passthrough.extend(["--version", args.version])

    failed = []
    for key in targets:
        spec = SPECIES_REGISTRY[key]
        script = _find_console_script(spec["console_script"])
        if not script:
            log_warn(f"Skipping {key} — not installed")
            continue
        log_section(f"Initializing {spec['name']} data")
        cmd = [script, "init", *passthrough]
        print(f"  $ {' '.join(cmd)}", file=sys.stderr)
        if args.dry_run:
            log_info("(dry run — command not executed)")
            continue
        rc = subprocess.call(cmd)
        if rc != 0:
            log_err(f"{key}: init failed (exit {rc})")
            failed.append(key)
        else:
            log_ok(f"{spec['name']} data refreshed")

    if failed:
        log_err(f"Failed to init: {', '.join(failed)}")
        return 1
    return 0


def cmd_version(args) -> int:
    print(f"ARGUS-CLI v{__version__} — {__affiliation__}")
    print()
    status = get_species_status()
    installed = [k for k, s in status.items() if s["installed"]]
    if not installed:
        print("  No species CLIs installed.")
        print("  Install with: argus install --all")
        return 0
    print(f"  Species modules ({len(installed)}/{len(SPECIES_REGISTRY)} installed):")
    for key in SPECIES_REGISTRY:
        s = status[key]
        if s["installed"]:
            print(f"    {key:<10} {s['package_version']:<12} data {s['data_version'] or '?'}")
    missing = [k for k, s in status.items()
               if not s["installed"] and s["status"] == "released"]
    if missing:
        print(f"  Not installed: {', '.join(missing)}")
    return 0


def cmd_doctor(args) -> int:
    print(f"ARGUS-CLI v{__version__} — diagnostic")
    print(f"Python:        {sys.version.split()[0]}")
    print(f"Executable:    {sys.executable}")
    print(f"Installer:     {_detect_installer()}")
    print()

    status = get_species_status()
    for key, s in status.items():
        log_section(f"{s['name']} — {s['pathogen']}")
        print(f"  Package:        {s['distribution']}")
        print(f"  Console script: {s['console_script']}")
        if not s["installed"]:
            print(f"  Status:         {C.GRAY}NOT INSTALLED{C.RESET}")
            if s["status"] == "released":
                print(f"  Install:        argus install {key}")
            continue
        print(f"  Status:         {C.GREEN}✓ installed{C.RESET}")
        print(f"  Package:        v{s['package_version']}")
        print(f"  Script:         {s['script_path']}")
        if s["data_version"]:
            print(f"  Data:           v{s['data_version']}")
            if s["data_location"]:
                exists = os.path.exists(s["data_location"])
                mark = "✓" if exists else "✗"
                print(f"  Data path:      {mark} {s['data_location']}")
                if not exists:
                    print(f"  {C.YELLOW}Data directory does not exist — run: argus init {key}{C.RESET}")
        else:
            print(f"  Data:           {C.YELLOW}NOT INSTALLED{C.RESET}")
            print(f"  Init:           argus init {key}")

    print()
    print("Environment:")
    for var in ("SAURUS_DATA_DIR", "ECLIPSE_DATA_DIR", "PSEUDA_DATA_DIR",
                "ABYSS_DATA_DIR", "ARGUS_DATA_DIR"):
        print(f"  {var:<20} {os.environ.get(var) or '(unset)'}")
    return 0


def cmd_examples(args) -> int:
    """Unified example gallery across all species."""
    print_banner(quiet=False, show_quote=False)
    print(f"""
{C.CYAN}{C.BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{C.RESET}
{C.CYAN}{C.BOLD}  🧬  ARGUS-CLI — Unified Example Gallery{C.RESET}
{C.GRAY}      Copy-paste these into your terminal.{C.RESET}
{C.CYAN}{C.BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{C.RESET}

{C.GOLD}{C.BOLD}  🦖  SAURUS — S. aureus{C.RESET}
    {C.CYAN}$ argus saurus --st 5 --count{C.RESET}                      # USA100 MLST ST5
    {C.CYAN}$ argus saurus --lineage USA300 --count{C.RESET}           # USA300 (ST8 · t008)
    {C.CYAN}$ argus saurus --mrsa --country USA --count{C.RESET}
    {C.CYAN}$ argus saurus --amr mecA --count{C.RESET}

{C.GOLD}{C.BOLD}  🌑  ECLIPSE — E. coli{C.RESET}
    {C.CYAN}$ argus eclipse --st 131 --count{C.RESET}                  # ST131 pandemic clone
    {C.CYAN}$ argus eclipse --serotype O25:H4 --count{C.RESET}
    {C.CYAN}$ argus eclipse --amr blaCTX-M-15 --count{C.RESET}
    {C.CYAN}$ argus eclipse --crab --count{C.RESET}                    # carbapenemases

{C.GOLD}{C.BOLD}  💧  PSEUDA — P. aeruginosa{C.RESET}
    {C.CYAN}$ argus pseuda --st 235 --count{C.RESET}                   # high-risk clone
    {C.CYAN}$ argus pseuda --serotype O11 --count{C.RESET}
    {C.CYAN}$ argus pseuda --crab --continent Europe --count{C.RESET}

{C.GOLD}{C.BOLD}  🌊  ABYSS — A. baumannii{C.RESET}
    {C.CYAN}$ argus abyss --ic IC2 --count{C.RESET}                    # Global Clone 2
    {C.CYAN}$ argus abyss --kl KL2 --count{C.RESET}                    # Kaptive capsule
    {C.CYAN}$ argus abyss --amr blaOXA-23 --count{C.RESET}
    {C.CYAN}$ argus abyss --crab --continent Europe --count{C.RESET}

{C.GOLD}{C.BOLD}  🌍  Unified workflows (all species, one script){C.RESET}
    {C.CYAN}$ for sp in saurus eclipse pseuda abyss; do{C.RESET}
    {C.CYAN}$     echo "=== $sp ==="; argus $sp --amr blaKPC --count 2>/dev/null || true{C.RESET}
    {C.CYAN}$ done{C.RESET}

{C.GOLD}{C.BOLD}  📤  Exporting accessions{C.RESET}
    {C.CYAN}$ argus saurus --st 5 --country USA --source blood -o usa100_blood.txt{C.RESET}
    {C.CYAN}$ argus eclipse --st 131 --format tsv,accession -o st131_results{C.RESET}
    {C.CYAN}$ argus pseuda --st 235 --format csv,json,accession -o st235{C.RESET}

{C.GOLD}{C.BOLD}  🔁  Reproducible configs{C.RESET}
    {C.CYAN}$ argus saurus --config my_query.json{C.RESET}
    {C.CYAN}$ argus eclipse --config st131_surveillance.json{C.RESET}

{C.GOLD}{C.BOLD}  🐞  Diagnostics{C.RESET}
    {C.CYAN}$ argus doctor{C.RESET}
    {C.CYAN}$ argus list{C.RESET}
    {C.CYAN}$ argus saurus --st 5 --agr I --debug --count{C.RESET}

{C.GOLD}{C.BOLD}  📚  Per-species help{C.RESET}
    {C.CYAN}$ argus saurus --examples{C.RESET}
    {C.CYAN}$ argus eclipse --help{C.RESET}
    {C.CYAN}$ argus pseuda --examples{C.RESET}
    {C.CYAN}$ argus abyss --help{C.RESET}

{C.CYAN}  Full docs:   {C.RESET}{WEB_URL}
{C.CYAN}  CLI repo:    {C.RESET}{GITHUB_URL}
""")
    return 0


def cmd_about(args) -> int:
    print_banner(quiet=False, show_quote=False)
    print(f"""
{C.CYAN}{C.BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{C.RESET}

  {C.CYAN}Author:{C.RESET}       {__author__}
  {C.CYAN}Affiliation:{C.RESET}  {__affiliation__}
  {C.CYAN}License:{C.RESET}      {__license__}
  {C.CYAN}Version:{C.RESET}      v{__version__}

{C.GOLD}{C.BOLD}  🧬  About ARGUS{C.RESET}
{C.GRAY}  ─────────────────────────────────────────────────────────────{C.RESET}

  ARGUS — Antimicrobial Resistance Genomic Unified Surveillance — covers
  the WHO priority ESKAPE pathogens through a family of independent,
  species-optimised command-line interfaces.

  One unified terminal — {C.BOLD}1M+ NCBI genome accessions{C.RESET} across
  seven ESKAPE pathogens, all queryable with the same flag syntax.

{C.GOLD}{C.BOLD}  🔬  ESKAPE Pathogens{C.RESET}
{C.GRAY}  ─────────────────────────────────────────────────────────────{C.RESET}

  {C.GREEN}released{C.RESET}:
    🦖  SAURUS    — Staphylococcus aureus           {C.CYAN}https://saurus-db.org/{C.RESET}
    🌑  ECLIPSE   — Escherichia coli                {C.CYAN}https://argus-db.org/eclipse/{C.RESET}
    💧  PSEUDA    — Pseudomonas aeruginosa          {C.CYAN}https://argus-db.org/pseuda/{C.RESET}
    🌊  ABYSS     — Acinetobacter baumannii         {C.CYAN}https://argus-db.org/abyss/{C.RESET}

  {C.GRAY}planned{C.RESET}:
    🏆  KLEOS     — Klebsiella pneumoniae           {C.CYAN}https://argus-db.org/kleos/{C.RESET}
    👑  EMPIRE    — Enterococcus faecium            {C.CYAN}https://argus-db.org/empire/{C.RESET}
    🌀  ENTROPY   — Enterobacter spp.               {C.CYAN}https://argus-db.org/entropy/{C.RESET}

{C.GOLD}{C.BOLD}  🚀  Quick start{C.RESET}
{C.GRAY}  ─────────────────────────────────────────────────────────────{C.RESET}

    {C.CYAN}$ argus list{C.RESET}                          # what's installed
    {C.CYAN}$ argus install --all{C.RESET}                 # install all species
    {C.CYAN}$ argus init --all{C.RESET}                    # refresh data
    {C.CYAN}$ argus saurus --st 5 --count{C.RESET}         # query S. aureus
    {C.CYAN}$ argus eclipse --st 131 --count{C.RESET}      # query E. coli
    {C.CYAN}$ argus pseuda --st 235 --count{C.RESET}       # query P. aeruginosa
    {C.CYAN}$ argus abyss --ic IC2 --count{C.RESET}        # query A. baumannii

{C.GOLD}{C.BOLD}  📚  Documentation{C.RESET}
{C.GRAY}  ─────────────────────────────────────────────────────────────{C.RESET}

    {C.CYAN}🌐  Web platform:{C.RESET}     {WEB_URL}
    {C.CYAN}📖  CLI repo:{C.RESET}         {GITHUB_URL}
    {C.CYAN}🐛  Report bugs:{C.RESET}      {GITHUB_ISSUES}
    {C.CYAN}🗃  Data releases:{C.RESET}    {DATA_URL}
    {C.CYAN}📦  PyPI:{C.RESET}             https://pypi.org/project/argus-db-cli/

{C.GOLD}{C.BOLD}  🧠  Fun fact{C.RESET}
{C.GRAY}  ─────────────────────────────────────────────────────────────{C.RESET}

    {random.choice(FUN_FACTS)}

{C.GOLD}{C.BOLD}  📖  Citation{C.RESET}
{C.GRAY}  ─────────────────────────────────────────────────────────────{C.RESET}

    If you use ARGUS in your research, please cite the individual species
    CLIs and their underlying pipelines — see `argus <species> --about` for
    each species' full citation block.
""")
    return 0


def cmd_dispatch(species_key: str, rest_args: list) -> int:
    """Forward args to a species CLI with typo tolerance + flag normalisation."""
    # Typo tolerance
    resolved = _resolve_species(species_key)
    if not resolved:
        log_err(f"Unknown species '{species_key}'.")
        print(f"  Species: {', '.join(SPECIES_REGISTRY)}", file=sys.stderr)
        print(f"  See: argus list", file=sys.stderr)
        return 1

    if resolved != species_key:
        log_warn(f"'{species_key}' → '{resolved}' (typo tolerance)")

    spec = SPECIES_REGISTRY[resolved]
    script = _find_console_script(spec["console_script"])
    if not script:
        log_err(f"{spec['name']} is not installed.")
        print(f"  Install: argus install {resolved}", file=sys.stderr)
        print(f"  Or:      pip install {spec['distribution']}", file=sys.stderr)
        return 1

    # Compatibility check — warn if the installed species is older than the
    # minimum ARGUS expects for this dispatcher's flag surface.
    pkg_ver = _package_version(spec["distribution"])
    if not _version_at_least(pkg_ver, spec.get("min_version")):
        log_warn(
            f"{spec['name']} v{pkg_ver} is older than the minimum v{spec['min_version']} "
            f"recommended by ARGUS-CLI v{__version__}; some flags may not work."
        )
        print(f"  Upgrade: argus install {resolved}", file=sys.stderr)

    # Flag normalisation:
    #   -st 5  →  --st 5   (single-dash short form promoted)
    #   st 5   →  --st 5   (bare-word flags recognised if they match --<word>
    #                       of the species' own --help, but we don't shell out
    #                       for this — only promote what we know)
    # We only promote '-<word>' -> '--<word>' when word length > 1. Single
    # letters like '-q', '-c' stay unchanged.
    KNOWN_BARE_FLAGS = {
        "st", "serotype", "country", "source", "host", "year", "amr", "vir",
        "vfdb", "plasmid", "mutation", "phylogroup", "fumc", "fimh",
        "o-type", "h-type", "o", "h", "cc", "spa", "mrsa", "mssa",
        "ic", "oxford-st", "kl", "ocl", "oxa", "combo", "ksk", "kso",
        "continent", "region", "super-group", "platform", "lineage",
        "crab", "any", "count", "format", "output", "data-dir",
        "complete-only", "min-completeness", "max-contamination",
        "has-st", "has-serotype", "has-chtyper", "has-kl", "has-oxa",
        "examples", "about", "list", "debug", "quiet", "config",
        "version", "help",
    }
    normalised = []
    i = 0
    while i < len(rest_args):
        tok = rest_args[i]
        # -<word>  where word is >1 char → promote to --<word>
        # BUT: only when the flag NAME (before `=`) is multi-letter.
        # `-o=file.txt` must NOT become `--o=file.txt` — `--o` is not a
        # valid flag in any species CLI (they use --output). Single-letter
        # flags pass through unchanged.
        if tok.startswith("-") and not tok.startswith("--") and len(tok) > 2:
            word = tok[1:]
            if "=" in word:
                head, tail = word.split("=", 1)
                if len(head) > 1:
                    normalised.append(f"--{head}={tail}")
                else:
                    normalised.append(tok)      # -o=file.txt stays
                i += 1
                continue
            if len(word) > 1:
                normalised.append(f"--{word}")
            else:
                normalised.append(tok)
            i += 1
            continue
        # Bare word matching a known flag → promote (only if followed by a value).
        # This is a compatibility shim — the canonical spelling is always
        # `--<flag>`. Emit a one-time deprecation warning so users learn it.
        if tok in KNOWN_BARE_FLAGS and i + 1 < len(rest_args):
            nxt = rest_args[i + 1]
            if not nxt.startswith("-"):
                if not getattr(cmd_dispatch, "_bare_warned", False):
                    log_warn(
                        f"bare flag '{tok}' detected — use '--{tok}' "
                        "(bare-word promotion is deprecated)"
                    )
                    cmd_dispatch._bare_warned = True
                normalised.append(f"--{tok}")
                i += 1
                continue
        normalised.append(tok)
        i += 1

    sys.stdout.flush()
    sys.stderr.flush()
    return subprocess.call([script, *normalised])


def print_help():
    print(f"""ARGUS-CLI v{__version__} — Unified ESKAPE pathogen surveillance

  Unified CLI to query 1M+ NCBI genome accessions across the seven ESKAPE
  pathogens via ARGUS — {WEB_URL}

USAGE
    argus <command> [<args>]
    argus <species> <species-args>...
    argus <species> <flag> <value>...       (dash optional — see below)

COMMANDS
    list                          Show installed species + data status
    install <species>...          pip install one or more species CLIs
    install --all                 install all released species CLIs
    init [<species>...]           refresh data (all installed if no args)
    init --all                    refresh data for all installed species
    doctor                        diagnostic: check installs, data, versions
    examples                      unified example gallery across all species
    version                       show ARGUS + species versions
    about                         about ARGUS + citation info
    help                          this message

SPECIES DISPATCH
    argus <species> <args>        forward args to that species CLI
    argus <species> --help        get that species CLI's help

    Available: {', '.join(SPECIES_REGISTRY)}

    Typos are tolerated: {C.GRAY}argus sarus --st 5  →  argus saurus --st 5{C.RESET}

    Single-dash flags are promoted: {C.GRAY}argus eclipse -st 131  →  --st 131{C.RESET}

EXAMPLES
    argus list
    argus install --all
    argus init --all
    argus saurus --st 5 --count
    argus eclipse --st 131 --count
    argus pseuda --st 235 --count
    argus abyss --ic IC2 --count
    argus abyss --help

LINKS
    🌐  {WEB_URL}
    📖  {GITHUB_URL}
    🐛  {GITHUB_ISSUES}
    🗃  {DATA_URL}
""")
    return 0


# ═══════════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════════
def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]

    if not argv:
        print_banner()
        print_fun_fact()
        print()
        print_help()
        return 0

    cmd = argv[0].lower()
    # Strip leading dash on the first token (so `argus -list` == `argus list`)
    if cmd.startswith("-") and len(cmd) > 1:
        cmd_stripped = cmd.lstrip("-")
        if cmd_stripped in ("list", "ls", "install", "init", "doctor",
                            "version", "about", "help", "examples",
                            "example"):
            cmd = cmd_stripped

    if cmd in ("list", "ls"):
        p = argparse.ArgumentParser(prog="argus list")
        p.add_argument("--json", action="store_true",
                       help="Output JSON instead of the table")
        return cmd_list(p.parse_args(argv[1:]))

    if cmd == "install":
        p = argparse.ArgumentParser(prog="argus install")
        p.add_argument("species", nargs="*")
        p.add_argument("--all", action="store_true",
                       help="Install all released species")
        p.add_argument("--dry-run", action="store_true",
                       help="Show commands without executing them")
        return cmd_install(p.parse_args(argv[1:]))

    if cmd == "init":
        p = argparse.ArgumentParser(prog="argus init")
        p.add_argument("species", nargs="*")
        p.add_argument("--all", action="store_true")
        p.add_argument("--force", action="store_true",
                       help="Pass --force to each species init")
        p.add_argument("--version", help="Pin data version (passed as -v to species init)")
        p.add_argument("--dry-run", action="store_true")
        return cmd_init(p.parse_args(argv[1:]))

    if cmd == "doctor":
        return cmd_doctor(argparse.Namespace())

    if cmd in ("examples", "example"):
        return cmd_examples(argparse.Namespace())

    if cmd in ("version", "--version", "-v"):
        return cmd_version(argparse.Namespace())

    if cmd in ("about", "--about"):
        return cmd_about(argparse.Namespace())

    if cmd in ("help", "--help", "-h"):
        print_banner(show_quote=False)
        return print_help()

    if cmd in ("quote", "fact", "fun-fact"):
        quote, author = random.choice(QUOTES)
        print(f'  "{quote}" — {author}')
        print()
        print_fun_fact()
        return 0

    # Species dispatch (with typo tolerance)
    resolved = _resolve_species(cmd)
    if resolved:
        return cmd_dispatch(cmd, argv[1:])

    # Unknown
    log_err(f"Unknown command '{cmd}'.")
    print(f"  Commands: list, install, init, doctor, examples, version, about, help",
          file=sys.stderr)
    print(f"  Species:  {', '.join(SPECIES_REGISTRY)}", file=sys.stderr)
    print(f"  Run 'argus help' for full usage.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n{C.YELLOW}⚠  Interrupted.{C.RESET}", file=sys.stderr)
        sys.exit(130)
