INNER SCIENCE: PROJECT MAP
A Jain discourse podcast in two voices (Harry and Muniraj). Folder layout set up on 14 Nov 2026.

1-guide\       Rules and facts. Read first.
                 style-guide.txt       tone, words, layout: the rules every script follows
                 series-plan.txt       episode list, welcome and ending lines, the Kshamavani context
                 people-and-facts.txt  Harry, Muniraj, checked facts, what stays out

2-sources\     The talks the episodes come from. One folder per talk, same shape.
                 rahasy-1\audio\          the recording (Uttam Brahmacharya, Muni Shri Samatva Sagar Ji)
                 rahasy-1\transcript\     rahasy-1.srt / .txt        first transcript, cut off in 30 places, never edited
                                          rahasy-1-full.srt / .txt   repaired transcript: use this one
                                          rahasy-1-full-timed.txt    the same with [mm:ss] at the start of each line
                                          gaps-report.txt            what was repaired, old text against new text
                 rahasy-1\source-map.txt  every minute of the talk: which episode uses it, or why it is skipped

3-episodes\    One folder per episode. The same names inside every one:
                 script.txt       the script you import into VoiceStudio (rendered as one job)
                 notes.txt        DO NOT IMPORT: SRT timecodes per section, what was left out, version log
                 audio\           finished renders (drop the mp3 here)
               demo\                              the first 20-minute script (whole talk in one); the style reference
               ep01-coming-home-to-yourself\      Part 1
               ep02-purity-in-real-life\          Part 2
               ep03-kshamavani\                   created when the material arrives

4-tools\       Python tools (see 4-tools\README.txt). script\ checks a script and applies edit lists, ingest\ makes transcripts,
               audit\ checks a finished render. _logs\ is scratch.

5-archive\     Old logs, test clips, retakes and one-off scripts. Nothing was deleted.
               restructure\ holds the list of every moved file (moves.log) and undo_moves.py to put them back.

RULES
- One live copy of each script: 3-episodes\<episode>\script.txt. Edit that one.
- Notes never go into script.txt. They go into notes.txt, which is never imported.
- Commit to git before each round of edits. Git history is the record of earlier versions; there are no backup folders.
  Delete nothing without asking.
- Voice is rendered only by the user, in VoiceStudio. Finished mp3 files go in the episode's audio\ folder.

GIT
- This folder is a git repository. Remote: https://github.com/mrsagarjain1/wonderfulJanism (private). Branch: main.
- Not in the repository (see .gitignore): all audio and video files, 5-archive\, 4-tools\_logs\ and Python caches.
  After a fresh clone, copy the recording back to 2-sources\rahasy-1\audio\rahasy-1-original.mp3 and create an empty audio\
  folder in each episode folder for finished renders.
- The repository is private on purpose: it holds the talk's transcript and notes with details about the Muni (3-episodes\demo\notes.txt
  names his earlier name). Before ever making it public, review 2-sources\, 1-guide\people-and-facts.txt and every notes.txt.
- Render parts and numbered backups are no longer used (the user dropped them on 14 Nov 2026): each script is rendered as one job,
  and git history is the record of earlier versions. The tools that made them (split_parts.py, verify_parts.py, backup_script.py)
  were removed; commit 6b4f5d1 still has them, for example: git show 6b4f5d1:4-tools/script/split_parts.py
