#!/bin/bash
# One thing at a time. Replies are cached, so it can be stopped and started again.
cd /home/msodoki/Desktop/Data/zindi || exit 1
run() { echo "[$(date +%H:%M)] $*" >> outputs/night_log.txt; nice -n 10 .venv/bin/python evals/lab.py "$@" >> outputs/night_log.txt 2>&1; }
run A5 A7 V1 blind
run A6 blind
run J1 J2 J3 J4
run J1 J2 J3 J4 blind
run S1 S2 S3 S4 S5 W3 W5 W5b Y7
run S1 S2 S3 S4 S5 W3 W5 W5b Y7 V2 V3 blind
run G1 G2 G3 GV
run X1 X5 X7 XV
run H1 H2 H3 HV
run G1 GV X5 XV H1 HV blind
run A5 A7 V1 W5 train_note
run L1 L2 L3 L4 L5 L6 K1
run L4 K1 blind
echo "[$(date +%H:%M)] setfit" >> outputs/night_log.txt
nice -n 10 outputs/setfit_env/bin/python evals/setfit_try.py > outputs/setfit_log.txt 2>&1
run T1 train practice
.venv/bin/python evals/confusion.py all > outputs/night_scores.txt 2>&1
echo "[$(date +%H:%M)] all done" >> outputs/night_log.txt
