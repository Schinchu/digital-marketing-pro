#!/usr/bin/env python3
"""Offline demo of four Digital Marketing Pro scripts. No network, no accounts, standard library only.

    python demo/run_demo.py

1. agent-readiness-audit  a broken site vs a fixed one (NOT_READY, then READY)
2. sample-size-calculator how many visitors an A/B test needs
3. ad-budget-pacer        is a campaign overspending?
4. budget-optimizer       where should the next dollar go?

Scripts run with a throw-away CLAUDE_MARKETING_HOME, so nothing is written to your home folder.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DEMO = ROOT / "demo"


def run(script: str, *args: str, env: dict) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *args],
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT, env=env)
    return proc.returncode, proc.stdout


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def heading(text: str) -> None:
    print(f"\n{'=' * 78}\n{text}\n{'=' * 78}")


def main() -> int:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    with tempfile.TemporaryDirectory() as home:
        env["CLAUDE_MARKETING_HOME"] = home
        broken, healthy = DEMO / "broken-site", DEMO / "healthy-site"

        heading("1. Can AI agents use this site?  (agent-readiness-audit)")
        for label, d, extra in (("BEFORE", broken, ["--expect", "Acme Anvil"]), ("AFTER", healthy, ["--expect", "Acme"])):
            htmls = sorted(d.glob("*.html"))
            args = ["--robots", rel(d / "robots.txt"), "--feed", rel(d / "products.tsv"), "--format", "text", *extra]
            for h in htmls:
                args += ["--html", rel(h)]
            code, out = run("agent-readiness-audit.py", *args, env=env)
            lines = out.splitlines()
            print(f"\n[{label}] exit code {code}")
            print("\n".join(l for l in lines if not l.startswith("Note:")))

        heading("2. How many visitors does an A/B test need?  (sample-size-calculator)")
        code, out = run("sample-size-calculator.py", "--baseline-rate", "0.03", "--mde", "0.2",
                        "--mde-type", "relative", "--daily-traffic", "1500", env=env)
        d = json.loads(out)
        print(f"3% baseline, +20% relative lift: {d['sample_size_per_variant']:,} visitors per variant, "
              f"about {d['estimated_days']} days at 1,500 visitors a day")

        heading("3. Is the campaign overspending?  (ad-budget-pacer)")
        code, out = run("ad-budget-pacer.py", "--budget", "10000", "--period-days", "30",
                        "--days-elapsed", "12", "--spend-to-date", "5200", env=env)
        d = json.loads(out)
        print(f"{d['pacing']['pace_percent']:.0f}% of expected spend ({d['pacing']['status']}). "
              f"Projected total: ${d['projection']['projected_total_spend']:,.0f} on a ${d['budget']:,.0f} budget.")
        print("->", d["recommendations"][0])

        heading("4. Where should the next dollar go?  (budget-optimizer)")
        code, out = run("budget-optimizer.py", "--file", rel(DEMO / "channels.json"), "--total-budget", "7500", env=env)
        d = json.loads(out)
        print(f"{'Channel':<8} {'Now':>8} {'Optimised':>10} {'Change':>8}")
        for c in d["optimized_allocation"]["channels"]:
            print(f"{c['name']:<8} {c['current_spend']:>8,.0f} {c['optimized_spend']:>10,.0f} {c['change_percent']:>+7.0f}%")
        imp = d["projected_improvement"]
        print(f"Projected revenue {imp['revenue_change_percent']:+.1f}% (model: square-root diminishing returns)")
        for w in d["warnings"]:
            print("! ", w)
    print("\nDone. Every number above came from a deterministic script run you can repeat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
