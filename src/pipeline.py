"""Creates the video: every plane becomes one frame, and the time is measured. Used by Ex0.py and by the UI."""
import textwrap
import time

import cv2
import numpy as np

from src.Plane import InvalidPlane
from src.projector import CpuProjector

RESOLUTION = 256
VIDEO_FPS = 30


def make_frame(image, brightness_range):
    """The 8 bit frame of an image. A value has the same brightness in all the frames of a volume."""
    black, white = brightness_range
    scale = 255 / (white - black)
    return cv2.convertScaleAbs(np.maximum(image, image.dtype.type(black)), alpha=scale, beta=-black * scale)


def make_error_frame(plane, resolution=RESOLUTION):
    """A black frame that shows which row of the CSV file is not valid, and why."""
    frame = np.zeros((resolution, resolution), np.uint8)
    size = resolution / 256
    lines = [("ERROR", 0.9), (f"line {plane.line} of the CSV file", 0.45)]
    lines += [(text, 0.4) for text in textwrap.wrap(plane.error, 32)]
    y = 70 * size
    for text, scale in lines:
        cv2.putText(frame, text, (int(14 * size), int(y)), cv2.FONT_HERSHEY_SIMPLEX, scale * size,
                    255, max(1, round(size)), cv2.LINE_AA)
        y += 26 * size
    return frame


def create_video(volume, planes, output_path, on_frame=lambda done: None, resolution=RESOLUTION, projector=None):
    """
    Writes the video and returns the measurements. The FPS includes writing the video.
    The projector computes the slices: see src/projector.py. Without one, they are computed on the CPU.
    """
    projector = projector or CpuProjector(volume)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, VIDEO_FPS, (resolution, resolution), isColor=False)
    if not writer.isOpened():
        raise OSError(f"Cannot write a video to {output_path}")

    brightness_range = volume.brightness_range
    projection = normalization = writing = 0.0
    blank = errors = 0
    start = time.perf_counter()
    for done, plane in enumerate(planes, 1):
        t0 = time.perf_counter()
        if isinstance(plane, InvalidPlane):
            errors += 1
            frame = make_error_frame(plane, resolution)
            t1 = time.perf_counter()
        else:
            image = projector.project(plane, resolution)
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
        "device": projector.name,
        "frames": len(planes),
        "blank": blank,
        "errors": errors,
        "seconds": total,
        "fps": len(planes) / total if total > 0 else 0,
        "projection": projection,
        "normalization": normalization,
        "writing": writing,
    }
