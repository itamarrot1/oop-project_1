"""The steps of Ex0.py as a function: every plane becomes one frame of a video, and the time is measured."""
import time

import cv2
import numpy as np

from src.Projection import project_plane_to_2d

RESOLUTION = 256
VIDEO_FPS = 30


def make_frame(image, brightness_range):
    """The 8 bit frame of an image. A value has the same brightness in all the frames of a volume."""
    black, white = brightness_range
    scale = 255 / (white - black)
    return cv2.convertScaleAbs(np.maximum(image, image.dtype.type(black)), alpha=scale, beta=-black * scale)


def create_video(volume, planes, output_path, on_frame=lambda done: None, resolution=RESOLUTION):
    """Writes the video and returns the measurements; the FPS includes writing the video, as in Ex0.py."""
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, VIDEO_FPS, (resolution, resolution), isColor=False)
    if not writer.isOpened():
        raise OSError(f"Cannot write a video to {output_path}")

    brightness_range = volume.brightness_range
    projection = normalization = writing = 0.0
    blank = 0
    start = time.perf_counter()
    for done, plane in enumerate(planes, 1):
        t0 = time.perf_counter()
        image = project_plane_to_2d(plane, volume, resolution=resolution)
        t1 = time.perf_counter()
        blank += not image.any()
        frame = make_frame(image, brightness_range)
        t2 = time.perf_counter()
        writer.write(frame)
        t3 = time.perf_counter()
        projection += t1 - t0
        normalization += t2 - t1
        writing += t3 - t2
        on_frame(done)
    total = time.perf_counter() - start
    writer.release()
    return {
        "frames": len(planes),
        "blank": blank,
        "seconds": total,
        "fps": len(planes) / total if total > 0 else 0,
        "projection": projection,
        "normalization": normalization,
        "writing": writing,
    }
