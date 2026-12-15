Feature 26: Road Style and Map Legend

Purpose

The DWMS map communicates two separate kinds of information at the same time:

1. Waste amount is shown by the fill colour of a waste-location marker.
2. Road condition is shown by the colour and pattern of the road segment serving that location.

Read the marker and the road separately. A marker describes the waste at a location; the road style describes how accessible the route to that location is.

The palette configuration is the source of truth for these visual styles: services/map/style/palette.json.

1. Waste Amount: Marker Fill

Waste bucket	Estimated range	Marker fill
Empty / clear	0–10%	Green (#2E7D32)
Low	11–40%	Light amber (#F9A825)
Moderate	41–70%	Orange (#EF6C00)
High	71–90%	Red (#C62828)
Overflow	More than 90% or flagged	Deep purple (#6A1B9A)
Unknown / stale	No report for more than 7 days	Grey at 50% opacity (#9E9E9E)

These are estimated volume buckets, not exact measurements. The map also uses marker size and shape/glyph as additional visual cues, so users should not rely on colour alone.

A greyed-out marker means the information is unknown or stale; it should not be interpreted as a confirmed low or high waste level.

2. Road Condition: Line Colour and Pattern

Road condition	Line style	Colour
Good / paved (good)	Solid, 3 px	Dark green (#1B5E20)
Degraded (degraded)	Dashed, 3 px	Dark amber (#F57F17)
Unpaved / dirt track (unpaved)	Dotted, 3 px	Brown (#6D4C41)
Impassable / blocked (impassable)	Cross-hatch overlay	Dark red (#B71C1C)

The pattern matters as much as the colour. A dotted line means an unpaved road, while a dashed line means a degraded road. A cross-hatch overlay identifies a blocked or impassable segment.

3. How to Read Both Dimensions Together

To interpret a location on the map:

1. Find the waste-location marker.
2. Read its fill colour and size/shape cue to estimate the amount of waste.
3. Follow the road segment serving that location.
4. Read the road’s line colour and pattern to understand its accessibility.
5. Consider both pieces of information before planning collection.

Worked Example

Suppose a location has a red marker and the road leading to it is a dotted brown line.

The red marker represents a high waste amount (71–90%). The dotted brown road represents an unpaved/dirt-track road.

The operator can therefore see that the location has a high estimated amount of waste, but the access road is unpaved and should be considered when selecting a suitable collection vehicle and planning the route.

If the same marker were connected to a cross-hatched dark-red road segment, the waste amount would still be high, but the road would be marked as impassable/blocked.

The marker and road are independent indicators; changing one does not change the meaning of the other.

4. Accessibility and Freshness

The map uses more than colour to communicate information: waste amount buckets also vary by marker size and shape/glyph, and road conditions use distinct line patterns. This helps users distinguish categories in greyscale and when colour differences are difficult to see.

Reports older than the configured seven-day freshness threshold are displayed greyed out. Treat these as stale information and seek an updated report before making an operational decision.

5. Source of Truth

The palette is versioned in services/map/style/palette.json.

Keep this guide aligned with that file and the project’s Map and Color Palette Specification. Do not invent or hard-code alternative colours or styles in this guide.
