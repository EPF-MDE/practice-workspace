# Transcribing videos and taking frames for an Evidence reading

Research for [#155](https://github.com/EPF-MDE/practice-workspace/issues/155) (map [#153](https://github.com/EPF-MDE/practice-workspace/issues/153)), 2026-12-10. Question: when a Student's evidence is a folder of videos, text and screenshots, which tool chain turns the videos into transcripts and still frames an agent can read, with which settings, and how to avoid the pitfalls seen so far: transcriptions that leave an agent waiting, transcripts that loop, a full disk, frames picked by hand.

Sources: the whisper.cpp and FFmpeg primary docs and source (linked below), prior local work by the Instructor (a transcription tool, a podcast pipeline and one evidence reading of seven screen recordings, about 44 min), and measurements taken for this note on an Apple M1, 16 GB, whisper.cpp 1.9.5 and FFmpeg 9.0.2 from Homebrew.

## The answer

1. **Audio**: `ffmpeg -nostdin -loglevel error -y -i in.mov -ar 16000 -ac 1 -c:a pcm_s16le $TMP/in.wav`, into a temporary folder deleted after each file.
2. **Transcript**: `whisper-cli -m ggml-large-v3-turbo.bin -l <lang> --vad -vm ggml-silero-v6.2.0.bin -osrt -otxt -np -f $TMP/in.wav -of out/in`. Name the language; turn VAD on.
3. **Loops**: detect repeated cues after the run; re-run only the looping file with `-mc 0 -sns` (or `-mc 64`), from the loop's start if needed.
4. **Frames**: one frame per scene change (`select='gt(scene,0.3)'`), plus the timestamps the transcript points at, capped, scaled to 1280 px wide.
5. **No waiting**: one detached batch command transcribes the whole folder, one file at a time, and writes a marker per file. The agent reads the text and screenshots meanwhile, or ends its turn; it never sleeps in a loop on the batch.

## 1. Settings, from the primary sources

whisper-cli flags ([examples/cli/cli.cpp](https://github.com/ggml-org/whisper.cpp/blob/master/examples/cli/cli.cpp), [include/whisper.h](https://github.com/ggml-org/whisper.cpp/blob/master/include/whisper.h)):

| Flag                 | Default                                  | Use here                                                                                                                                                                                                                                                           |
| -------------------- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `-l`                 | `en`                                     | Always name it (`-l fr`). `-l auto` detects from the first window only.                                                                                                                                                                                            |
| `--vad -vm <silero>` | off                                      | On. Only speech segments are sent to the model ([README, VAD](https://github.com/ggml-org/whisper.cpp#voice-activity-detection-vad)); the model comes from `models/download-vad-model.sh silero-v6.2.0` (~0.9 MB). Thresholds: `-vt 0.5`, `-vspd 250`, `-vsd 100`. |
| `-mc`                | -1 (library 16384, capped at 224 tokens) | Context carried from the previous text: the source of most loops. `0` removes it, `64` or `32` keeps some.                                                                                                                                                         |
| `-sns`               | off                                      | Suppresses non-speech tokens.                                                                                                                                                                                                                                      |
| `-et`                | 2.40                                     | Raise to 2.8 against repeats ([#1507](https://github.com/ggml-org/whisper.cpp/issues/1507)).                                                                                                                                                                       |
| `-p`                 | 1                                        | Splits one file in chunks; accuracy can drop at chunk edges (whisper.h). Not useful.                                                                                                                                                                               |
| `-t`                 | min(4, cores)                            | Leave it: on Apple Silicon the model runs on the GPU through Metal by default (README).                                                                                                                                                                            |
| `-osrt -otxt -of`    | off                                      | SRT keeps timestamps for frames; TXT is for reading.                                                                                                                                                                                                               |

Input: whisper-cli decodes WAV, MP3, FLAC and OGG with miniaudio; it reads `.mov` only if built with `WHISPER_COMMON_FFMPEG=yes` ([README](https://github.com/ggml-org/whisper.cpp), section "FFmpeg support"), which the Homebrew build is not. Hence the WAV step.

Model sizes ([models/README.md](https://github.com/ggml-org/whisper.cpp/blob/master/models/README.md)): `large-v3-turbo` 1.5 GiB, `large-v3-turbo-q5_0` 547 MiB, `-q8_0` 834 MiB.

Loops: large-v3 repeats more than v2 ([#1507](https://github.com/ggml-org/whisper.cpp/issues/1507)); fixes reported there and in [#2755](https://github.com/ggml-org/whisper.cpp/issues/2755): `--vad`, `-mc 64` or `0`, `-et 2.8`, beam search `-bs 5` to `8`. [#3744](https://github.com/ggml-org/whisper.cpp/issues/3744) (open) discusses limiting the context instead of dropping it.

FFmpeg ([ffmpeg-filters](https://ffmpeg.org/ffmpeg-filters.html), [ffmpeg](https://ffmpeg.org/ffmpeg.html)):

- `select='gt(scene,0.3)'` keeps frames whose scene score (0 to 1) passes the threshold; add `showinfo` to log each frame's `pts_time`, and `-fps_mode vfr` so only those frames are written.
- `scdet=threshold=10` logs `lavfi.scd.time` and `lavfi.scd.score` per change (threshold in percent, "good values" 8 to 14); `scdet=s=1` passes only those frames.
- `mpdecimate` drops near-duplicate frames: a screen recording that barely moves collapses to its distinct states.
- `-ss T -i in.mov -frames:v 1` seeks before decoding: fast and exact for one frame at a transcript timestamp.
- FFmpeg 8.0 added a `whisper` audio filter (reads the video directly, `vad_model`, `format=srt`), but it needs `--enable-whisper`; the Homebrew FFmpeg 9.0.2 checked here does not have it.

## 2. Measured on an Apple M1, 16 GB

| Run                                                          | Audio     | Wall time      | Real-time factor      |
| ------------------------------------------------------------ | --------- | -------------- | --------------------- |
| Synthetic French speech, `-l fr`, no VAD (this note)         | 416 s     | 141 s          | 0.34                  |
| Same file, two processes at once (this note)                 | 2 × 416 s | 240 s for both | 0.29 per audio second |
| Same file, `--vad -mc 64` (this note)                        | 416 s     | 119 s          | 0.29                  |
| Prior local work, seven screen recordings, `-l auto`, no VAD | 2637 s    | ≤ 825 s        | ≤ 0.31                |
| Prior local work, one re-run with `-l fr -mc 0 -sns`         | 945 s     | ~244 s         | 0.26                  |
| Prior local work, a podcast, `-l fr --vad`                   | 960 s     | 260 s          | 0.27                  |

So **about 16 to 20 minutes of compute per hour of video**, free, on this machine; whisper-cli held about 2.1 GB of memory. A cloud service measured in prior local work cost $0.26 per audio hour, but it means sending a Student's recordings to a third party.

Two whisper-cli processes at once share the one GPU: together they took 240 s where one after the other would take about 282 s, a gain of about 15 %, while each file took 1.7 times longer (and a package install ran during part of that run, so the gain may be a little larger). Running in parallel saves little; it is the waiting, not the sequence, that costs. One sequential batch is enough. The synthetic speech has almost no silence, so VAD saved little time here (119 s against 141 s); on recordings with pauses it also skips the silent stretches.

Scene detection, on a synthetic 80 s 1280×720 video with three hard cuts: `select='gt(scene,0.3)'` found exactly the three cuts (20, 40, 60 s) in 4.6 s; `scdet=threshold=10` scored them 28 to 54.

## 3. Pitfalls and what avoids them

- **An agent waiting on the batch.** In prior local work an agent sat about 20 minutes on a `sleep` loop while seven files were transcribed in sequence. The batch is the slow part (about 0.3 × the video length); the agent should start it detached (`nohup batch.sh folder/ > out/batch.log 2>&1 &`), then read the folder's text and screenshots, and pick the transcripts up when the run reports, or at its next turn. Each file writes `out/<name>.srt` atomically (write to `.tmp`, then rename) and the batch skips files already done, so a stopped batch resumes.
- **Loops.** Seen on three of seven screen recordings in prior local work, over silence or quiet stretches, with `-l auto` and no VAD. Prior local work on lecture videos counted 4 suspect passages without VAD, 3 of them invented text, against 1 false alarm with VAD. Run with VAD and a named language first; after the run, flag any file where consecutive cues repeat (same text three times or more) and re-run only that file, or the span from the loop's start (`ffmpeg -ss <start>`), with `-mc 0 -sns`. When reading, collapse identical consecutive cues and say which spans stayed unreadable.
- **Disk.** 16 kHz mono 16-bit WAV is 32 KB/s, about 115 MB per hour; the model is 1.5 GiB (547 MiB quantized); a JPEG frame at 1280 px weighs tens to a few hundred KB. A full disk (120 MiB free) stopped prior local work. Check `df` before the batch, write WAVs to a temporary folder deleted per file, and never copy the videos.
- **Frames by hand.** Screen recordings change in steps: scene detection on the video gives the distinct screens, and the transcript's cues ("as you can see", a command, a URL) give the moments the Student points at. Take the union, drop frames under 2 s apart, cap at about 30 per hour of video, and name each frame by video and time (`3_0412.jpg`) so a quote in the letter can cite it. Scene thresholds for screen recordings are not documented; 0.3 found hard cuts, scrolling and typing may need a lower one: try it on the first video and adjust.
