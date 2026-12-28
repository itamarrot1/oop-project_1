# Progress

What each version of the project does, how fast it is, and what is still wrong.
Every version has a section with the same four parts: **speed**, **correctness**, **invalid input** and **next steps**.

## Versions at a glance

| Version | Date | Processor used | Head | Croissant | Cake | Croissant at 1024 x 1024 | Correct shape | Error frames |
|---|---|---|---|---|---|---|---|---|
| [v1](#v1-the-submitted-version) | 3 Nov 2026 | CPU | 139 FPS | 139 FPS | 136 FPS | 8 FPS | squares only | no |
| [v2](#v2-the-true-shape) | 27 Dec 2026 | CPU | 125 FPS | 137 FPS | 136 FPS | 10 FPS | **yes** | no |
| [v3](#v3-steady-brightness-and-error-frames) | 28 Dec 2026 | CPU | 136 FPS | 158 FPS | 140 FPS | 10 FPS | yes | **yes** |

The first three speeds are for the whole CSV file at 256 x 256. The versions were measured at different times, so small differences between them are noise. Each chapter compares its version to the previous one directly.

## How the speed is measured

```bash
python benchmarks/measure.py v1
```

The script is the same for all versions, so the numbers can be compared:

- **FPS** is the number of frames divided by the total time: computing the slices, normalizing them and writing the video. This is also how `Ex0.py` measures. Loading the files is not included.
- Each result is the **median** of 5 runs of the whole CSV file. The range is the slowest and the fastest run.
- To compare image sizes, 30 planes from the whole file are run 3 times at each size.
- All the numbers are saved in `docs/<version>/measurements.json`.

**The computer:** laptop with an Intel Core i7-7500U (2 cores), 8 GB of memory, NVIDIA GeForce 940MX (4 GB), Windows 10, connected to power. Python 3.12.3, NumPy 2.1.1, OpenCV 5.0.0.

**The data:**

| Object | Volume | Values | Planes |
|---|---|---|---|
| Head (`MRHead_1.nrrd`) | 256 x 256 x 130 | 16 bit | 280: 220 squares, 60 triangles |
| Croissant (`croissant.nrrd`) | 500 x 500 x 500 | 8 bit | 100 triangles |
| Cake (`biscuit_cake.nrrd`) | 256 x 256 x 130 | 16 bit | 120 squares |

---

## v3: steady brightness and error frames

Two improvements of the video: it does not flicker, and one bad row in the CSV file does not stop it. The algorithm that computes the slice is the same as in v2.

**v3 is the version that the GPU will be compared to**, because both will do exactly the same work.

Videos: [head](v3/videos/head.mp4), [croissant](v3/videos/croissant.mp4), [cake](v3/videos/cake.mp4), [error frames](v3/videos/error_frames.mp4).

### Speed

The whole CSV file, at 256 x 256:

| Object | Frames | FPS | Range |
|---|---|---|---|
| Head | 280 | **136** | 130 to 142 |
| Croissant | 100 | **158** | 155 to 164 |
| Cake | 120 | **140** | 134 to 144 |

| Object | 256 x 256 | 512 x 512 | 1024 x 1024 |
|---|---|---|---|
| Head | 139 FPS | 35 FPS | 8 FPS |
| Croissant | 159 FPS | 38 FPS | 10 FPS |
| Cake | 146 FPS | 37 FPS | 9 FPS |

These numbers are a little higher than those of v2, but v3 is **not** faster. When both versions computed the same planes in turns, 4 times each, the time of a slice and its frame was the same, up to 3%:

| Object | v2 | v3 |
|---|---|---|
| Head | 6.86 ms | 6.77 ms |
| Croissant | 5.93 ms | 6.08 ms |
| Cake | 6.93 ms | 6.86 ms |

Where the time of one frame goes, for the head:

| Step | 256 x 256 | 1024 x 1024 |
|---|---|---|
| Computing the slice | 6.6 ms (89%) | 108.6 ms (90%) |
| Converting to 0 to 255 | 0.2 ms (2%) | 2.8 ms (2%) |
| Writing to the video | 0.6 ms (8%) | 9.6 ms (8%) |

At 1024 x 1024, everything except the slice takes about 12 ms. So if only the slice moves to the GPU, the whole program can reach at most about 81 FPS, 10 times faster than v3.

### Correctness

Before v3, each frame was stretched by its own brightest pixel. In plane 192 of the head there is a small bright point near the ear, and in plane 193 it is gone, so the whole image suddenly became brighter:

![Planes 192 and 193 in v2 above, and in v3 below](v3/images/brightness.png)

Now black and white are chosen once for the whole volume. The brightest 0.1% of the voxels are ignored, because a few bright points would make everything else dark. The average brightness of planes 186 to 195:

| Version | Average brightness of 10 frames in a row |
|---|---|
| v2 | 42, 34, 28, 26, 25, 26, 30, 44, 45, 46 |
| v3 | 44, 44, 45, 45, 46, 47, 47, 48, 49, 50 |

| # | Problem in v1 | In v3 |
|---|---|---|
| 1 to 4 | The shape of the image | ✅ fixed in v2 |
| 5 | The image is always 256 x 256 | Not yet. `measure.py` can use other sizes, but `Ex0.py` cannot |
| 6 | The brightness jumps between frames | ✅ fixed |

### Invalid input

A row that is not a valid plane becomes a black frame with its line number and the reason, and the video continues:

![Two valid planes and two error frames](v3/images/error_frames.png)

| Input | v1 | v3 |
|---|---|---|
| A word instead of a number, or missing numbers | No video at all | Error frame |
| The sides are not equal (a difference of 0.001 or more) | Draws an image | Error frame |
| All the points are on one line | Draws an image | Error frame |
| 4 points that are not on one plane, or a top that is longer than the base | Draws an image | Error frame |
| `inf` or `nan` | Stops in the middle of the video | Error frame |
| A valid plane outside the volume | Black frame | Black frame |

`edge_cases.csv` has 16 planes, and 9 of them are not valid. v1 did not create a video from it, and v3 creates all the 16 frames.

### Next steps

1. Compute the slices on the GPU, and check that the images are the same as in v3.
2. Compare the GPU to v3 in turns, at 256, 512 and 1024.
3. Let the user choose the size of the image.

---

## v2: the true shape

The slice is computed with a new algorithm: two points go down the two sides of the frame together, and the row between them becomes a row of the image. It is explained in [Algorithm.md](Algorithm.md).

v2 is still on the CPU.

![The same planes in v1 above, and in v2 below](v2/images/before_after.png)

The croissant in v1 on the left, and in v2 on the right:

![The video of the croissant before and after](v2/images/croissant.gif)

Videos: [head](v2/videos/head.mp4), [croissant](v2/videos/croissant.mp4), [cake](v2/videos/cake.mp4).

### Speed

The whole CSV file, at 256 x 256:

| Object | Frames | FPS | Range |
|---|---|---|---|
| Head | 280 | **125** | 112 to 130 |
| Croissant | 100 | **137** | 135 to 144 |
| Cake | 120 | **136** | 127 to 140 |

| Object | 256 x 256 | 512 x 512 | 1024 x 1024 |
|---|---|---|---|
| Head | 133 FPS | 33 FPS | 8 FPS |
| Croissant | 159 FPS | 36 FPS | 10 FPS |
| Cake | 140 FPS | 33 FPS | 9 FPS |

v1 and v2 were measured on different days, and other programs were running, so small differences between their tables are not reliable. To compare them directly, both versions computed the same planes in turns, 4 times each:

| Object | v1, one slice | v2, one slice | Change |
|---|---|---|---|
| Head | 5.95 ms | 6.41 ms | 8% slower |
| Croissant | 6.08 ms | 5.12 ms | 16% faster |
| Cake | 5.66 ms | 6.00 ms | 6% slower |

Finding the pixels that are inside the frame takes some time. In triangles it is worth it, because about half of the pixels are skipped. In squares nothing is skipped. **The goal of v2 was the correct shape, and the speed stayed about the same.**

Where the time of one frame goes, for the head:

| Step | 256 x 256 | 1024 x 1024 |
|---|---|---|
| Computing the slice | 7.2 ms (91%) | 107.9 ms (90%) |
| Normalizing to 0 to 255 | 0.2 ms (2%) | 2.9 ms (2%) |
| Writing to the video | 0.6 ms (7%) | 9.4 ms (8%) |

At 1024 x 1024, everything except the slice takes about 12 ms. So even if the GPU computed the slice in no time, the whole program could reach about 81 FPS, 10 times faster than v2.

### Correctness

| # | Problem in v1 | In v2 |
|---|---|---|
| 1 | Triangles and trapezoids are distorted | ✅ fixed |
| 2 | The head lies on its side | ✅ fixed |
| 3 | In a triangle, half of the image is outside the frame | ✅ fixed: these pixels are black |
| 4 | A trapezoid is cut | ✅ fixed: all 4 points are used |
| 5 | The image is always 256 x 256 | Not yet. The frame is now in the center, without stretching |
| 6 | The brightness jumps between frames | Not yet |

The slice of a ball is now a circle in all the shapes. All 11 tests in `tests/test_geometry.py` pass, and one of them compares every pixel to the exact value in the volume.

### Invalid input

| Input | What v2 does | Expected |
|---|---|---|
| All the points are on one line | Error, but no complete video | Error frame |
| `inf` or `nan` | Black frame | Error frame |
| The sides are not equal, or 4 points that are not on one plane | Draws an image, as in v1 | Error frame |
| A word instead of a number, or missing numbers | Error with the line number, but no video at all, as in v1 | Error frame |

### Next steps

1. Choose the size of the image by the plane, and use one brightness scale for the whole video.
2. Draw error frames for invalid planes, and continue.
3. Compute the slices on the GPU, and compare it to v2.

---

## v1: the submitted version

The code as it was submitted for assignment 1 (git tag `v1-submitted`). NumPy computes all the pixels of an image together, on the CPU.

![The video of the head](v1/images/head.gif)

The report that was submitted: [results.md](v1/results.md). Videos: [head](v1/videos/head.mp4), [croissant](v1/videos/croissant.mp4), [cake](v1/videos/cake.mp4).

### Speed

The whole CSV file, at 256 x 256:

| Object | Frames | FPS | Range |
|---|---|---|---|
| Head | 280 | **139** | 130 to 139 |
| Croissant | 100 | **139** | 135 to 141 |
| Cake | 120 | **136** | 136 to 138 |

The assignment asks for at least 30 FPS and expects 100 FPS, so v1 is fast enough at this size.

The speed falls quickly when the image grows:

| Object | 256 x 256 | 512 x 512 | 1024 x 1024 |
|---|---|---|---|
| Head | 139 FPS | 33 FPS | 8 FPS |
| Croissant | 136 FPS | 33 FPS | 8 FPS |
| Cake | 139 FPS | 32 FPS | 7 FPS |

Twice the width and height means 4 times the pixels, and about 4 times the work. The planes of the croissant cover about 500 x 500 voxels, so at 256 x 256 about half of the voxels in each direction are skipped. At 512 x 512, where they are not, v1 reaches only 33 FPS.

Where the time of one frame goes, for the head:

| Step | 256 x 256 | 1024 x 1024 |
|---|---|---|
| Computing the slice | 6.4 ms (89%) | 111.2 ms (90%) |
| Normalizing to 0 to 255 | 0.2 ms (2%) | 2.7 ms (2%) |
| Writing to the video | 0.6 ms (9%) | 9.2 ms (8%) |

**Computing the slice takes about 90% of the time.** Each pixel is computed independently, so this is the part to move to the GPU.

### Correctness

Each pixel gets the value of the closest voxel, as the assignment suggests, and pixels outside the volume are black. But the image does not always have the shape of the plane:

![The images of v1 above, and the true shape of the same planes below](v1/images/distortion.png)

The upper row is the output of v1. The lower row was computed separately, without distortion.

| # | Problem | Cause |
|---|---|---|
| 1 | Triangles and trapezoids are distorted: the round croissant becomes an ellipse | The sides from the first point to the second and third points are always drawn at 90°. In the triangles of the croissant the angle is 53° |
| 2 | The head lies on its side | The direction from the top to the base of the frame is drawn to the right instead of down |
| 3 | In a triangle, half of the image is outside the frame | The image always shows a full parallelogram |
| 4 | A trapezoid is cut | Only the first 3 points are used; the fourth is ignored |
| 5 | The image is always 256 x 256 | The size does not depend on the plane |
| 6 | The brightness jumps between frames | Each frame is normalized by its own brightest pixel. In the video of the head, the same voxel value of 100 is drawn as about 91 in one frame and 167 in another |

Problems 1 to 4 were not noticed because the tests checked only the size of the image and that its values are legal. The new tests in `tests/test_geometry.py` (branch `geometry-tests`) slice a ball, which must always give a circle. **5 of the 7 tests fail with v1:**

| Frame | Roundness of the slice (1.0 is a circle) |
|---|---|
| Square | 1.00 |
| Trapezoid | 0.54 |
| Triangle | 0.50 |

### Invalid input

The assignment asks for an error when the points are not valid, and for an "error frame" in the video while the other planes continue.

| Input | What v1 does | Expected |
|---|---|---|
| A word instead of a number, or missing numbers | Error with the line number, but no video at all | Error frame |
| The sides of the triangle are not equal | Draws an image | Error frame |
| All the points are on one line | Draws an image | Error frame |
| 4 points that are not on one plane | Draws an image | Error frame |
| `inf` or `nan` | Stops in the middle of the video | Error frame |
| A valid plane outside the volume | Black frame | Black frame |

Two of the CSV files in `data/csvFiles` are rejected for this reason: `edge_cases.csv` and `correct_format_planes.csv`.

### What was already improved before the submission

In the first draft of 27 October ([video](v1/videos/head_first_draft_2026-10-27.mp4)), the edge of the volume was smeared over the pixels outside it. The submitted version draws them in black:

![The first draft above, and the submitted version below](v1/images/borders.png)

### Next steps

1. Fix the shape of the image (problems 1 to 4).
2. Choose the size of the image by the plane, and use one brightness scale for the whole video (problems 5 and 6).
3. Draw error frames for invalid planes, and continue.
4. Compute the slices on the GPU, and compare it to the CPU with the same algorithm, planes and image sizes.
