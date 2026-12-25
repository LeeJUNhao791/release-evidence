#!/usr/bin/env python3
"""Render a 15-second offline terminal demo GIF and sanitized transcript for release-evidence.

Runs the real `skills/release-evidence/scripts/release_evidence.py` CLI against
deterministic synthetic fixtures (matching `tests/test_release_evidence.py`):
  1. Tampered `--published-artifact` with `--run-smoke` -> exit 1 (`download.status: "failed"`,
     `smoke.status: "not_run"` withheld, `release_verified: false`).
  2. Matching `--published-artifact` with `--run-smoke` -> exit 0 (`download.status: "bytes_match"`,
     `smoke.status: "verified"`, `origin_verified: false`, `release_verified: false`).
  3. Reusing existing `--output` directory -> exit 2 (existing directory untouched).

Usage (from repository root, requires Pillow locally for GIF rendering):
    python -B docs/assets/render_demo.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any
import zipfile

ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = ASSETS_DIR.parents[1]
CLI_REL = "skills/release-evidence/scripts/release_evidence.py"
CLI_PATH = REPO_ROOT / CLI_REL
DEMO_COMMIT = "a" * 40

_HOME_USER = Path.home().name
_FORBIDDEN_PARTS = [
    r"(?<![A-Za-z])[A-Za-z]:[\\/]+",
    r"/(?:Users|home)/",
    r"AppData",
    r"/(?:Volumes|mnt|media)/",
    r"(?:sk-|ghp_|github_pat_|AKIA|AIza|xoxb-)[A-Za-z0-9_\-]+",
]
if len(_HOME_USER) >= 3:
    _FORBIDDEN_PARTS.insert(0, re.escape(_HOME_USER))
FORBIDDEN_RE = re.compile("|".join(_FORBIDDEN_PARTS), re.IGNORECASE)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _path_variants(path_obj: Path) -> set[str]:
    raw_forms = {str(path_obj)}
    try:
        raw_forms.add(str(path_obj.resolve()))
    except OSError:
        pass
    variants: set[str] = set()
    for form in raw_forms:
        variants.add(form)
        variants.add(form.replace("\\", "/"))
        variants.add(form.replace("/", "\\"))
        variants.add(form.replace("\\", "\\\\"))
    return variants


def _sanitize_text(text: str, extra_replacements: list[tuple[Path, str]]) -> str:
    """Redact host-specific paths, temp dirs, Python prefixes, usernames, and secrets."""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")

    # Redact ephemeral smoke extraction temp dir embedded in smoke.command BEFORE Path.home()
    cleaned = re.sub(
        r"[A-Za-z]:[\\/]+[^\"]*?release-evidence-[^\\/\s\"']+",
        "<SMOKE_TMP>",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"/[^\"]*?release-evidence-[^/\s\"']+",
        "<SMOKE_TMP>",
        cleaned,
    )

    replacements: list[tuple[Path, str]] = [
        *extra_replacements,
        (Path(tempfile.gettempdir()), "<SYS_TEMP>"),
        (Path(sys.executable), "<PYTHON>"),
        (Path(sys.executable).parent, "<PYTHON_DIR>"),
        (Path(sys.prefix), "<PYTHON_DIR>"),
        (Path(sys.base_prefix), "<PYTHON_DIR>"),
        (REPO_ROOT, "<REPO_ROOT>"),
        (Path.home(), "<USER_HOME>"),
    ]
    pairs: list[tuple[str, str]] = []
    for path_obj, token in replacements:
        for variant in _path_variants(path_obj):
            if variant:
                pairs.append((variant, token))
    for raw, token in sorted(pairs, key=lambda item: len(item[0]), reverse=True):
        cleaned = cleaned.replace(raw, token)
    cleaned = re.sub(
        r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+",
        "<USER_HOME>",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"/(?:Users|home)/[^/\s\"']+", "<USER_HOME>", cleaned)
    cleaned = re.sub(
        r"(?:sk-|ghp_|github_pat_|AKIA|AIza|xoxb-)[A-Za-z0-9_\-]+",
        "<REDACTED_SECRET>",
        cleaned,
    )
    _assert_sanitized(cleaned, "transcript")
    return cleaned


def _assert_sanitized(text: str, label: str) -> None:
    match = FORBIDDEN_RE.search(text)
    if match:
        raise RuntimeError(f"Sanitization check failed in {label}: {match.group(0)!r}")


def _build_fixture(work_dir: Path) -> tuple[Path, Path, Path]:
    archive = work_dir / "release.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        info = zipfile.ZipInfo("smoke.py", date_time=(2026, 1, 1, 0, 0, 0))
        info.external_attr = 0o644 << 16
        zf.writestr(info, 'print("smoke ok")\n')

    record = work_dir / "tests.json"
    record.write_text(
        json.dumps(
            {
                "source_commit": DEMO_COMMIT,
                "command": ["python", "-m", "unittest"],
                "exit_code": 0,
            }
        ),
        encoding="utf-8",
    )

    manifest = {
        "schema_version": 1,
        "source_commit": DEMO_COMMIT,
        "artifact": {
            "path": "release.zip",
            "sha256": _sha256(archive),
            "published_url": "https://example.org/release.zip",
        },
        "test_records": [{"path": "tests.json", "sha256": _sha256(record)}],
        "smoke": {"argv": ["{python}", "smoke.py"], "timeout_seconds": 5},
    }
    manifest_path = work_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    good_dl = work_dir / "download.zip"
    good_dl.write_bytes(archive.read_bytes())

    bad_dl = work_dir / "tampered.zip"
    bad_dl.write_bytes(b"tampered-release-bytes")

    return manifest_path, good_dl, bad_dl


def _run_cli(work_dir: Path, *args: str) -> tuple[subprocess.CompletedProcess[str], float]:
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-B", str(CLI_PATH), *args],
        cwd=work_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return proc, (time.perf_counter() - t0) * 1000.0


def _load_font(paths: list[str], size: int) -> Any:
    from PIL import ImageFont

    for fp in paths:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _write_demo_gif(
    gif_path: Path,
    fail_rep: dict[str, Any],
    pass_rep: dict[str, Any],
    fail_ms: float,
    pass_ms: float,
    fail_exit: int,
    pass_exit: int,
    guard_exit: int,
    guard_err_line: str,
) -> None:
    """Render a crisp 15-second terminal demo GIF (1040x500, 12 frames = 15,000 ms)."""
    from PIL import Image, ImageDraw

    width, height = 1040, 500
    font_candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    bold_candidates = [
        "C:/Windows/Fonts/consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "DejaVuSansMono-Bold.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]

    font = _load_font(font_candidates, 14)
    font_bold = _load_font(bold_candidates, 14)
    font_title = _load_font(bold_candidates, 14)
    font_small = _load_font(font_candidates, 13)

    c_bg = "#0b1020"
    c_chrome = "#111933"
    c_border = "#253252"
    c_text = "#e2e8f0"
    c_muted = "#94a3b8"
    c_cyan = "#38bdf8"
    c_green = "#34d399"
    c_red = "#f87171"
    c_amber = "#fbbf24"

    commit_short = f"{DEMO_COMMIT[:10]}...{DEMO_COMMIT[-4:]}"
    log_sha_short = pass_rep["smoke"]["log_sha256"][:16] + "..."

    s1_cmd: list[tuple[str, bool, str]] = [
        (c_cyan, True, f"$ python {CLI_REL} --manifest manifest.json \\"),
        (c_cyan, True, f"    --expected-commit {commit_short} --published-artifact tampered.zip --run-smoke --output report-fail"),
    ]
    s1_body: list[tuple[str, bool, str]] = [
        (
            c_red,
            True,
            f"[FAIL] exit={fail_exit} | release_verified={str(fail_rep['release_verified']).lower()} | {fail_ms:.0f} ms offline",
        ),
        (
            c_green,
            False,
            f"  - local_validation: \"{fail_rep['local_validation']['status']}\" | test_evidence: \"{fail_rep['test_evidence']['status']}\"",
        ),
        (
            c_red,
            False,
            f"  - download: \"{fail_rep['download']['status']}\" | origin_verified={str(fail_rep['download']['origin_verified']).lower()}",
        ),
        (c_red, False, f"    error: \"{fail_rep['download']['error']}\""),
        (
            c_amber,
            True,
            f"  ! smoke: \"{fail_rep['smoke']['status']}\"  (withheld after published artifact SHA-256 mismatch)",
        ),
        (c_muted, False, "  [REPORT] Wrote report-fail/report.json and report-fail/report.md"),
        (c_red, True, f"$ echo $?  -> {fail_exit}  (tampered download never executes smoke script)"),
    ]

    s2_cmd: list[tuple[str, bool, str]] = [
        (c_cyan, True, f"$ python {CLI_REL} --manifest manifest.json \\"),
        (c_cyan, True, f"    --expected-commit {commit_short} --published-artifact download.zip --run-smoke --output report-pass"),
    ]
    s2_body: list[tuple[str, bool, str]] = [
        (
            c_green,
            True,
            f"[PASS] exit={pass_exit} | release_verified={str(pass_rep['release_verified']).lower()} (always) | {pass_ms:.0f} ms offline",
        ),
        (
            c_green,
            False,
            f"  - local_validation: \"{pass_rep['local_validation']['status']}\" | test_evidence: \"{pass_rep['test_evidence']['status']}\"",
        ),
        (
            c_green,
            False,
            f"  - download: \"{pass_rep['download']['status']}\" | origin_verified={str(pass_rep['download']['origin_verified']).lower()}",
        ),
        (
            c_green,
            False,
            f"  - smoke: \"{pass_rep['smoke']['status']}\" | exit_code={pass_rep['smoke']['exit_code']} | log_sha256={log_sha_short}",
        ),
        (c_cyan, False, "  [REPORT] Retained manifest.json, test-record-0.json, smoke.log, report.json/.md"),
        (c_green, True, f"$ echo $?  -> {pass_exit}  (matching bytes != source provenance)"),
    ]

    # Avoid tofu glyphs in ASCII monospace terminal fonts when OS locale is non-English
    if not guard_err_line.isascii() and "WinError 183" in guard_err_line:
        guard_err_display = "Cannot create new output directory: [WinError 183] file exists: 'report-pass'"
    else:
        guard_err_display = guard_err_line

    s3_all: list[tuple[str, bool, str]] = [
        *s2_cmd,
        s2_body[0],
        s2_body[2],
        s2_body[3],
        s2_body[5],
        (c_muted, False, ""),
        (c_cyan, True, f"$ python {CLI_REL} --manifest manifest.json \\"),
        (c_cyan, True, f"    --expected-commit {commit_short} --output report-pass"),
        (c_amber, True, f"[GUARD] exit={guard_exit} | existing output directory preserved untouched"),
        (c_amber, False, f"  [stderr] {_truncate(guard_err_display, 92)}"),
        (c_muted, False, ""),
        (c_cyan, False, "Synthetic offline replay | Python 3.11+ stdlib | No network fetch | Exit 0 / 1 / 2"),
    ]

    # 12 frames totaling exactly 15,000 ms
    frame_specs: list[tuple[str, list[tuple[str, bool, str]], int, float, str]] = [
        ("1/3 Tampered Download (exit 1)", s1_cmd, 700, 0.08, c_red),
        ("1/3 Tampered Download (exit 1)", s1_cmd + s1_body[:2], 1000, 0.16, c_red),
        ("1/3 Tampered Download (exit 1)", s1_cmd + s1_body[:4], 1200, 0.25, c_red),
        ("1/3 Tampered Download (exit 1)", s1_cmd + s1_body[:5], 1200, 0.34, c_red),
        ("1/3 Tampered Download (exit 1)", s1_cmd + s1_body, 2100, 0.42, c_red),
        ("2/3 Match + Smoke (exit 0)", s2_cmd, 700, 0.50, c_green),
        ("2/3 Match + Smoke (exit 0)", s2_cmd + s2_body[:3], 1000, 0.60, c_green),
        ("2/3 Match + Smoke (exit 0)", s2_cmd + s2_body[:5], 1100, 0.69, c_green),
        ("2/3 Match + Smoke (exit 0)", s2_cmd + s2_body, 1900, 0.76, c_green),
        ("3/3 No-Overwrite Guard (exit 2)", s3_all[:9], 900, 0.84, c_amber),
        ("3/3 No-Overwrite Guard (exit 2)", s3_all[:11], 1200, 0.92, c_amber),
        ("3/3 No-Overwrite Guard (exit 2)", s3_all, 2000, 1.00, c_amber),
    ]

    total_ms = sum(spec[2] for spec in frame_specs)
    assert total_ms == 15000, f"Expected 15000 ms total duration, got {total_ms}"

    frames: list[Image.Image] = []
    durations: list[int] = []
    max_text_right = 0.0

    for stage_label, lines, duration_ms, progress, bar_color in frame_specs:
        img = Image.new("RGB", (width, height), c_bg)
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle([(8, 8), (width - 9, height - 9)], radius=14, fill=c_bg, outline=c_border, width=2)
        draw.rounded_rectangle([(10, 10), (width - 11, 48)], radius=12, fill=c_chrome)
        draw.rectangle([(10, 34), (width - 11, 48)], fill=c_chrome)
        draw.line([(10, 48), (width - 11, 48)], fill=c_border, width=1)

        draw.ellipse([(26, 23), (38, 35)], fill="#ef4444")
        draw.ellipse([(46, 23), (58, 35)], fill="#f59e0b")
        draw.ellipse([(66, 23), (78, 35)], fill="#10b981")

        draw.text((96, 21), "release-evidence — Offline Release Evidence Checker", fill=c_text, font=font_title)
        pill_w = 278
        draw.rounded_rectangle([(width - pill_w - 22, 17), (width - 22, 41)], radius=10, fill="#1e293b", outline="#334155")
        pill_text_w = draw.textlength(stage_label, font=font_small)
        pill_x = width - pill_w - 22 + (pill_w - pill_text_w) / 2
        draw.text((pill_x, 22), stage_label, fill=c_cyan, font=font_small)

        y = 66
        line_h = 28 if len(lines) <= 13 else 26
        for color, is_bold, text in lines:
            _assert_sanitized(text, f"GIF frame ({stage_label})")
            fnt = font_bold if is_bold else font
            if text:
                tw = draw.textlength(text, font=fnt)
                max_text_right = max(max_text_right, 28 + tw)
                draw.text((28, y), text, fill=color, font=fnt)
            y += line_h

        assert y <= height - 34, f"Vertical overflow: y={y} exceeds bar margin in stage {stage_label!r}"

        bar_y = height - 28
        draw.rounded_rectangle([(28, bar_y), (width - 28, bar_y + 8)], radius=4, fill="#1e293b")
        fill_w = max(12, int((width - 56) * progress))
        draw.rounded_rectangle([(28, bar_y), (28 + fill_w, bar_y + 8)], radius=4, fill=bar_color)

        frames.append(img.convert("P", palette=Image.ADAPTIVE, colors=64))
        durations.append(duration_ms)

    assert max_text_right <= width - 26, f"Horizontal overflow: max_text_right={max_text_right:.1f} > {width - 26}"

    gif_path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        gif_path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="re_demo_work_") as tmp:
        work_dir = Path(tmp)
        _build_fixture(work_dir)

        # 1. Tampered download withholds smoke -> exit 1
        fail_proc, fail_ms = _run_cli(
            work_dir,
            "--manifest", "manifest.json",
            "--expected-commit", DEMO_COMMIT,
            "--published-artifact", "tampered.zip",
            "--run-smoke",
            "--output", "report-fail",
        )
        assert fail_proc.returncode == 1, f"Expected exit 1, got {fail_proc.returncode}: {fail_proc.stderr}"
        fail_rep = json.loads((work_dir / "report-fail/report.json").read_text(encoding="utf-8"))
        assert fail_rep["download"]["status"] == "failed"
        assert fail_rep["smoke"]["status"] == "not_run"
        assert fail_rep["release_verified"] is False

        # 2. Matching download + opt-in smoke -> exit 0
        pass_proc, pass_ms = _run_cli(
            work_dir,
            "--manifest", "manifest.json",
            "--expected-commit", DEMO_COMMIT,
            "--published-artifact", "download.zip",
            "--run-smoke",
            "--output", "report-pass",
        )
        assert pass_proc.returncode == 0, f"Expected exit 0, got {pass_proc.returncode}: {pass_proc.stderr}"
        pass_rep = json.loads((work_dir / "report-pass/report.json").read_text(encoding="utf-8"))
        assert pass_rep["download"]["status"] == "bytes_match"
        assert pass_rep["download"]["origin_verified"] is False
        assert pass_rep["smoke"]["status"] == "verified"
        assert pass_rep["release_verified"] is False
        smoke_log = (work_dir / "report-pass/smoke.log").read_text(encoding="utf-8")

        # 3. Reuse existing --output -> exit 2
        guard_proc, _guard_ms = _run_cli(
            work_dir,
            "--manifest", "manifest.json",
            "--expected-commit", DEMO_COMMIT,
            "--output", "report-pass",
        )
        assert guard_proc.returncode == 2, f"Expected exit 2, got {guard_proc.returncode}"
        guard_err_line = next(
            (ln.strip() for ln in guard_proc.stderr.splitlines() if ln.strip()),
            "",
        )

        fail_rep_raw = (work_dir / "report-fail/report.json").read_text(encoding="utf-8").rstrip("\n")
        pass_rep_raw = (work_dir / "report-pass/report.json").read_text(encoding="utf-8").rstrip("\n")

        transcript_raw = "\n".join(
            [
                "# release-evidence — Offline CLI Execution Transcript",
                f"# Provenance: Executed locally via `python -B {CLI_REL}` (Python {sys.version.split()[0]} stdlib) against deterministic synthetic fixtures matching tests/test_release_evidence.py.",
                "# Boundary: Synthetic offline replay only (no network fetch; matching bytes != provenance; release_verified is always false).",
                "# Redactions: Host-specific paths replaced with <TMP_DIR>, <SMOKE_TMP>, <PYTHON>, <PYTHON_DIR>, <REPO_ROOT>, <USER_HOME>.",
                "",
                "=== 1/3 Tampered published artifact withholds --run-smoke ===",
                f"$ python -B {CLI_REL} --manifest manifest.json --expected-commit {DEMO_COMMIT} --published-artifact tampered.zip --run-smoke --output report-fail",
                fail_proc.stdout.rstrip("\n"),
                f"[exit_code={fail_proc.returncode}]",
                "",
                "--- report-fail/report.json ---",
                fail_rep_raw,
                "",
                "=== 2/3 Matching published artifact + opt-in smoke check ===",
                f"$ python -B {CLI_REL} --manifest manifest.json --expected-commit {DEMO_COMMIT} --published-artifact download.zip --run-smoke --output report-pass",
                pass_proc.stdout.rstrip("\n"),
                f"[exit_code={pass_proc.returncode}]",
                "",
                "--- report-pass/report.json ---",
                pass_rep_raw,
                "",
                "--- report-pass/smoke.log ---",
                smoke_log.rstrip("\n"),
                "",
                "=== 3/3 No-overwrite guard: reuse existing --output directory ===",
                f"$ python -B {CLI_REL} --manifest manifest.json --expected-commit {DEMO_COMMIT} --output report-pass",
                "[stderr]",
                guard_proc.stderr.rstrip("\n"),
                f"[exit_code={guard_proc.returncode}]",
                "",
            ]
        )

        transcript_clean = _sanitize_text(transcript_raw, [(work_dir, "<TMP_DIR>")])
        guard_err_clean = _sanitize_text(guard_err_line, [(work_dir, "<TMP_DIR>")])

        transcript_path = ASSETS_DIR / "release-evidence-demo-transcript.txt"
        transcript_path.write_text(transcript_clean, encoding="utf-8", newline="\n")

        gif_path = ASSETS_DIR / "release-evidence-demo.gif"
        _write_demo_gif(
            gif_path,
            fail_rep,
            pass_rep,
            fail_ms,
            pass_ms,
            fail_proc.returncode,
            pass_proc.returncode,
            guard_proc.returncode,
            guard_err_clean,
        )

    print(f"Wrote {transcript_path} ({transcript_path.stat().st_size} bytes)")
    print(f"Wrote {gif_path} ({gif_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
