# Unified Field Journal

Phase 2A (v0.3.3) provides a private text journal under **Field Journal** in the sidebar, directly after Field Toolkit. Open it, enter a title and note, choose a category, optionally add comma-separated tags, and select **Save entry**. Select a saved entry to edit or delete it. Unsaved drafts remain in the open page only; switching entries or clearing a dirty editor requires confirmation. A browser reload or crash can lose unsaved drafts. There is no automatic draft upload or collection.

- Search is a case-insensitive literal substring across title, note and tags (not a regular expression or SQL wildcard). Combine it with a category filter. Entries are ordered newest-created first, with 20 entries per page; concurrent changes can shift pagination.
- Categories: General, Radio, Travel, Weather, Emergency, Equipment and Other. Limits: title 120 characters, note 8,000, 12 tags of 32 characters each, 10,000 entries. Tags are deduplicated case-insensitively; commas separate tags.
- Creation and update times are device-clock UTC values, displayed in the browser's timezone. They are not GNSS-verified timestamps. Revision checks reject stale edits or deletes (HTTP 409); refresh the list, retain or copy your unsaved text as needed, then reopen the current entry.
- Journal records are in the existing private OpenRF SQLite database, created through an additive schema migration. No separate encryption, cloud service, analytics, location access, guest sharing or new dependency. Existing full-main-database encrypted backup includes journal data; it does not separately count notes in the emergency preview. That existing backup has a 16 MiB main database size limit and may not support a large journal; no dedicated journal export is implemented yet. Protect that database and its backups. Deleting an entry removes the live row but is not guaranteed secure erasure from SQLite pages, backups or filesystem snapshots.

## Private HTTP API

All four endpoints use the existing loopback administrative authentication and origin checks. Responses are no-store. JSON fields are plain text, not HTML.

| Method | Path | Request |
|---|---|---|
| GET | `/api/journal/entries` | Optional `q`, `category`, `page` (1–500) |
| POST | `/api/journal/entries` | `title`, `note`, `category`, `tags` (array of strings) |
| POST | `/api/journal/entries/update` | Same fields plus integer `id` and `revision` |
| POST | `/api/journal/entries/delete` | `id`, `revision` |

Creation returns 201 with `entry`; update returns 200 with `entry`; deletion returns 200 with `deleted: true`. Listing returns `entries`, `page`, `page_size`, `has_more`. Missing rows return 404, stale revisions 409, invalid input 400. Create and update JSON requests are bounded to 128 KiB. No file or sensor fields are accepted in this phase.

## Planned Phase 2 sequence

These are implementation batches, not completed features or guaranteed release numbers:

- **2A:** Local text entries, categories, tags, retrieval, editing and deletion (delivered).
- **2B:** Explicit GPS and manually entered coordinates with provenance, freshness and accuracy, plus local map links. No background location capture.
- **2C:** Explicit local photo and audio attachments; bounded formats and sizes, permissions, storage lifecycle and backup considerations.
- **2D:** Opt-in weather snapshots, observation/investigation and trip references, with provenance and missing-reference handling.
- **2E:** Journal map layer, search/filter refinements and private user-initiated export (with location/attachment disclosure choices), then complete Phase 2 validation.

The original [expansion roadmap](EXPANSION_ROADMAP.md) remains unchanged. Compass and physical GNSS validation remain separate hardware follow-ups from Phase 1B.
