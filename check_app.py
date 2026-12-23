"""Run the real app hands-free: press its keys, save screenshots, measure FPS.

Usage:  python check_app.py [video]     (about 40 seconds, opens the window)
"""
import sys
import time
from pathlib import Path

import numpy as np
import pygame

import ascii_video
from ascii_video import App

SHOTS = Path("screenshots")
SHOTS.mkdir(exist_ok=True)


def press(app, key):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
    app.step()


def shot(app, name):
    pygame.image.save(app.screen, SHOTS / f"{name}.png")


def run_until(app, finished):
    """Step the app and return the time each loop pass took, in seconds."""
    times = []
    while not finished():
        before = time.perf_counter()
        app.step()
        times.append(time.perf_counter() - before)
    return times


def report(name, times):
    ms = np.array(times) * 1000
    print(f"{name:18} {1000 / ms.mean():5.1f} FPS average | slowest 1%: "
          f"{1000 / np.percentile(ms, 99):5.1f} FPS | worst frame {ms.max():.0f} ms")


def check_intro(app, label, screenshots):
    times = []
    for name, moment in screenshots:
        times += run_until(app, lambda: app.intro.time >= moment)
        shot(app, name)
    times += run_until(app, lambda: app.intro is None)
    assert app.video.index > 0, "The video should already be playing as the intro ends"
    report(f"intro {label}", times)


def check_playback(app, label, seconds=5):
    times, advanced, start = [], 0, time.perf_counter()
    while time.perf_counter() - start < seconds:
        index, before = app.video.index, time.perf_counter()
        app.step()
        times.append(time.perf_counter() - before)
        advanced += max(app.video.index - index, 0)  # ignore the jump when it loops
    speed = advanced / (time.perf_counter() - start)
    report(f"playback {label}", times)
    print(f"{'':18} video advanced at {speed:.1f} FPS (original: {app.video.fps:.1f})")
    shot(app, f"playback_{label}")


app = App(sys.argv[1] if len(sys.argv) > 1 else ascii_video.VIDEO_PATH)
print(f"Grid {app.cols}x{app.rows}, window {app.size[0]}x{app.size[1]}")
app.step()

check_intro(app, "mono", [("1_scramble", 1.0), ("2_assemble_early", 3.0),
                          ("3_assemble_late", 3.7)])
check_playback(app, "mono")

press(app, pygame.K_SPACE)
index = app.video.index
run_until(app, lambda t=time.perf_counter(): time.perf_counter() - t > 0.5)
assert app.paused and app.video.index == index, "Space should pause"

press(app, pygame.K_c)
assert app.color_mode, "C should turn on color"
press(app, pygame.K_r)
assert app.intro and not app.paused and app.video.index == 0, "R should replay the intro"
check_intro(app, "color", [("4_assemble_color", 3.5)])
check_playback(app, "color")

press(app, pygame.K_p)
assert app.person_mode, "P should turn on person mode"
check_playback(app, "person_color")
press(app, pygame.K_c)
press(app, pygame.K_r)
check_intro(app, "person", [("5_assemble_person", 3.7)])
check_playback(app, "person")
press(app, pygame.K_p)
assert not app.person_mode, "P again should turn it off"

press(app, pygame.K_ESCAPE)
assert not app.running, "Esc should quit"
print("Controls OK")
pygame.quit()
