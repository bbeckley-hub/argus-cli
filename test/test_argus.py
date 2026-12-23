#!/usr/bin/env python3
"""
test_argus.py — comprehensive test suite for argus_cli.py

Tests every public and internal function of argus_cli to verify that all
commands, arguments, and dispatch logic work correctly.

Covers:
  • Species registry integrity (7 species: 4 released + 3 planned)
  • Species resolution (exact, alias, fuzzy typo, near-miss rejection)
  • Version comparison helpers
  • Installer detection (env vars must not affect detection)
  • Flag promotion (single-dash, bare-word, -o=file.txt preserved)
  • Command dispatch (valid, invalid species, missing script)
  • Non-destructive commands (list, version, examples, about, help, doctor)
  • Data version parsing (path vs genome count)
  • Color support and palette

NOTE: Some tests verify the v0.1.0 bug fixes applied by
patch_argus_cli.py (Bugs 1–7). If those patches have not been applied
yet, the tests for the affected functions will fail — run
`python3 patch_argus_cli.py` first, then re-run this test file.

Usage:
    cd ~/argus-cli
    python3 test/test_argus.py

Results are written to test/test_results.txt (overwritten each run).

Exit code: 0 if all pass, 1 if any fail.
"""

import argparse
import io
import os
import shutil
import sys
import traceback
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

# ---------------------------------------------------------------------------
# Locate argus_cli module
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    import argus_cli
except ImportError as e:
    print(f"ERROR: Could not import argus_cli from {REPO_ROOT}")
    print(f"       {e}")
    print(f"       Expected: {REPO_ROOT}/argus_cli.py")
    sys.exit(2)

# ---------------------------------------------------------------------------
# Test framework
# ---------------------------------------------------------------------------

RESULTS = []
CURRENT_SECTION = ""


def section(name):
    global CURRENT_SECTION
    CURRENT_SECTION = name
    RESULTS.append(("__section__", name, ""))
    print(f"\n{'=' * 72}")
    print(f"  {name}")
    print(f"{'=' * 72}")


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    RESULTS.append((name, status, detail))
    icon = "✓" if condition else "✗"
    print(f"  {icon} {name}")
    if not condition and detail:
        print(f"      {detail}")
    return condition


def check_eq(name, actual, expected):
    return check(name, actual == expected,
                 f"expected {expected!r}, got {actual!r}")


def check_in(name, item, container):
    return check(name, item in container,
                 f"{item!r} not in {container!r}")


def check_url(name, url):
    return check(
        name,
        isinstance(url, str) and (url.startswith("http://") or url.startswith("https://")),
        f"got {url!r}"
    )


def ns(**kwargs):
    return argparse.Namespace(**kwargs)


