"""Play a video as ASCII art, with an animated scramble -> assemble intro.

Usage:     python ascii_video.py [video] [--cols 200] [--color] [--person]
                                 [--save out.mp4]
Controls:  Space pause | R replay intro | C color mode | P person mode | Esc quit
"""
import argparse
import gc
import math
import os
import string
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg
import mediapipe as mp
import numpy as np
import pygame
from mediapipe.tasks.python import BaseOptions, vision

# Use real screen pixels on Windows, otherwise the text is scaled up and blurry.
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")

# ---- Settings ---------------------------------------------------------------
VIDEO_PATH = "test_clip.mp4"
COLUMNS = 200  # more columns = smaller characters and finer detail
RAMP = " .:-=+*#%@"  # dark -> bright, must start with a space
FLICKER_CHARS = string.ascii_letters + string.digits + "!?$&<>/\\{}[]()~^;"
FONTS = "consolas,cascadiamono,menlo,dejavusansmono,couriernew"
LINE_SPACING = 0.8  # below 1 packs lines closer, for larger text with more detail
MAX_FPS = 60

LOCAL_CONTRAST = 1.5  # brings out details such as eyes; 1 is subtle, 5 is harsh
SHADOW_LIFT = 0.65    # below 1 brightens dark areas such as eye sockets
SHARPNESS = 1.2       # 0 = off
MIN_BRIGHTNESS = 0.4  # brightness of the darkest characters; higher is softer

SCRAMBLE_TIME = 2.0  # seconds of drifting before the assembly starts
SWEEP_TIME = 1.3     # how much later the corners take off than the center
FLIGHT_TIME = 1.1    # how long each character flies
DRIFT_SPEED = 35     # max pixels per second
FLICKER_RATE = 12    # average character changes per second

# Person mode: the person in dense characters, the background as faint noise.
MODEL_PATH = Path(__file__).with_name("selfie_segmenter.tflite")
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/image_segmenter/"
             "selfie_segmenter/float16/latest/selfie_segmenter.tflite")
PERSON_RAMP_START = 5              # darkest ramp position used for the person
NOISE_BRIGHTNESS = (0.08, 0.28)    # faintest and strongest background noise
NOISE_DENSITY = 0.5                # share of background cells that show noise

FADE_LEVELS = 16     # brightness steps each glyph is pre-rendered in
MIN_FONT_SIZE, MAX_FONT_SIZE = 8, 32

SAVE_QUALITY = 23    # for --save: lower is sharper but a bigger file (0 to 51)
MIN_SAVE_FPS = 20    # slower videos repeat frames, to keep the intro smooth


# ---- Video ------------------------------------------------------------------
class Video:
    """Reads frames in order and can skip ahead to a given frame number."""

    def __init__(self, path):
        self.path = path
        self.open()
        fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.fps = fps if 1 <= fps <= 240 else 30.0
        self.length = max(self.capture.get(cv2.CAP_PROP_FRAME_COUNT), 1)  # an estimate

    def open(self):
        """(Re)start from the first frame, which is kept in self.frame."""
        self.capture = cv2.VideoCapture(self.path)
        ok, self.frame = self.capture.read()
        if not ok:
            sys.exit(f"Could not read a video from: {self.path}")
        self.index = 0

    def advance_to(self, index):
        """Decode frame `index`, dropping any before it. False at the end."""
        while self.index < index - 1:
            if not self.capture.grab():
                return False
            self.index += 1
        if self.index < index:
            ok, frame = self.capture.read()
            if not ok:
                return False
            self.frame = frame
            self.index += 1
        return True


class PersonFinder:
    """Finds the person in a frame with MediaPipe selfie segmentation."""

    def __init__(self):
        # Passing the bytes avoids trouble with special characters in the path.
        self.segmenter = vision.ImageSegmenter.create_from_options(
            vision.ImageSegmenterOptions(
                base_options=BaseOptions(model_asset_buffer=MODEL_PATH.read_bytes())))

    def find(self, frame, cols, rows):
        """Return a True/False value per grid cell, row by row."""
        small = cv2.resize(frame, (256, 256), interpolation=cv2.INTER_AREA)  # model size
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        result = self.segmenter.segment(mp.Image(mp.ImageFormat.SRGB, rgb))
        confidence = np.squeeze(result.confidence_masks[0].numpy_view())
        confidence = cv2.resize(confidence, (cols, rows), interpolation=cv2.INTER_AREA)
        return confidence.ravel() > 0.5


