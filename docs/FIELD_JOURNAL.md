# Unified Field Journal

Phase 2A (v0.3.3) provides a private text journal under **Field Journal** in the sidebar, directly after Field Toolkit. Open it, enter a title and note, choose a category, optionally add comma-separated tags, and select **Save entry**. Select a saved entry to edit or delete it. Unsaved drafts remain in the open page only; switching entries or clearing a dirty editor requires confirmation. A browser reload or crash can lose unsaved drafts. There is no automatic draft upload or collection.

- Search is a case-insensitive literal substring across title, note and tags (not a regular expression or SQL wildcard). Combine it with a category filter. The editor and saved entries are stacked full width at every screen size (v0.3.4). Choose newest first (default, creation/insertion order), oldest first, recently edited, or case-insensitive title A–Z/Z–A. Search, category and optional case-insensitive exact-tag filters combine before sorting and pagination (20 entries per page). Sort and category changes apply immediately; use Search / refresh or Enter for text filters. Clear filters restores newest first. Selecting a saved entry focuses the editor above. Concurrent changes can shift pagination; recently edited uses the device clock.
- Categories: General, Radio, Travel, Weather, Emergency, Equipment and Other. Limits: title 120 characters, note 8,000, 12 tags of 32 characters each, 10,000 entries. Tags are deduplicated case-insensitively; commas separate tags.
- Creation and update times are device-clock UTC values, displayed in the browser's timezone. They are not GNSS-verified timestamps. Revision checks reject stale edits or deletes (HTTP 409); refresh the list, retain or copy your unsaved text as needed, then reopen the current entry.
- Journal records are in the existing private OpenRF SQLite database, created through an additive schema migration. No separate encryption, cloud service, analytics, automatic location access, guest sharing or new dependency. Existing full-main-database encrypted backup includes journal data; it does not separately count notes in the emergency preview. That existing backup has a 16 MiB main database size limit and may not support a large journal; no dedicated journal export is implemented yet. Protect that database and its backups. Deleting an entry removes the live row but is not guaranteed secure erasure from SQLite pages, backups or filesystem snapshots.

## Optional location (Phase 2B, v0.3.5)

- In the editor, select **Read local GPS** for a single authenticated localhost gpsd request. No GPS read on workspace opening, list/search, save or map centering. The receiver must report a fix no older than 15 seconds (up to three seconds future clock tolerance) and known horizontal accuracy. The displayed location is an unsaved historical snapshot; save explicitly to persist it. A failed or canceled read leaves the previous location alone.
- Alternatively enter both decimal coordinates and select **Attach manual coordinates**. Latitude must be within −90 to 90, longitude within −180 to 180; zero is valid. No accuracy, device identity or GNSS time is inferred for manual entries. Select **Remove location**, then save, to remove the current attachment. Old entries have no location by default. A text-only edit preserves an existing location.
- GPS records contain the local gpsd receiver label, UTC fix and capture times, estimated horizontal error in meters and age at capture. A server-generated, in-memory-key-authenticated capture token travels with the unsaved draft; it is not written into SQLite. It attests only to the report received by this server, not independently verified position, and can be used as a historical snapshot within the same server launch. Restart invalidates unsaved tokens. Saved snapshots remain usable after restart. GPS freshness is checked at capture, not when writing a note later.
- Select a saved entry with a location, then **Open saved location on map** to center the existing map on the historical coordinates. No navigation route, geocoding request, live GPS query or new RF observation is created. The configured map may fetch online basemap tiles if not in offline mode; map requests can reveal the viewed area. Use an offline basemap for private offline viewing. A persistent journal map layer is planned for 2E.
- Locations are sensitive local records and part of the existing database backup. Removing a location does not securely erase old backups. The private administrative API is unchanged in route count.

## Private HTTP API

All four endpoints use the existing loopback administrative authentication and origin checks. Responses are no-store. JSON fields are plain text, not HTML.

| Method | Path | Request |
|---|---|---|
| GET | `/api/journal/entries` | Optional `q`, `category`, `tag`, `sort` (`newest`, `oldest`, `updated`, `title_asc`, `title_desc`), `page` (1–500) |
| POST | `/api/journal/entries` | `title`, `note`, `category`, `tags` (array of strings) |
| POST | `/api/journal/entries/update` | Same fields plus integer `id` and `revision` |
| POST | `/api/journal/entries/delete` | `id`, `revision` |

Creation returns 201 with `entry`; update returns 200 with `entry`; deletion returns 200 with `deleted: true`. Listing returns `entries`, `page`, `page_size`, `has_more`. Missing rows return 404, stale revisions 409, invalid input 400. Create and update JSON requests are bounded to 128 KiB. Create and update optionally accept `location`: `null` removes it; `{"source":"manual","latitude":38.0,"longitude":-120.0}` attaches manual coordinates; `{"source":"gpsd","token":"<server-issued token>"}` attaches a server-captured GPS snapshot. To obtain the token and preview, use the existing authenticated `GET /api/navigation/gnss` with `X-OpenRF-GNSS-Consent: field-journal`; no token is issued for other consent modes or invalid fixes. Omission on update preserves the existing location; on create it means no location. Responses include a `location` object or null, never a capture token on persisted entries. No file fields accepted.

## Planned Phase 2 sequence

These are implementation batches, not completed features or guaranteed release numbers:

- **2A:** Local text entries, categories, tags, retrieval, editing and deletion (delivered).
- **2B:** Explicit GPS and manually entered coordinates with provenance, freshness and accuracy, plus local map links. No background location capture (delivered).
- **2C:** Explicit local photo and audio attachments; bounded formats and sizes, permissions, storage lifecycle and backup considerations.
- **2D:** Opt-in weather snapshots, observation/investigation and trip references, with provenance and missing-reference handling.
- **2E:** Journal map layer, search/filter refinements and private user-initiated export (with location/attachment disclosure choices), then complete Phase 2 validation.

The original [expansion roadmap](EXPANSION_ROADMAP.md) remains unchanged. Compass and physical GNSS validation remain separate hardware follow-ups from Phase 1B.
