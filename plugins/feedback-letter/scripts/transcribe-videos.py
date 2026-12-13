from __future__ import annotations

import argparse
import fcntl
import itertools
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

TOOLS = ("ffmpeg", "ffprobe", "whisper-cli")
SPEECH_MODEL = "ggml-large-v3-turbo.bin"
VOICE_MODEL = "ggml-silero-v6.2.0.bin"
DEFAULT_MODELS = Path("~/.cache/whisper.cpp")

SOUNDS = {".aac", ".aif", ".aiff", ".amr", ".flac", ".m4a", ".mp3", ".oga", ".ogg"}
SOUNDS |= {".opus", ".wav", ".wma"}
VIDEOS = {".3gp", ".avi", ".flv", ".m4v", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg"}
VIDEOS |= {".ogv", ".webm", ".wmv"}

PARTIAL = ".partial-"
LOCK = ".lock"

SCENE_CHANGE = 0.3
FRAMES_PER_HOUR = 30
FRAME_WIDTH = 1280
SECONDS_BETWEEN_FRAMES = 2
REPEATS_IN_A_LOOP = 3
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")

POINTING = {
    "en": r"\b(you can see|as you see|here(?:'s| is| are| we| you)|look at"
    r"|(?:let me|i'll|i will) (?:show|open|run|click)"
    r"|i'm (?:showing|opening|running|clicking)|on (?:the|my) screen)\b",
    "fr": r"\b(on voit|on peut voir|vous voyez|vous pouvez voir|voici|ici|regarde[zr]?"
    r"|regardons|à l'écran|je (?:vous )?montre|je (?:lance|clique)|j'ouvre)\b",
}
AGAINST_LOOPS = ("-mc", "0", "-sns")

ADDRESS = r"https?:|www\.|localhost"

WAV_BYTES_PER_SECOND = 32_000
FRAME_BYTES = 500_000
SPARE_BYTES = 500_000_000


class Failed(Exception):
    pass


@dataclass(frozen=True)
class Recording:
    path: Path
    seconds: float
    has_sound: bool
    has_picture: bool

    @property
    def frame_cap(self) -> int:
        return max(1, math.ceil(self.seconds * FRAMES_PER_HOUR / 3600))


@dataclass(frozen=True)
class Cue:
    start: str
    end: str
    text: str

    @property
    def middle(self) -> float:
        return (in_seconds(self.start) + in_seconds(self.end)) / 2


def in_seconds(stamp: str) -> float:
    hours, minutes, seconds = stamp.replace(",", ".").split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def run(command: list[str], folder: Path | None = None) -> str:
    done = subprocess.run(
        command,
        cwd=folder,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    if done.returncode != 0:
        said = done.stderr.strip().splitlines() or ["it said nothing"]
        raise Failed(f"{command[0]} failed: {said[-1]}")
    return done.stdout


def ffprobe(path: Path, *options: str) -> str:
    return run(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file", *options, str(path)]
    )


def last_packet_time(path: Path) -> float:
    listed = ffprobe(path, "-show_entries", "packet=pts_time", "-of", "json")
    times = [
        float(packet["pts_time"])
        for packet in json.loads(listed)["packets"]
        if "pts_time" in packet
    ]
    return max(times, default=0.0)


def probe(path: Path) -> Recording:
    shown = json.loads(
        ffprobe(path, "-show_format", "-show_streams", "-of", "json"),
    )
    kinds = {
        stream.get("codec_type")
        for stream in shown["streams"]
        if not stream.get("disposition", {}).get("attached_pic")
    }
    if not kinds & {"audio", "video"}:
        raise Failed("it holds neither sound nor picture")
    seconds = float(shown["format"].get("duration", 0)) or last_packet_time(path)
    return Recording(path, seconds, "audio" in kinds, "video" in kinds)


def probe_each(paths: list[Path]) -> tuple[list[Recording], dict[Path, str]]:
    recordings: list[Recording] = []
    failures: dict[Path, str] = {}
    for path in paths:
        try:
            recordings.append(probe(path))
        except Failed as error:
            failures[path] = str(error)
    return recordings, failures


def recordings_in(folder: Path) -> list[Path]:
    return sorted(
        Path(parent) / name
        for parent, _, names in os.walk(folder)
        for name in names
        if Path(name).suffix.lower() in SOUNDS | VIDEOS
        and not name.startswith(".")
        and not (Path(parent) / name).is_symlink()
    )


def missing_tools(models: Path) -> list[str]:
    tools = [f"{tool}, not on the PATH" for tool in TOOLS if not shutil.which(tool)]
    files = [models / SPEECH_MODEL, models / VOICE_MODEL]
    return tools + [f"{file}, the model file" for file in files if not file.is_file()]


def bytes_needed(recordings: list[Recording]) -> int:
    longest = max((recording.seconds for recording in recordings), default=0)
    frames = sum(recording.frame_cap for recording in recordings)
    return int(longest * WAV_BYTES_PER_SECOND) + frames * FRAME_BYTES + SPARE_BYTES


def bytes_free(folder: Path) -> int:
    existing = next(place for place in (folder, *folder.parents) if place.exists())
    return shutil.disk_usage(existing).free


def read_cues(srt: Path) -> list[Cue]:
    cues = []
    for block in srt.read_text(encoding="utf-8", errors="replace").split("\n\n"):
        _, _, timed = block.strip().partition("\n")
        span, _, text = timed.partition("\n")
        if " --> " in span:
            start, end = span.split(" --> ")
            cues.append(Cue(start, end.strip(), " ".join(text.split())))
    return cues


def extract_sound(recording: Recording, work: Path) -> None:
    run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file"]
        + ["-i", str(recording.path), "-vn", "-ar", "16000", "-ac", "1"]
        + ["-c:a", "pcm_s16le", "sound.wav"],
        work,
    )


def whisper(spoken: str, models: Path, work: Path, *options: str) -> list[Cue]:
    srt = work / "cues.srt"
    srt.unlink(missing_ok=True)
    run(
        ["whisper-cli", "-m", str(models / SPEECH_MODEL), "-l", spoken]
        + ["--vad", "-vm", str(models / VOICE_MODEL), *options]
        + ["-np", "-osrt", "-of", "cues", "-f", "sound.wav"],
        work,
    )
    if not srt.is_file():
        raise Failed("whisper-cli wrote no transcript")
    return read_cues(srt)


def same_words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold())) or text


