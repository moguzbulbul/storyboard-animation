---
name: storyboard-animation
description: "Make or refine a short product UI film from a Figma frame, a screenshot, or a working interface. Use for product motion reels, camera choreography, chart scrubbing, theme transitions, cursor animation and soft UI sound mixes, including Searchable-style requests in Turkish. Skip general UI design and isolated CSS changes."
---

# Storyboard

Start on the interface. Make the viewer able to follow one task with the sound off. Match the user's brief and any approved reference first. If they ask for a new mix only, keep the video stream unchanged.

## Choose the shots

1. Inspect the design, font files, icons and interactive states. Separate the video matte from the product bounds. Match the approved type, spacing and colors. Check the tightest crop for substitutions before rendering.
2. Pick one goal. For example, change a metric, inspect a point on its chart, then open the row that explains it. Derive related states from one set of data. Label sample data in the handoff.
3. Use [the two reference cuts](references/searchable.md) for pacing. A series of close shots suits several distinct actions. A continuous move suits a single exploration. Open on a meaningful detail and quickly frame the action and its result together. Skip logo interludes unless requested. Straighten the last shot, clear the cursor and hold for about a second.

## Keep a single clock

Evaluate frames at `index / fps`. Give the interface, camera, pointer and audio the same event times in seconds. Attach the pointer tip to the control's coordinates before projecting the scene. Show hover, a small compression on press, then motion in the part of the interface that changed. Update chart selection, tooltip, cursor tick and data at the same boundary.

When changing theme, render both states with identical geometry and data. Start a broad soft sweep near the control. Blur behind open menus while keeping the overlay and cursor crisp. Remove residual blur and tilt at the end.

## Produce the film

Prefer the project's existing renderer if it can deliver the shot. The bundled workflow uses Python 3, the [dependencies](requirements.txt), FFmpeg with libx264 and ffprobe. Run the tools from the skill folder or resolve their paths from it. Keep working files in the project. Choose fresh output names.

- [motion.py](scripts/motion.py) executes a trusted local scene. Inspect it before running. Implement `frame(t, width, height)` returning an RGB NumPy array, dtype uint8, shape `(height, width, 3)`. Draw component states from the source. Use `from motion import camera, ease, exposure` for the helpers. Use the [Searchable camera groups](references/insights-shots.json) as a timing reference. Remap the centers to the new interface.
- [soft_mix.py](scripts/soft_mix.py) synthesizes sounds from [timed cues](references/insights-cues.json). Match their times to the new scene. It expects one silent video stream. For a remix, extract the picture with `ffmpeg -v error -n -i approved.mp4 -map 0:v:0 -c:v copy -an silent.mp4`. Keep any dialogue or other required audio on a separate track and mix it back before delivery. If a usable music track is supplied and requested, add `--music music.wav --offset 4` or choose another suitable start. Keep the music behind the interactions.
- [audit.py](scripts/audit.py) decodes the final movie, reports timing and loudness and saves a proof sheet. Pick frames around interactions. The following commands analyze the Searchable Insights portfolio cut and create a separate effects-only version. Run them from the skill directory with the full film saved as `media/example.mp4`. Keep all original media untouched.

```sh
mkdir -p renders
ffmpeg -v error -n -i media/example.mp4 -map 0:v:0 -c:v copy -an renders/silent.mp4
python3 scripts/soft_mix.py renders/silent.mp4 references/insights-cues.json renders/effects.mp4
python3 scripts/audit.py renders/effects.mp4 renders/proof.jpg --times 0 2.53 4.7 10.3 11.7 15.8 20.4
```

For a new scene, render with `python3 scripts/motion.py scene.py renders/shot.mp4 --seconds 10 --width 1920 --fps 60`. Set duration and cue times to the actual edit before mixing.

## Review in three passes

1. Compare matching stills with the original design. Check weights, column alignment, spacing and values.
2. Inspect the frames around each press and cut. Keep the active control, result, cursor and overlays in view. Never sample motion blur across a cut.
3. Play the encoded video with and without sound. Check rapid taps, the theme change, total frames, A/V sync and any file size limit. Keep a separate compressed copy if needed.

Deliver a direct link to the movie. Disclose substitutions, sample data and any checks you could not run. Publish only when the user asks.