# ---- Characters -------------------------------------------------------------
def choose_grid(video_w, video_h, cols):
    """Pick the largest font whose grid fits on the desktop.

    Cells are taller than wide, so the row count is scaled by the cell shape
    to keep the video's proportions. Returns (font, cell_w, cell_h, cols, rows).
    """
    desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
    max_w, max_h = desktop_w * 0.95, desktop_h * 0.85

    for size in range(MAX_FONT_SIZE, MIN_FONT_SIZE - 1, -1):
        font = pygame.font.SysFont(FONTS, size, bold=True)
        cell_w, line_h = font.size("M")
        cell_h = max(1, round(line_h * LINE_SPACING))
        rows_per_col = video_h / video_w * cell_w / cell_h
        rows = max(1, round(cols * rows_per_col))
        if cols * cell_w <= max_w and rows * cell_h <= max_h:
            return font, cell_w, cell_h, cols, rows

    # Too big even with the smallest font (e.g. a portrait video): fewer columns.
    cols = max(1, int(min(max_w / cell_w, max_h / cell_h / rows_per_col)))
    print(f"Using {cols} columns so the window fits on the screen.")
    return font, cell_w, cell_h, cols, max(1, round(cols * rows_per_col))


def render_glyphs(font):
    """Pre-render every character at every brightness level.

    Glyph (char, level) is at index char * (FADE_LEVELS + 1) + level. The ramp
    comes first, so a ramp position is also a valid char number (0 = blank).
    """
    glyphs = []
    for char in RAMP + FLICKER_CHARS:
        for level in range(FADE_LEVELS + 1):
            gray = 255 * level // FADE_LEVELS
            glyph = font.render(char, True, (gray,) * 3, (0, 0, 0)).convert()
            glyph.set_colorkey((0, 0, 0), pygame.RLEACCEL)
            glyphs.append(glyph)
    return glyphs


def bring_out_details(gray):
    """Raise the contrast within each area, lift the shadows, then sharpen."""
    gray = cv2.createCLAHE(LOCAL_CONTRAST, (8, 8)).apply(gray)
    lifted = 255 * (np.arange(256) / 255) ** SHADOW_LIFT
    gray = cv2.LUT(gray, lifted.astype(np.uint8))
    blurred = cv2.GaussianBlur(gray, (0, 0), gray.shape[1] / 100)
    return cv2.addWeighted(gray, 1 + SHARPNESS, blurred, -SHARPNESS, 0)


def ease_in_out(p):
    return np.where(p < 0.5, 4 * p**3, 1 - (2 - 2 * p) ** 3 / 2)


class Flicker:
    """Random characters that keep changing, one per grid cell."""

    def __init__(self, n):
        self.rng = np.random.default_rng()
        self.chars = self.random_chars(n)

    def random_chars(self, n):
        return self.rng.integers(len(RAMP), len(RAMP) + len(FLICKER_CHARS), n)

    def update(self, dt):
        changing = self.rng.random(len(self.chars)) < FLICKER_RATE * dt
        self.chars[changing] = self.random_chars(changing.sum())


# ---- Intro ------------------------------------------------------------------
class Intro:
    """One particle per grid cell: drifts around, then flies to its cell."""

    def __init__(self, targets, window_size):
        n = len(targets)
        rng = np.random.default_rng()
        self.time = 0.0
        self.targets = targets

        self.start = rng.uniform((0, 0), window_size, (n, 2))
        self.velocity = rng.uniform(-DRIFT_SPEED, DRIFT_SPEED, (n, 2))
        self.start_brightness = rng.uniform(0.25, 0.9, n)
        self.flicker = Flicker(n)

        center = np.array(window_size) / 2
        distance = np.linalg.norm((targets - center) / center, axis=1)
        jitter = rng.uniform(0, 0.15, n)
        self.takeoff = SCRAMBLE_TIME + SWEEP_TIME * distance / distance.max() + jitter
        self.first_landing = self.takeoff.min() + FLIGHT_TIME
        self.duration = self.takeoff.max() + FLIGHT_TIME

    @property
    def done(self):
        return self.time >= self.duration

    def update(self, dt):
        self.time += dt
        self.flicker.update(dt)

    def particles(self, end_chars, end_brightness):
        """Current (chars, brightness, positions, progress) of all particles,

        given the characters and brightness they should end up with.
        """
        progress = np.clip((self.time - self.takeoff) / FLIGHT_TIME, 0, 1)
        eased = ease_in_out(progress)
        drifting = self.start + self.velocity * self.time
        positions = drifting + (self.targets - drifting) * eased[:, None]
        brightness = self.start_brightness + (
            end_brightness - self.start_brightness) * eased
        chars = np.where(progress >= 1, end_chars, self.flicker.chars)
        return chars, brightness, positions, eased


