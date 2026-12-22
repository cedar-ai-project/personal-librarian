#!/usr/bin/env python3
"""Export every book with highlights or ideas on WeChat Reading into notes/<书名>/.

Run from the personal-librarian repository root with WEREAD_API_KEY set:
    python3 <skill-dir>/scripts/import_weread.py                 # import books not yet under notes/
    python3 <skill-dir>/scripts/import_weread.py --overwrite     # re-export books that already exist too
    python3 <skill-dir>/scripts/import_weread.py --list          # only list the books that would be imported

For each book it writes, in the format the rest of the repository expects:
- 划线与想法.md   highlights grouped by chapter, each idea right below the passage it belongs to;
- cover.jpg       the cover image shown on the website's bookshelf;
- meta.json       { "finished": true } when the book is marked as finished on WeChat Reading.
Then it runs write-reading-reflection's clean_notes.py on the new files.
"""

import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

GATEWAY = "https://i.weread.qq.com/api/agent/gateway"
SKILL_VERSION = "1.0.6"
NOTES = pathlib.Path("notes")
CLEAN_NOTES = pathlib.Path("skills/write-reading-reflection/scripts/clean_notes.py")


def call(api_name: str, **params) -> dict:
    body = json.dumps({"api_name": api_name, **params, "skill_version": SKILL_VERSION}).encode()
    req = urllib.request.Request(GATEWAY, data=body, headers={
        "Authorization": f"Bearer {os.environ['WEREAD_API_KEY']}",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def notebooks() -> list[dict]:
    """All books with notes, following the lastSort cursor until hasMore is 0."""
    books, last_sort = [], None
    while True:
        params = {"count": 100} | ({"lastSort": last_sort} if last_sort else {})
        res = call("/user/notebooks", **params)
        page = res.get("books", [])
        books += page
        if not res.get("hasMore") or not page:
            return books
        last_sort = page[-1]["sort"]


def my_reviews(book_id: str) -> list[dict]:
    reviews, synckey = [], 0
    while True:
        res = call("/review/list/mine", bookid=book_id, synckey=synckey, count=50)
        reviews += [r["review"] for r in res.get("reviews", []) if r.get("review")]
        if not res.get("hasMore"):
            return reviews
        synckey = res["synckey"]


def dir_name(title: str) -> str:
    return title.replace("/", "／").strip()


def span(value) -> tuple[int, int]:
    """"2959-3007" -> (2959, 3007)."""
    try:
        start, _, end = str(value).partition("-")
        return int(start), int(end or start)
    except ValueError:
        return 0, 0


def range_start(value) -> int:
    return span(value)[0]


def quote(text: str, prefix: str = "") -> list[str]:
    """One blockquote paragraph per line of text, separated by `>` lines; the prefix goes on the first one."""
    out = []
    for line in (line.strip() for line in text.splitlines()):
        if line:
            out += ([">"] if out else []) + [f"> {'' if out else prefix}{line}"]
    return out


def render(title: str, author: str, link: str | None, marks: dict, reviews: list[dict]) -> tuple[str, int, int]:
    chapters = {c["chapterUid"]: (c.get("chapterIdx", 0), c.get("title", "")) for c in marks.get("chapters", [])}
    highlights = marks.get("updated", [])
    items: dict = {}  # chapterUid -> [(position, kind, text)], kind 0 = highlight, 1 = idea
    for h in highlights:
        items.setdefault(h.get("chapterUid"), []).append((range_start(h.get("range")), 0, h.get("markText", "")))
    book_reviews, ideas = [], 0
    for r in reviews:
        content = (r.get("content") or "").strip()
        if not content:
            continue
        ideas += 1
        uid = r.get("chapterUid")
        if uid not in chapters and r.get("chapterName"):
            chapters[uid] = (r.get("chapterIdx") or 0, r.get("chapterName") or "")
        if r.get("range") and r.get("abstract"):
            # Put the idea right below the highlight that covers its passage (often a sentence inside a longer one).
            start, end = span(r["range"])
            covering = [s for h in highlights if h.get("chapterUid") == uid
                        for s in [span(h.get("range"))] if s[0] <= start and end <= s[1]]
            if covering:
                pos = min(covering)[0]
            else:
                # An idea on a passage that was not highlighted: show the passage too.
                pos = start
                items.setdefault(uid, []).append((pos, 0, r["abstract"]))
            items.setdefault(uid, []).append((pos, 1, content))
        elif uid in chapters:
            items.setdefault(uid, []).append((float("inf"), 1, content))
        else:
            book_reviews.append(content)

    out = [
        f"# 《{title}》划线与想法",
        "",
        f"- 作者：{author}",
        f"- 导出日期：{datetime.date.today().isoformat()}",
        *([f"- 来源：[打开阅读]({link})"] if link else []),
        f"- 划线数：{len(highlights)}，想法数：{ideas}",
    ]
    for uid in sorted(items, key=lambda u: chapters.get(u, (10**9, ""))[0]):
        out += ["", f"## {chapters.get(uid, (0, '其他'))[1] or '其他'}", ""]
        paragraphs = [quote(text, "**想法**：" if kind else "") for _, kind, text in sorted(items[uid], key=lambda i: i[:2])]
        for i, para in enumerate(p for p in paragraphs if p):
            out += ([">"] if i else []) + para
    if book_reviews:
        out += ["", "## 书评", ""]
        for i, text in enumerate(book_reviews):
            out += ([">"] if i else []) + quote(text, "**想法**：")
    return "\n".join(out) + "\n", len(highlights), ideas


def import_book(entry: dict) -> pathlib.Path:
    book_id = entry["bookId"]
    info = call("/book/info", bookId=book_id)
    book = entry.get("book") or {}
    title = info.get("title") or book.get("title") or book_id
    author = info.get("author") or book.get("author") or "未知"
    link = info.get("readerLink") or info.get("deepLink")
    md, highlights, ideas = render(title, author, link, call("/book/bookmarklist", bookId=book_id), my_reviews(book_id))

    folder = NOTES / dir_name(title)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "划线与想法.md").write_text(md, encoding="utf-8")
    cover = info.get("cover") or book.get("cover")
    if cover:
        # The API returns the t6_ size (250x360); t9_ is the 428x616 one used across this repository.
        for url in dict.fromkeys([re.sub(r"/t\d_", "/t9_", cover), cover]):
            try:
                with urllib.request.urlopen(url, timeout=30) as res:
                    (folder / "cover.jpg").write_bytes(res.read())
                break
            except OSError as err:
                print(f"  cover not downloaded from {url}: {err}")
    if entry.get("markedStatus") == 4:  # 4 = 读完 on WeChat Reading
        (folder / "meta.json").write_text('{ "finished": true }\n', encoding="utf-8")
    print(f"《{title}》 {highlights} highlights, {ideas} ideas -> {folder}")
    return folder


def main() -> None:
    if not (pathlib.Path("site").is_dir() and pathlib.Path("skills").is_dir()):
        sys.exit("Run this script from the personal-librarian repository root.")
    sys.stdout.reconfigure(line_buffering=True)  # keep our lines ordered with clean_notes.py's output
    if not os.environ.get("WEREAD_API_KEY"):
        sys.exit("WEREAD_API_KEY is not set: export WEREAD_API_KEY=<your_api_key>")
    overwrite, list_only = "--overwrite" in sys.argv, "--list" in sys.argv

    books = notebooks()
    todo = [b for b in books if overwrite or not (NOTES / dir_name((b.get("book") or {}).get("title", b["bookId"]))).exists()]
    print(f"{len(books)} book(s) with notes on WeChat Reading, {len(todo)} to import")
    if list_only:
        for b in todo:
            print(f"- 《{(b.get('book') or {}).get('title', b['bookId'])}》 划线 {b.get('noteCount', 0)}，想法 {b.get('reviewCount', 0)}")
        return

    folders = []
    for b in todo:
        try:
            folders.append(import_book(b))
        except Exception as err:  # keep going; report the book that failed
            print(f"failed: {b['bookId']} {(b.get('book') or {}).get('title', '')}: {err}")
    if folders and CLEAN_NOTES.exists():
        subprocess.run([sys.executable, str(CLEAN_NOTES), *map(str, folders)], check=False)
    print(f"Imported {len(folders)} of {len(todo)} book(s).")


if __name__ == "__main__":
    main()
