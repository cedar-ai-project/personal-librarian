#!/usr/bin/env python3
"""Turn a fork of personal-librarian into an empty library for its new owner.

Run from the repository root of the fork:
    python3 <skill-dir>/scripts/reset_library.py --owner "显示名" --github <GitHub 用户名> [--dry-run]

It refuses to run in the upstream repository (cedar-ai-project/personal-librarian). In a fork it:
- deletes the previous owner's reading data: notes/, reflections/, profile/, knowledge/, recommendations/;
- writes library.config.json with the new owner (shown in the website footer);
- puts the new owner's name on the original writing and reading data in LICENSE-CONTENT and NOTICE.md,
  while the software keeps the original author's copyright notice (the GPL requires it to stay);
- points the website link in README.md and README.zh-CN.md at the fork's GitHub Pages address.
"""

import argparse
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys

UPSTREAM = "cedar-ai-project/personal-librarian"
UPSTREAM_SITE = "https://cedar-ai-project.github.io/personal-librarian/"
DATA_DIRS = ["notes", "reflections", "profile", "knowledge", "recommendations"]
UPSTREAM_COPYRIGHT = "Copyright 2026 Shanshan Shen (https://github.com/shen-shanshan)"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def origin_repo() -> str | None:
    """owner/repo of the origin remote, for both https and ssh URLs."""
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", git("remote", "get-url", "origin"))
    return m.group(1) if m else None


def site_url(repo: str) -> str:
    owner, name = repo.split("/")
    return f"https://{owner.lower()}.github.io/" + ("" if name.lower().endswith(".github.io") else f"{name}/")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--owner", required=True, help="name shown in the website footer and the content copyright")
    parser.add_argument("--github", help="GitHub user name of the owner, linked from the footer")
    parser.add_argument("--dry-run", action="store_true", help="only print what would change")
    args = parser.parse_args()

    if not (pathlib.Path("site").is_dir() and pathlib.Path("skills").is_dir()):
        sys.exit("Run this script from the personal-librarian repository root.")
    repo = origin_repo()
    if not repo:
        sys.exit("Could not read a GitHub origin remote. Fork the repository on GitHub and clone your fork first.")
    if repo.lower() == UPSTREAM:
        sys.exit(f"origin is the upstream repository {UPSTREAM}; refusing to delete its data. Run this in your fork.")
    if git("status", "--porcelain"):
        sys.exit("The working tree has uncommitted changes. Commit or stash them first.")

    year = datetime.date.today().year
    owner_url = f"https://github.com/{args.github}" if args.github else None
    content_copyright = f"Copyright {year} {args.owner}" + (f" ({owner_url})" if owner_url else "")
    url = site_url(repo)
    print(f"Fork: {repo}  site: {url}")

    for name in DATA_DIRS:
        path = pathlib.Path(name)
        if path.exists():
            print(f"delete {name}/ ({sum(1 for p in path.rglob('*') if p.is_file())} files)")
            if not args.dry_run:
                shutil.rmtree(path)

    config = {"owner": args.owner, **({"ownerUrl": owner_url} if owner_url else {}), "since": year}
    print(f"write library.config.json: {json.dumps(config, ensure_ascii=False)}")

    edits = {
        "LICENSE-CONTENT": [(UPSTREAM_COPYRIGHT, content_copyright)],
        "NOTICE.md": [(
            UPSTREAM_COPYRIGHT,
            f"Software: {UPSTREAM_COPYRIGHT}\n\nOriginal writing and reading data: {content_copyright}",
        )],
        "README.md": [(UPSTREAM_SITE, url)],
        "README.zh-CN.md": [(UPSTREAM_SITE, url)],
    }
    if args.dry_run:
        for file in edits:
            print(f"update {file}")
        return

    pathlib.Path("library.config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for file, replacements in edits.items():
        path = pathlib.Path(file)
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for old, new in replacements:
            text = text.replace(old, new, 1 if file == "NOTICE.md" else -1)
        path.write_text(text, encoding="utf-8")
        print(f"update {file}")


if __name__ == "__main__":
    main()
