# Shares resolution fix

Status: **Ready** (Dom: "plan and fix", 2026-12-01)

## Problem

Two independent breakages left new shares `unmatched`, and xomify hides unmatched
shares, so Shares looked frozen.

1. **Stale Spotify secret.** xomtracks reads its own copy at `/xomtracks/spotify/*`.
   Dom rotated xomify's secret on 2026-10-02; the copy only refreshes on a
   xomtracks-infrastructure apply, so every Spotify call failed `invalid_client`
   until an unrelated apply on 2026-12-01 07:36 copied it over. Fixed for now,
   will recur on the next rotation.
2. **SoundCloud blocks AWS.** `api-v2.soundcloud.com/resolve` returns 403 from
   Lambda even with a freshly scraped client_id, and 200 from the Mac mini with
   the same id. Every SoundCloud share now ends `unmatched`. Three Tori shares
   since October are stuck.

## Fix

**Spotify:** Lambdas read `/xomify/spotify/CLIENT_ID` and `CLIENT_SECRET`
directly. One secret, one rotation. The `/xomtracks/spotify/*` copies are deleted.

**SoundCloud:** the extractor on the Mac mini (home IP, not blocked) resolves
SoundCloud links via the public oEmbed endpoint
(`soundcloud.com/oembed?format=json&url=…`, no key; verified working for
`on.soundcloud.com` short links) and sends `hintTitle` / `hintArtist` with the
share. The matcher tries the existing API resolve first and falls back to the
hints for its Spotify search. oEmbed titles look like
"Chris Lorenzo - In This Bih (YDG Remix) by YDG": parse "Artist - Title" when
present, else title + `author_name`.

## Pieces

| # | Repo | What | Size | Needs |
|---|---|---|---|---|
| 1 | xomtracks-infrastructure | Lambda role: `ssm:GetParameter` on `/xomify/spotify/*` | ~5 | — |
| 2 | xomtracks-backend | `ssm_helpers` reads `/xomify/spotify/*` | ~5 + test | 1 applied |
| 3 | xomtracks-infrastructure | delete `/xomtracks/spotify/*` params and their Terraform | ~20 | 2 deployed |
| 4 | xomtracks-backend | ingest accepts + stores `hintTitle`/`hintArtist`; matcher falls back to them for SoundCloud | ~60 + tests | — |
| 5 | xomtracks-backend | extractor resolves SoundCloud via oEmbed, sends hints; then `git pull` in `~/.xomtracks/app` | ~50 + tests | 4 deployed |
| 6 | ops | backfill the 3 stuck Tori shares: resolve via oEmbed from the Mac, write hints, set `pending`, run `xomtracks-cron-matching-sweep` | script | 4 deployed |

1→2→3 and 4→5→6 are independent chains.

## Out of scope

- Rich's 2026-11-20 Spotify share is `unmatched` for a different reason (direct
  Spotify ID lookup); check after the chains land.
