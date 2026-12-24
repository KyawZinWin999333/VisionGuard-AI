"""VisionGuard AI V2-C: add audited, violation-bearing Roboflow v30 train images.

Run from the project with: python scripts/prepare_dataset_v3.py
Creates a new processed dataset; never changes V1, V2, or raw data.
"""
import hashlib
import json
import math
import random
import shutil
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/processed/construction-ppe-v1"
RF = ROOT / "data/raw/construction-safety-roboflow"
DEST = ROOT / "data/processed/construction-ppe-v3"
STAGE = DEST.with_name(DEST.name + ".building")
REPORTS = ROOT / "reports"
NAMES = ["Person", "helmet", "vest", "no_helmet", "no_vest"]
ALIASES = {
    "Person": 0, "Hardhat": 1, "Safety Vest": 2,
    "NO-Hardhat": 3, "NO-Safety Vest": 4,
}
EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
NEAR_DISTANCE = 5
COLORS = ["white", "lime", "cyan", "red", "orange"]


def names_dict(names):
    if isinstance(names, list):
        return dict(enumerate(names))
    return {int(k): v for k, v in names.items()}


def read_yaml(path):
    with path.open(encoding="utf-8-sig") as f:
        return yaml.safe_load(f)


def images(folder):
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in EXT)


