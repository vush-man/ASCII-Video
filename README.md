# ASCII Video

Turn any video into a live ASCII animation. Thousands of random characters drift and flicker across the window, and fly into place from the center outwards. The video starts moving as soon as the first ones land, drawn entirely in text.

Built with Python, OpenCV, NumPy, pygame, MediaPipe and ffmpeg.

![A portrait rendered in colored ASCII characters over faint background noise](screenshots/playback_person_color.png)

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Installation](#installation)
- [Usage](#usage)
- [Controls](#controls)
- [Settings](#settings)
- [How it works](#how-it-works)
- [Performance](#performance)
- [Project structure](#project-structure)
- [Checking your setup](#checking-your-setup)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)
- [Credits](#credits)

## Features

- **Animated intro:** characters scramble, then assemble into the picture with easing and a staggered sweep.
- **Fluid handover:** the video is already playing in the center while the outer characters are still flying in.
- **Real-time playback** at the video's original speed. Frames are skipped if rendering falls behind.
- **Color mode** that tints each character with the hue of the video.
- **Person mode** that shows people in dense, bright characters and turns the background into faint flickering noise.
- **Save to MP4:** export the intro and the whole video with one command.
- **Detail enhancement** so small features, such as eyes, stay readable.
- **Correct proportions:** character cells are taller than wide, and the grid accounts for it.
- **Automatic sizing:** the largest font that fits your screen is used.

## Screenshots

| Scramble | Assemble |
|---|---|
| ![Random characters scattered across the window](screenshots/1_scramble.png) | ![Characters flying into place to form a picture](screenshots/3_assemble_late.png) |

| Playback | Color mode |
|---|---|
| ![A video frame in white ASCII characters](screenshots/playback_mono.png) | ![The same video in colored ASCII characters](screenshots/playback_color.png) |

| Person mode, assembling | Person mode |
|---|---|
| ![A person forming out of flying characters](screenshots/5_assemble_person.png) | ![A person in bright characters on a faint noisy background](screenshots/playback_person.png) |

## Installation

You need **Python 3.12 or newer**. The project was developed and tested with Python 3.15 on Windows 11. macOS and Linux should work but haven't been tested.

**1. Get the code**

```
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
```

**2. Create a virtual environment and install the packages**

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**3. Check that the segmentation model is there**

Person mode needs `selfie_segmenter.tflite` (about 250 KB) in the same folder as `ascii_video.py`. If it's missing, download it from [Google's MediaPipe model storage](https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite). Everything else works without it.

## Usage

The examples use Windows paths. On macOS and Linux, replace `.\.venv\Scripts\python` with `.venv/bin/python`.

Play your own video:

```powershell
.\.venv\Scripts\python ascii_video.py "path\to\video.mp4"
```

No video at hand? Generate a short test clip and play it:

```powershell
.\.venv\Scripts\python make_test_clip.py
.\.venv\Scripts\python ascii_video.py
```

| Argument | Default | Description |
|---|---|---|
| `video` | `VIDEO_PATH` in the script (`test_clip.mp4`) | The video to play |
| `--cols` | `200` | Number of character columns. Fewer columns means bigger characters, less detail and faster rendering |
| `--color` | off | Start in color mode |
| `--person` | off | Start in person mode |
| `--save FILE.mp4` | off | Save the animation to a file instead of playing it |

For finer detail with smaller characters, try `--cols 320`. For a chunkier look, try `--cols 120`.

The video loops when it ends. The window title shows the current FPS.

### Saving the animation

```powershell
.\.venv\Scripts\python ascii_video.py "path\to\video.mp4" --person --color --save "ascii.mp4"
```

This saves the intro and the whole video once, as an H.264 MP4 without sound. Leave out `--person` or `--color` for the other looks.

- The window shows the progress. Press `Esc` to stop early and keep the part saved so far. The other keys do nothing while saving.
- No frames are skipped, even if saving is slower than real time. A 10-second 1080p clip took about 16 seconds to save in person + color mode, or 27 while other programs were busy.
- The saved video has the same size in pixels as the window, so it depends on your screen and `--cols`.
- Files are large, because thousands of small changing characters are hard to compress. Expect roughly 3 MB per second at the default settings. Raise `SAVE_QUALITY` for smaller files.
- Existing files are never overwritten.

## Controls

| Key | Action |
|---|---|
| `Space` | Pause or resume |
| `R` | Restart the video with the intro |
| `C` | Toggle color mode |
| `P` | Toggle person mode |
| `Esc` | Quit |

All keys work during the intro as well as during playback.

## Settings

The settings are constants at the top of [`ascii_video.py`](ascii_video.py).

### General

| Setting | Default | Description |
|---|---|---|
| `VIDEO_PATH` | `"test_clip.mp4"` | Video to play when none is given on the command line |
| `COLUMNS` | `200` | Default number of columns. More means smaller characters and finer detail |
| `LINE_SPACING` | `0.8` | Below 1 packs the lines closer together, which allows larger text with more detail |
| `RAMP` | `" .:-=+*#%@"` | Characters from dark to bright. Must start with a space |
| `FLICKER_CHARS` | letters, digits, symbols | Characters used for scrambling and noise |
| `FONTS` | Consolas, Cascadia Mono, ... | Monospace fonts to try, in order |
| `MAX_FPS` | `60` | Upper limit for the rendering speed |
| `FADE_LEVELS` | `16` | Brightness steps each character is pre-rendered in |
| `MIN_FONT_SIZE`, `MAX_FONT_SIZE` | `8`, `32` | Range of font sizes to choose from |

### Picture

| Setting | Default | Description |
|---|---|---|
| `LOCAL_CONTRAST` | `1.5` | Brings out detail within each area. 1 is subtle, 5 is harsh |
| `SHADOW_LIFT` | `0.65` | Below 1 brightens dark areas |
| `SHARPNESS` | `1.2` | Edge sharpening. 0 turns it off |
| `MIN_BRIGHTNESS` | `0.4` | Brightness of the darkest characters. Higher looks softer |

**Too harsh?** Raise `MIN_BRIGHTNESS` or lower `LOCAL_CONTRAST`. **Details getting lost?** Raise `SHARPNESS` or use more columns.

### Intro

| Setting | Default | Description |
|---|---|---|
| `SCRAMBLE_TIME` | `2.0` | Seconds of drifting before the assembly starts |
| `SWEEP_TIME` | `1.3` | How many seconds later the corners take off than the center |
| `FLIGHT_TIME` | `1.1` | Seconds each character spends flying |
| `DRIFT_SPEED` | `35` | Maximum drift, in pixels per second |
| `FLICKER_RATE` | `12` | Average character changes per second |

### Saving

| Setting | Default | Description |
|---|---|---|
| `SAVE_QUALITY` | `23` | Lower is sharper but makes a bigger file, from 0 to 51 |
| `MIN_SAVE_FPS` | `20` | Videos slower than this are saved with repeated frames, so the intro stays smooth |

### Person mode

| Setting | Default | Description |
|---|---|---|
| `PERSON_RAMP_START` | `5` | Darkest position in `RAMP` used for the person. Higher is denser |
| `NOISE_BRIGHTNESS` | `(0.08, 0.28)` | Faintest and strongest background noise |
| `NOISE_DENSITY` | `0.5` | Share of background cells that show noise |

## How it works

1. **Read:** OpenCV decodes the video. The clock decides which frame is due, and late frames are skipped.
2. **Shrink:** the frame is resized to one pixel per character cell. Large frames are quickly halved first.
3. **Enhance:** local contrast (CLAHE), a shadow lift and sharpening bring out small details.
4. **Map:** NumPy turns brightness into characters from the ramp. Each character's own brightness varies too, which gives smoother shading than ten characters alone.
5. **Draw:** every character is rendered once per brightness level at startup. Each frame then only copies those images to the window with `Surface.blits`.
6. **Tint:** in color mode, the finished white text is multiplied by a small image of the cell colors, scaled up to the window.

**The intro** has one particle per grid cell. Positions, easing and take-off delays are calculated for all particles at once with NumPy. The video clock starts when the first characters land, and every particle aims for what its cell shows right now, so there is no pause between the intro and the video. Characters whose cell is blank fade out as they fly.

**Person mode** runs MediaPipe's selfie segmentation (Tasks API) on every displayed frame and splits the grid into person and background.

**Saving** uses the same drawing code, but moves the clock on by exactly one frame per picture and sends each picture to ffmpeg, which comes with the `imageio-ffmpeg` package.

## Performance

Measured on an Intel Core 5 210H laptop with a 1080p, 30 FPS video at 200 × 75 characters in a 1600 × 900 window. The app is capped at 60 FPS.

| Stage | Average FPS | Slowest 1% of frames |
|---|---|---|
| Intro | 61 | 40 |
| Intro, color | 59 | 40 |
| Intro, person | 59 | 33 |
| Playback | 60 | 40 |
| Playback, color | 59 | 38 |
| Playback, person | 59 | 33 |
| Playback, person + color | 51 | 33 |

The video kept its original 30 FPS speed in every mode. If playback isn't smooth on your machine, lower `--cols`.

## Project structure

| File | Purpose |
|---|---|
| `ascii_video.py` | The app |
| `make_test_clip.py` | Generates `test_clip.mp4`, a short synthetic video |
| `check_app.py` | Runs the app hands-free, tests the keys, saves screenshots and measures FPS |
| `selfie_segmenter.tflite` | MediaPipe model for person mode |
| `requirements.txt` | Python packages |
| `screenshots/` | Images used in this README |

## Checking your setup

```powershell
.\.venv\Scripts\python check_app.py "path\to\video.mp4"
```

This opens the window for about 40 seconds, runs through every mode, and prints the FPS for each. Leave out the path to use `test_clip.mp4`.

It saves its images to `screenshots/` and **overwrites the ones already there**, including those shown in this README.

## Troubleshooting

| Problem | Solution |
|---|---|
| `Could not read a video from: ...` | Check the path, and put it in quotes if it contains spaces. For the default clip, run `make_test_clip.py` first |
| `P` does nothing and prints a link | `selfie_segmenter.tflite` is missing. See [Installation](#installation) |
| `Using N columns so the window fits on the screen.` | Normal for portrait videos, which would be too tall at full width |
| Playback is choppy | Lower `--cols`, for example `--cols 160`, and close other heavy apps |
| `... already exists, choose another name` | `--save` never overwrites a file. Pick another name or delete the old file |
| Small details are hard to see | Use more columns or raise `SHARPNESS` |
| `import pygame` fails or behaves oddly | Don't install `pygame` next to `pygame-ce`. They use the same module name, so uninstall both and reinstall from `requirements.txt` |

## Limitations

- No audio.
- Saved videos have no sound.
- Person mode can mistake nearby background objects for part of the person.
- Color mode shows hues at full strength, so colors look more vivid than in the original video.

## Credits

- [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/), [pygame-ce](https://pyga.me/), [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) and [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/guide)
- The screenshots show a U.S. Navy portrait of computer scientist Grace Hopper, taken from Matplotlib's sample data.
