Write the Weekly Review of the Morning Briefing for {{WEEK}}, covering {{START}} to {{END}}.

The listener heard (or skipped) the daily briefings of this week on the drive to work. The
weekly review is the 30 minute catch-up: what really mattered this week, how stories
developed across days, what should be done by now, and what to watch next week.

1. Read `briefing/WEEKLY.md` and follow it. For the spoken-text rules and the severity
   scale, also read the matching sections of `briefing/INSTRUCTIONS.md`.
2. Start from the digest at `{{DIGEST}}`. It contains every story of the daily editions
   of this week with summaries and source links. Do not invent anything beyond it. You may
   use WebSearch and WebFetch only to check the latest status of the three to five biggest
   stories (for example, has a patch shipped, has a breach grown, was a deal closed), and
   only add facts you verified, with the source URL.
3. Write `briefing/weekly/data/{{WEEK}}.json`, then run
   `python3 briefing/weekly.py build briefing/weekly/data/{{WEEK}}.json`.
   Fix every error and warning, including LENGTH, and rerun until it is clean.
   The length is a hard limit: at most 4,300 spoken words (30 minutes).
4. Do not run git, curl or any publishing step. Finish with one line: items and minutes.
