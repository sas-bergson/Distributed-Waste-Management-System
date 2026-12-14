import { MapLegend } from "./components/map/map-legend";
import {
  RoadLayer,
  type RoadPath,
} from "./components/map/road-layer";

const roads: RoadPath[] = [
  {
    id: "road-good",
    condition: "good",
    d: "M 40 100 L 280 100 L 520 160",
  },
  {
    id: "road-degraded",
    condition: "degraded",
    d: "M 520 160 L 760 180 L 960 260",
  },
  {
    id: "road-unpaved",
    condition: "unpaved",
    d: "M 960 260 L 840 420 L 620 500",
  },
  {
    id: "road-impassable",
    condition: "impassable",
    d: "M 620 500 L 400 460 L 180 380",
  },
];

export function MapPage() {
  return (
    <main
      style={{
        minHeight: "100vh",
        padding: "24px",
        backgroundColor: "#f5f5f5",
      }}
    >
      <div
        style={{
          maxWidth: "1200px",
          margin: "0 auto",
          display: "flex",
          flexDirection: "column",
          gap: "16px",
        }}
      >
        <h1>Road Conditions Map</h1>

        <div
          style={{
            width: "100%",
            overflow: "hidden",
            border: "1px solid #d0d0d0",
            borderRadius: "8px",
            backgroundColor: "#ffffff",
          }}
        >
          <div style={{ height: "520px" }}>
            <RoadLayer
              roads={roads}
              viewBox="0 0 1000 600"
              width="100%"
              height="100%"
            />
          </div>
          <MapLegend />
        </div>
      </div>
    </main>
  );
}

export default MapPage;