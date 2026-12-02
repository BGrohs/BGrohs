#!/usr/bin/env bash
# Daily maintenance after the morning briefing:
#   1. catch-up reviews for old editions that no weekly review covers yet
#   2. the regular weekly review on WEEKLY_DAY (default Monday), covering the 7 days up to yesterday
#   3. delete daily editions older than RETENTION_DAYS that a review covers,
#      and weekly reviews older than WEEKLY_RETENTION_DAYS
# Started by morning-briefing-maintenance.timer (see setup_weekly.sh). Safe to run by hand.
set -uo pipefail
export GIT_TERMINAL_PROMPT=0

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO"
source briefing/server/config.env
RETENTION_DAYS="${RETENTION_DAYS:-7}"
WEEKLY_DAY="${WEEKLY_DAY:-1}"          # 1 = Monday ... 7 = Sunday
WEEKLY_RETENTION_DAYS="${WEEKLY_RETENTION_DAYS:-90}"
WEEKLY_URL="${SITE_URL%/}/weekly/"

TODAY="$(TZ=Europe/Berlin date +%F)"
WORK="briefing/work"
LOG="$WORK/$TODAY-maintenance.log"
mkdir -p "$WORK" "$SITE_DIR/weekly/data" "$SITE_DIR/weekly/scripts" "$SITE_DIR/weekly/audio"
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date -Is) maintenance $TODAY"

notify() {  # notify <title> <message> <click> [priority] [tags]
  local auth=()
  [ -n "${NTFY_TOKEN:-}" ] && auth=(-H "Authorization: Bearer $NTFY_TOKEN")
  curl -fsS "${auth[@]}" -H "Title: $1" -H "Click: $3" -H "Priority: ${4:-default}" \
       -H "Tags: ${5:-calendar}" -d "$2" "$NTFY_URL/$NTFY_TOPIC" >/dev/null || echo "ntfy push failed"
}

publish_site() {
  cp briefing/weekly/index.html "$SITE_DIR/weekly/index.html"
  cp briefing/weekly/data/*.json "$SITE_DIR/weekly/data/" 2>/dev/null || true
  cp briefing/scripts/weekly/????-W??.txt "$SITE_DIR/weekly/scripts/" 2>/dev/null || true
}

# make_review <end-date> <days>
make_review() {
  local END="$1" DAYS="$2"
  local START WEEK DIGEST PROMPT FILE
  START="$(date -d "$END -$((DAYS - 1)) days" +%F)"
  WEEK="$(date -d "$END" +%G-W%V)"
  FILE="briefing/weekly/data/$WEEK.json"
  DIGEST="$WORK/$WEEK-digest.md"
  echo "--- weekly review $WEEK ($START to $END)"
  python3 briefing/weekly.py digest --end "$END" --days "$DAYS" --out "$DIGEST" || return 1
  PROMPT="$(sed -e "s|{{WEEK}}|$WEEK|g" -e "s|{{START}}|$START|g" -e "s|{{END}}|$END|g" \
                -e "s|{{DIGEST}}|$DIGEST|g" briefing/server/PROMPT_WEEKLY.md)"
  timeout "${CLAUDE_TIMEOUT:-5400}" "${CLAUDE_BIN:-claude}" -p "$PROMPT" \
    --model "${CLAUDE_MODEL:-sonnet}" --permission-mode acceptEdits \
    --allowedTools "Read" "Write" "Edit" "Glob" "Grep" "WebSearch" "WebFetch" \
                   "Bash(python3 briefing/weekly.py build:*)" || return 1
  [ -f "$FILE" ] || return 1
  python3 briefing/weekly.py build "$FILE" || return 1
  publish_site

  # Optional server TTS. Example in config.env:
  #   WEEKLY_TTS_CMD='.venv-tts/bin/python briefing/tts.py --script {SCRIPT} --out {OUT}'
  if [ -n "${WEEKLY_TTS_CMD:-}" ]; then
    local CMD="${WEEKLY_TTS_CMD//\{SCRIPT\}/briefing/scripts/weekly/$WEEK.txt}"
    CMD="${CMD//\{JSON\}/$FILE}"
    CMD="${CMD//\{OUT\}/$SITE_DIR/weekly/audio/$WEEK.mp3}"
    bash -c "$CMD" || echo "weekly TTS failed (review is still published)"
  fi

  local MSG
  MSG="$(python3 -c "import json,sys; w=json.load(open(sys.argv[1])); print(f\"{w['stats']['items']} stories, ~{w['stats']['minutes']} min. \" + '; '.join(w['headlines'][:3]))" "$FILE")"
  notify "Weekly Review $WEEK" "$MSG" "${WEEKLY_URL}#w-$WEEK"
}

git pull -q --ff-only || echo "git pull failed, continuing with local copy"

# 1. Catch-up: group uncovered old editions by ISO week, one review per week.
mapfile -t UNCOVERED < <(python3 briefing/weekly.py uncovered --keep "$RETENTION_DAYS")
if [ "${#UNCOVERED[@]}" -gt 0 ]; then
  echo "uncovered old editions: ${UNCOVERED[*]}"
  declare -A FIRST LAST
  for d in "${UNCOVERED[@]}"; do
    w="$(date -d "$d" +%G-W%V)"
    [ -z "${FIRST[$w]:-}" ] && FIRST[$w]="$d"
    LAST[$w]="$d"
  done
  for w in "${!LAST[@]}"; do
    days=$(( ( $(date -d "${LAST[$w]}" +%s) - $(date -d "${FIRST[$w]}" +%s) ) / 86400 + 1 ))
    make_review "${LAST[$w]}" "$days" || notify "Weekly Review failed" "Catch-up for $w failed. Log: $REPO/$LOG" "$WEEKLY_URL" high warning
  done
fi

# 2. Regular weekly review.
if [ "$(TZ=Europe/Berlin date +%u)" = "$WEEKLY_DAY" ] || [ "${FORCE_WEEKLY:-0}" = "1" ]; then
  # The finished week: the 7 days up to and including yesterday (Monday run -> Mon..Sun).
  END="$(date -d "$TODAY -1 day" +%F)"
  make_review "$END" 7 || notify "Weekly Review failed" "Log: $REPO/$LOG" "$WEEKLY_URL" high warning
fi

# 3. Retention.
python3 briefing/weekly.py prune --keep "$RETENTION_DAYS" --site "$SITE_DIR"
python3 briefing/weekly.py prune-weekly --keep-days "$WEEKLY_RETENTION_DAYS" --site "$SITE_DIR"
publish_site

git add -A briefing/data briefing/scripts briefing/weekly
git commit -qm "Weekly review and retention $TODAY" || true
[ "${GIT_PUSH:-0}" = "1" ] && { git push -q || echo "git push failed"; }
echo "=== $(date -Is) done"