def repeated(cue: Cue, times: int, text: str) -> str:
    return f"{cue.start} --> {cue.end} repeated {times} times: {text}"


def collapse_sentences(cue: Cue) -> tuple[Cue, list[str]]:
    kept: list[str] = []
    unreadable = []
    for _, same in itertools.groupby(SENTENCE_END.split(cue.text), key=same_words):
        said = list(same)
        if len(said) < REPEATS_IN_A_LOOP:
            kept.extend(said)
            continue
        kept.append(said[0])
        unreadable.append(repeated(cue, len(said), said[0]))
    return Cue(cue.start, cue.end, " ".join(kept)), unreadable


def collapse(cues: list[Cue]) -> tuple[list[Cue], list[str]]:
    collapsed = []
    unreadable = []
    for _, same in itertools.groupby(cues, key=lambda cue: same_words(cue.text)):
        said = list(same)
        if len(said) < REPEATS_IN_A_LOOP:
            for cue in said:
                once, loops = collapse_sentences(cue)
                collapsed.append(once)
                unreadable.extend(loops)
            continue
        loop, _ = collapse_sentences(Cue(said[0].start, said[-1].end, said[0].text))
        collapsed.append(loop)
        unreadable.append(repeated(loop, len(said), loop.text))
    return collapsed, unreadable


def write_transcript(cues: list[Cue], folder: Path, name: str) -> None:
    blocks = [
        f"{number}\n{cue.start} --> {cue.end}\n{cue.text}\n"
        for number, cue in enumerate(cues, start=1)
    ]
    (folder / f"{name}.srt").write_text("\n".join(blocks), encoding="utf-8")
    lines = "".join(f"{cue.text}\n" for cue in cues)
    (folder / f"{name}.txt").write_text(lines, encoding="utf-8")


def scene_changes(recording: Recording) -> list[float]:
    printed = run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file"]
        + ["-i", str(recording.path), "-an", "-vf"]
        + [f"select='gt(scene,{SCENE_CHANGE})',metadata=print:file=-"]
        + ["-f", "null", os.devnull]
    )
    return [float(time) for time in re.findall(r"pts_time:([\d.]+)", printed)]


def pointed_moments(cues: list[Cue], spoken: str) -> list[float]:
    pointing = re.compile(
        "|".join(filter(None, [ADDRESS, POINTING.get(spoken)])), re.IGNORECASE
    )
    return [cue.middle for cue in cues if pointing.search(cue.text.replace("’", "'"))]


def apart(moments: list[float], kept: list[float]) -> list[float]:
    chosen: list[float] = []
    for moment in sorted(moments):
        if all(abs(moment - k) >= SECONDS_BETWEEN_FRAMES for k in kept + chosen):
            chosen.append(moment)
    return chosen


def spread(moments: list[float], places: int) -> list[float]:
    if len(moments) <= places:
        return moments
    return [moments[int((i + 0.5) * len(moments) / places)] for i in range(places)]


def frame_moments(recording: Recording, cues: list[Cue], spoken: str) -> list[float]:
    within = [m for m in pointed_moments(cues, spoken) if m < recording.seconds]
    pointed = spread(apart(within, []), recording.frame_cap)
    opening = min(1.0, recording.seconds / 2)
    screens = apart([opening, *scene_changes(recording)], pointed)
    return sorted(pointed + spread(screens, recording.frame_cap - len(pointed)))


