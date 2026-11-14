INNER SCIENCE: PROJECT MAP
A Jain discourse podcast in two voices (Harry and Muniraj). Folder layout set up on 9 Nov 2026.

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
                 script.txt       the script you import into VoiceStudio
                 render-parts\    the same script cut into text parts (part1.txt ...) so a crash costs one part
                 notes.txt        DO NOT IMPORT: SRT timecodes per section, what was left out, version log
                 audio\           finished renders (drop the mp3 here)
                 backups\         numbered copies of script.txt before every edit (vNN-label.txt)
               demo\                              the first 20-minute script (whole talk in one); the style reference
               ep01-coming-home-to-yourself\      Part 1
               ep02-purity-in-real-life\          Part 2
               ep03-kshamavani\                   created when the material arrives

4-tools\       Python tools (see 4-tools\README.txt). script\ checks and splits a script, ingest\ makes transcripts,
               audit\ checks a finished render. _logs\ is scratch.

5-archive\     Old logs, test clips, retakes and one-off scripts. Nothing was deleted.
               restructure\ holds the list of every moved file (moves.log) and undo_moves.py to put them back.

RULES
- One live copy of each script: 3-episodes\<episode>\script.txt. Edit that one.
- Notes never go into script.txt. They go into notes.txt, which is never imported.
- Back up before every edit (the tools do it). Delete nothing without asking.
- Voice is rendered only by the user, in VoiceStudio. Finished mp3 files go in the episode's audio\ folder.

GIT
- This folder is a git repository. Remote: https://github.com/mrsagarjain1/wonderfulJanism (private). Branch: main.
- Not in the repository (see .gitignore): all audio and video files, 5-archive\, 4-tools\_logs\ and Python caches.
  After a fresh clone, copy the recording back to 2-sources\rahasy-1\audio\rahasy-1-original.mp3 and create an empty audio\
  folder in each episode folder for finished renders.
- The repository is private on purpose: it holds the talk's transcript and notes with details about the Muni (3-episodes\demo\notes.txt
  names his earlier name). Before ever making it public, review 2-sources\, 1-guide\people-and-facts.txt and every notes.txt.
- The render-parts\ and backups\ folders inside the episode folders were deleted by the user on 10 Nov 2026, before the first commit
  (they can be in the Recycle Bin). split_parts.py recreates render-parts\ from script.txt: ep01 and ep02 list their break phrases in
  notes.txt; the demo's were "So that's the climb", "somewhere surprisingly modern", "if a person takes away just one thing".
  From now on git history is the record of earlier versions; the edit tools still make a numbered backup when they run.
