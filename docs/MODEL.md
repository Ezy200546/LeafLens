# Real disease detection: what is needed

**Status:** a first model has been trained by the team (4 classes, 2,819 images, 1 epoch, 87.6% validation accuracy as reported
by the team). Without `models/mobilenetv2_rice.pt` the backend never invents a result: a scan is refused with
"Disease detection is not available yet", nothing is saved, and `GET /model/status` lists what is missing.
To improve the model, use **resumed training** below.

## What the team must provide

| # | Item | Who |
|---|------|-----------|
| 1 | **A labelled rice-leaf dataset**, 4 classes: `healthy`, `blast`, `brown_spot`, `bacterial_blight` (the folder names must be exactly these). Aim for at least a few hundred photos per class, ideally taken in field conditions (not only lab photos). Public rice-leaf datasets exist (for example on Kaggle); check each dataset's licence and class names before using it. | Ezy |
| 2 | **Python packages** on the machine that trains and on the machine that runs the backend: `pip install torch torchvision scikit-learn` | Ezy |
| 3 | **Training run** (a laptop CPU works for a small dataset, a GPU is faster) | Ezy |
| 4 | **The weights file** `backend/models/mobilenetv2_rice.pt`, then restart the backend | Ezy (with Iftekhar for the deployed machine) |

## Dataset layout

```
dataset/
  train/  healthy/  blast/  brown_spot/  bacterial_blight/     (about 80%)
  val/    healthy/  blast/  brown_spot/  bacterial_blight/     (about 20%, different photos from train)
```

## Train

```
cd backend
pip install torch torchvision scikit-learn
```

### Fresh training (starts from ImageNet weights)

```
python scripts/train_mobilenetv2.py --data dataset --epochs 15
```

If `models/mobilenetv2_rice.pt` already exists, the script first measures that model on your current validation set
and only replaces it if a new epoch is **better**. A fresh run that does not beat it leaves your model untouched.
To keep a fresh experiment separately, add `--out models/experiment1.pt`.

### Resumed training (continue from weights you already trained)

```
python scripts/train_mobilenetv2.py --data dataset --epochs 10 --resume
```

`--resume` with no path continues from `models/mobilenetv2_rice.pt`. To continue from a different file:
`--resume models/some_weights.pt`. The weights must be a plain MobileNetV2 state_dict with 4 outputs (the format the script
and `classifier.py` already use); anything else is refused with a clear message.

What happens:
1. The resumed weights are loaded and measured on the validation set ("starting weights" accuracy).
2. The model already saved at `--out` (if there is one) is measured too.
3. **The bar to beat is the higher of the two.** If `--out` does not exist yet, the bar is simply the starting model's accuracy.
4. Each epoch is evaluated. It is saved to `--out` only if its accuracy is **strictly higher** than the bar. Equal or worse is never saved.
5. The learning rate defaults to `0.0001` when resuming (instead of `0.001`), so a good model is not shaken up. Override with `--lr`.
6. The epochs of a resumed run are added up: "epoch 2 of 10 (total 3)".

#### When `--resume` and `--out` are different files

```
python scripts/train_mobilenetv2.py --data dataset --epochs 10 --resume models/mobilenetv2_rice.pt --out models/continued.pt
```

- The `--resume` file is only **read**. It is never modified, whatever happens.
- If `models/continued.pt` does not exist, it is created **only when an epoch beats the starting model's accuracy**.
  If no epoch does, nothing is written and the script says so: *"No improved checkpoint was produced"*. That is a normal result
  (for example when the model is already near its best), not an error. A worse model is never saved.
- If `models/continued.pt` already exists, an epoch must beat **both** it and the starting model. When it does, the old
  `continued.pt` is copied to `continued_before_<time>.pt` before being replaced.
- To resume *from* your epoch-1 backup, use `--resume models/mobilenetv2_rice_epoch1_backup.pt --out models/<another name>.pt`.
  Reading a backup is allowed; writing to a file with `backup` in its name is refused.
- The `.json` file saved next to the new checkpoint records `resumed_from`, so you can see which weights it continued from.

If your first model was trained with the old script, there is no `.json` file recording that it had 1 epoch, so tell the script once:
`--prior-epochs 1`. From then on the `.json` file keeps count.

**First time, try it without risk.** The source is only read and the output is a different file, so your real model cannot change:

```
python scripts/train_mobilenetv2.py --data dataset --epochs 1 --resume models/mobilenetv2_rice.pt --prior-epochs 1 --out models/trial.pt
```

If that one epoch does not beat the starting accuracy, the script prints "No improved checkpoint was produced" and creates no
`trial.pt`. That still proves that loading, evaluation and the rules work. Run 2 or 3 epochs if you also want to see a file written.

### Checkpoint files

| File | What it is |
|------|-----------|
| `models/mobilenetv2_rice.pt` | The best model. Plain state_dict. The backend loads exactly this file (`LEAFLENS_MODEL` can point elsewhere). |
| `models/mobilenetv2_rice.json` | Best validation accuracy, the epoch that achieved it (in the run and in total), class order, learning rate, image counts. |
| `models/mobilenetv2_rice_before_<UTC time>.pt` | A copy of the previous best, made once per run just before the first replacement. |
| `models/mobilenetv2_rice_epoch1_backup.pt` | Your epoch-1 backup. The script refuses any `--out` whose name contains `backup`, so it is never written to. |

At the end of every run the script prints the best validation accuracy of that run and the epoch that achieved it, tells you
whether the saved model changed, and prints the confusion matrix and per-class precision/recall of the best saved model.
**Put those numbers in your report.** Restart the backend after a new model is saved.

The class order is `healthy, blast, brown_spot, bacterial_blight` (`CLASS_ORDER` in `knowledge.py`). The script stops if the
dataset folders, or the class list recorded in the `.json` file, do not match it.

### Windows and DataLoader workers

`--workers` (default `0`) sets how many helper processes load images. `0` is the safe choice on Windows and is what you
should keep unless loading is clearly the bottleneck. If you try `--workers 2` or `4`: Windows starts each worker by importing
the script again, which is safe because all work now happens inside `main()` behind `if __name__ == "__main__"`; always start
the script with `python scripts/train_mobilenetv2.py ...` (not by pasting it into a notebook or an interactive prompt).
More workers also use more memory, so if Windows slows down or reports a paging-file error, go back to `--workers 0`.

## How a scan works (already implemented)

1. Phone uploads the photo to `POST /reports`.
2. Server refuses if the model is unavailable (503, nothing stored).
3. Quality check (too small, too blurry, too dark or too bright): rejected with the reasons (422).
4. MobileNetV2 predicts; the result, probabilities, and the model version are stored.
5. If confidence is below 70% (`LEAFLENS_THRESHOLD`), the case is sent automatically to the nearest approved agronomist.

## Known limits to mention honestly

- The first training (1 epoch, 87.6% validation accuracy) was run by the team. The checkpoint and resume logic added afterwards was
  tested with a stand-in for PyTorch, not with real PyTorch, so do the risk-free trial run above before a long resumed training.
- Training preprocessing uses PIL and inference uses OpenCV; resizing differs slightly. Check that validation
  accuracy on photos sent through the app is close to the validation accuracy printed by the script.
- A model trained on clean lab photos will do worse on field photos. Say so in the presentation and show the confusion matrix.
- The treatment texts are general draft guidance (`treatments.reviewed_at` is empty) until an agronomist reviews them.