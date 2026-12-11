"""Re-run the paper's offline experiments into paper/draft/results/.

Reuses paper/experiments/*.py unchanged; only their output directories are
redirected, so the original paper/results/ and paper/figures/ stay untouched.
Run from the repository root with .venv active:

    python paper/draft/experiments/rerun_offline.py

Writes portfolio_results.json, wf_*_weights.csv and guardrail_stress.json, plus
environment.json (interpreter, library versions, platform, git revision and the
SHA-256 of the frozen dataset). No network access is needed.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
sys.path.insert(0, str(REPO / "paper" / "experiments"))
sys.path.insert(0, str(REPO))

import common  # noqa: E402

RESULTS = DRAFT / "results"
RESULTS.mkdir(parents=True, exist_ok=True)
# The original scripts also draw their own versions of Figures 3 and 6; the
# revised figures come from make_figures.py, so those drafts go to a temp dir.
common.RES_DIR = RESULTS
common.FIG_DIR = Path(tempfile.mkdtemp(prefix="financeai_legacy_figs_"))

import llm_experiments  # noqa: E402  (imports RES_DIR from the patched module)
import portfolio_experiments  # noqa: E402


def environment() -> dict:
    def version(name: str) -> str | None:
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            return None

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True).stdout.strip()

    dataset = REPO / "data" / "raw" / "stock_prices.parquet"
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": platform.processor(),
        "packages": {p: version(p) for p in ("numpy", "pandas", "scipy", "matplotlib", "pyarrow",
                                             "langgraph", "openai", "langchain-groq", "fastapi",
                                             "scikit-learn")},
        "git_revision": git("rev-parse", "HEAD"),
        "git_dirty_paths": git("status", "--porcelain").splitlines(),
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
    }


def main() -> None:
    (RESULTS / "environment.json").write_text(json.dumps(environment(), indent=2))
    portfolio_experiments.main()
    llm_experiments.stress()
    print("results written to", RESULTS)


if __name__ == "__main__":
    main()
