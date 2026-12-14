# Stale report rendering (Feature 29)

**Group:** Map (Objective 2) · **Role:** DOC · **Author:** Glorymaya

## 1. What "stale" means

A report is **stale** when nobody has updated it for a long time.
Example: a bin was reported as "overflow" 10 days ago. Today it may be empty.
We cannot trust the old colour any more.

## 2. Why we show stale reports in grey

- A strong colour (red or purple) says "go now".
- An old report must not look like a new emergency.
- Grey tells the operator: "this information is old, check again".

## 3. The age rule (TTL)

- TTL means "time to live": how long a report is trusted.
- The project README says: no report for more than **7 days** means stale.
- The map must use the TTL given by the locations/map contract (Feature 23).
- The code must not use a different number.

## 4. How a stale marker looks

| Item | Value |
|---|---|
| Colour | Grey `#9E9E9E` |
| Opacity | 50 % |
| Source of the colour | `services/map/style/palette.json` |

Components must read the colour from the palette file. They must not copy the hex code.
The stale marker must also differ by size or shape, so it is readable in greyscale.

## 5. Dependencies

- Feature 23 (staleness TTL, Locations group) must be merged first.
- Feature 25 (palette) gives the grey colour.
- Feature 26 (legend) must show a "stale" entry.

## 6. What the operator sees and does

- A grey marker means old data.
- The operator can filter by freshness.
- If the report matters, ask a field agent or a citizen for a new report.

## 7. Edge cases (to confirm with the IMP and TEST roles)

- A report has no date.
- A report is exactly 7 days old.
- The TTL value is missing from the contract.

## 8. Questions to confirm

- What is the exact field name of the report date?
- Is the 7-day TTL final?
- Who decides "stale": the map service or the browser?
