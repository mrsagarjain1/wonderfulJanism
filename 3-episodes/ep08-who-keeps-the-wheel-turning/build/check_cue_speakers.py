# -*- coding: utf-8 -*-
"""List caption cues that carry words of more than one speaker.

A cue like that shows the second speaker's words before they are spoken (ep05 19:49.6: Harry says "Zero." and the
cue already shows Muniraj's "At least that much is guaranteed."). The check re-runs the cue builder of
make_ep08_assets and maps every aligned word to the cue that shows it.

Run from the workspace root:  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\check_cue_speakers.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep08_align import make_alignment          # noqa: E402
from make_ep08_assets import make_cues, mmss   # noqa: E402


def main():
    items = make_alignment()["items"]
    cues = make_cues(items)
    bad = []
    pos = 0                                   # every script word sits in exactly one cue, in order
    for cue in cues:
        tokens = cue["text"].split()
        words = items[pos:pos + len(tokens)]
        if [w["text"] for w in words] != tokens:
            raise SystemExit(f"cue at {mmss(cue['start'])} does not match the script words that follow word {pos}")
        pos += len(tokens)
        speakers = []
        for w in words:
            if not speakers or speakers[-1] != w["speaker"]:
                speakers.append(w["speaker"])
        if len(speakers) > 1:
            switch = next(w for w in words if w["speaker"] != words[0]["speaker"])
            bad.append((cue, speakers, switch["start"] - cue["start"]))
    if pos != len(items):
        raise SystemExit(f"cues hold {pos} words, the alignment has {len(items)}")
    print(f"cues {len(cues)} holding all {pos} script words, cues with more than one speaker {len(bad)}")
    for cue, speakers, early in bad:
        print(f"  {mmss(cue['start'])}-{mmss(cue['end'])}  {' > '.join(speakers)}  "
              f"second speaker shown {early:.2f} s early | {cue['text'].replace(chr(10), ' / ')}")


if __name__ == "__main__":
    main()
