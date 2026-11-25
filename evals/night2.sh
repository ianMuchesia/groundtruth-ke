#!/bin/bash
# The second queue: waits for night.sh, then one thing at a time.
# After a shutdown run only this:  bash evals/night2.sh      (it starts night.sh first if needed; saved replies are reused)
cd /home/msodoki/Desktop/Data/zindi || exit 1
say() { echo "[$(date +%H:%M)] $*" >> outputs/night_log.txt; }
first=$(pgrep -fx "bash evals/night.sh")
if [ -n "$first" ]; then
  tail --pid="$first" -f /dev/null
elif ! tail -1 outputs/night_log.txt | grep -q "all done"; then
  bash evals/night.sh
fi
ollama stop qwen3.5:2b
say sorter
nice -n 10 outputs/setfit_env/bin/python evals/sorter_try.py > outputs/sorter_log.txt 2>&1
say smol one menu at a time
for w in A4 A5 A7 V1 S1 S2 S3 W3 X5; do
  say "smol$w"
  nice -n 10 .venv/bin/python evals/lab_smol.py "smol$w" train practice blind >> outputs/night_log.txt 2>&1
done
ollama stop hf.co/ggml-org/SmolLM3-3B-GGUF:Q8_0
.venv/bin/python evals/confusion.py all > outputs/night_scores.txt 2>&1
say "queue 2 done"
