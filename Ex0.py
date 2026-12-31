import sys
import os
from src.VolumeLoader import VolumeLoader
from src.CSVPointLoader import CSVPointLoader
from src.DenseMatrix3D import DenseMatrix3D
from src.Plane import InvalidPlane
from src.pipeline import create_video
from src.projector import DEVICES, create_projector

def main():
    # 1. Validate command line arguments (file.nrrd, file.csv, file.mp4, and where to compute)
    device = sys.argv[4] if len(sys.argv) > 4 else "auto"
    if len(sys.argv) < 4 or device not in DEVICES:
        print("Error: Missing or wrong arguments.")
        print("Usage: python Ex0.py <file.nrrd> <file.csv> <file.mp4> [auto|cpu|gpu]")
        sys.exit(1)

    nrrd_path = sys.argv[1]
    csv_path = sys.argv[2]
    output_mp4_path = sys.argv[3]

    print("=== Starting MPR Pipeline Execution ===")
    print(f"NRRD File: {nrrd_path}")
    print(f"CSV Points File: {csv_path}")
    print(f"Output Video: {output_mp4_path}")

    # 2. Verify that input files exist
    if not os.path.exists(nrrd_path):
        print(f"Error: NRRD file not found at '{nrrd_path}'")
        sys.exit(1)
    if not os.path.exists(csv_path):
        print(f"Error: CSV file not found at '{csv_path}'")
        sys.exit(1)

    try:
        # 3. Load the NRRD volumetric data using VolumeLoader
        print("Loading volumetric data...")
        loader = VolumeLoader(nrrd_path)
        raw_volume = loader.load()
        
        # Wrap the volume data in a 3D matrix (DenseMatrix3D) as required by projection
        volume_matrix = DenseMatrix3D(raw_volume)
        print("Volume data loaded successfully.")

        # 4. Load the planes directly from the CSV file using CSVPointLoader
        print("Loading planes from CSV...")
        csv_loader = CSVPointLoader(csv_path)
        planes_list = csv_loader.load_planes()
        total_planes = len(planes_list)
        print(f"Loaded {total_planes} plane objects successfully.")

        for plane in planes_list:
            if isinstance(plane, InvalidPlane):
                print(f"Line {plane.line} is not a valid plane, and gets an error frame: {plane.error}")

        # 5. Create the video: one frame for each plane, in the order of the file
        projector = create_projector(volume_matrix, device)
        print(f"Creating the video of {total_planes} planes. The slices are computed on: {projector.name}")
        result = create_video(volume_matrix, planes_list, output_mp4_path, projector=projector)

        # 6. Print the results
        print(f"\n" + "=" * 40)
        print(f"          📊 PERFORMANCE RESULTS          ")
        print(f"=" * 40)
        print(f"⏱️ Total runtime: {result['seconds']:.4f} seconds")
        print(f"🎯 Actual frame rate: {result['fps']:.2f} FPS")
        print(f"Black frames, of planes outside the volume: {result['blank']}")
        print(f"Error frames, of planes that are not valid: {result['errors']}")
        print(f"🎥 Video successfully saved as '{output_mp4_path}'")
        print(f"=" * 40)

    except Exception as e:
        print(f"\nAn error occurred during execution: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()