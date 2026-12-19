# Two ways to cut the same interaction

These measurements come from two Searchable UI films. The JSON files describe the Insights Soft cut only. Both cuts use the same actions. Adapt the timings to what a viewer needs to read. The original films, music and fonts are not bundled.

| Action | Insights Soft · seconds | UI v2 Soft · seconds |
| --- | --- | --- |
| Open in dark mode | 0.00 · angled chart detail | 0.00 · approach the metrics |
| Select Mentions | 2.53 | 1.68 |
| Linger at three chart points | 3.82–6.42 | 3.36–5.78 |
| Highlight two models | 6.91 and 7.92 | 6.20 and 7.16 |
| Show the entire interface | 8.53–9.47 | 8.66–8.84 |
| Open the theme menu → select Light | 10.11 → 11.05 | 9.52 → 10.38 |
| Sweep to the light theme | 11.34–12.22 | 10.65–11.45 |
| Select Visibility | 13.26 | 12.65 |
| Expand → collapse the row | 15.16 → 17.68 | 14.40 → 16.68 |
| Hold still, front on | 19.48–20.52 | 17.94–18.75 |

Insights Soft used 32.5 beats at 95 BPM. Set reading time first. For music sync, move presses to nearby meaningful beats, use monotone interpolation for the in-between motion and retime the audio cues with the picture. UI v2 has one continuous camera move, so its clicks arrive earlier.

## Camera and focus

[insights-shots.json](insights-shots.json) has ten groups. Each row holds `[seconds, centerX, centerY, zoom, pitch, yaw, roll]` with angles in degrees. The 1600 × 1200 canvas has a #ededed matte. The UI starts at (224, 80) and measures 1152 × 1040.55 with a corner radius of 24.

- `camera(t, shots, width, height)` returns a 3×3 projection matrix including the output scale. Project the UI, menu and cursor through the same camera. Preserve the pointer hotspot.
- Within each group, the camera uses shape-preserving cubic interpolation (PCHIP). End a group at the time the next one starts. The next group owns the cut frame. Match the poses on both sides of a continuous boundary. The closing move goes from 3.08× to 1×. Repeat its last pose for the final hold.
- The opening 6.8× zoom and −46° pitch were for a short chart detail. Reduce both when viewers need to read. For UI v2, use one group with an approach, reading pause and pullback. That cut moved from 2.59× to 4.15× and finished near 1.04×.
- For focus blur, preserve a sharp center. At a canvas width of 1600, the reference interpolated between sigma levels around 1.12, 3.4 and 8.9 px toward the edges. For motion blur, sample near ±3.25 ms around a fast-moving frame. Clamp samples to the current shot. Remove the effects for the final hold.

## Pointer and controls

- Hover for 120–200 ms before pressing. Give the path a slight arc. Scale the pointer down by 10.5% and the target by 3.5% at peak press, weighted by `exp(-((t-tap)/0.063)**2)`.
- Slide the selected pill over 280 ms. Keep both labels fixed and mask the text contrast at the moving edge. For a switch from 53% to 534, roll only the final character. Keep the digit columns aligned.
- Scrub the nearest column, clamp the tooltip inside the canvas and stagger its rows by 25 ms. For a highlighted series, fade the other series to about 25% opacity. Expand a row over 485 ms and collapse it over 335 ms. Start the detail bars 100 ms into the expansion, 65 ms apart.
- Let the pressed theme control settle before the transition. Pass a linear 0–1 progress value to `exposure(dark_rgb, light_rgb, progress)`. It eases a light sweep from the upper right toward the lower left. Adapt the mask if the control moves. Draw the cursor and open menu separately when blurring the background.

## Sound and delivery

[insights-cues.json](insights-cues.json) contains 41 synthesized events for the 20.516667 s cut. Each entry has a time in seconds and a type. Optional gain is relative to the preset.

```json
[
  {"time": 0.8, "type": "tap"},
  {"time": 0.92, "type": "settle", "gain_db": -2},
  {"time": 2.3, "type": "tick"}
]
```

- Place a tap on a press. Add a quieter settle 110–190 ms later if a control visibly lands. Derive ticks from the data boundaries the cursor crosses. Short cuts may use air starting about 166 ms before the cut. Leave space between cues.
- The music faded in over 720 ms and out over 1.76 s. Duck it about 2.4 dB at clicks, taking the strongest duck during bursts. If the mix sounds sharp, soften percussion and high frequencies first. The reference measured −29.4 LUFS for music and −27.6 LUFS for effects. Recheck levels on each track.
- Both exports were 4:3 H.264, YUV 4:2:0, 60 fps with stereo AAC at 48 kHz. Insights Soft was 1920 × 1440 with 1231 frames. UI v2 was 2400 × 1800 with 1125 frames. Mixes measured −27.2 and −27.0 LUFS with true peaks of −6.2 and −5.7 dBTP respectively.
- When remixing, run `ffmpeg -v error -i input.mp4 -map 0:v:0 -c:v copy -f hash -hash sha256 -` on both files and compare the video hashes. Keep audio and video within one frame at both ends.
