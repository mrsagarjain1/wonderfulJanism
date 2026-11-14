TOOLS
Run from the project root. In PowerShell set the encoding first:   $env:PYTHONIOENCODING='utf-8'; py -3.12 <tool> <arguments>
<episode> = a folder under 3-episodes (a unique name prefix works, e.g. ep01 or demo) or a full folder path.
Every script tool also writes its report to 4-tools\_logs\<tool>.log (read it with a file viewer: the console may garble Devanagari).

script\
  check_script.py <episode>                  style check against 1-guide\style-guide.txt: FAIL (fix), WARN (look), NOTE
  list_words.py <episode>                    every Latin-letter word in the spoken text (Hindi must be Devanagari)
  apply_edit_list.py <episode> <edits> <log> applies "old ==> new" lines to script.txt. No backup is made: commit first,
                                             then git diff shows the change and git restore undoes it
  common.py                                  shared helpers (not run directly)
  (split_parts.py, verify_parts.py and backup_script.py were removed on 14 Nov 2026; commit 6b4f5d1 still has them.)

ingest\   (for a new talk, copy the rahasy-1 folder shape under 2-sources)
  Repair order for a new talk: srt_gaps2.py -> retranscribe_gaps.py -> merge_full_srt.py -> find_thin_ranges.py ->
  retranscribe_gaps.py <source> <thin-ranges.json> -> merge_ranges.py. (Done for rahasy-1 on 14 Nov 2026.)
  retranscribe_gaps.py [source folder] [ranges json]
                                             without the json: finds SRT blocks of 25 s or more (cut off by Whisper's token limit);
                                             with thin-ranges.json: the ranges listed there. Transcribes them again in pieces of
                                             about 10 s. GPU: about 5 minutes for 16 minutes of audio. Do not run it while
                                             VoiceStudio is rendering (they share the 8 GB card).
  merge_full_srt.py [source folder]          first repair: builds rahasy-1-full.srt / .txt / -timed.txt and gaps-report.txt
  find_thin_ranges.py [source] [srt name]    second look: blocks with very little text for their length, and silent holes of 6 s or more
  merge_ranges.py [source] [pieces file]     second repair: merges those pieces into rahasy-1-full.srt (keeps a .before-... copy)
  srt_gaps2.py [srt file]                    lists the suspect blocks (about 210 characters in 25 s or more)
  srt_gaps.py, transcribe.py, dl.py          first-pass tools; they still hold fixed paths from the old layout,
                                             fix the paths at the top before using them

audit\    Render audit (Whisper on a finished mp3, line alignment, segment checks, a look into VoiceStudio's database).
          These still hold fixed paths from the old layout (build\...). Fix the paths at the top before using one.

_logs\    Scratch reports. Safe to clear.
