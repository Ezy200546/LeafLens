import os
import random
import hashlib
import shutil
from pathlib import Path

source = Path("dataset") / "A Rice Leaf Disease Image Dataset for Multi-Class"
output = Path("dataset")

mapping = {
    "Healthy": "healthy",
    "leaf_blast": "blast",
    "brown_spot": "brown_spot",
    "bacterial_leaf_blight": "bacterial_blight"
}

random.seed(42)
seen = set()
total = 0

for original, target in mapping.items():
    files = []

    for path in (source / original).iterdir():
        if path.is_file() and path.suffix.lower() in (".jpg", ".jpeg", ".png"):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()

            if digest not in seen:
                seen.add(digest)
                files.append(path)

    random.shuffle(files)

    val_count = round(len(files) * 0.20)
    val_files = files[:val_count]
    train_files = files[val_count:]

    for split, selected in [("train", train_files), ("val", val_files)]:
        destination = output / split / target
        destination.mkdir(parents=True, exist_ok=True)

        for file in selected:
            shutil.copy2(file, destination / file.name)

    print(f"{target}: {len(train_files)} train, {len(val_files)} validation")
    total += len(files)

print(f"\nTotal unique images prepared: {total}")
print("Dataset preparation complete.")
