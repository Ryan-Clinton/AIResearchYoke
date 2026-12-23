"""Copy one hypothesis's own record into docs/evidence/NAME/: the request the model was given, its answer, its
idea, its code (and the independent planting code, if any) and the engine's result with every measurement. The
stored stage files (per-block scores, often megabytes) stay in the project. Home folders in paths are shortened
to ~. Usage: python tools/evidence_bundle.py HYPOTHESIS_FOLDER NAME"""
import re
import shutil
import sys
from pathlib import Path

KEEP = ("request.md", "answer.md", "idea.json", "independent_answer.md", "result.json")


def main(src, name):
    src, out = Path(src), Path(__file__).resolve().parents[1] / "docs" / "evidence" / name
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.iterdir()):
        if f.is_file() and (f.name in KEEP or f.suffix == ".py"):
            text = f.read_text(encoding="utf-8")
            text = re.sub(r"/home/[^/\"'\s]+/", "~/", text)
            text = re.sub(r"[A-Za-z]:\\\\Users\\\\[^\\\"]+\\\\", r"~\\\\", text)
            (out / f.name).write_text(text, encoding="utf-8")
            print(out / f.name)


if __name__ == "__main__":
    main(*sys.argv[1:3])
