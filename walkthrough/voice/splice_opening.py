"""Replace the narration's first sentence pair, where "Corroborate" came out as "Corvette", with a re-take.

Source files live in voice/raw/ (git-ignored): narration-original.m4a and opening-takes.caf (four takes of
"I'm Adwait Keshari. I built Corroborate for the HydraDB hackathon."). Take 2 is the clean one: whisper
hears "Coroborate" there, "corporate" in take 1 and "Koo Robert 8" in takes 3 and 4.
Writes voice/narration.m4a and prints the shift to apply to every later narration time.
"""

import json
import subprocess
from pathlib import Path

VOICE = Path(__file__).resolve().parent
ORIGINAL = VOICE / "raw" / "narration-original.m4a"
TAKES = VOICE / "raw" / "opening-takes.caf"
OUT = VOICE / "narration.m4a"

# Boundaries from silencedetect and 20 ms RMS: take 2 sits in quiet at 8.20 s and 12.64 s.
TAKE = (8.20, 12.64)
# In the original, "hackathon." ends in quiet at 3.96 s and "It checks" starts at 4.02 s.
CUT = 3.96
LEAD = 0.03  # the original opens with 30 ms of room tone
PAUSE = 0.08  # extra breath before "It checks", so the join does not feel clipped
XFADE = 0.03
# Integrated loudness: take 2 measures -28.7 LUFS, the original's opening 4 s -25.2 LUFS.
GAIN_DB = 3.5


def duration(path: Path) -> float:
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def main() -> None:
    graph = (
        f"[0:a]atrim={TAKE[0]}:{TAKE[1]},asetpts=PTS-STARTPTS,pan=mono|c0=0.5*c0+0.5*c1,aresample=24000,"
        f"volume={GAIN_DB}dB,adelay={int(LEAD * 1000)},apad=pad_dur={PAUSE + XFADE}[head];"
        f"[1:a]atrim=start={CUT},asetpts=PTS-STARTPTS[tail];"
        f"[head][tail]acrossfade=d={XFADE}:c1=tri:c2=tri[a]"
    )
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(TAKES), "-i", str(ORIGINAL), "-filter_complex", graph,
                    "-map", "[a]", "-c:a", "aac", "-b:a", "96k", "-ar", "24000", "-ac", "1", str(OUT)], check=True)
    shift = round(duration(OUT) - duration(ORIGINAL), 3)
    print(json.dumps({"cut": CUT, "shift": shift, "head": round(LEAD + TAKE[1] - TAKE[0] + PAUSE, 3)}))


if __name__ == "__main__":
    main()
