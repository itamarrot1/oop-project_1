# 3D Medical Imaging Processing Pipeline

## 📌 Project Overview
This project implements a high-performance **Multi-Planar Reconstruction (MPR)** pipeline for 3D medical imaging (e.g., CT and MRI scans). 

In medical imaging, 3D volumetric datasets captured in NRRD formats need to be sliced and projected at arbitrary 3D spatial angles and planes defined by specific anatomical coordinate files (CSV). This repository provides an optimized, vectorized pipeline built with **Python, NumPy, and OpenCV** capable of extracting 2D cross-sectional slices and rendering high-speed MPR video sequences with an average target performance exceeding **100 FPS**.

---
## 🚀 Quick Start: How to Run the Project

Follow these simple step-by-step instructions to run the project on your machine, even if you are new to Git and GitHub!

### Step 1: Clone the Repository
Open your terminal (or Command Prompt) and run:
```bash
git clone https://github.com/itamarrot1/oop-project_1.git
cd oop-project_1
```

### Step 2: (Optional but Recommended) Create a Virtual Environment
It's good practice to run Python projects in an isolated environment:
* **On Windows:**
  ```bash
  python -m venv venv
  .\venv\Scripts\activate
  ```
* **On macOS/Linux:**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

### Step 3: Install Dependencies
Install all required Python packages (NumPy, OpenCV, pytest, nrrd, etc.):
```bash
pip install -r requirements.txt
```
### Step 4 (optional): Use your NVIDIA GPU
The project runs on every computer. With an NVIDIA graphics card (GPU) it is **4 to 8 times faster** (measured on a GeForce 940MX).
Without one, skip this step: the CPU is used, and the images are the same.

1. Install the package that fits your card, in the same environment as in step 3:

   | Your card | Command | Needs |
   |---|---|---|
   | **RTX 20, 30, 40, 50**, GTX 16 | `pip install cupy-cuda13x "cuda-toolkit[cudart,nvrtc]==13.*"` | Python 3.11 or newer, and a driver with CUDA 13 |
   | GTX 10 or older, MX | `pip install cupy-cuda11x "nvidia-cuda-nvrtc-cu11==11.7.99"` | Python 3.9 to 3.13, and a driver with CUDA 11.2 or newer |

   Each one downloads about 100 MB. Install only one of them.

2. Check your driver with the command `nvidia-smi`. The number next to `CUDA Version` must be at least the one in the table.
   If it is lower, install the newest driver from [nvidia.com/drivers](https://www.nvidia.com/drivers). You do not need to install CUDA itself.

3. That is all. The project finds the GPU by itself, and prints where it runs:
   ```
   The slices are computed on: NVIDIA GeForce 940MX
   ```

If the GPU cannot be used, the project uses the CPU and prints the reason.

What was tested: the whole project on a GeForce 940MX with Windows 10 (the second row).
For the first row, we checked that the code compiles for the RTX 20, 30, 40 and 50 cards, but we did not run it on such a card.

### Step 5: Run the Main Pipeline (`Ex0.py`)
To execute the MPR projection pipeline, process the 3D volume using the plane coordinates from the CSV file, and generate the output video (`mpr_output_video.mp4`), run:

```bash
python Ex0.py <your nrrd file path> <your csv file path> mpr_output_video.mp4
```

To choose where to compute, add `cpu` or `gpu` at the end of the command.

### Step 6 (optional): Run the Benchmark & Video Generator (with Print Outputs)
To run the automated tests, execute the high-speed MPR projection benchmark, see live print outputs directly in your terminal, and generate the output video (`mpr_output_video.mp4`):
```bash
python -m pytest -s
```
> 💡 *Note: You can open the generated `mpr_output_video.mp4` file using your system's video player (such as VLC or Windows Media Player).*

### Step 7 (optional): Open the interactive UI
Cut a head, a croissant or a cake in 3D, and see the image that the Python code computes for the same plane:
```bash
python -m src.server
```
Then open http://localhost:8130 in the browser.

The second tab runs the whole pipeline of `Ex0.py` on files that you choose: it reads an NRRD and a CSV file,
creates the MP4 video, and shows the measured FPS.

The third tab measures the CPU and the GPU on the same planes, and shows them side by side.

---

## 📁 Project Structure

| Path | What is in it |
|---|---|
| `Ex0.py` | The main program: NRRD + CSV -> MP4 |
| `src/` | All the Python code: loading the files, the projection, the video and the server of the UI |
| `ui/` | The web page itself (HTML, CSS, JavaScript) and the 3D models that it shows |
| `tests/` | The automated tests |
| `benchmarks/` | The script that measures the speed of each version |
| `data/` | The NRRD volumes and the CSV files of the planes |
| `docs/` | The documents. Start with [progress.md](docs/progress.md): the results of each version |

---


