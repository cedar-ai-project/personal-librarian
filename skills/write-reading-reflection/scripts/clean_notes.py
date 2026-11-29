#!/usr/bin/env python3
"""Tidy highlights and ideas exported from WeChat Reading.

Run from the personal-librarian repository root after every export:
    python3 <skill-dir>/scripts/clean_notes.py notes/投资第1课          # clean one book
    python3 <skill-dir>/scripts/clean_notes.py                         # clean every notes/*/划线与想法.md
    python3 <skill-dir>/scripts/clean_notes.py --check                 # only list what would change

For every blockquote paragraph (highlight or `**想法**：` idea) it:
- removes placeholders WeChat Reading leaves in the text, such as `[插图]`;
- drops paragraphs that held nothing but a placeholder;
- adds the missing `。` at the end of Chinese sentences.
Paragraphs that already end in punctuation (including colons, quote marks and brackets), short
terms of up to 4 characters such as `单例`, and English-only fragments are left as they are.
"""

import pathlib
import re
import sys

PLACEHOLDERS = re.compile(r"\[(?:插图|图片|公式|表格)\]")
END_PUNCT = set("。！？；：，、…—～~.!?;:,\"'“”‘’）)】]》」』>")
CJK = re.compile(r"[㐀-鿿]")


def clean_line(line: str) -> str | None:
    """Return the cleaned line, or None when the paragraph was only a placeholder."""
    if not line.startswith("> "):
        return line
    text = PLACEHOLDERS.sub("", line[2:])
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    if not text:
        return None if PLACEHOLDERS.search(line) else ">"
    if text[-1] not in END_PUNCT and CJK.search(text) and len(text) > 4:
        text += "。"
    return "> " + text


def tidy(lines: list[str]) -> list[str]:
    """Remove the `>` separators and blank lines left behind by dropped paragraphs."""
    out: list[str] = []
    for line in lines:
        if line == "" and out and out[-1] == ">":
            out.pop()
        prev = out[-1] if out else None
        if line in ("", ">") and prev in (None, "", ">"):
            continue
        out.append(line)
    return out


def clean_file(path: pathlib.Path, check: bool) -> int:
    lines = path.read_text(encoding="utf-8").split("\n")
    cleaned = [clean_line(line) for line in lines]
    changed = [(a, b or "(removed)") for a, b in zip(lines, cleaned) if a != b]
    if changed and not check:
        path.write_text("\n".join(tidy([c for c in cleaned if c is not None])), encoding="utf-8")
    for before, after in changed:
        print(f"{path}:\n  - {before[-40:]}\n  + {after[-40:]}" if check else f"{path}: {after[-40:]}")
    return len(changed)


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--check"]
    check = "--check" in sys.argv
    targets = [pathlib.Path(a) for a in args] or [pathlib.Path("notes")]
    files = []
    for t in targets:
        files += sorted(t.rglob("划线与想法.md")) if t.is_dir() else [t]
    total = sum(clean_file(f, check) for f in files)
    print(f"{total} paragraph(s) {'to fix' if check else 'fixed'} in {len(files)} file(s)")


if __name__ == "__main__":
    main()
