# Dollytap

Turn a Figma frame or a working interface into a short product film. The camera follows the cursor, the chart responds to the pointer, and the sound lands on the same frame.

A motion skill by **Oğuz** · [@moguzbulbul](https://x.com/moguzbulbul) · [oguz.design](https://oguz.design)

[![A cursor moves through a week of listening data, then switches the interface from dark to light](media/preview.gif)](media/example.mp4)

[Watch with sound · 6 seconds, 60 fps](https://github.com/moguzbulbul/dollytap/releases/download/v1.0.0/dollytap-demo.mp4) · [Download the skill](https://github.com/moguzbulbul/dollytap/releases/download/v1.0.0/dollytap.zip) · [View the scene](example-scene.py)

## Try it

Give your agent a design or a running interface and one interaction to follow. Include the fonts, icons and any states that the viewer should see.

> Use $dollytap to make an eight-second film of this analytics screen. Follow the cursor from the chart into the detail view. Keep the selected date in frame. End on the whole interface. Use soft taps and no music.

For an approved video, ask for a sound pass on its own.

> Use $dollytap to remix this clip. Add a tick when the cursor crosses each point and a soft click when the panel opens. Preserve the video stream.

## Inside the skill

- **Camera** · Use a continuous move for one interaction, or cut between details for a longer tour. [Two annotated edits](references/searchable.md) show the timing tradeoffs.
- **Interface** · Drive hover, press, chart data and theme changes from a shared timeline. The [example scene](example-scene.py) uses sample listening data and generates its own sound cues.
- **Sound** · Synthesize taps, ticks, settling sounds and soft air movement. Optionally mix a local music bed under the interactions. The [mixer](scripts/soft_mix.py) copies the video track.
- **Review** · [Decode the export](scripts/audit.py) to check timing, audio peaks, frame count and size. Inspect the resulting contact sheet against the design.

## Install

Download [dollytap.zip](https://github.com/moguzbulbul/dollytap/releases/download/v1.0.0/dollytap.zip). The archive contains a single `dollytap/` folder with the skill, scene, scripts and timing references. The preview media stays in this repository.

For Codex, extract the folder into `$CODEX_HOME/skills` (usually `~/.codex/skills`). Open a new session and call `$dollytap`. For another agent that accepts skill archives, import the ZIP and check that it can run local Python scripts and FFmpeg.

## Render the example

Use Python 3.9 or newer, FFmpeg with libx264 and ffprobe. Run the following from the extracted folder in a new virtual environment. The commands use a fresh output directory because the tools protect existing files.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
mkdir -p renders
python3 example-scene.py > renders/cues.json
python3 scripts/motion.py example-scene.py renders/silent.mp4 --seconds 6 --width 1440 --fps 60
python3 scripts/soft_mix.py renders/silent.mp4 renders/cues.json renders/film.mp4
python3 scripts/audit.py renders/film.mp4 renders/proof.jpg --times 0 1.5 2.5 3.7 4.3 5.9
```

The demo uses Helvetica Neue on macOS, with Arial or DejaVu Sans as fallbacks. Set `DOLLYTAP_FONT` to a local TTF path to choose another font. The sounds are synthesized locally. No font files, music tracks or API keys are required in the archive.

The renderer executes Python scene files. Review any scene you get from someone else before running it.
