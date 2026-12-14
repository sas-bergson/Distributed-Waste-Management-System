from fastapi import FastAPI, Response
import mapbox_vector_tile

app = FastAPI(
    title="DWMS Map Tiles Service",
    description="Serves Mapbox Vector Tiles (MVT) for Feature 28",
    version="0.1.0"
)

@app.get("/")
def root():
    return {
        "service": "map-tiles",
        "feature": 28,
        "status": "running"
    }

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/tiles/{z}/{x}/{y}.mvt")
def get_mvt_tile(z: int, x: int, y: int):
    # Temporary fake data (we will replace this later with real data from PostGIS / Feature 24)
    tile_data = [
        {
            "name": "waste",
            "features": [
                {
                    "geometry": {
                        "type": "Point",
                        "coordinates": [0.5, 0.5]  # Center of the tile
                    },
                    "properties": {
                        "id": 1,
                        "amount": "high",
                        "road_condition": "good"
                    }
                }
            ]
        }
    ]

    # Encode as Mapbox Vector Tile
    mvt = mapbox_vector_tile.encode(tile_data)

    return Response(
        content=mvt,
        media_type="application/vnd.mapbox-vector-tile",
        headers={
            "Cache-Control": "public, max-age=60"
        }
    )