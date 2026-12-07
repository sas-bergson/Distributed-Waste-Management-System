# main.py
from pathlib import Path

import numpy as np
import hdbscan
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List

app = FastAPI(title="Dense Map Clustering API")

BASE_DIR = Path(__file__).resolve().parent


# --- Pydantic Models for Input/Output ---
class Coordinate(BaseModel):
    lat: float
    lon: float


class PointClusterRequest(BaseModel):
    points: List[Coordinate]
    min_cluster_size: int = 5  # HDBSCAN parameter


# --- Clustering Logic ---
def cluster_points(points: List[Coordinate], min_cluster_size: int):
    # Convert to a numpy array of [lat, lon]
    coords = np.array([[p.lat, p.lon] for p in points])

    # Convert degrees to radians (required for the Haversine metric)
    coords_rad = np.radians(coords)

    # Initialize and fit HDBSCAN
    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=min_cluster_size,
        metric="haversine",          # Essential for geographic coordinates
        cluster_selection_method="eom",
    )
    labels = clusterer.fit_predict(coords_rad)

    return coords, labels


# --- GeoJSON Formatter ---
def to_geojson(coords, labels):
    features = []

    # --- Clusters ---
    unique_labels = set(labels)
    for label in unique_labels:
        if label == -1:
            continue  # Skip noise points
        cluster_indices = np.where(labels == label)[0]
        cluster_coords = coords[cluster_indices]

        # Centroid of the cluster
        centroid = np.mean(cluster_coords, axis=0)

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                # GeoJSON uses [longitude, latitude] order
                "coordinates": [float(centroid[1]), float(centroid[0])],
            },
            "properties": {
                "cluster_id": int(label),
                "point_count": int(len(cluster_indices)),
                "cluster": True,
            },
        }
        features.append(feature)

    # --- Noise points (unclustered) ---
    noise_indices = np.where(labels == -1)[0]
    for idx in noise_indices:
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(coords[idx][1]), float(coords[idx][0])],
            },
            "properties": {
                "cluster": False,
                "point_count": 1,
            },
        }
        features.append(feature)

    return {"type": "FeatureCollection", "features": features}


# --- Routes ---
@app.get("/")
async def index():
    return FileResponse(BASE_DIR / "index.html")


@app.post("/cluster")
async def cluster_endpoint(request: PointClusterRequest):
    if not request.points:
        raise HTTPException(status_code=400, detail="No points provided")

    coords, labels = cluster_points(request.points, request.min_cluster_size)
    geojson_result = to_geojson(coords, labels)
    return geojson_result