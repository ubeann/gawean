# Photos and labels

Reference for the Log and Review branches of [`selfcare`](../SKILL.md). Images are git-ignored in the journal: they exist only on the user's disk, and `scripts/check.py` fails when the journal names one that is missing.

## Where a sent image is

T3 Code saves each attached image in `~/.t3/userdata/attachments/` as `<thread id>-<uuid>.<ext>`. This turn's images are the newest files there. Copy them, and leave the originals: the thread still shows them.

## Names

Lower case, hyphens, the date the photo was taken. A second shot of the same thing on one day ends `-2`.

| Kind | Path |
|---|---|
| Body | `photos/<area>/<YYYY-MM-DD>-<state>-<view>.<ext>`, as in `2026-11-29-dry-front.png` |
| Object or sample | `photos/<area>/<YYYY-MM-DD>-<what>.<ext>`, as in `2026-11-29-combs.jpg` |
| Label | `sources/labels/<YYYY-MM-DD>-<product slug>-<side>.<ext>` |
| Video | `sources/video/<YYYY-MM-DD>-<slug>/` with the `video-context` bundle's `README.md`, `captions.txt`, `meta.json` and `summary.md` |

## Reading an image

- Write what the image shows and what it cannot show. A pale detail on a pale background, a blurred end, a label cut by the frame: record it as unread and ask for the retake with its exact setup.
- Zoom by cropping: `ffmpeg -loglevel error -y -i in.jpg -vf "crop=iw*0.25:ih*0.25:iw*0.4:ih*0.4,scale=iw*3:-1" out.png`. ImageMagick is not installed.
- From a label, copy the ingredient list in label order into the product file and mark each word you could not read.

## Shots that compare

Two photos compare when these match. Ask for them in these words, and record in the log entry any condition that differed.

| Subject | The shot |
|---|---|
| Hair | Either air-dried with nothing in it, or styled by the routine at a stated number of hours after washing. Front, one side, back, crown. Same mirror, daylight, no flash. |
| Lost hairs | 5 to 10 strands from one wash on black paper or dark cloth, in daylight. A close-up of each end. One strand beside a ruler. A root bulb is small and pale, so a light background hides it. |
| Skin | Bare, before any product, at the same time of day. Front and both sides, facing a window, no flash, no filter. |
| Label | The whole back panel, flat and in focus, and a second shot of the small print. The batch or expiry code where one is printed. |
