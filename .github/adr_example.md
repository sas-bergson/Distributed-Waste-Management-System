Hi Group 4. I've drafted two ADRs (status *Proposed*, numbers provisional) and would like your comments before I open the PR. @TABs2-0 @fanyicharllson @kynn237 @precious02-23 @chillanicole-cell @JustSympa @tracy-hub-star @Tanyuransom

**ADR 0005: Objective 1 architecture.** One page and one diagram for the whole ingestion path. It **restates what we already agreed**, with links, and does not change it:
- people → gateway → user report API; bins → `dwms/bins/{bin_id}/telemetry` → `mqtt-bridge` → HTTP → IoT report API; only `locations` writes its schema (#122, #261);
- `Idempotency-Key` on both paths, `<bin_id>:<measured_at>` for bins (#258, #261);
- fill level → bucket mapping (#259); staleness on read from `observed_at` (#257); outbox → Redis Streams → realtime (#196, ADR 0003).

It adds three things nobody owns yet:
1. **Photos (F19):** photo first, then the report references `photo_ids` (not URLs); `photo-svc` strips EXIF/GPS, makes thumbnails, stores under `{tenant_id}/` in a private bucket, serves presigned URLs; bins upload photos over HTTPS, not MQTT.
2. **A bin registry**, `locations.bins` (position, tenant, last `fill_pct`, battery, health, `last_seen_at`). #261 called it "the robust option" but nobody owns it.
3. **A reading updates the bin; the bin's open report changes only when its bucket changes**, so we don't create one report per reading.

**ADR 0006: bin proximity network (new capability, outside the catalogue).** When a bin becomes `full` (> 90 %, back to `available` only under 70 %), people nearby are told which available bin is closest, and bins learn their neighbours' state:
- `locations` finds the nearest available bins with one GiST-backed KNN query on `location::geography` (500 m, top 3, offline bins excluded) and writes a `bin.status_changed` event to the outbox;
- the bridge publishes retained `dwms/cells/{tenant_id}/{geohash6}/bins/{bin_id}` messages; each bin subscribes to its cell and the 8 around it, so neighbours talk **through the broker** (the telemetry topic from #261 is unchanged);
- the app gets a `bin_alerts` topic on the realtime hub, plus `GET /bins/nearest-available`.

**Questions**
1. @TABs2-0: is the registry + "update the report only when the bucket changes" rule OK for the IoT endpoint? Do bins have a display for a "use bin 17, 240 m" hint? And as coordinator: is ADR 0006 in scope, or should I ask the lecturer?
2. @fanyicharllson, F21 (@JustSympa @tracy-hub-star): `photo_ids uuid[]` or a `report_photos` table? Are you OK owning the `bins` migration?
3. @kynn237: can the bridge also publish the downlink topics and generate Mosquitto ACLs from the registry?
4. @Tanyuransom: photo first or report first?
5. @chillanicole-cell: a separate 30-minute "offline" rule for bins, next to your 5-day report TTL?

Realtime side: I'll ask on #288 about an optional `area` filter on `subscribe`. ADR 0006 works without it (the app filters by distance).

I'll open the PR around **Dec 16**; comments are welcome here or in the review. If ADR 0006 is judged out of scope, I'll keep only ADR 0005.