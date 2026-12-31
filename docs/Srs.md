# Software Requirements Specification (SRS)

What the project must do. The results of each version are in [progress.md](progress.md).

**Status:** ✅ done, 🟡 partly done, ⬜ planned. The status describes the current code, and is updated in every stage.

---

## 1. Introduction

### 1.1 Purpose
The program cuts a 3D volume (for example, an MRI scan of a head) with planes, and creates a video in which every plane is one frame. This is called Multi-Planar Reconstruction (MPR).

The project started as assignment 1 of the course. The final project extends it: correct images for every plane, an interactive UI, and a version that runs on the GPU.

### 1.2 Terms

| Term | Meaning |
|---|---|
| Volume | A 3D array of numbers, read from an NRRD file |
| Voxel | One value in the volume, like a pixel in 3D |
| Plane | A frame in 3D space: a square, a rectangle, a trapezoid or an isosceles triangle. One row in the CSV file |
| Slice | The 2D image of the part of the volume that is inside the frame |
| Error frame | A frame with an error message, shown instead of a plane that is not valid |

### 1.3 Users
- Students and researchers who want to look inside a volume.
- People without a technical background, who use the UI.

---

## 2. Input and output

```bash
python Ex0.py <file.nrrd> <file.csv> <file.mp4> [auto|cpu|gpu]
```

The last argument is optional. With `auto`, the program uses the GPU if there is one that works, and otherwise the CPU.

- **NRRD:** a volume with 3 dimensions.
- **CSV:** a header row, and then one plane in each row: the number of points (3 or 4), and x, y, z of each point, in voxels.
- **MP4:** one gray frame for each plane, 30 frames per second.

The order of the points:

| Shape | Points | Meaning |
|---|---|---|
| Triangle | a, b, c | a is the top, b and c are the base |
| 4 points | a1, b, a2, c | a1 and a2 are the top. The sides are a1 to b, and a2 to c |

---

## 3. Functional requirements

### 3.1 Files

| ID | Requirement | Status |
|---|---|---|
| F1 | Load a volume from an NRRD file | ✅ |
| F2 | Load planes of 3 or 4 points from a CSV file | ✅ |
| F3 | Give a clear error when a file is missing | ✅ |
| F4 | Say the row number and the reason when a CSV row cannot be read | ✅ |

### 3.2 The image of a plane

| ID | Requirement | Status |
|---|---|---|
| F5 | Each pixel gets the value of the closest voxel | ✅ |
| F6 | A pixel outside the volume is black | ✅ |
| F7 | The image keeps the true shape: a round object looks round in a square, a trapezoid and a triangle | ✅ |
| F8 | The top of the frame is at the top of the image | ✅ |
| F9 | All 4 points of a trapezoid are used, and a pixel outside the frame is black | ✅ |
| F10 | The size of the image fits the size of the plane | ⬜ always 256 x 256 |

### 3.3 Planes that are not valid

Lengths and distances are compared with a tolerance of 0.001.

| ID | Requirement | Status |
|---|---|---|
| F11 | Reject a plane when its sides are not equal, its points are on one line, its 4 points are not on one plane, its top is longer than its base or not parallel to it, or a coordinate is `inf` or `nan` | ✅ |
| F12 | Show an error frame with the row number and the reason for a plane that is not valid, or a row that cannot be read, and continue to the next planes | ✅ |

### 3.4 Video

| ID | Requirement | Status |
|---|---|---|
| F13 | Create an MP4 video with one frame for each plane, in the order of the CSV file | ✅ |
| F14 | Print the measured FPS at the end | ✅ |
| F15 | The same voxel value has the same brightness in all the frames of a video | ✅ |

### 3.5 User interface

| ID | Requirement | Status |
|---|---|---|
| F16 | Show the volume in 3D, cut by the plane, next to the image of the slice | ✅ |
| F17 | The image of the slice is computed by the Python code of the project, and not by the browser | ✅ |
| F18 | Open NRRD and CSV files of the user, create the video, and show the FPS and the time of each step | ✅ |
| F19 | Show a message when a file has an error, and keep the previous file | ✅ |
| F20 | Show the CPU and the GPU side by side, using only times that were really measured. The user chooses the size of the image | ✅ |

### 3.6 GPU

| ID | Requirement | Status |
|---|---|---|
| F21 | Compute the slices on an NVIDIA GPU | ✅ |
| F22 | The GPU gives the same images as the CPU | ✅ every pixel is equal |
| F23 | The program still works on a computer without a suitable GPU | ✅ |
| F24 | The UI shows whether the code runs on the CPU or on the GPU, and lets the user choose | ✅ |

---

## 4. Performance requirements

The main measure is **FPS**: the number of frames divided by the total time of computing the slices, normalizing them and writing the video. Loading the files is not included.

| ID | Requirement | Status |
|---|---|---|
| P1 | At least 30 FPS on a volume of 500 x 500 x 500. This is required by the assignment | ✅ 625 FPS at 256 x 256, and 81 FPS at 1024 x 1024 |
| P2 | At least 100 FPS on the same volume. This is the goal of the assignment | ✅ 625 FPS at 256 x 256, and 256 FPS at 512 x 512 |
| P3 | All versions are measured in the same way, on the same planes and image sizes: 256, 512 and 1024 | ✅ `benchmarks/measure.py` |
| P4 | The GPU is faster than the CPU **with the same algorithm** at 1024 x 1024. The time of the GPU includes copying the image back | ✅ 81 FPS and 10 FPS, 7.9 times faster |

The speeds of P1 and P2 are on the GPU. On the CPU, the same volume reaches 138 FPS at 256 x 256, 38 FPS at 512 x 512, and 10 FPS at 1024 x 1024. At 1024 x 1024, P2 is not met even on the GPU, because writing the video takes most of the time.

---

## 5. Other requirements

| ID | Requirement | Status |
|---|---|---|
| N1 | Automated tests check the values and the shape of the image, and not only its size | ✅ `tests/test_geometry.py` |
| N2 | The code that computes slices does not depend on the UI | ✅ |
| N3 | The UI needs no installation except the Python packages in `requirements.txt` | ✅ |
| N4 | The server of the UI can be reached only from the same computer | ✅ |

---

## 6. Structure

| Part | Role |
|---|---|
| `Ex0.py` | The main program |
| `src/VolumeLoader.py` | Reads the NRRD file |
| `src/CSVPointLoader.py` | Reads the CSV file, and creates a `Plane` from each row |
| `src/DenseMatrix3D.py` | Holds the volume |
| `src/Plane.py` | Holds the points of one plane |
| `src/Projection.py` | Computes the slice of a plane |
| `src/GpuProjection.py` | Computes the same slice on the GPU |
| `src/projector.py` | Chooses between the CPU and the GPU |
| `src/pipeline.py` | Creates the video and measures the time of each step |
| `src/compare.py` | Measures the CPU and the GPU in separate programs, for the comparison screen |
| `src/server.py` | Connects the UI to the Python code |
| `src/build_volumes.py` | Prepares the volumes for the 3D view |
| `ui/` | The web page |
| `benchmarks/measure.py` | Measures the speed of a version |

---

## 7. Out of scope
- Medical diagnosis. The project only shows images.
- Smoothing between voxels (interpolation). The closest voxel is enough for the assignment.
- GPUs that are not made by NVIDIA.
