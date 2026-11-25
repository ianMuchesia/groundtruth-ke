# Progress of the home laptop

Written 25 Nov 2026, 09:14. Updated every hour while the queue is running.

**Last things started**

```
[06:29] X1 X5 X7 XV
[06:45] H1 H2 H3 HV
[07:01] G1 GV X5 XV H1 HV blind
[08:14] A5 A7 V1 W5 train_note
[08:31] L1 L2 L3 L4 L5 L6 K1
[08:44] L4 K1 blind
[08:58] setfit
[08:58] T1 train practice
```

**All scores so far** (all jobs exactly right; main job right in brackets)

```
way   calls              train          practice             blind        train_note      (all jobs exactly right; main job right)
S1        1        8/9 ( 8)        12/16 (15)        29/40 (32)                   -
W3        3        8/9 ( 8)        13/16 (15)        29/40 (34)                   -
XV        3        9/9 ( 9)        14/16 (15)        29/40 (33)                   -
A4        1        7/9 ( 7)        11/16 (13)        27/40 (31)                   -
A6        1        7/9 ( 7)        10/16 (13)        27/40 (30)                   -
A7        1        8/9 ( 9)        12/16 (15)        27/40 (31)         8/9 ( 9)  
S2        1        7/9 ( 7)        12/16 (13)        27/40 (34)                   -
V1        3        8/9 ( 8)        14/16 (15)        27/40 (32)         8/9 ( 8)  
A5        1        7/9 ( 7)        13/16 (14)        26/40 (31)         7/9 ( 7)  
HV        3        8/9 ( 9)        10/16 (12)        26/40 (30)                   -
S5        1        6/9 ( 7)        13/16 (14)        26/40 (33)                   -
W5        5        8/9 ( 8)        12/16 (14)        26/40 (31)         9/9 ( 9)  
X5        1        9/9 ( 9)        13/16 (15)        26/40 (32)                   -
A1        1        7/9 ( 7)        11/16 (13)        25/40 (30)                   -
V3        2        7/9 ( 8)        11/16 (15)        25/40 (31)                   -
Y7        7        9/9 ( 9)        13/16 (16)        25/40 (31)                   -
H1        1        6/9 ( 9)         9/16 (11)        24/40 (28)                   -
W5b       5        7/9 ( 8)        12/16 (15)        24/40 (32)                   -
S3        1        7/9 ( 8)        14/16 (15)        23/40 (30)                   -
S4        1        8/9 ( 8)        11/16 (13)        23/40 (28)                   -
V2        2        6/9 ( 7)        11/16 (14)        23/40 (31)                   -
GV        3        3/9 ( 4)         8/16 (11)        22/40 (30)                   -
J2        3        4/9 ( 4)         6/16 ( 7)        20/40 (27)                   -
J4        5        5/9 ( 5)         6/16 ( 7)        20/40 (25)                   -
G1        1        1/9 ( 3)         8/16 ( 9)        16/40 (21)                   -
J1        2        2/9 ( 2)         2/16 ( 3)        13/40 (17)                   -
J3        4        2/9 ( 2)         2/16 ( 3)        12/40 (16)                   -
L4        1        3/9 ( 5)         6/16 (11)        12/40 (19)                   -
K1        1        1/9 ( 3)         5/16 (10)         8/40 (16)                   -
A2        1        6/9 ( 7)        11/16 (14)                   -                 -
A3        1        5/9 ( 6)        13/16 (13)                   -                 -
B1        1        5/9 ( 7)         6/16 (11)                   -                 -
B2        1        5/9 ( 7)         6/16 (11)                   -                 -
C1        1        3/9 ( 4)         7/16 ( 8)                   -                 -
C2        1        1/9 ( 2)         5/16 ( 5)                   -                 -
D1        5        5/9 ( 6)         4/16 (10)                   -                 -
G2        1        2/9 ( 4)        10/16 (12)                   -                 -
G3        1        2/9 ( 3)         7/16 ( 9)                   -                 -
H2        1        3/9 ( 8)        10/16 (12)                   -                 -
H3        1        7/9 ( 7)        11/16 (12)                   -                 -
L1        1        4/9 ( 6)         5/16 ( 8)                   -                 -
L2        1        4/9 ( 6)         7/16 (12)                   -                 -
L3        1        2/9 ( 4)         7/16 (11)                   -                 -
L5        1        5/9 ( 7)         5/16 (10)                   -                 -
L6        1        4/9 ( 6)         7/16 (12)                   -                 -
X1        1        6/9 ( 7)        13/16 (14)                   -                 -
X7        1        8/9 ( 9)        13/16 (15)                   -                 -
```

**Sorter**

```
not started
```

**SetFit**

```
frozen MiniLM + simple classifier, on the question   21/38   claims found 6/8   false alarms 0

Trained on 'how' (5-fold check on its own examples: 89%)
frozen MiniLM + simple classifier, on the how        27/38   claims found 5/8   false alarms 0
Could not reach the Hub (Cannot reach https://huggingface.co/api/models/sentence-transformers/all-MiniLM-L6-v2: offline mode is enabled. To disable it, please unset the `HF_HUB_OFFLINE` environment variable.). Using cached commit hash for 'sentence-transformers/all-MiniLM-L6-v2'.
Loading weights:   0%|          | 0/103 [00:00<?, ?it/s]Loading weights: 100%|██████████| 103/103 [00:00<00:00, 8355.03it/s]
model_head.pkl not found on HuggingFace Hub, initialising classification head with random weights. You should TRAIN this model on a downstream task to use it for predictions and inference.
SetFit on the question failed: ImportError: Using the `Trainer` with `PyTorch` requires `accelerate>=1.1.0`: Please run `pip install transformers[torch]` or `pip install 'accelerate>=1.1.0'`
Could not reach the Hub (Cannot reach https://huggingface.co/api/models/sentence-transformers/all-MiniLM-L6-v2: offline mode is enabled. To disable it, please unset the `HF_HUB_OFFLINE` environment variable.). Using cached commit hash for 'sentence-transformers/all-MiniLM-L6-v2'.
Loading weights:   0%|          | 0/103 [00:00<?, ?it/s]Loading weights: 100%|██████████| 103/103 [00:00<00:00, 9091.76it/s]
model_head.pkl not found on HuggingFace Hub, initialising classification head with random weights. You should TRAIN this model on a downstream task to use it for predictions and inference.
SetFit on the how failed: ImportError: Using the `Trainer` with `PyTorch` requires `accelerate>=1.1.0`: Please run `pip install transformers[torch]` or `pip install 'accelerate>=1.1.0'`
```