# ---- App --------------------------------------------------------------------
class App:
    def __init__(self, path, cols=COLUMNS):
        self.video = Video(path)
        pygame.init()
        video_h, video_w = self.video.frame.shape[:2]
        font, cell_w, cell_h, self.cols, self.rows = choose_grid(video_w, video_h, cols)
        self.size = (self.cols * cell_w, self.rows * cell_h)
        self.screen = pygame.display.set_mode(self.size)
        self.glyphs = render_glyphs(font)

        # Pixel position of every cell, row by row.
        ys, xs = np.mgrid[0:self.rows, 0:self.cols]
        self.cell_positions = np.column_stack((xs.ravel() * cell_w, ys.ravel() * cell_h))

        self.clock = pygame.time.Clock()
        self.running = True
        self.color_mode = False
        self.person_mode = False
        self.person_finder = None  # loaded the first time it is needed
        self.noise = Flicker(len(self.cell_positions))
        rng = np.random.default_rng()
        self.noise_brightness = rng.uniform(*NOISE_BRIGHTNESS, len(self.cell_positions))
        self.noise_brightness[rng.random(len(self.cell_positions)) > NOISE_DENSITY] = 0
        self.title_age = 0.0
        self.restart()

        # MediaPipe loads so many objects that Python's garbage collector would
        # stall us for ~20 ms while checking them. Tell it to skip those.
        gc.collect()
        gc.freeze()

    def restart(self):
        """Go back to the first frame and play the intro."""
        self.video.open()
        self.convert_frame()
        self.intro = Intro(self.cell_positions, self.size)
        self.play_time = 0.0
        self.looped = False  # has the video reached its end?
        self.paused = False

    def convert_frame(self):
        """Turn the current video frame into characters and cell colors."""
        # Halving is quick and makes the slower exact resizes below much cheaper.
        frame = self.video.frame
        while frame.shape[1] >= max(1280, 4 * self.cols):
            frame = cv2.resize(frame, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        small = cv2.resize(frame, (self.cols, self.rows), interpolation=cv2.INTER_AREA)
        gray = bring_out_details(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)).ravel()
        self.chars = gray.astype(int) * len(RAMP) // 256
        # Shade the characters too: ten different ones alone lose fine detail.
        self.brightness = MIN_BRIGHTNESS + (1 - MIN_BRIGHTNESS) * gray / 255
        # Colors at full strength: the characters already carry the brightness.
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        strongest = np.maximum(rgb.max(axis=2, keepdims=True), 1).astype(np.float32)
        self.colors = (rgb * (255 / strongest)).astype(np.uint8)

        if self.person_mode:
            self.person = self.person_finder.find(frame, self.cols, self.rows)
            # Squeeze the brightness into the dense end of the ramp.
            steps = len(RAMP) - PERSON_RAMP_START
            self.chars = PERSON_RAMP_START + gray.astype(int) * steps // 256
            self.colors[~self.person.reshape(self.rows, self.cols)] = 255  # gray noise

    def toggle_person_mode(self):
        if not MODEL_PATH.exists():
            print(f"Person mode needs {MODEL_PATH.name} next to this script:\n{MODEL_URL}")
            return
        if self.person_finder is None:
            self.person_finder = PersonFinder()
        self.person_mode = not self.person_mode
        self.convert_frame()

    # -- update --
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_SPACE:
                    self.paused = not self.paused
                elif event.key == pygame.K_r:
                    self.restart()
                elif event.key == pygame.K_c:
                    self.color_mode = not self.color_mode
                elif event.key == pygame.K_p:
                    self.toggle_person_mode()

    def update(self, dt):
        if self.paused:
            return
        self.noise.update(dt)
        if self.intro:
            self.intro.update(dt)
            if self.intro.done:
                self.intro = None
            elif self.intro.time < self.intro.first_landing:
                return
        # The video starts as soon as the first characters land, so the picture is
        # already moving while the rest fly in.
        # The clock decides which frame is due, so slow rendering skips frames.
        self.play_time += dt
        due = int(self.play_time * self.video.fps + 1e-6)  # allow for rounding errors
        if due > self.video.index:
            if not self.video.advance_to(due):  # end of the video: loop
                self.video.open()
                self.play_time = 0.0
                self.looped = True
            self.convert_frame()

    # -- draw --
    def picture(self):
        """The (chars, brightness) every cell should show right now."""
        if self.person_mode:
            return (np.where(self.person, self.chars, self.noise.chars),
                    np.where(self.person, self.brightness, self.noise_brightness))
        return self.chars, self.brightness * (self.chars > 0)  # blanks fade out in the intro

    def draw(self):
        self.screen.fill((0, 0, 0))
        chars, brightness = self.picture()
        if self.intro:
            chars, brightness, positions, progress = self.intro.particles(
                chars, brightness)
            self.draw_chars(chars, brightness, positions)
        else:
            progress = None
            self.draw_chars(chars, brightness, self.cell_positions)
        if self.color_mode:
            self.apply_colors(progress)
        pygame.display.flip()

    def draw_chars(self, chars, brightness, positions):
        levels = np.rint(brightness * FADE_LEVELS).astype(int)
        visible = (chars > 0) & (levels > 0)
        glyph_ids = (chars * (FADE_LEVELS + 1) + levels)[visible].tolist()
        places = np.rint(positions[visible]).astype(int).tolist()
        self.screen.blits(
            [(self.glyphs[i], place) for i, place in zip(glyph_ids, places)], False)

    def apply_colors(self, progress):
        """Tint the white text by multiplying the window with the cell colors.

        During the intro a cell's tint starts white and blends to its real
        color as its character arrives, so the picture isn't given away early.
        """
        tint = self.colors
        if progress is not None:
            weight = progress.reshape(self.rows, self.cols, 1)
            tint = (255 + (tint - 255.0) * weight).astype(np.uint8)
        small = pygame.image.frombytes(tint.tobytes(), (self.cols, self.rows), "RGB")
        self.screen.blit(pygame.transform.scale(small.convert(), self.size), (0, 0),
                         special_flags=pygame.BLEND_RGB_MULT)

    # -- main loop --
    def step(self):
        """One pass of the main loop."""
        # Cap dt so that dragging the window pauses instead of jumping ahead.
        dt = min(self.clock.tick(MAX_FPS) / 1000, 0.25)
        self.handle_events()
        self.update(dt)
        self.draw()

        self.title_age += dt
        if self.title_age > 0.5:
            self.title_age = 0.0
            pygame.display.set_caption(f"ASCII video - {self.clock.get_fps():.0f} FPS")

    def run(self):
        while self.running:
            self.step()
        pygame.quit()

    # -- saving --
    def save(self, path):
        """Save the intro and the whole video to an MP4 file, without sound.

        Time moves on by exactly one frame per drawn picture, however long the
        drawing takes, so nothing is skipped. Esc stops early.
        """
        fps = self.video.fps * math.ceil(MIN_SAVE_FPS / self.video.fps)
        total = (self.intro.first_landing + self.video.length / self.video.fps) * fps
        writer = imageio_ffmpeg.write_frames(
            path, self.size, fps=fps, codec="libx264", quality=None, macro_block_size=1,
            output_params=[
                "-crf", str(SAVE_QUALITY),
                # Players need an even width and height, and the usual HD colors.
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,scale=out_color_matrix=bt709",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart"])
        writer.send(None)  # start ffmpeg

        count = 0
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (
                        event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    self.running = False
            if not self.running or (self.looped and not self.intro):
                break
            self.draw()
            writer.send(pygame.image.tobytes(self.screen, "RGB"))
            count += 1
            if count % 10 == 0:
                progress = f"Saving {min(count / total, 1):.0%} (Esc stops)"
                pygame.display.set_caption(progress)
                print(f"\r{progress}", end="", flush=True)
            self.update(1 / fps)
        writer.close()  # waits until ffmpeg has finished the file
        pygame.quit()
        state = "Saved" if self.running else "Stopped early. Saved the first part"
        print(f"\r{state}: {path} ({count / fps:.1f} seconds)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Play a video as ASCII art.")
    parser.add_argument("video", nargs="?", default=VIDEO_PATH)
    parser.add_argument("--cols", type=int, default=COLUMNS)
    parser.add_argument("--color", action="store_true", help="start in color mode")
    parser.add_argument("--person", action="store_true", help="start in person mode")
    parser.add_argument("--save", metavar="FILE.mp4",
                        help="save the animation to this file instead of playing it")
    args = parser.parse_args()
    if args.cols < 1:
        parser.error("--cols must be at least 1")
    if args.save:
        target = Path(args.save)
        if target.suffix.lower() != ".mp4":
            parser.error("the --save file name must end in .mp4")
        if target.exists():
            parser.error(f"{target} already exists, choose another name")
        if not target.parent.is_dir():
            parser.error(f"the folder {target.parent} does not exist")

    app = App(args.video, args.cols)
    app.color_mode = args.color
    if args.person:
        app.toggle_person_mode()
        if not app.person_mode:
            sys.exit(1)  # the model is missing, which has just been explained
    if args.save:
        app.save(args.save)
    else:
        app.run()
