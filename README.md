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
### Step 4: Run the Main Pipeline (`Ex0.py`)
To execute the MPR projection pipeline, process the 3D volume using the plane coordinates from the CSV file, and generate the output video (`mpr_output_video.mp4`), run:

```bash
python Ex0.py <your nrrd file path> <your csv file path> mpr_output_video.mp4
```

### Step 5(optional): Run the Benchmark & Video Generator (with Print Outputs)
To run the automated tests, execute the high-speed MPR projection benchmark, see live print outputs directly in your terminal, and generate the output video (`mpr_output_video.mp4`):
```bash
python -m pytest -s
```
> 💡 *Note: You can open the generated `mpr_output_video.mp4` file using your system's video player (such as VLC or Windows Media Player).*

### Step 6 (optional): Open the interactive UI
Cut a head, a croissant or a cake in 3D, and see the image that the Python code computes for the same plane:
```bash
python -m src.server
```
Then open http://localhost:8130 in the browser.

The second tab runs the whole pipeline of `Ex0.py` on files that you choose: it reads an NRRD and a CSV file,
creates the MP4 video, and shows the measured FPS.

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


