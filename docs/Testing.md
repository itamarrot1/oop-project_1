# Testing

```bash
python -m pytest
```

To see the printed FPS, add `-s`. The requirements (F1, F2, ...) are in [Srs.md](Srs.md).

| File | What it checks | Requirements |
|---|---|---|
| `test_loader.py` | An NRRD file is loaded | F1 |
| `test_csv_loader.py` | Planes are loaded from a CSV file, and errors give the row number | F2, F3, F4 |
| `test_3Dmatrix.py` | Reading and changing voxels in the volume | F1 |
| `test_geometry.py` | The image has the right shape and the right values | F5, F7, F8, F9 |
| `test_brightness.py` | The same value has the same brightness in all the frames | F15 |
| `test_error_frames.py` | Which planes are valid, and a bad plane becomes an error frame without stopping the video | F11, F12 |
| `test_gpu.py` | The GPU gives exactly the images of the CPU, and without a GPU the CPU is used. Most of it is skipped on a computer without a suitable GPU | F21, F22, F23 |
| `test_projection.py` | All the planes of the head give an image of the right size, and the FPS is printed | F13, F14 |
| `test_server.py` | The UI gets the image of the Python code, files can be opened, and the video is the same as the video of `Ex0.py` | F17, F18, F19, N4 |

## How the shape is tested

`test_geometry.py` uses volumes that we build, so we know in advance what each image must show:

- **A ball gives a circle**, in a square, a trapezoid, a triangle, a low frame and a high frame. The test measures the *roundness*: the spread of the bright pixels in the narrowest direction, divided by the spread in the widest one. It is 1 for a circle, and less for an ellipse.
- **A ball near the top right corner** of the frame appears at the top right of the image.
- **A full volume** is bright only inside the frame. For example, a triangle covers half of the image.
- **Random values:** with one pixel for each voxel, the image must be exactly the slice of the volume.

These tests were written before the fix, and 5 of the 7 failed with the submitted version. The original tests checked only the size of the image and that its values are legal, so they did not find the problem.

## What is not tested automatically
- The speed. It depends on the computer, so it is measured separately with `benchmarks/measure.py`.
- The look of the web page. It is checked by hand in the browser.
