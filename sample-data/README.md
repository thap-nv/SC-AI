# Sample videos

DEMO mode draws a walking person on a generated frame, so the stack starts without a video file.

To use a real clip, open a camera, choose Upload MP4, and the worker will loop that file as the camera background. An RTSP URL can be saved on the same camera when a factory stream is available.

## Gate and feeder-table clips

The gate and cane cameras play one file each, joined from three generated 10 s clips. Put the clips in `videos/`; MP4 files there are not committed. The commands run in the worker image, which has ffmpeg, from the repository root in Git Bash. Open a shell in it first:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -it -v "$(pwd -W):/repo" -w /repo/sample-data/videos sc-ai-ai-worker bash
```

### 1. A number on a blank plate

Only for a clip whose plate is blank. If the generator wrote a clean number that stays the same from frame to frame, leave the clip as it is.

Take a frame while the vehicle stands still and read off the plate's four corners in pixels, clockwise from its top left:

```bash
ffmpeg -ss 5 -i gate-1.mp4 -frames:v 1 gate-1-5s.png
echo '{"marks": [{"t": 5.0, "corners": [[905, 742], [1087, 744], [1086, 835], [904, 833]]}]}' > gate-1.json
python /repo/tools/demo_video/overlay_plate.py gate-1.mp4 gate-1-plate.mp4 --plate 51C-123.45 --lines 2 --corners gate-1.json --check gate-1-check.png
```

Look at `gate-1-check.png`: the number must sit still on the plate in every view. Where it slides or stops, add a mark near that time. `--hide 0.5-1.0` leaves the right half unprinted, for a plate half under mud.

### 2. Join

All three clips of a camera need the same size and frame rate. Check with `ffprobe -v error -select_streams v -show_entries stream=width,height,r_frame_rate -of csv=p=0 clip.mp4` and put those figures in `N`; the clips made so far are 1280x720 at 24 fps. For 1080p clips at 30 fps use `scale=1920:1080,setsar=1,fps=30`. A larger size than the clips have gains nothing: the worker looks at 1280x720.

```bash
N="scale=1280:720,setsar=1,fps=24"
OUT="-an -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p"

ffmpeg -i "gate-correct.mp4" -i "gate-unfamiliar vehicle.mp4" -i "gate-illegible license plate.mp4" \
  -filter_complex "[0:v]$N[a];[1:v]$N[b];[2:v]$N[c];[a][b][c]concat=n=3:v=1:a=0[v]" -map "[v]" $OUT gate.mp4
```

For the cane, each clip starts with the last frame of the one before, so the first frame of the second and third is dropped:

```bash
CUT="trim=start_frame=1,setpts=PTS-STARTPTS"
ffmpeg -i "cane-correct.mp4" -i "cane-rock and metal.mp4" -i "cane-shoot and root and soil.mp4" \
  -filter_complex "[0:v]$N[a];[1:v]$CUT,$N[b];[2:v]$CUT,$N[c];[a][b][c]concat=n=3:v=1:a=0[v]" -map "[v]" $OUT cane-a.mp4
```

### 3. Look at the seams

Four frames on either side of the seams at 10 and 20 s, one row a seam:

```bash
ffmpeg -i gate.mp4 -vf "select='between(n,236,243)+between(n,476,483)',scale=480:-1,tile=8x2" -fps_mode passthrough -frames:v 1 gate-seams.png
```

- Gate: walls, booth and road must not move. A vehicle still in the picture at a seam disappears there; the worker takes the next one as a new visit.
- Cane: the stalks must run on from where they were, not jump back or stand still.
- Colour: if one clip is lighter or tinted, compare the averages with `ffmpeg -i clip.mp4 -vf signalstats,metadata=print:key=lavfi.signalstats.YAVG -f null -` (then `UAVG` and `VAVG`) and correct that clip before joining, for example with `eq=brightness=0.02` after its `$N`.
- What cannot be put right this way has to be generated again.

Then upload the joined file on the camera's page and redraw the zone on it. `models/cane.onnx` is trained on these three cane clips, so the demo shows it at its best; the seeded zone fits `cane-a.mp4` as it is.
