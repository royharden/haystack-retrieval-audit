"""Prove selected regressions are caught, using disposable copies under this folder."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main() -> None:
    root = Path(__file__).resolve().parent
    mutants = [
        ("document-id", "fixtures/documents.json", '"OPS-01"', '"OPS-99"',
         "tests/test_retrieval.py::test_index_identity"),
        ("category-filter", "retrieval.py", "query=query, filters=filters,",
         "query=query, filters=None,", "tests/test_retrieval.py::test_category_isolation"),
    ]
    for name, filename, before, after, test in mutants:
        with tempfile.TemporaryDirectory(prefix="mutation-", dir=root) as folder:
            target = Path(folder)
            for path in ["offline.py", "retrieval.py", "evaluate.py", "pyproject.toml"]:
                shutil.copy2(root / path, target / path)
            for path in ["fixtures", "tests"]:
                shutil.copytree(root / path, target / path, ignore=shutil.ignore_patterns("__pycache__"))
            source = target / filename
            content = source.read_text(encoding="utf-8")
            if content.count(before) != 1:
                raise RuntimeError(f"Mutation anchor changed: {name}")
            source.write_text(content.replace(before, after), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", test],
                                    cwd=target, capture_output=True, text=True)
            # 1 is assertion failure; collection errors (2) do not count as a kill.
            if result.returncode != 1 or "1 failed" not in result.stdout:
                raise RuntimeError(f"Mutant not caught: {name}\n{result.stdout}\n{result.stderr}")
            print(f"KILLED {name}: {test} (pytest exit 1, assertion failure)")


if __name__ == "__main__":
    main()