def capture_output(fn, *args, **kwargs):
    """Run fn, capture stdout/stderr, return (out, err, return_value).
    Catches SystemExit so argparse's --version/--help can be tested."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rv = fn(*args, **kwargs)
    except SystemExit as e:
        rv = e.code if e.code is not None else 0
    return out.getvalue(), err.getvalue(), rv


# =============================================================================
# TESTS
# =============================================================================

def test_patch_status():
    section("0. Patch status check (run patch_argus_cli.py if any fail)")

    has_pv = hasattr(argus_cli, "_parse_version_tuple")
    has_va = hasattr(argus_cli, "_version_at_least")

    check("_parse_version_tuple exists (Bug 4a applied)",
          has_pv, "run patch_argus_cli.py first")
    check("_version_at_least exists (Bug 4a applied)",
          has_va, "run patch_argus_cli.py first")

    if has_va:
        # Bug 3 runtime check
        sars = argus_cli._resolve_species("sars")
        check("Bug 3 applied (sars does not resolve to saurus)",
              sars is None,
              f"sars resolved to {sars!r} — patch not applied")

        # Bug 2 runtime check
        with patch.dict(os.environ, {"PIPX_HOME": "/tmp/x"}, clear=False):
            inst = argus_cli._detect_installer()
            check("Bug 2 applied (PIPX_HOME does not force pipx)",
                  inst != "pipx",
                  f"detected {inst!r} despite PIPX_HOME — patch not applied")

    # Bug 7 runtime check
    try:
        status = argus_cli.get_species_status()
        if status:
            first_key = next(iter(status))
            has_genomes = "data_genomes" in status[first_key]
            check("Bug 7 applied (data_genomes in status)",
                  has_genomes, "run patch_argus_cli.py first")
    except Exception as e:
        check("Bug 7 status check did not raise", False,
              f"{type(e).__name__}: {e}")

    if not has_pv or not has_va:
        print("\n  ⚠ Some patches are not applied.")
        print("  Run: python3 patch_argus_cli.py")
        print("  Then re-run this test file.")


def test_module_metadata():
    section("1. Module metadata")

    check("__version__ exists", hasattr(argus_cli, "__version__"))
    check("__version__ is non-empty string",
          isinstance(getattr(argus_cli, "__version__", None), str)
          and len(argus_cli.__version__) > 0,
          f"got {getattr(argus_cli, '__version__', None)!r}")
    check("__author__ exists", hasattr(argus_cli, "__author__"))
    check("__affiliation__ exists", hasattr(argus_cli, "__affiliation__"))
    check("__license__ exists", hasattr(argus_cli, "__license__"))

    check_url("WEB_URL is https", getattr(argus_cli, "WEB_URL", ""))
    check_url("GITHUB_URL is https", getattr(argus_cli, "GITHUB_URL", ""))
    check_url("GITHUB_ISSUES is https", getattr(argus_cli, "GITHUB_ISSUES", ""))
    check_url("DATA_URL is https", getattr(argus_cli, "DATA_URL", ""))

    check("WEB_URL points to argus-db.org",
          "argus-db.org" in getattr(argus_cli, "WEB_URL", ""))


def test_species_registry():
    section("2. SPECIES_REGISTRY integrity")
    reg = argus_cli.SPECIES_REGISTRY

    check_eq("registry has 7 species", len(reg), 7)

    for species in ("saurus", "eclipse", "pseuda", "abyss", "kleos", "empire", "entropy"):
        check_in(f"registry includes '{species}'", species, reg)

    released = [k for k, v in reg.items() if v.get("status") == "released"]
    planned = [k for k, v in reg.items() if v.get("status") == "planned"]

    check_eq("4 species are released", len(released), 4)
    check_eq("3 species are planned", len(planned), 3)
    check_eq("released species set", set(released),
             {"saurus", "eclipse", "pseuda", "abyss"})
    check_eq("planned species set", set(planned),
             {"kleos", "empire", "entropy"})

    required = ("name", "pathogen", "pathogen_short", "distribution",
                "console_script", "emoji", "status", "web")
    for key, spec in reg.items():
        for field in required:
            check_in(f"{key} has '{field}'", field, spec)

    for key in released:
        spec = reg[key]
        check(f"{key} has min_version",
              spec.get("min_version") is not None,
              f"got {spec.get('min_version')!r}")
        check(f"{key} has repo URL",
              bool(spec.get("repo")),
              f"got {spec.get('repo')!r}")

    for key, spec in reg.items():
        check_url(f"{key} web URL is https", spec.get("web", ""))

    check_eq("saurus distribution", reg["saurus"]["distribution"], "saurus-cli")
    check_eq("eclipse distribution", reg["eclipse"]["distribution"], "eclipse-cli")
    check_eq("pseuda distribution", reg["pseuda"]["distribution"], "pseuda-cli")
    check_eq("abyss distribution", reg["abyss"]["distribution"], "abyss-db-cli")

    check_eq("saurus console_script", reg["saurus"]["console_script"], "saurus")
    check_eq("eclipse console_script", reg["eclipse"]["console_script"], "eclipse")
    check_eq("pseuda console_script", reg["pseuda"]["console_script"], "pseuda")
    check_eq("abyss console_script", reg["abyss"]["console_script"], "abyss")


def test_species_aliases():
    section("3. SPECIES_ALIASES")
    aliases = argus_cli.SPECIES_ALIASES

    check("non-empty", len(aliases) > 0, f"got {len(aliases)}")
    check("has ≥ 20 aliases", len(aliases) >= 20, f"only {len(aliases)}")

    for alias, target in aliases.items():
        check_in(f"alias '{alias}' → real species",
                 target, argus_cli.SPECIES_REGISTRY)

    for alias, expected in [
        ("sarus", "saurus"),
        ("ecplise", "eclipse"),
        ("pseud", "pseuda"),
        ("abys", "abyss"),
    ]:
        check_eq(f"alias '{alias}' → '{expected}'",
                 aliases.get(alias), expected)


def test_species_web_map():
    section("4. SPECIES_WEB_MAP")
    wm = argus_cli.SPECIES_WEB_MAP

    check_eq("has 7 entries", len(wm), 7)
    for species in argus_cli.SPECIES_REGISTRY:
        check_in(f"has '{species}'", species, wm)
        check_url(f"URL for '{species}' is https", wm.get(species, ""))


def test_quotes_and_facts():
    section("5. QUOTES and FUN_FACTS")
    quotes = argus_cli.QUOTES
    facts = argus_cli.FUN_FACTS

    check("QUOTES has ≥ 10 entries", len(quotes) >= 10, f"got {len(quotes)}")
    check("FUN_FACTS has ≥ 5 entries", len(facts) >= 5, f"got {len(facts)}")

    for q in quotes:
        check("quote is a (text, author) 2-tuple",
              isinstance(q, tuple) and len(q) == 2, f"got {q!r}")

    check("all quote texts are non-empty strings",
          all(isinstance(q[0], str) and len(q[0]) > 0 for q in quotes))
    check("all quote authors are non-empty strings",
          all(isinstance(q[1], str) and len(q[1]) > 0 for q in quotes))

    check("all facts are non-empty strings",
          all(isinstance(f, str) and len(f) > 0 for f in facts))


def test_resolve_species():
    section("6. _resolve_species — exact, alias, fuzzy, rejection")
    rs = argus_cli._resolve_species

    # Exact
    for species in ("saurus", "eclipse", "pseuda", "abyss", "kleos", "empire", "entropy"):
        check_eq(f"exact '{species}'", rs(species), species)

    # Case-insensitive
    check_eq("'SAURUS' → saurus", rs("SAURUS"), "saurus")
    check_eq("'Eclipse' → eclipse", rs("Eclipse"), "eclipse")

    # Whitespace tolerance
    check_eq("' saurus ' → saurus", rs(" saurus "), "saurus")

    # Explicit aliases
    check_eq("alias 'sarus' → saurus", rs("sarus"), "saurus")
    check_eq("alias 'ecplise' → eclipse", rs("ecplise"), "eclipse")
    check_eq("alias 'pseud' → pseuda", rs("pseud"), "pseuda")
    check_eq("alias 'abys' → abyss", rs("abys"), "abyss")

    # Fuzzy match (via difflib, cutoff 0.85)
    check_eq("fuzzy 'saurs' → saurus", rs("saurs"), "saurus")
    check_eq("fuzzy 'sauru' → saurus", rs("sauru"), "saurus")

    # Bug 3 — sars must NOT resolve to saurus
    check_eq("Bug 3: 'sars' → None", rs("sars"), None)
    check_eq("Bug 3: 'SARS' → None", rs("SARS"), None)

    # Random nonsense
    check_eq("garbage → None", rs("random_nonsense_xyz"), None)
    check_eq("empty string → None", rs(""), None)


def test_version_helpers():
    section("7. _parse_version_tuple + _version_at_least")
    pt = getattr(argus_cli, "_parse_version_tuple", None)
    va = getattr(argus_cli, "_version_at_least", None)

    if pt is None or va is None:
        check("Post-patch version helpers available", False,
              "AttributeError — run patch_argus_cli.py first")
        return

    check_eq("'0.4.1' → (0, 4, 1)", pt("0.4.1"), (0, 4, 1))
    check_eq("'v1.0.0' → (1, 0, 0)", pt("v1.0.0"), (1, 0, 0))
    check_eq("'2.3' → (2, 3)", pt("2.3"), (2, 3))
    check_eq("'0.4.1rc1' → (0, 4, 1)", pt("0.4.1rc1"), (0, 4, 1))
    check_eq("'' → None", pt(""), None)
    check_eq("None → None", pt(None), None)

    check_eq("0.4.1 ≥ 0.4.1", va("0.4.1", "0.4.1"), True)
    check_eq("0.4.0 ≥ 0.4.1", va("0.4.0", "0.4.1"), False)
    check_eq("0.5.0 ≥ 0.4.1", va("0.5.0", "0.4.1"), True)
    check_eq("1.0.0 ≥ 0.4.1", va("1.0.0", "0.4.1"), True)
    check_eq("None ≥ 0.4.1 (can't tell, don't block)", va(None, "0.4.1"), True)
    check_eq("any ≥ None (no requirement)", va("0.1.0", None), True)
    check_eq("None ≥ None", va(None, None), True)


def test_installer_detection():
    section("8. _detect_installer — env vars must not affect detection")
    di = argus_cli._detect_installer

    result = di()
    check("returns a known installer",
          result in ("pip", "pipx", "uv", "conda"), f"got {result!r}")

    with patch.dict(os.environ, {"PIPX_HOME": "/tmp/fake_pipx"}, clear=False):
        result_with_env = di()
        check_eq("Bug 2: PIPX_HOME env does NOT force pipx",
                 result_with_env, result)

    with patch.dict(os.environ, {"UV_TOOL_DIR": "/tmp/fake_uv"}, clear=False):
        result_with_env = di()
        check_eq("UV_TOOL_DIR env does NOT force uv",
                 result_with_env, result)


def test_pip_install_command():
    section("9. _pip_install_command — command per installer")
    pic = argus_cli._pip_install_command

    with patch("argus_cli._detect_installer", return_value="pip"):
        cmd = pic("eclipse-cli")
        check("pip → pip install --upgrade",
              any("pip" in str(c) for c in cmd) and "install" in cmd,
              f"got {cmd!r}")

    with patch("argus_cli._detect_installer", return_value="pipx"):
        cmd = pic("eclipse-cli")
        check("pipx → pipx inject argus-db-cli",
              cmd[0] == "pipx" and "inject" in cmd and "argus-db-cli" in cmd,
              f"got {cmd!r}")

    with patch("argus_cli._detect_installer", return_value="uv"):
        cmd = pic("eclipse-cli")
        check("uv → uv tool install --with",
              cmd[0] == "uv" and "tool" in cmd and "--with" in cmd,
              f"got {cmd!r}")

    with patch("argus_cli._detect_installer", return_value="conda"):
        cmd = pic("eclipse-cli")
        check("conda → pip install --upgrade",
              any("pip" in str(c) for c in cmd) and "install" in cmd,
              f"got {cmd!r}")


def test_find_console_script():
    section("10. _find_console_script")
    fcs = argus_cli._find_console_script

    # Try `ls` (universal on Unix)
    ls = fcs("ls")
    check("finds 'ls' on PATH", ls is not None, f"got {ls!r}")

    nope = fcs("nonexistent_command_xyz_12345")
    check_eq("nonexistent → None", nope, None)


def test_package_version():
    section("11. _package_version")
    pv = argus_cli._package_version

    ver = pv("pip")
    check("finds version of 'pip'", ver is not None, f"got {ver!r}")
    if ver is not None:
        check("'pip' version is a string", isinstance(ver, str))

    nope = pv("definitely-nonexistent-package-xyz-12345")
    check_eq("nonexistent package → None", nope, None)


def test_parse_data_version():
    section("12. _parse_data_version — path vs genome count (Bug 7)")
    pdv = argus_cli._parse_data_version

    # Case 1: eclipse-style (path in parens)
    with patch("argus_cli.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            stdout="ECLIPSE-CLI v0.1.0\n Data version: 1.0.0  (/home/u/.eclipse/data)\n",
            stderr="",
        )
        result = pdv("/usr/bin/eclipse")
        check("eclipse: version extracted",
              result.get("version") == "1.0.0",
              f"got {result.get('version')!r}")
        check("eclipse: location extracted",
              result.get("location") == "/home/u/.eclipse/data",
              f"got {result.get('location')!r}")
        check_eq("eclipse: genomes is None", result.get("genomes"), None)

    # Case 2: pseuda-style (genome count in parens)
    with patch("argus_cli.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            stdout="PSEUDA-CLI v0.1.0\n Data version: 1.1.0  (59,409 genomes)\n",
            stderr="",
        )
        result = pdv("/usr/bin/pseuda")
        check("pseuda: version extracted",
              result.get("version") == "1.1.0",
              f"got {result.get('version')!r}")
        check("Bug 7: genome count in genomes slot",
              result.get("genomes") == 59409,
              f"got genomes={result.get('genomes')!r}")
        check("Bug 7: genome count NOT in location slot",
              "genomes" not in str(result.get("location", "")).lower(),
              f"location={result.get('location')!r}")

    # Case 3: no data version line
    with patch("argus_cli.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout="no version here", stderr="")
        result = pdv("/usr/bin/foo")
        check_eq("no version → all None",
                 (result.get("version"), result.get("location"),
                  result.get("genomes")),
                 (None, "", None))


def test_flag_promotion():
    section("13. Flag promotion in cmd_dispatch (mocked subprocess)")
    captured = []

    def fake_call(args):
        captured.append(list(args))
        return 0

    with patch("argus_cli.subprocess.call", side_effect=fake_call):
        with patch("argus_cli._find_console_script", return_value="/fake/eclipse"):
            with patch("argus_cli._package_version", return_value="0.1.0"):

                # Bug 1 — -o=file.txt must NOT become --o=file.txt
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["-o=file.txt", "--count"])
                sent = captured[-1] if captured else None
                check("Bug 1: -o=file.txt preserved",
                      sent is not None and "-o=file.txt" in sent,
                      f"sent {sent}")

                # -o path (space form) unchanged
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["-o", "file.txt", "--count"])
                sent = captured[-1] if captured else None
                check("-o path preserved",
                      sent is not None and "-o" in sent and "file.txt" in sent,
                      f"sent {sent}")

                # Multi-letter flag with = promotes
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["-st=131", "--count"])
                sent = captured[-1] if captured else None
                check("multi-letter -st=131 → --st=131",
                      sent is not None and "--st=131" in sent,
                      f"sent {sent}")

                # Multi-letter flag with space promotes
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["-st", "131", "--count"])
                sent = captured[-1] if captured else None
                check("multi-letter -st 131 → --st 131",
                      sent is not None and "--st" in sent and "131" in sent,
                      f"sent {sent}")

                # Single-letter -q unchanged
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["-q", "--count"])
                sent = captured[-1] if captured else None
                check("-q single letter preserved",
                      sent is not None and "-q" in sent,
                      f"sent {sent}")

                # --st 131 unchanged
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["--st", "131", "--count"])
                sent = captured[-1] if captured else None
                check("--st 131 unchanged",
                      sent is not None and "--st" in sent,
                      f"sent {sent}")

                # Bare word 'st 131' → --st 131
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["st", "131", "--count"])
                sent = captured[-1] if captured else None
                check("bare word 'st 131' → --st 131",
                      sent is not None and "--st" in sent and "131" in sent,
                      f"sent {sent}")

                # --output path unchanged
                captured.clear()
                argus_cli.cmd_dispatch("eclipse", ["--output", "file.txt", "--count"])
                sent = captured[-1] if captured else None
                check("--output path unchanged",
                      sent is not None and "--output" in sent,
                      f"sent {sent}")


def test_cmd_dispatch_errors():
    section("14. cmd_dispatch error handling")

    out, err, rv = capture_output(argus_cli.cmd_dispatch, "not_a_real_species", [])
    check_eq("unknown species → exit 1", rv, 1)
    check("unknown species → error message",
          "unknown" in err.lower() or "species" in err.lower(),
          f"stderr: {err[:200]}")

    with patch("argus_cli._find_console_script", return_value=None):
        out, err, rv = capture_output(argus_cli.cmd_dispatch, "eclipse", ["--count"])
        check_eq("species not installed → exit 1", rv, 1)
        check("species not installed → install hint",
              "install" in err.lower(),
              f"stderr: {err[:200]}")


def test_species_typo_tolerance():
    section("15. Species typo tolerance end-to-end")
    captured = []

    def fake_call(args):
        captured.append(list(args))
        return 0

    with patch("argus_cli.subprocess.call", side_effect=fake_call):
        with patch("argus_cli._find_console_script", return_value="/fake/eclipse"):
            with patch("argus_cli._package_version", return_value="0.1.0"):

                captured.clear()
                rv = argus_cli.cmd_dispatch("ecplise", ["--count"])
                check_eq("typo 'ecplise' dispatches eclipse", rv, 0)

                captured.clear()
                rv = argus_cli.cmd_dispatch("sars", ["--count"])
                check("Bug 3: 'sars' rejected",
                      rv != 0,
                      f"returned {rv} (expected non-zero)")


def test_cmd_version():
    section("16. cmd_version")
    out, err, rv = capture_output(argus_cli.cmd_version, ns())
    check_eq("returns 0", rv, 0)
    check("includes ARGUS-CLI", "ARGUS-CLI" in out)
    check("includes version info",
          "v" in out or "version" in out.lower())


def test_cmd_about():
    section("17. cmd_about")
    out, err, rv = capture_output(argus_cli.cmd_about, ns())
    check_eq("returns 0", rv, 0)
    check("includes author", "Brown Beckley" in out or "author" in out.lower())
    check("includes links",
          "github" in out.lower() or "argus-db" in out.lower())


def test_cmd_examples():
    section("18. cmd_examples")
    out, err, rv = capture_output(argus_cli.cmd_examples, ns())
    check_eq("returns 0", rv, 0)
    check("includes species",
          "SAURUS" in out or "ECLIPSE" in out)
    check("includes argus commands", "argus " in out)


def test_cmd_doctor():
    section("19. cmd_doctor")
    out, err, rv = capture_output(argus_cli.cmd_doctor, ns())
    check_eq("returns 0", rv, 0)
    check("includes installer info", "installer" in out.lower())
    check("includes environment info",
          "SAURUS_DATA_DIR" in out or "Environment" in out)


def test_print_help():
    section("20. print_help")
    out, err, rv = capture_output(argus_cli.print_help)
    check_eq("returns 0", rv, 0)
    check("mentions list", "list" in out.lower())
    check("mentions install", "install" in out.lower())
    check("mentions species dispatch", "species" in out.lower())


def test_print_banner():
    section("21. print_banner")

    out, err, rv = capture_output(argus_cli.print_banner, quiet=False, show_quote=False)
    check("no crash when quiet=False", rv is None or rv == 0)

    out, err, rv = capture_output(argus_cli.print_banner, quiet=True, show_quote=True)
    check("quiet=True → empty output",
          out == "" and err == "",
          f"got stdout={out[:50]!r}, stderr={err[:50]!r}")


def test_print_fun_fact():
    section("22. print_fun_fact")
    out, err, rv = capture_output(argus_cli.print_fun_fact)
    check("no crash", rv is None or rv == 0)


def test_cmd_list():
    section("23. cmd_list")

    def make_status(installed_set):
        base = {}
        for k, v in argus_cli.SPECIES_REGISTRY.items():
            base[k] = {
                **v,
                "installed": k in installed_set,
                "package_version": "0.1.0" if k in installed_set else None,
                "script_path": f"/usr/bin/{v['console_script']}" if k in installed_set else None,
                "data_version": "1.0.0" if k in installed_set else None,
                "data_location": f"/home/u/.{k}/data" if k in installed_set else "",
                "data_genomes": None,
            }
        return base

    with patch("argus_cli.get_species_status", return_value=make_status(set())):
        out, err, rv = capture_output(argus_cli.cmd_list, ns(json=False))
        check_eq("0 installed → returns 0", rv, 0)
        check("shows species table header",
              "Species" in out or "species" in out)

    with patch("argus_cli.get_species_status",
               return_value=make_status({"saurus", "eclipse"})):
        out, err, rv = capture_output(argus_cli.cmd_list, ns(json=False))
        check_eq("2 installed → returns 0", rv, 0)
        check("shows '2 of 4' or '2/4'",
              "2 of 4" in out or "2/4" in out,
              f"stdout: {out[:300]}")

    with patch("argus_cli.get_species_status",
               return_value=make_status({"saurus", "eclipse", "pseuda", "abyss"})):
        out, err, rv = capture_output(argus_cli.cmd_list, ns(json=False))
        check_eq("all 4 installed → returns 0", rv, 0)
        check("shows 'all 4' or '4 of 4'",
              "all 4" in out.lower() or "4 of 4" in out,
              f"stdout: {out[:300]}")


def test_cmd_install_dry_run():
    section("24. cmd_install --dry-run")

    out, err, rv = capture_output(
        argus_cli.cmd_install,
        ns(species=["eclipse"], all=False, dry_run=True)
    )
    check_eq("single species dry-run → returns 0", rv, 0)
    check("mentions eclipse-cli",
          "eclipse-cli" in err or "eclipse-cli" in out,
          f"stderr: {err[:200]}")

    out, err, rv = capture_output(
        argus_cli.cmd_install,
        ns(species=[], all=True, dry_run=True)
    )
    check_eq("--all dry-run → returns 0", rv, 0)

    out, err, rv = capture_output(
        argus_cli.cmd_install,
        ns(species=["not_a_species"], all=False, dry_run=True)
    )
    check_eq("unknown species → exit 1", rv, 1)

    out, err, rv = capture_output(
        argus_cli.cmd_install,
        ns(species=["eclipse"], all=True, dry_run=True)
    )
    check_eq("--all + species → exit 1", rv, 1)

    out, err, rv = capture_output(
        argus_cli.cmd_install,
        ns(species=[], all=False, dry_run=True)
    )
    check_eq("no args → exit 1", rv, 1)


def test_cmd_init_dry_run():
    section("25. cmd_init --dry-run")

    def fake_status():
        out = {}
        for k, v in argus_cli.SPECIES_REGISTRY.items():
            out[k] = {
                **v,
                "installed": k in {"saurus", "eclipse"},
                "package_version": "0.4.1" if k == "saurus" else "0.1.0",
                "script_path": f"/usr/bin/{v['console_script']}",
                "data_version": "1.0.0",
                "data_location": f"/home/u/.{k}/data",
                "data_genomes": None,
            }
        return out

    with patch("argus_cli.get_species_status", side_effect=fake_status):
        out, err, rv = capture_output(
            argus_cli.cmd_init,
            ns(species=[], all=True, dry_run=True, force=False, version=None)
        )
        check_eq("--all dry-run (2 installed) → returns 0", rv, 0)

    out, err, rv = capture_output(
        argus_cli.cmd_init,
        ns(species=["nope"], all=False, dry_run=True, force=False, version=None)
    )
    check_eq("unknown species → exit 1", rv, 1)

    out, err, rv = capture_output(
        argus_cli.cmd_init,
        ns(species=["eclipse"], all=True, dry_run=True, force=False, version=None)
    )
    check_eq("--all + species → exit 1", rv, 1)

    def empty_status():
        out = {}
        for k, v in argus_cli.SPECIES_REGISTRY.items():
            out[k] = {**v, "installed": False, "package_version": None,
                      "script_path": None, "data_version": None,
                      "data_location": "", "data_genomes": None}
        return out

    with patch("argus_cli.get_species_status", side_effect=empty_status):
        out, err, rv = capture_output(
            argus_cli.cmd_init,
            ns(species=[], all=True, dry_run=True, force=False, version=None)
        )
        check_eq("--all (0 installed) → exit 1", rv, 1)


def test_main_entry():
    section("26. main() — top-level entry point")

    out, err, rv = capture_output(argus_cli.main, [])
    check_eq("main([]) → 0", rv, 0)
    check("main([]) prints help",
          "USAGE" in out or "usage" in out.lower())

    out, err, rv = capture_output(argus_cli.main, ["version"])
    check_eq("main(['version']) → 0", rv, 0)
    check("prints ARGUS-CLI",
          "ARGUS-CLI" in out or "version" in out.lower())

    out, err, rv = capture_output(argus_cli.main, ["help"])
    check_eq("main(['help']) → 0", rv, 0)
    check("shows commands",
          "list" in out and "install" in out)

    out, err, rv = capture_output(argus_cli.main, ["examples"])
    check_eq("main(['examples']) → 0", rv, 0)
    check("shows species",
          "SAURUS" in out or "ECLIPSE" in out)

    out, err, rv = capture_output(argus_cli.main, ["about"])
    check_eq("main(['about']) → 0", rv, 0)

    out, err, rv = capture_output(argus_cli.main, ["doctor"])
    check_eq("main(['doctor']) → 0", rv, 0)

    out, err, rv = capture_output(argus_cli.main, ["list"])
    check_eq("main(['list']) → 0", rv, 0)

    out, err, rv = capture_output(argus_cli.main, ["notacommand"])
    check_eq("main(['notacommand']) → 1", rv, 1)

    out, err, rv = capture_output(argus_cli.main, ["quote"])
    check_eq("main(['quote']) → 0", rv, 0)

    out, err, rv = capture_output(argus_cli.main, ["fact"])
    check_eq("main(['fact']) → 0", rv, 0)

    out, err, rv = capture_output(argus_cli.main, ["-list"])
    check("main(['-list']) strips dash", rv == 0)


def test_color_support():
    section("27. Color support")
    sc = argus_cli._supports_color

    check("StringIO (non-TTY) → False", sc(io.StringIO()) is False)

    class FakeTTY:
        def isatty(self):
            return True

    with patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False):
        check("NO_COLOR → False even on TTY", sc(FakeTTY()) is False)


def test_palette():
    section("28. _Palette class")

    p_on = argus_cli._Palette(True)
    check_eq("enabled RED = ANSI", p_on.RED, "\033[91m")
    check_eq("enabled RESET = ANSI", p_on.RESET, "\033[0m")
    check_eq("enabled BOLD = ANSI", p_on.BOLD, "\033[1m")

    p_off = argus_cli._Palette(False)
    check_eq("disabled RED = ''", p_off.RED, "")
    check_eq("disabled RESET = ''", p_off.RESET, "")
    check_eq("disabled BOLD = ''", p_off.BOLD, "")

    check_eq("unknown attr → ''", p_off.NO_SUCH_ATTR, "")
    check_eq("unknown attr → '' (enabled)", p_on.NO_SUCH_ATTR, "")


# ---------------------------------------------------------------------------
# Report + main
# ---------------------------------------------------------------------------

def write_report(results, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write("=" * 72 + "\n")
        f.write("ARGUS-CLI Test Results\n")
        f.write("=" * 72 + "\n")
        f.write(f"argus_cli version: {getattr(argus_cli, '__version__', 'unknown')}\n")
        f.write(f"Python:            {sys.version.split()[0]}\n")
        f.write(f"Executable:        {sys.executable}\n")
        f.write(f"Platform:          {sys.platform}\n")
        f.write(f"Generated:         {datetime.now().isoformat(timespec='seconds')}\n")
        f.write(f"Repo root:         {REPO_ROOT}\n")
        f.write("=" * 72 + "\n")

        total_pass = total_fail = 0
        for name, status, detail in results:
            if name == "__section__":
                f.write(f"\n{'=' * 72}\n")
                f.write(f"  {status}\n")
                f.write(f"{'=' * 72}\n")
                continue
            if status == "PASS":
                total_pass += 1
                f.write(f"  [PASS] {name}\n")
            else:
                total_fail += 1
                f.write(f"  [FAIL] {name}\n")
                if detail:
                    for line in str(detail).splitlines():
                        f.write(f"          {line}\n")

        f.write("\n" + "=" * 72 + "\n")
        f.write(f"  TOTAL:  {total_pass + total_fail}\n")
        f.write(f"  PASS:   {total_pass}\n")
        f.write(f"  FAIL:   {total_fail}\n")
        f.write("=" * 72 + "\n")

        if total_fail == 0:
            f.write("\n  ✓ ALL TESTS PASSED\n")
        else:
            f.write(f"\n  ✗ {total_fail} TEST(S) FAILED\n")
            f.write("  Review the FAIL lines above.\n")

        return total_pass, total_fail


def main():
    print("=" * 72)
    print("ARGUS-CLI Test Suite")
    print("=" * 72)
    print(f"argus_cli version: {getattr(argus_cli, '__version__', 'unknown')}")
    print(f"Python:            {sys.version.split()[0]}")
    print(f"Executable:        {sys.executable}")
    print(f"Repo root:         {REPO_ROOT}")
    print("=" * 72)

    test_functions = [
        test_patch_status,
        test_module_metadata,
        test_species_registry,
        test_species_aliases,
        test_species_web_map,
        test_quotes_and_facts,
        test_resolve_species,
        test_version_helpers,
        test_installer_detection,
        test_pip_install_command,
        test_find_console_script,
        test_package_version,
        test_parse_data_version,
        test_flag_promotion,
        test_cmd_dispatch_errors,
        test_species_typo_tolerance,
        test_cmd_version,
        test_cmd_about,
        test_cmd_examples,
        test_cmd_doctor,
        test_print_help,
        test_print_banner,
        test_print_fun_fact,
        test_cmd_list,
        test_cmd_install_dry_run,
        test_cmd_init_dry_run,
        test_main_entry,
        test_color_support,
        test_palette,
    ]

    for fn in test_functions:
        try:
            fn()
        except Exception as e:
            tb = traceback.format_exc()
            check(f"{fn.__name__} raised {type(e).__name__}",
                  False, f"{type(e).__name__}: {e}\n{tb}")

    total_pass = sum(1 for _, s, _ in RESULTS if s == "PASS")
    total_fail = sum(1 for _, s, _ in RESULTS if s == "FAIL")
    total = total_pass + total_fail

    print("\n" + "=" * 72)
    print(f"  TOTAL:  {total}")
    print(f"  PASS:   {total_pass}")
    print(f"  FAIL:   {total_fail}")
    print("=" * 72)

    report_path = Path(__file__).resolve().parent / "test_results.txt"
    write_report(RESULTS, report_path)
    print(f"\nReport written to: {report_path}")

    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
