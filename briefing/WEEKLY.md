# Weekly Review: run book

Every Monday the daily editions of the past week (Monday to Sunday) are condensed into
one review of **at most 30 minutes** (3,000 to 4,300 spoken words). Daily editions older than
seven days are deleted afterwards, but only once a weekly review covers them. Weekly reviews
are deleted after about three months.

## What goes in

Not a replay of the dailies. Pick what still matters at the end of the week:

| id | title | content | items |
|---|---|---|---|
| `themes` | The Week in Brief | Two to four threads that ran through the week, such as a wave of attacks on one product class, an AI model race or a regulatory push. Connect stories from different days. | 2 to 4 |
| `vulns` | Patch Check | The vulnerabilities you should have patched by now: exploited, KEV, CVSS 9+. One item per product, with the current status. | 3 to 6 |
| `attacks` | Attacks & Breaches | The incidents with lasting impact, plus later developments. | 2 to 4 |
| `ai` | AI | The releases and moves that change the landscape. | 2 to 4 |
| `tech` | Tech & Industry | | 1 to 3 |
| `business` | Business & Markets | | 1 to 3 |
| `policy` | Regulation & Policy | | 1 to 3 |

Leave a section's `items` empty if nothing that week deserves the recap.

- Merge stories that ran on several days into one item and tell the arc: what happened
  first, what came later, where it stands now.
- The intro (about 150 to 250 words) gives the week in three sentences, then previews.
- The outro (about 100 to 200 words) lists the open to-dos ("if you have not patched X
  yet, do it Monday") and the two or three things to watch next week.
- Spoken item length: themes 250 to 400 words, other leads 200 to 300, small items 80 to 150.

## Item fields

As in the daily schema (`headline`, `severity`, `tags`, `summary`, `why`, optional `action`,
`spoken`, `sources`), plus `dates`: the list of daily editions (YYYY-MM-DD) the story
appeared in. `why` is optional here. Carry the sources over from the dailies; add a new one
only for a verified status update.

## JSON schema

```json
{
  "week": "2026-W49",
  "start": "2026-11-30",
  "end": "2026-12-06",
  "title": "Short title naming the two or three defining stories of the week",
  "description": "Three to five sentences of flowing prose for the podcast description.",
  "headlines": ["Top story one-liner", "...", "..."],
  "intro": "Spoken intro.",
  "sections": [
    {
      "id": "themes",
      "title": "The Week in Brief",
      "spoken_intro": "First, the big picture.",
      "items": [
        {
          "id": "themes-1",
          "headline": "Edge devices under fire all week",
          "severity": "critical",
          "dates": ["2026-12-01", "2026-12-03"],
          "tags": ["Fortinet", "Ivanti", "KEV"],
          "summary": "Written summary.",
          "why": "Optional.",
          "action": "Optional.",
          "spoken": "Spoken narration.",
          "sources": [{"name": "BleepingComputer", "url": "https://..."}]
        }
      ]
    }
  ],
  "outro": "Spoken outro."
}
```

Item ids are `<section>-<n>`. `weekly.py build` adds `stats` and `generated_at`.
