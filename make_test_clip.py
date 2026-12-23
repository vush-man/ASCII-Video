"""Generate a short synthetic clip (test_clip.mp4) for trying out the app."""
import cv2
import numpy as np

WIDTH, HEIGHT, FPS, SECONDS = 1280, 720, 30, 8

writer = cv2.VideoWriter("test_clip.mp4", cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH, HEIGHT))
if not writer.isOpened():
    raise SystemExit("Could not create test_clip.mp4")

glow = np.linspace(0, 110, WIDTH)[None, :, None] * np.array([1.0, 0.5, 0.2])

for i in range(FPS * SECONDS):
    t = i / FPS
    # Blue glow on the right, black on the left (so some cells are blank).
    frame = np.broadcast_to(glow, (HEIGHT, WIDTH, 3)).astype(np.uint8).copy()

    # A true circle: it should still look round in ASCII.
    cv2.circle(frame, (int(640 + 330 * np.sin(t)), 330), 190, (60, 200, 255), -1)
    cv2.circle(frame, (int(640 + 330 * np.sin(t)) - 60, 270), 60, (255, 255, 255), -1)

    square = cv2.boxPoints(((230, 480), (210, 210), t * 60)).astype(int)
    cv2.fillPoly(frame, [square], (70, 70, 230))

    cv2.putText(frame, f"{i:03d}", (930, 660), cv2.FONT_HERSHEY_SIMPLEX, 5, (120, 255, 120), 24)
    writer.write(frame)

writer.release()
print("Wrote test_clip.mp4")
