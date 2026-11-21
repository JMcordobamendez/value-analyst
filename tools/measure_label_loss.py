"""How much extension evidence an older ``read_package`` lost, measured on the frozen ESEF golden caches.

    PYTHONPATH=src python tools/measure_label_loss.py [--old-ref a6c3559]

The older reader is ``src/valor/esef/package.py`` at the git ref (default: the commit before the shared
``xlink:label`` fix of Plan 7, Task 9). For every company of ``tests/golden/esef`` the fetch runs offline
twice, once with each reader, and prints (decision 0013, «Before the run»):

- ``packages``: package reads the fetch made, and how many of them the old reader gave fewer labels;
- ``gain``: distinct concepts that have a label with the current reader in some package and had none with the
  old one;
- ``gaps``: distinct concepts of the stored gaps, and how many had no label with the old reader.
"""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from test_esef_golden import COMPANIES, _cache  # noqa: E402

from valor.chart import load_ifrs  # noqa: E402
from valor.esef import package as current  # noqa: E402
from valor.esef import pipeline  # noqa: E402
from valor.esef.client import EsefClient  # noqa: E402
from valor.http import CachedFetcher  # noqa: E402
from valor.store import Store  # noqa: E402

GOLDEN = ROOT / "tests" / "golden"


def load_old(ref: str):
    source = subprocess.run(["git", "show", f"{ref}:src/valor/esef/package.py"], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "old_package.py"
        path.write_text(source, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("old_package", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["old_package"] = module
        spec.loader.exec_module(module)
    return module



def fetch_gaps(name: str, reader) -> tuple[dict[str, str | None], list[dict]]:
    """The stored gaps (concept -> label) of one fetch with ``reader``, and the labels of each package."""
    seen: list[dict] = []

    def read(body, prefixes):
        info = reader(body, prefixes)
        seen.append(dict(info.labels))
        return info

    pipeline.read_package = read
    spec = COMPANIES[name]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        import shutil
        shutil.copytree(_cache(name), root / "cache")
        if spec["sec"] and (GOLDEN / spec["sec"] / "cache").is_dir():
            shutil.copytree(GOLDEN / spec["sec"] / "cache", root / "cache", dirs_exist_ok=True)
        fetcher = CachedFetcher(root / "cache", offline=True)
        store = Store(root / "valor.sqlite")
        chart, ifrs = load_ifrs()
        pipeline.fetch_esef(store, EsefClient(fetcher), fetcher, root / "docs", chart, ifrs, spec["lei"],
                            name=name, fetched_on=date(2026, 10, 31))
        company = store.company(spec["lei"])
        gaps = {g["concept"]: g["detail"].get("label") for g in store.gaps(company.company_id)}
    return gaps, seen


def main() -> int:
    parser = argparse.ArgumentParser(prog="measure_label_loss")
    parser.add_argument("--old-ref", default="a6c3559")
    args = parser.parse_args()
    old = load_old(args.old_ref).read_package
    new = current.read_package
    total = {"gain": 0, "gaps": 0, "gaps_unlabelled": 0}
    for name in sorted(COMPANIES):
        old_gaps, old_seen = fetch_gaps(name, old)
        new_gaps, new_seen = fetch_gaps(name, new)
        gained = {c for labels in new_seen for c in labels} - {c for labels in old_seen for c in labels}
        short = sum(1 for o, n in zip(old_seen, new_seen, strict=True) if len(o) < len(n))
        unlabelled = sum(1 for c, label in old_gaps.items() if not label)
        print(f"{name}: packages {len(new_seen)}, with fewer labels under the old reader {short}; "
              f"gain {len(gained)} concepts; gaps {len(new_gaps)} concepts, {unlabelled} unlabelled by the "
              f"old reader, {sum(1 for c in new_gaps.values() if not c)} by the current one")
        total["gain"] += len(gained)
        total["gaps"] += len(new_gaps)
        total["gaps_unlabelled"] += unlabelled
    print(f"total: gain {total['gain']}, gap concepts {total['gaps']}, unlabelled by the old reader "
          f"{total['gaps_unlabelled']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
