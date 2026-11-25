#!/bin/bash
# Once an hour, puts the scores so far on the branch home-progress. Scores and results only: no Train or Test text, no files from data/.
# It never touches main or evals. Stops by itself when the queue is done.
cd /home/msodoki/Desktop/Data/zindi || exit 1
W=outputs/home_progress
[ -d $W ] || git worktree add -q -B home-progress $W || exit 1
while true; do
  {
    echo "# Progress of the home laptop"; echo
    echo "Written $(date '+%d %b %Y, %H:%M'). Updated every hour while the queue is running."; echo
    echo "**Last things started**"; echo; echo '```'; grep -E '^\[' outputs/night_log.txt | tail -8; echo '```'; echo
    echo "**All scores so far** (all jobs exactly right; main job right in brackets)"; echo
    echo '```'; .venv/bin/python evals/confusion.py all; echo '```'; echo
    echo "**Sorter**"; echo; echo '```'; grep -E '^===' outputs/sorter_log.txt 2>/dev/null || echo "not started"; echo '```'; echo
    echo "**SetFit**"; echo; echo '```'; tail -12 outputs/setfit_log.txt 2>/dev/null || echo "not started"; echo '```'
  } > $W/PROGRESS.md
  .venv/bin/python evals/copy_results.py $W/results
  git -C $W add PROGRESS.md results
  git -C $W commit -q -m "progress: home laptop $(date '+%d %b %H:%M')" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  GIT_TERMINAL_PROMPT=0 git -C $W push -q origin home-progress
  grep -q "queue 2 done" outputs/night_log.txt && exit 0
  sleep 3600
done
