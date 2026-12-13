from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

COPIES = "copies"
TRANSCRIPTS = "transcripts"
STARTED = "started"
READINGS = "readings"
MARK = ".student-copies"
LOG = "transcribe.log"
OURS = (COPIES, TRANSCRIPTS, STARTED, READINGS, LOG, MARK)
VERSION_CONTROL = (".git", ".hg", ".svn", ".jj", ".fslckout", "_FOSSIL_")


class Refused(Exception):
    pass


def outside_version_control(root: Path) -> None:
    for folder in (root, *root.parents):
        for name in VERSION_CONTROL:
            if (folder / name).exists():
                raise Refused(f"{root} is under version control: {folder / name}")


def ours(root: Path) -> None:
    if not (root / MARK).is_file():
        raise Refused(f"{root} is not a folder of copies: it holds no {MARK}")
    linked = [name for name in OURS if (root / name).is_symlink()]
    if linked:
        raise Refused(f"{root / linked[0]} is a symbolic link")


def no_transcription_running(root: Path) -> None:
    lock = root / TRANSCRIPTS / ".lock"
    if not lock.is_file():
        return
    with lock.open("r+") as held:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused("the transcription script is running: wait for it") from None


def student_folder(name: str) -> str:
    if not re.fullmatch(r"\d+-[A-Za-z0-9-]+", name):
        raise argparse.ArgumentTypeError("write <GitHub id>-<login>")
    return name


def place(student: str, link: str) -> Path:
    host = re.sub(r"[^a-z0-9.-]", "", (urlsplit(link).hostname or "link").lower())
    return Path(student) / f"{host}-{hashlib.sha256(link.encode()).hexdigest()[:8]}"


def list_beside(copy: Path) -> Path:
    return copy.with_name(f"{copy.name}.json")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def hashes(folder: Path) -> dict[str, str]:
    found = sorted(folder.rglob("*"))
    for path in found:
        if path.is_symlink():
            raise Refused(f"{path} is a symbolic link: remove it, and name it left out")
    files = {
        path.relative_to(folder).as_posix(): sha256(path)
        for path in found
        if path.is_file()
    }
    if not files:
        raise Refused(f"{folder} holds no file")
    return files


def remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def forget_old_transcripts(
    transcripts: Path, listed: Path, new: dict[str, str]
) -> None:
    if not listed.is_file():
        remove(transcripts)
        return
    for old in json.loads(listed.read_text(encoding="utf-8"))["files"]:
        if new.get(old["path"]) != old["sha256"]:
            remove(transcripts / old["path"])


def check(given: argparse.Namespace) -> None:
    root = given.root
    outside_version_control(root)
    if not (root / MARK).is_file():
        if root.exists() and (not root.is_dir() or any(root.iterdir())):
            raise Refused(f"{root} already holds something else: name a new folder")
        root.mkdir(parents=True, exist_ok=True)
        (root / MARK).touch()
    ours(root)
    print(f"ready: {root}")


def start(given: argparse.Namespace) -> None:
    root = given.root
    outside_version_control(root)
    ours(root)
    where = place(given.student, given.link)
    listed = list_beside(root / COPIES / where)
    if listed.is_file() and not given.again:
        copied_at = json.loads(listed.read_text(encoding="utf-8"))["copied_at"]
        print(f"already copied on {copied_at}: {root / COPIES / where}")
        return
    started = root / STARTED / where
    remove(started)
    started.mkdir(parents=True)
    print(f"copy into: {started}")


def save(given: argparse.Namespace) -> None:
    root = given.root
    outside_version_control(root)
    ours(root)
    where = place(given.student, given.link)
    started, copy = root / STARTED / where, root / COPIES / where
    if not started.is_dir():
        raise Refused("this copy was not started")
    files = hashes(started)
    listed = list_beside(copy)
    no_transcription_running(root)
    forget_old_transcripts(root / TRANSCRIPTS / where, listed, files)
    listed.unlink(missing_ok=True)
    remove(copy)
    copy.parent.mkdir(parents=True, exist_ok=True)
    started.rename(copy)
    now = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    content = {
        "link": given.link,
        "copied_at": now,
        "files": [{"path": path, "sha256": digest} for path, digest in files.items()],
        "left_out": given.left_out,
        "dates_checked": not given.dates_unknown,
    }
    written = started.with_name(f"{started.name}.json")
    written.write_text(
        json.dumps(content, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    written.rename(listed)
    print(f"saved {len(files)} files: {listed}")


def delete(given: argparse.Namespace) -> None:
    root = given.root
    ours(root)
    no_transcription_running(root)
    held = [root / name for name in OURS if (root / name).exists()]
    for path in held:
        files = [file for file in path.rglob("*") if file.is_file()]
        inside = sorted(child.name for child in path.iterdir()) if path.is_dir() else []
        count = len(files) if path.is_dir() else 1
        print(f"{path}: {count} files {', '.join(inside)}".rstrip())
    kept = sorted(path.name for path in root.iterdir() if path not in held)
    if kept:
        print(f"left alone in {root}: {', '.join(kept)}")
    if not given.approved:
        print("Nothing was deleted. Once approved, run again with --approved.")
        return
    for path in held:
        remove(path)
    if not kept:
        root.rmdir()
    print("deleted")


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Keep the copies of what Students gave, outside any repository."
    )
    commands = parser.add_subparsers(required=True, metavar="command")
    for command, about in (
        (check, "refuse a folder under version control, else make it ready"),
        (start, "give the empty folder to copy one Student's link into"),
        (save, "put a started copy in its place, with the list of its files"),
        (
            delete,
            "show every copy, transcript and reading, and delete them if approved",
        ),
    ):
        one = commands.add_parser(command.__name__, help=about)
        one.set_defaults(command=command)
        one.add_argument("root", type=lambda path: Path(path).expanduser().resolve())
        if command in (start, save):
            one.add_argument("student", type=student_folder, help="<GitHub id>-<login>")
            one.add_argument("link", help="the link, as the Student gave it")
        if command is start:
            one.add_argument("--again", action="store_true", help="replace the copy")
        if command is save:
            one.add_argument(
                "--left-out", action="append", default=[], help="what, and why"
            )
            one.add_argument(
                "--dates-unknown", action="store_true", help="the host shows no date"
            )
        if command is delete:
            one.add_argument("--approved", action="store_true", help="really delete")
    return parser.parse_args()


def main() -> int:
    given = arguments()
    try:
        given.command(given)
    except Refused as reason:
        print(f"Refused: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
