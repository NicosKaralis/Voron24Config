#!/bin/bash
# Back up ~/printer_data/config to GitHub and pull in what has been merged to main.
#
# Run by cron every 6 h, by the BACKUP_CFG macro (config_backup.cfg) and at every shutdown or
# reboot (scripts/autocommit-on-shutdown.service). An optional first argument labels the run
# in the log and the commit message, e.g. "shutdown". Steps:
#   1. Snapshot Moonraker's database into the config folder (moonraker-sql.db).
#   2. Commit local changes (SAVE_CONFIG, KlipperScreen, Happy Hare state...), if any.
#   3. Merge origin/main. On a conflict the merge is aborted and nothing is pushed, so
#      printer.cfg never gets conflict markers. Resolve it by hand (see the log).
#   4. Push.
# Pulled changes take effect at the next Klipper restart.
#
# Output goes to the log below (Mainsail: Machine > logs) as well as to stdout.
# Auth: fine-grained token in ~/.git-credentials (findings F02). It expires.
# To restore the database: stop Moonraker, copy moonraker-sql.db to
# ~/printer_data/database/, start Moonraker.

set -u

config_folder=~/printer_data/config
branch=main
db_file=~/printer_data/database/moonraker-sql.db
log_file=~/printer_data/logs/autocommit.log
log_lines=5000

klipper_folder=~/klipper
moonraker_folder=~/moonraker
mainsail_folder=~/mainsail

# Keep the log from growing without limit. Trimmed before tee opens it, not at exit:
# tee would keep writing to the old file.
if [ -f "$log_file" ]; then
  tail -n "$log_lines" "$log_file" > "$log_file.tmp" && mv "$log_file.tmp" "$log_file"
fi
exec > >(tee -a "$log_file") 2>&1

log() { echo "$(date '+%F %T') $*"; }

fail() {
  log "FAILED: $*"
  exit 1
}

version_of() {
  git -C "$1" describe --always --tags --long 2>/dev/null || echo unknown
}

trigger=${1:-}
log "--- autocommit start${trigger:+ ($trigger)}"
cd "$config_folder" || fail "no config folder at $config_folder"

# Cron, BACKUP_CFG and the shutdown run can overlap: one at a time.
exec 9> .git/autocommit.lock
flock -w 25 9 || fail "another autocommit is still running"

current=$(git symbolic-ref --short -q HEAD)
[ "$current" = "$branch" ] || fail "on branch '${current:-detached}', not '$branch'. Not touching it."
[ -e .git/MERGE_HEAD ] && fail "a merge is in progress. Resolve or 'git merge --abort' first."

# 1. Consistent snapshot of the live database (a plain cp can catch it mid-write).
#    It's written to a new file and only replaces the copy if it differs, so an idle printer
#    doesn't make a commit every run.
if [ -f "$db_file" ]; then
  db_copy=$config_folder/moonraker-sql.db
  rm -f "$db_copy.new"
  # A failed snapshot doesn't stop the config backup: the last good copy stays committed.
  if /usr/bin/python3 - "$db_file" "$db_copy.new" <<'EOF'
import sqlite3, sys
src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
dst.close()
src.close()
EOF
  then
    if cmp -s "$db_copy.new" "$db_copy"; then rm -f "$db_copy.new"; else mv "$db_copy.new" "$db_copy"; fi
  else
    rm -f "$db_copy.new"
    log "WARNING: database snapshot failed, committing the config without it"
  fi
else
  log "no database at $db_file, skipping it"
fi

# 2. Commit local changes.
git add -A || fail "git add"
if git diff --cached --quiet; then
  log "no local changes"
else
  git diff --cached --stat
  mainsail_ver=$(head -n 1 "$mainsail_folder/.version" 2>/dev/null || echo unknown)
  git commit -q -m "Autocommit from $(date '+%F %T')${trigger:+ ($trigger)}" \
    -m "Klipper version: $(version_of "$klipper_folder")" \
    -m "Moonraker version: $(version_of "$moonraker_folder")" \
    -m "Mainsail version: $mainsail_ver" || fail "git commit"
fi

# 3. Merge what's on GitHub.
before=$(git rev-parse HEAD)
git fetch -q origin "$branch" || fail "git fetch (network or token?)"
if ! git merge -q --no-edit "origin/$branch"; then
  git merge --abort
  fail "merge conflict with origin/$branch. Local commits kept, nothing pushed. Merge by hand."
fi
if [ "$(git rev-parse HEAD)" != "$before" ]; then
  log "pulled from origin/$branch (restart Klipper to apply):"
  git diff --name-only "$before" HEAD | sed 's/^/    /'
fi

# 4. Push.
if [ -n "$(git rev-list "origin/$branch..HEAD")" ]; then
  git push -q origin "$branch" || fail "git push (token expired?)"
  log "pushed $(git rev-parse --short HEAD)"
else
  log "nothing to push"
fi

log "--- autocommit done"
exit 0
