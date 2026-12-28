import os
import pytest
from src.CSVPointLoader import CSVPointLoader
from src.Plane import InvalidPlane, Plane
import numpy as np

FILENAME = "data/csvFiles/Ex0.csv"

def test_load_valid_csv():
    """Test that loads a valid CSV file and verifies that the data was read correctly row by row"""
    loader = CSVPointLoader(FILENAME)
    rows_data = loader.load_points()
    
    #Create a fit rows for test and Load all rows in :  Ex0.csv
    expected_rows = [
        # (Number of Point = 3)
        {
            "point_count": 3,
            "points": [
                (200.0, 200.0, 0.0),
                (0.0, 200.0, 400.0),
                (400.0, 200.0, 400.0),
            ]
        },
        # (Number of Point = 4)
        {
            "point_count": 4,
            "points": [
                (200.0, 0.0, 0.0),
                (200.0, 0.0, 500.0),
                (200.0, 400.0, 0.0),
                (200.0, 400.0, 500.0),
            ]
        },
        #  (Number of Point = 3)
        {
            "point_count": 3,
            "points": [
                (200.0, 200.0, -30.0),
                (-50.0, 200.0, 400.0),
                (400.0, 250.0, 400.0),
            ]
        },
        # (Number of Point = 4)
        {
            "point_count": 4,
            "points": [
                (200.0, 50.0, 0.0),
                (200.0, 0.0, 500.0),
                (200.0, 350.0, 0.0),
                (200.0, 400.0, 500.0),
            ]
        }
    ]
    
    # Verify that rows were loaded
    assert len(rows_data) > 0
    assert len(rows_data) == len(expected_rows), \
        f"Expected {len(expected_rows)} rows, but got {len(rows_data)} rows from CSV."
        
    print(f"\nSuccessfully loaded {len(rows_data)} rows from CSV.")
    
    # Iterate through rows using a standard index loop
    for row_index in range(len(expected_rows)):
        actual_row = rows_data[row_index]
        expected_row = expected_rows[row_index]
        
        # Verify point count from the first column
        assert actual_row["point_count"] == expected_row["point_count"], \
            f"Mismatch in point count at row {row_index + 1}! Expected {expected_row['point_count']}, but got {actual_row['point_count']}."
        
        # Verify points list length
        assert len(actual_row["points"]) == len(expected_row["points"]), \
            f"Mismatch in points list length at row {row_index + 1}!"
            
        # Iterate through points within the row using a standard index loop
        for point_index in range(len(expected_row["points"])):
            actual_point = actual_row["points"][point_index]
            expected_point = expected_row["points"][point_index]
            
            print(f"Row {row_index + 1}, Point {point_index}: actual={actual_point}, expected={expected_point}")
            
            assert actual_point == expected_point, \
                f"Mismatch at row {row_index + 1}, point {point_index + 1}! Expected {expected_point}, but got {actual_point}."
                
    print("\nAll 4 rows and their points verified successfully!\n")


def test_file_not_found():
    """Test that the class raises an error when the file name does not exist"""
    loader = CSVPointLoader("non_existent_file.csv")
    with pytest.raises(FileNotFoundError):
        loader.load_points()



def test_load_planes():
    """Test that loads planes using load_planes() and verifies Plane objects and NumPy integration"""
    loader = CSVPointLoader(FILENAME)
    planes = loader.load_planes()
    
    # Verify that planes were loaded successfully from Ex0.csv (expects 4 planes)
    assert len(planes) == 4, f"Expected 4 planes, but got {len(planes)}"
    
    # Verify each item is an instance of Plane
    # The sides of the third plane are not equal (497.39 and 476.86), so it is not valid
    for index, plane in  enumerate(planes):
        assert isinstance(plane, InvalidPlane if index == 2 else Plane)
    assert planes[2].line == 4
        
    # Check specific details for the first plane (should have 3 points)
    first_plane = planes[0]
    assert first_plane.point_count == 3
    
    np_points = first_plane.get_points_as_numpy()
    assert isinstance(np_points, np.ndarray)
    assert np_points.dtype == np.float32
    assert np_points.shape == (3, 3)
    
    # Check specific details for the second plane (should have 4 points)
    second_plane = planes[1]
    assert second_plane.point_count == 4
    assert second_plane.get_points_as_numpy().shape == (4, 3)
    
    print(f"\nSuccessfully verified {len(planes)} Plane objects with NumPy arrays!")

def test_edge_cases_csv_validation():
    loader = CSVPointLoader("data/csvFiles/edge_cases.csv")
    
    with pytest.raises(ValueError) as exc_info:
        loader.load_points()

    assert "Line 35" in str(exc_info.value)


def test_a_bad_row_does_not_stop_the_others():
    """The rows of edge_cases.csv that are not valid, by their line in the file"""
    planes = CSVPointLoader("data/csvFiles/edge_cases.csv").load_planes()
    bad = [plane.line for plane in planes if isinstance(plane, InvalidPlane)]
    assert len(planes) == 16
    assert bad == [29, 31, 35, 37, 39, 41, 43, 45, 47]