def signature(path):
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        pixels = list(im.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    dhash = 0
    for row in range(8):
        for col in range(8):
            i = row * 9 + col
            dhash = (dhash << 1) | int(pixels[i] > pixels[i + 1])
    return sha, dhash


def read_boxes(path, mapping, known_ids):
    boxes = []
    seen = set()
    clipped = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError("Malformed YOLO detection row")
        cid = int(parts[0])
        if cid not in known_ids:
            raise ValueError(f"Unknown class ID {cid}")
        if cid not in mapping:
            continue
        x, y, w, h = map(float, parts[1:])
        if not all(math.isfinite(v) for v in (x, y, w, h)):
            raise ValueError("Non-finite coordinates")
        if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
            raise ValueError("Invalid normalized box")
        x1, y1, x2, y2 = x-w/2, y-h/2, x+w/2, y+h/2
        overflow = max(0, -x1, -y1, x2-1, y2-1)
        if overflow > 0.01000001:
            raise ValueError("Bounding box overflows image by more than 1%")
        if overflow > 0:
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(1, x2), min(1, y2)
            x, y = (x1+x2)/2, (y1+y2)/2
            w, h = x2-x1, y2-y1
            clipped += 1
        box = (mapping[cid], round(x, 8), round(y, 8), round(w, 8), round(h, 8))
        if box[3] <= 0 or box[4] <= 0:
            raise ValueError("Empty rounded box")
        if box not in seen:
            boxes.append(box)
            seen.add(box)
    return boxes, clipped


def preview(items, output):
    if not items:
        return
    canvas = Image.new("RGB", (1120, math.ceil(len(items)/2)*365), "#171717")
    draw = ImageDraw.Draw(canvas)
    for i, (caption, path, boxes) in enumerate(items):
        with Image.open(path) as source:
            im = ImageOps.exif_transpose(source).convert("RGB")
        im.thumbnail((540, 330))
        ox, oy = (i % 2)*560+10, (i//2)*365+25
        canvas.paste(im, (ox, oy))
        draw.text((ox, oy-18), caption, fill="white")
        for c, x, y, w, h in boxes:
            left, top = ox+(x-w/2)*im.width, oy+(y-h/2)*im.height
            right, bottom = ox+(x+w/2)*im.width, oy+(y+h/2)*im.height
            draw.rectangle((left,top,right,bottom), outline=COLORS[c], width=2)
            draw.text((left, max(oy,top-12)), NAMES[c], fill=COLORS[c], stroke_width=1, stroke_fill="black")
    canvas.save(output, quality=90)


def main():
    if DEST.exists() or STAGE.exists():
        raise FileExistsError(f"Existing output: {DEST} or {STAGE}. No files overwritten.")

    cfg = read_yaml(BASE / "data.yaml")
    if names_dict(cfg["names"]) != dict(enumerate(NAMES)):
        raise ValueError("Unexpected V1 class mapping")
    rf_cfg = read_yaml(RF / "data.yaml")
    rf_names = names_dict(rf_cfg["names"])
    meta = rf_cfg.get("roboflow", {})
    if str(meta.get("version")) != "30" or meta.get("license") != "CC BY 4.0":
        raise ValueError("Expected Roboflow version 30 with CC BY 4.0. Review downloaded metadata.")
    mapping = {old_id: ALIASES[name] for old_id, name in rf_names.items() if name in ALIASES}
    if set(mapping.values()) != set(range(5)) or len(mapping) != 5:
        raise ValueError("External dataset is missing required class names")
    print("Class mapping:", {rf_names[k]: NAMES[v] for k,v in mapping.items()})

    print("\nIndexing all V1 images and Roboflow held-out images...")
    references = []
    for split in ("train", "val", "test"):
        for p in images(BASE / "images" / split):
            sha, dh = signature(p)
            references.append((sha, dh, f"V1/{split}/{p.name}"))
    for split in ("valid", "test"):
        for p in images(RF / split / "images"):
            sha, dh = signature(p)
            references.append((sha, dh, f"RF/{split}/{p.name}"))
    hashes = {sha: ref for sha, _, ref in references}

    train_images = images(BASE / "images/train")
    baseline = Counter()
    samples_v1 = []
    identity = dict(enumerate(range(5)))
    for p in train_images:
        label = BASE / "labels/train" / p.relative_to(BASE/"images/train").with_suffix(".txt")
        b, _ = read_boxes(label, identity, set(range(5)))
        baseline.update(row[0] for row in b)
        if any(row[0] in (3,4) for row in b):
            samples_v1.append(("V1 training example", p, b))

    candidates = images(RF / "train/images")
    selected = []
    excluded = Counter()
    issues = []
    added = Counter()
    clips = 0
    print(f"Auditing {len(candidates)} Roboflow training images...")
    for p in candidates:
        rel = p.relative_to(RF/"train/images")
        label = RF/"train/labels"/rel.with_suffix(".txt")
        try:
            boxes, repairs = read_boxes(label, mapping, set(rf_names))
            if not any(b[0] in (3,4) for b in boxes):
                excluded["no_violation_annotation"] += 1
                continue
            sha, dh = signature(p)
        except (OSError, ValueError, SyntaxError) as e:
            excluded["invalid_image_or_label"] += 1
            issues.append({"file": str(rel), "reason": str(e)})
            continue
        if sha in hashes:
            excluded["exact_duplicate"] += 1
            issues.append({"file": str(rel), "reason": "exact_duplicate", "match": hashes[sha]})
            continue
        near = next((ref for _, other, ref in references if (dh ^ other).bit_count() <= NEAR_DISTANCE), None)
        if near is not None:
            excluded["near_duplicate_candidate"] += 1
            issues.append({"file": str(rel), "reason": "near_duplicate_candidate", "match": near})
            continue
        name = "rf30_" + sha[:24] + p.suffix.lower()
        selected.append((p, name, boxes))
        references.append((sha, dh, f"RF/selected/{rel.as_posix()}"))
        hashes[sha] = str(rel)
        added.update(b[0] for b in boxes)
        clips += repairs

    if not selected:
        raise RuntimeError("No eligible external images; nothing written.")
    if not (added[3] and added[4]):
        raise RuntimeError("At least one target violation class has no eligible new annotations; review source labels.")

    print("\n=== V2-C DATASET SUMMARY ===")
    print(f"Original training images: {len(train_images)}")
    print(f"External training candidates: {len(candidates)}")
    print(f"Selected external training images: {len(selected)}")
    print(f"Total training images: {len(train_images)+len(selected)}")
    for i, name in enumerate(NAMES):
        print(f"{name}: {baseline[i]} + {added[i]} = {baseline[i]+added[i]}")
    print("Excluded:", dict(excluded))
    print("Minor bounding boxes clipped:", clips)

    shutil.copytree(BASE, STAGE, ignore=shutil.ignore_patterns("*.cache", "__pycache__"))
    for p, name, boxes in selected:
        dest_image = STAGE/"images/train"/name
        dest_label = STAGE/"labels/train"/Path(name).with_suffix(".txt")
        if dest_image.exists() or dest_label.exists():
            raise FileExistsError(f"Output collision for {name}")
        shutil.copy2(p, dest_image)
        dest_label.write_text("\n".join(f"{c} {x:.8f} {y:.8f} {w:.8f} {h:.8f}" for c,x,y,w,h in boxes)+"\n", encoding="utf-8")
    cfg["path"] = DEST.as_posix()
    with (STAGE/"data.yaml").open("w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, sort_keys=False)
    for name in ("README.dataset.txt", "README.roboflow.txt"):
        if (RF/name).is_file():
            shutil.copy2(RF/name, STAGE/("ROBOFLOW_"+name))
    with (STAGE/"README.md").open("a", encoding="utf-8") as f:
        f.write("\nV2-C: V1 plus selected Roboflow Construction Site Safety v30 training images. "
                "Roboflow Universe Projects, CC BY 4.0. Source: "
                "https://universe.roboflow.com/roboflow-universe-projects/construction-site-safety/dataset/30\n"
                "Changes: remapped classes, selected violation examples, clipped minor box overflow, "
                "excluded exact/near-duplicate candidates. V1 val/test unchanged. "
                "Roboflow valid/test excluded from training.\n")
    STAGE.rename(DEST)

    REPORTS.mkdir(exist_ok=True)
    report = {
        "dataset": str(DEST), "source": meta, "class_mapping": mapping,
        "v1_training_images": len(train_images),
        "external_candidates": len(candidates), "external_selected": len(selected),
        "before": {NAMES[i]: baseline[i] for i in range(5)},
        "added": {NAMES[i]: added[i] for i in range(5)},
        "after": {NAMES[i]: baseline[i]+added[i] for i in range(5)},
        "excluded": dict(excluded), "clipped_boxes": clips, "issues": issues,
        "selected": [{"source": str(p.relative_to(RF)), "destination": n} for p,n,_ in selected],
        "note": "Hashes detect candidates, but cannot certify scene-level independence or label completeness."
    }
    report_path = REPORTS/"dataset_preparation_v3.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    rng = random.Random(42)
    external_samples = [("Roboflow training example",p,b) for p,_,b in selected]
    example_items = rng.sample(samples_v1,min(4,len(samples_v1))) + rng.sample(external_samples,min(4,len(external_samples)))
    preview_path = REPORTS/"annotation_preview_v3.jpg"
    preview(example_items, preview_path)
    print(f"Dataset: {DEST}")
    print(f"Report: {report_path}")
    print(f"Preview: {preview_path}")
    print("DATASET V3 PREPARATION COMPLETED. Review annotation preview before training.")


if __name__ == "__main__":
    main()
