[![Made for Home Assistant](https://img.shields.io/badge/Made%20for-Home%20Assistant-blue?style=for-the-badge&logo=homeassistant)](https://www.home-assistant.io/)
[![marketplace_badge](https://img.shields.io/badge/Marketplace-Custom-orange.svg?style=for-the-badge)](https://contributors.home-assistant.io/marketplace/)

# Top 2000: Home Assistant integration

> [!NOTE]
> This integration is vibe coded. Not affiliated with NPO or top2k.nl.

Shows the previous, current and next NPO Radio 2 Top 2000 songs on a Home
Assistant dashboard, with a small tile-styled card around the song that's
playing right now.

Only has data during the actual Top 2000 broadcast (25-31 December). The
rest of the year the sensor is simply `unavailable`.

## Features

- **One sensor, no setup**: adds a single `sensor.top2000_position` with no
  configuration needed, state is the current chart position so Home
  Assistant draws a history graph of the countdown automatically.
- **Companion dashboard card**: previous/current/next songs in a short,
  tile-styled list, the current song as a red block with its cover art,
  stijger/daler trend on every row.
- **Configurable in the editor**: how many previous/next songs to show,
  whether to show year and trend, reversed row order, one card or split
  cards per row, and a compact or featured (large cover) look for the
  current song.

## Installation

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=klaptafel&repository=ha-top2000&category=integration)

1. Go to **Marketplace** → three-dot menu → **Custom repositories**.
2. Enter `https://github.com/klaptafel/ha-top2000`, category **Integration**, click **Add**.
3. Find **Top 2000** and click **Download**.
<!-- ha-marketplace:exclude-end -->

Then, in Home Assistant:
1. **Settings → Devices & services → Add integration → Top 2000.** There's
   nothing to configure, it just adds the one sensor. The dashboard card is
   registered automatically at this point, no separate resource step needed.
2. Add a card to any dashboard, type "Top 2000 Card" (or `type:
   custom:top2000-card` in YAML).

## The sensor

`sensor.top2000_position`: its state is the current chart position (a
number, so Home Assistant draws a history graph of the countdown over the
week automatically). Attributes:

| Attribute | Description |
|---|---|
| `title`, `artist`, `year` | The currently playing song. |
| `entity_picture` | Cover art, shown automatically by Home Assistant's own UI too. |
| `last_position` | Last year's chart position, absent if the song wasn't charted last year. |
| `trend` | `stijger`, `daler`, `gelijk`, `nieuw` (never charted before) or `terug` (charted before, just not last year). |
| `trend_delta` | How many places up/down versus last year. |
| `from`, `until` | Start/end time of the currently playing song. |
| `previous_songs` | Up to 20 already-played songs, most recent first, each with its own `trend`. |
| `next_songs` | Up to 20 upcoming songs, closest first, each with its own `trend`. |
| `songs_remaining` | Equal to the current position, since the countdown runs to 1. |
| `total_songs` | Length of the full chart list (normally 2000). |

## The card

Configurable in the dashboard editor:
- How many previous songs to show (0-20).
- How many upcoming songs to show (0-20).
- Whether to show the release year and the stijger/daler indicator.

## Where the data comes from

Two sources, combined:

- **NPO Radio 2's own live feed** (undocumented but public): the currently
  playing song (and the 2 played just before it), its chart position, cover
  art and timing. This is the authoritative, realtime source for "what's
  playing right now", but it never looks ahead, so it can't say what's
  coming up next, and it carries no song history.
- **[top2k.nl](https://www.top2k.nl/)** (a fan site, not an official NPO
  source): its full yearly list, refetched once a day and cached, gives
  each song's `song_id`; its own `/api/song/{id}` endpoint (a real JSON API,
  not scraped HTML) then gives that song's release year and its full
  year-by-year ranking history, which is what makes `trend` possible for
  every displayed song, not only the current one. Per-song results are
  cached for the life of the Home Assistant process, so this stays to
  roughly one new request per song that enters the displayed window, not
  one per 30-second poll. Upcoming songs (not yet played) get their
  title/artist/year/trend entirely from this source, since NPO's own feed
  never looks ahead; this assumes the countdown plays strictly in
  descending order, which is how it's actually broadcast.

If top2k.nl is ever redesigned and this integration's parsing of its list
page breaks, only the release year and the upcoming-songs list are
affected, the live position, cover art, and current/previous song (without
trend) keep working independently via NPO's own feed.
