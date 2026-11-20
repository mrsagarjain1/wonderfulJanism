"""The one place the ep04 babble cut is defined (seconds in the ORIGINAL ep04.mp3).

Script line 97 ("Look at the worries we carry. Can't pass an exam? Off to show the horoscope.")
came out of VoxCPM2 as a 28 s runaway: fluent-sounding nonsense (Whisper hears Thai, or
"Hello, my name is Akshita. I am from Karnataka" in forced-English mode). No real speech is
inside it, so the whole clip is removed and that one line is simply not spoken (same call as ep03).

Cut points sit in the digital-silence gaps between VoiceStudio clips, found from 1 ms RMS:
  CUT_START  616.951-616.997 is a 46 ms clip boundary right after "...don't they?"; babble starts at 617.00.
  CUT_END    645.765-645.877 is near-silence ahead of "Our business isn't running." (speech starts 645.88);
             the babble itself is finished by about 645.64.

Everything else is derived from these two numbers: make_fixed_audio.py (the audio),
make_ep04_assets.py (caption times, slide times, DURATION) and make_voice_bars.py (reads the fixed audio).
"""

CUT_START = 616.974
CUT_END = 645.800
CUT_LEN = CUT_END - CUT_START


def map_time(t):
    """Seconds in the original ep04.mp3 -> seconds in ep04-fixed.mp3 (times inside the cut land on the join)."""
    if t <= CUT_START:
        return t
    if t >= CUT_END:
        return t - CUT_LEN
    return CUT_START


def overlaps_cut(start, end):
    """True if a span (a word, say) touches the removed stretch."""
    return end > CUT_START and start < CUT_END
