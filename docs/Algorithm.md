# The Algorithm

The program gets a volume and a plane, and creates the image of the part of the volume that is inside the frame of the plane. The code is in `src/Projection.py`.

The algorithm of the submitted version is in the git tag `v1-submitted`. Its problems are described in [progress.md](progress.md).

## The idea

Two points start at the top of the frame, and go down its two sides together: from `a1` to `b`, and from `a2` to `c`. At each step, the row between them becomes one row of the image.

```text
   a1 ______ a2            a1 = a2
     /      \                /\
    / -row-> \              /  \
   /          \            /row>\
  b ---------- c          b ---- c
    trapezoid             triangle
```

## The steps

**1. Find the corners** (`frame_corners`). The order in the CSV is `a1, b, a2, c`. In a triangle, `a, b, c`, both points start at `a`.

**2. Find where the image lies in the volume** (`square_around_frame`). The image is a square around the frame:

- *Down* is from the middle of the top to the middle of the base.
- *Right* is the direction from `b` to `c`.
- The side of the square is the longest of the top, the base and the height.

Both directions have the same length and are at 90°, so nothing is stretched, and the top of the frame is at the top of the image.

**3. Find the place of each pixel.** NumPy computes all the pixels together, without a Python loop:

```python
places = rows[:, np.newaxis] + columns
```

**4. Find the closest voxel**, by rounding the place to whole numbers.

**5. Choose the visible pixels** (`columns_in_frame`). In each row, the frame is between the two points that go down. The distance between them changes evenly, from the top width to the base width. Pixels outside the frame or outside the volume stay black.

**6. Copy the values** of the voxels to the visible pixels.

The function gets only valid planes: `Plane` checks its points when it is created, and raises a `ValueError` with the reason. In the video, such a plane becomes an error frame.

## The cost
The work depends on the number of pixels in the image, and almost not on the size of the volume. Each pixel is computed independently of the others, so the algorithm fits a GPU.

## On the GPU

`src/GpuProjection.py` does steps 3 to 6 on the graphics card, with CuPy:

- The volume is copied to the memory of the GPU once, before the first slice.
- For each plane, the CPU does steps 1 and 2, and finds where the rows and the columns of the image lie in the volume (`scan_lines`). This is a small amount of data.
- The GPU computes all the pixels, many at the same time, and the image is copied back.

Both versions get their rows and columns from the same function, and only add them up. So every pixel is exactly the same, and not only close.
