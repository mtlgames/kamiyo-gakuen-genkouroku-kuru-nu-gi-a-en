"""jp_release.py: no Japanese in anything the game printed during the English tour (the release's "jp_left" step).

    python -X utf8 tools/jp_release.py      exit 1 on kana or kanji in a textlog, or when there is no textlog

It reads work/qa/run/en_*/textlog.tsv (tools/tour.py screens). The one-byte codes A1-DF draw the patch's own
punctuation, so half-width katakana is not Japanese here. Lines of the entries script/keep_jp.txt keeps in Japanese
(files no player reaches, which the tour's debug menu scenes still print) pass."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batches  # noqa: E402
import build  # noqa: E402
import textlog  # noqa: E402

JAPANESE = re.compile("[\u3041-\u30ff\u3400-\u9fff]")
CODES = re.compile(r"#\w+\[[^\]]*\]|\s")  # \s takes full-width spaces too


def lines(text):
    return [s for s in (CODES.sub("", p) for p in re.split(r"\n|#n", text)) if s]


def kept_lines():
    keep = batches.keep_jp()
    return {line for doc in build.read_script().values() for e in doc
            if not e.get("en") and (e["id"] in keep or e["id"].split(":")[0] + ":" in keep)
            for line in lines(e["jp"])}


def main():
    logs = sorted((textlog.ROOT / "work/qa/run").glob("en_*"))
    kept, seen, found = kept_lines(), 0, {}
    for row in textlog.rows(logs):
        seen += 1
        if any(JAPANESE.search(line) and line not in kept for line in lines(row[-1])):
            found.setdefault((row[0], row[-1]), None)
    for window, text in found:
        print(f"{window}\t{text!r}")
    print(f"jp_release: {seen} printed strings, {len(found)} with Japanese")
    return 1 if found or not seen else 0


if __name__ == "__main__":
    sys.exit(main())
