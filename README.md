<div align="center">

# 🎙️ Inner Science

**Turn a recorded talk into podcast scripts for VoiceStudio.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![faster-whisper large-v3](https://img.shields.io/badge/faster--whisper-large--v3-0F766E)](https://github.com/SYSTRAN/faster-whisper)
[![Made for VoiceStudio](https://img.shields.io/badge/made%20for-VoiceStudio-E8590C)](https://github.com/debpalash/VoiceStudio)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-0078D6)

[Guide](1-guide/) · [Sources](2-sources/) · [Episodes](3-episodes/) · [Tools](4-tools/)

</div>

---

A recorded talk goes in as audio. It is transcribed, and the transcript becomes a two-voice podcast script that VoiceStudio reads aloud.

## 🔄 How it works

```mermaid
flowchart LR
    A["🎧 Talk<br/>audio"] --> B["📝 Transcript<br/>Whisper + gap repair"]
    B --> C["✍️ Script<br/>Harry and Muniraj"]
    C --> D["✅ Checks<br/>style + Devanagari"]
    D --> E["🎙️ VoiceStudio<br/>render to mp3"]
```

| Step | What happens | Where |
| :-- | :-- | :-- |
| **1. Audio** | The recording goes in. | `2-sources/<talk>/audio/` |
| **2. Transcript** | Whisper transcribes it. The stretches it cut off are found and transcribed again. | `4-tools/ingest/` |
| **3. Script** | Each episode is written from the repaired transcript, following the style guide. | `3-episodes/<episode>/script.txt` |
| **4. Checks** | The style check runs. Hindi still in Latin letters is listed, because it must be Devanagari. | `4-tools/script/` |
| **5. Voice** | `script.txt` is imported into VoiceStudio and rendered. The mp3 goes in the episode's `audio/` folder. | `3-episodes/<episode>/audio/` |

## 🎭 The voices

| Voice | Who | Direction that opens each line |
| :-- | :-- | :-- |
| **Harry** | A host and practical beginner who asks the plain questions. | `(natural conversational tone, natural pace, understated, <mood>)` |
| **Lina** | A host who carries continuity and asks reflective questions. | `(natural conversational tone, natural pace, understated, <mood>)` |
| **Muniraj** | The guest, Muni Shri Samatva Sagar Ji, voiced in the first person. | `(melodious, soulful, expressive voice, natural pace, <mood>)` |

## 📚 Episodes

| # | Working title | Length | Status |
| :-: | :-- | :-- | :-- |
| 01 | [Coming Home to Yourself](3-episodes/ep01-coming-home-to-yourself/) | about 18 min | ✅ Script written |
| 02 | [Purity in Real Life](3-episodes/ep02-purity-in-real-life/) | about 16 min | ✅ Script written |
| 03 | [Who Decides Your Future?](3-episodes/ep03-who-decides-your-future/) | about 30 min | ✅ Script written |
| 04 | [Who Runs Your Life?](3-episodes/ep04-who-runs-your-life/) | about 40 min | ✅ Script written |
| 05 | [Who Sent Me Into This World?](3-episodes/ep05-who-sent-me-into-this-world/) | about 27 min | ✅ Script written |

Episodes 1 and 2 come from one talk, `rahasy-1` (Uttam Brahmacharya, by Muni Shri Samatva Sagar Ji). Episode 3 is the whole of `rahasy-2` (Future results and remedies, part 1) in one long script, episode 4 is the whole of `rahasy-3` (part 2), and episode 5 uses `rahasy-4` (part 4, intentionally skipping part 3). All are talks by the same Muni. Lengths are estimates at 2.58 words per second. There is no fixed duration or word target: each script uses as much of its source as needed to make the conversation complete, clear and natural.

## 📝 Script format

One speaker turn per line: `Name: (direction) spoken text`.

```text
Muniraj: (melodious, soulful, expressive voice, natural pace, smiling, warm) Then you're exactly the right ज्ञानी for the job.
Harry: (natural conversational tone, natural pace, understated, curious) Wait. The truth looks like a lie?
Muniraj: (melodious, soulful, expressive voice, natural pace, quiet, unhurried) रूप नहीं, स्वरूप. Not the outer form. The true nature. [pause 0.4s]
```

- The `(direction)` carries the mood of the line, because VoiceStudio's Style box drops free text.
- `[pause 0.4s]` is the only bracket tag. It goes once, at the end of a line. Any other tag would be read aloud.
- Hindi and Sanskrit words are written in Devanagari, with a short English gloss at first use. "Jain", "Jainism" and the speaker labels stay in Latin letters.
- The active labels (`Harry`, `Lina`, `Muniraj`) must match the voice names in VoiceStudio.
- Every claim traces to the talk and is logged in `notes.txt`. Nothing is invented or brought in from outside.
- Notes never go into `script.txt`, because VoiceStudio would read them aloud. `notes.txt` is never imported.
- There is one live copy of each script: `3-episodes/<episode>/script.txt`.

The full rules are in [`1-guide/style-guide.txt`](1-guide/style-guide.txt).

## 📁 Folder layout

```text
wonderfulJanism/
├── 1-guide/                            rules and facts: read first
│   ├── style-guide.txt                 tone, words, layout
│   ├── series-plan.txt                 episode list and framing lines
│   └── people-and-facts.txt            Harry, Muniraj, checked facts
├── 2-sources/                          one folder per talk
│   └── rahasy-1/
│       ├── audio/                      the recording (not in git)
│       ├── transcript/                 use rahasy-1-full.*, the repaired transcript
│       └── source-map.txt              which episode uses each minute of the talk
├── 3-episodes/                         one folder per episode
│   ├── ep01-coming-home-to-yourself/
│   │   ├── script.txt                  import this into VoiceStudio
│   │   ├── notes.txt                   never import: timecodes, what was left out
│   │   └── audio/                      finished renders (not in git)
│   └── ep02-purity-in-real-life/       same three items
├── 4-tools/                            Python tools
└── 5-archive/                          old logs and one-off scripts (local only)
```

<details>
<summary><b>Transcript files</b> in <code>2-sources/rahasy-1/transcript/</code></summary>

| File | What it is |
| :-- | :-- |
| `rahasy-1-full.srt` and `.txt` | The repaired transcript. **Write from this one.** |
| `rahasy-1-full-timed.txt` | The same text with `[mm:ss]` at the start of each line. |
| `gaps-report.txt` | What was repaired, old text against new text. |
| `rahasy-1.srt` and `.txt` | The first pass. Cut off in 30 places and never edited. |
| All other files | Working files of the repair tools: pieces, ranges, logs, and a copy of the SRT from before the last merge. |

</details>

## 🛠️ Tools

Run them from the project root, in PowerShell:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
py -3.12 4-tools\script\check_script.py ep01
py -3.12 4-tools\script\list_words.py ep01
```

| Tool | What it does |
| :-- | :-- |
| `script/check_script.py <episode>` | Checks a script against the style guide. Reports FAIL (fix it), WARN (look at it) and NOTE. |
| `script/list_words.py <episode>` | Lists every Latin-letter word in the spoken text. Hindi must be Devanagari. |
| `script/apply_edit_list.py <episode> <edits> <log>` | Applies `old ==> new` lines from an edits file to `script.txt`. It makes no backup. Git can undo a change to a committed file. |
| `ingest/` | Transcribes a talk. `transcribe_pieces.py <source>` does the whole job in pieces of about 10 s, so nothing is cut off. The older route (first pass, then repair), and the first-pass tools that still hold fixed paths, are in [`4-tools/README.txt`](4-tools/README.txt). |
| `audit/` | Audits a finished render. These tools still hold fixed paths from the old layout, so fix the paths at the top of a file before using it. |

`<episode>` is a folder name under `3-episodes/` or a unique prefix such as `ep01`. Each script tool also saves its report to `4-tools/_logs/<tool>.log`. Read that file in an editor, because the console can garble Devanagari.

A script is final when `check_script.py` reports 0 FAIL and `list_words.py` finds no Hindi in Latin letters.

## ⚙️ Requirements

- Windows with PowerShell and Python 3.12 (`py -3.12`).
- `4-tools/script/` needs nothing else. It uses only the standard library.
- `4-tools/ingest/` needs `ffmpeg` on the PATH and `pip install faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12`.
- The `large-v3` model runs in float16 on an NVIDIA GPU. It was set up on an RTX 4060 with 8 GB, which VoiceStudio shares. Do not transcribe while VoiceStudio is rendering.

## 🔒 Git and privacy

Remote: [mrsagarjain1/wonderfulJanism](https://github.com/mrsagarjain1/wonderfulJanism), branch `main`.

> [!IMPORTANT]
> This repository is **private**. Keep it that way: it holds the talk's transcript and notes about the monk, and the git history includes older notes that name his earlier name. Before ever making it public, review `2-sources/`, `1-guide/people-and-facts.txt` and every `notes.txt`.

> [!NOTE]
> Audio and video files, `5-archive/`, `4-tools/_logs/` and Python caches are not in git (see `.gitignore`). After a fresh clone, copy the recording to `2-sources/rahasy-1/audio/rahasy-1-original.mp3` and create an empty `audio/` folder in each episode folder.

---

<div align="center">
<sub><i>Inner Science: a new series where the mystery reveals itself.</i></sub>
</div>