def take_frames(
    recording: Recording, moments: list[float], work: Path, folder: Path
) -> int:
    taken = 0
    for moment in moments:
        run(
            ["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file"]
            + ["-ss", f"{moment:.3f}", "-i", str(recording.path), "-frames:v", "1"]
            + ["-vf", f"scale={FRAME_WIDTH}:-2", "-q:v", "3", "-update", "1"]
            + ["frame.jpg"],
            work,
        )
        frame = work / "frame.jpg"
        if frame.is_file():
            minutes, seconds = divmod(int(moment), 60)
            name = f"{recording.path.stem}_{minutes:02d}{seconds:02d}.jpg"
            frame.rename(folder / name)
            taken += 1
    if moments and not taken:
        raise Failed("ffmpeg took no frame")
    return taken


def transcribe(
    recording: Recording, spoken: str, models: Path, output: Path, to: Path
) -> str:
    name = recording.path.stem
    with tempfile.TemporaryDirectory(prefix=PARTIAL, dir=output) as temporary:
        work = Path(temporary)
        whole = work / "whole"
        whole.mkdir()
        cues: list[Cue] = []
        unreadable: list[str] = []
        if recording.has_sound:
            extract_sound(recording, work)
            cues, unreadable = collapse(whisper(spoken, models, work))
            if unreadable:
                say(f"  {len(unreadable)} loops: made again")
                cues, unreadable = collapse(
                    whisper(spoken, models, work, *AGAINST_LOOPS)
                )
        write_transcript(cues, whole, name)
        if unreadable:
            spans = "".join(f"{span}\n" for span in unreadable)
            (whole / f"{name}.unreadable.txt").write_text(spans, encoding="utf-8")
        frames = 0
        if recording.has_picture:
            moments = frame_moments(recording, cues, spoken)
            frames = take_frames(recording, moments, work, whole)
        to.parent.mkdir(parents=True, exist_ok=True)
        whole.rename(to)
    return f"{len(cues)} cues, {frames} frames, {len(unreadable)} spans unreadable"


def language(name: str) -> str:
    if name == "auto" or not name.isalpha():
        raise argparse.ArgumentTypeError("name the language spoken, such as fr")
    return name


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transcribe every video and sound of a folder, and take frames."
    )
    parser.add_argument("folder", type=Path, help="the folder to read, with its own")
    parser.add_argument("output", type=Path, help="the folder to write to")
    parser.add_argument(
        "--language", type=language, required=True, help="the language spoken: fr, en"
    )
    parser.add_argument(
        "--models",
        type=Path,
        default=DEFAULT_MODELS,
        help=f"the folder of {SPEECH_MODEL} and {VOICE_MODEL} (default: %(default)s)",
    )
    return parser.parse_args()


def say(line: str) -> None:
    print(line, flush=True)


def refuse(reasons: list[str]) -> int:
    print("Nothing was started. Missing:", file=sys.stderr)
    for reason in reasons:
        print(f"- {reason}", file=sys.stderr)
    return 2


def main() -> int:
    given = arguments()
    folder = given.folder.expanduser().resolve()
    output = given.output.expanduser().resolve()
    models = given.models.expanduser().resolve()

    missing = missing_tools(models)
    if not folder.is_dir():
        missing.append(f"{folder}, the folder to read")
    if missing:
        return refuse(missing)

    paths = recordings_in(folder)
    waiting = [p for p in paths if not (output / p.relative_to(folder)).is_dir()]
    recordings, failures = probe_each(waiting)
    needed, free = bytes_needed(recordings), bytes_free(output)
    if free < needed:
        return refuse(
            [f"disk space: {needed / 1e9:.1f} GB needed, {free / 1e9:.1f} GB free"]
        )

    output.mkdir(parents=True, exist_ok=True)
    with (output / LOCK).open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"Another run is writing to {output}.", file=sys.stderr)
            return 2
        for left_over in output.glob(f"{PARTIAL}*"):
            shutil.rmtree(left_over)
        say(f"{len(paths)} videos and sounds, {len(paths) - len(waiting)} already done")
        for number, recording in enumerate(recordings, start=1):
            name = recording.path.relative_to(folder)
            say(f"{number}/{len(recordings)} {name} ({recording.seconds / 60:.1f} min)")
            try:
                made = transcribe(
                    recording, given.language, models, output, output / name
                )
                say(f"  done: {made}")
            except (Failed, OSError) as error:
                failures[recording.path] = str(error)
                say(f"  failed: {error}")

    say(f"{len(waiting) - len(failures)} made, {len(failures)} failed")
    for path, reason in failures.items():
        say(f"- {path.relative_to(folder)}: {reason}")
    return 1 if failures else 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    sys.exit(main())
