# Storyboard

A motion skill for turning interfaces into short product films. Plan the shots, follow the cursor and time each sound to a visible action.

Created by **Oğuz** · [@moguzbulbul](https://x.com/moguzbulbul) · [oguz.design](https://oguz.design)

[![Searchable Insights · chart scrubbing, appearance change and prompt detail](media/preview.gif)](https://cdn.sanity.io/files/9asf15ub/production/72ad10043fec40ae3ad6ff0fe7f54bcc508be8d6.mp4)

[Watch Searchable Insights with sound](https://cdn.sanity.io/files/9asf15ub/production/72ad10043fec40ae3ad6ff0fe7f54bcc508be8d6.mp4) · [Download the skill](https://github.com/moguzbulbul/storyboard-animation/releases/download/v1.1.0/storyboard-animation.zip) · [Read the shot notes](references/searchable.md)

## Searchable Insights

This is the original portfolio film from [oguz.design](https://oguz.design). The [full-resolution MP4](media/example.mp4) runs for 20.52 seconds at 1920 × 1440 and 60 fps. The GIF is a silent preview.

| Time | What to watch |
| --- | --- |
| 0:00 | The camera opens on the chart and moves to the metric selector. |
| 0:03 | The cursor scrubs through dates. The tooltip and quiet ticks follow the bars. |
| 0:07 | Two model highlights bring individual series forward. |
| 0:10 | The appearance menu opens. The same data stays in place as the interface turns light. |
| 0:13 | The metric switches back to visibility. A prompt opens to show the breakdown. |
| 0:18 | The camera pulls back and holds on the complete interface. |

The skill includes the film’s [10 camera groups](references/insights-shots.json) and [41 sound cues](references/insights-cues.json). The [timing guide](references/searchable.md) compares this edit with a continuous camera move. Both use one clock for the interface, pointer, camera and sound.

## Install

Download [storyboard-animation.zip](https://github.com/moguzbulbul/storyboard-animation/releases/download/v1.1.0/storyboard-animation.zip). It contains a single `storyboard-animation/` folder with the skill, scripts and timing references. The movie and GIF stay outside the installation.

For Codex, extract the folder into `$CODEX_HOME/skills` (usually `~/.codex/skills`). Open a new session and call `$storyboard-animation`. For agents that import skill archives, upload the ZIP and check that local Python and FFmpeg are available.

## Try it

Give your agent the design or working interface, the fonts and icons, and one interaction to follow.

> Use $storyboard-animation to make a short film of this analytics screen. Start on the chart, follow the cursor across three dates, switch themes and open the row explaining the change. End on the whole interface. Use soft clicks and keep the music low.

## Try the sound cues on the film

Use Python 3.9 or newer, FFmpeg with libx264 and ffprobe. From this repository, run the steps below in a fresh directory for outputs. If you installed the ZIP, first save the [portfolio movie](https://github.com/moguzbulbul/storyboard-animation/releases/download/v1.1.0/Searchable-Insights-Soft.mp4) as `media/example.mp4` in the extracted folder.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
mkdir -p renders
ffmpeg -v error -n -i media/example.mp4 -map 0:v:0 -c:v copy -an renders/silent.mp4
python3 scripts/soft_mix.py renders/silent.mp4 references/insights-cues.json renders/effects.mp4
python3 scripts/audit.py renders/effects.mp4 renders/proof.jpg --times 0 2.53 4.7 10.3 11.7 15.8 20.4
```

This exercise keeps the video stream intact and synthesizes a separate effects-only mix. The original movie keeps its complete soundtrack. The release includes no standalone music track, font files or original project files.

For a new film, use the [scene contract](SKILL.md) with your own interface. The [renderer](scripts/motion.py) runs Python code, so inspect a scene from another author before rendering.
