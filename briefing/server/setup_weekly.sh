#!/usr/bin/env bash
# One-time setup of the weekly review and 7-day retention. Run from the repo root:
#   bash briefing/server/setup_weekly.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO"
source briefing/server/config.env

grep -q '^RETENTION_DAYS=' briefing/server/config.env || cat >> briefing/server/config.env <<'EOF'

# Weekly review and retention (maintenance.sh)
RETENTION_DAYS=7          # keep the newest 7 daily editions
WEEKLY_DAY=1              # 1 = Monday ... 7 = Sunday
WEEKLY_RETENTION_DAYS=90  # delete weekly reviews after about 3 months
# Optional server TTS for the weekly review; placeholders {SCRIPT} {JSON} {OUT}
WEEKLY_TTS_CMD=""
EOF

mkdir -p "$SITE_DIR/weekly/data" "$SITE_DIR/weekly/scripts" "$SITE_DIR/weekly/audio"
cp briefing/weekly/index.html "$SITE_DIR/weekly/index.html"

cat > ~/.config/systemd/user/morning-briefing-maintenance.service <<EOF
[Unit]
Description=Morning Briefing weekly review and retention
Wants=network-online.target
After=network-online.target morning-briefing.service

[Service]
Type=oneshot
WorkingDirectory=$REPO
Environment=PATH=$HOME/.local/bin:$HOME/.npm-global/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/env bash $REPO/briefing/server/maintenance.sh
TimeoutStartSec=3h
EOF
cat > ~/.config/systemd/user/morning-briefing-maintenance.timer <<'EOF'
[Unit]
Description=Morning Briefing maintenance at 05:00 Europe/Berlin

[Timer]
OnCalendar=*-*-* 05:00:00 Europe/Berlin
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now morning-briefing-maintenance.timer

echo "Weekly page: ${SITE_URL%/}/weekly/"
echo "Preview what would be deleted:  python3 briefing/weekly.py prune --keep 7 --site \"$SITE_DIR\" --dry-run"
echo "Run now (catch-up reviews, then prune):  briefing/server/maintenance.sh"
