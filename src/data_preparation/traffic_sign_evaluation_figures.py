"""Plot B4 metrics and render deterministic local image contact sheets."""
from collections import defaultdict
from random import Random

from PIL import Image, ImageDraw, ImageOps

from evaluate_traffic_sign_detector import DATA, FIGURES, category, dimensions, evaluate_setting

COLORS = dict(matched="#31f783", missed="#ffcb36", fp="#ff5367",
              excluded="#54e2ff", ignored="#b38aff", duplicate="#ff78dc")


def plot(filename, title, xlabel, ylabel, series):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(8, 4.8), layout="constrained")
    for label, x, y in series:
        axis.plot(x, y, marker="o", markersize=4, label=label)
    axis.set(title=title, xlabel=xlabel, ylabel=ylabel)
    axis.grid(alpha=0.25)
    axis.legend()
    fig.savefig(FIGURES / filename, dpi=150)
    plt.close(fig)


def plots(dataset, thresholds, suppression, crops):
    scores = [r["confidence"] for r in thresholds]
    plot("precision_recall.png", "Front-sign precision–recall at IoU 0.50", "Recall", "Precision",
         [(str(group), [r["recall"] for r in suppression if r["nms"] == group],
           [r["precision"] for r in suppression if r["nms"] == group])
          for group in ("none", 0.30, 0.50, 0.70)])
    plot("confidence_performance.png", "Confidence sweep without extra NMS", "Minimum confidence", "Metric",
         [(k, scores, [r[k] for r in thresholds]) for k in ("precision", "recall", "f1")])
    plot("confidence_prediction_count.png", "Saved predictions retained by confidence", "Minimum confidence",
         "Predictions", [("No extra NMS", scores, [r["retained"] for r in thresholds])])
    plot("duplicate_suppression.png", "Class-agnostic suppression comparison", "Minimum confidence", "F1",
         [(f"NMS {group}", scores, [r["f1"] for r in suppression if r["nms"] == group])
          for group in ("none", 0.30, 0.50, 0.70)])
    candidate = [r for r in crops if r["setting"] == "candidate"]
    plot("crop_image_yield.png", "Native crop yield: confidence 0.25, NMS 0.50", "Minimum width and height (px)",
         "Images (of 100)", [(label, [r["minimum"] for r in candidate], [r[k] for r in candidate])
         for label, k in (("Eligible manual sign", "images_with_eligible_gt"),
                          ("Detected eligible sign, no prediction size filter", "images_with_matched_eligible"),
                          ("Retained predicted crop", "images_with_retained_crops"),
                          ("Retained crop matched to eligible sign", "images_with_matched_crop"))])
    import matplotlib.pyplot as plt

    sizes = defaultdict(list)
    for r in dataset:
        for g in r["entry"]["boxes"]:
            sizes[category(g)].append(dimensions(g["xyxy"])["shorter_side"])
        sizes["prediction"].extend(p["shorter_side"] for p in r["predictions"])
    bins = [0, 5, 10, 16, 20, 24, 32, 48, 64, 128, 256, 512]
    while max(max(values) for values in sizes.values()) >= bins[-1]:
        bins.append(bins[-1]*2)
    fig, axis = plt.subplots(figsize=(8, 4.8), layout="constrained")
    for label, values in sorted(sizes.items()):
        axis.hist(values, bins=bins, histtype="step", linewidth=1.6, label=label)
    axis.set(xlabel="Native shorter side (px)", ylabel="Boxes per bin",
             title="Manual boxes and predictions collected at confidence 0.01", xscale="symlog")
    axis.legend()
    fig.savefig(FIGURES / "native_sign_sizes.png", dpi=150)
    plt.close(fig)


def draw_box(draw, box, color):
    x1, y1, x2, y2 = box
    draw.rectangle((x1, y1, max(x1, x2-1), max(y1, y2-1)), outline=color, width=1)


def overlay(record, focus=None):
    with Image.open(DATA / record["image_path"]) as source:
        image = source.convert("RGB")
    if focus is None:
        panel = image
        origin = (0, 0)
    else:
        x1, y1, x2, y2 = focus
        cx, cy = (x1+x2)/2, (y1+y2)/2
        half = max(30, x2-x1, y2-y1)
        left, top = max(0, int(cx-half)), max(0, int(cy-half))
        panel = image.crop((left, top, min(image.width, int(cx+half)), min(image.height, int(cy+half))))
        panel = panel.resize((panel.width*3, panel.height*3), Image.Resampling.NEAREST)
        origin = left, top

    def transformed(box):
        if focus is None:
            return box
        return [(edge-origin[i % 2])*3 for i, edge in enumerate(box)]

    draw = ImageDraw.Draw(panel)
    boxes = record["entry"]["boxes"]
    for idx, box in enumerate(boxes):
        kind = "excluded" if idx in record["excluded"] else "missed" if idx in record["missed"] else "matched"
        # Matched manual boxes use white; green is reserved for detector boxes.
        draw_box(draw, transformed(box["xyxy"]), "white" if kind == "matched" else COLORS[kind])
    for idx in record["kept"]:
        kind = ("matched" if idx in record["matches"] else "ignored" if idx in record["ignored"]
                else "duplicate" if idx in record["duplicates"] else "fp")
        draw_box(draw, transformed(record["predictions"][idx]["xyxy"]), COLORS[kind])
    return panel


def legend(draw, y):
    items = [("Matched manual", "white"), ("Matched prediction", COLORS["matched"]),
             ("Missed manual", COLORS["missed"]), ("False positive", COLORS["fp"]),
             ("Excluded manual", COLORS["excluded"]), ("Ignored prediction", COLORS["ignored"]),
             ("Duplicate FP", COLORS["duplicate"])]
    for index, (label, color) in enumerate(items):
        x = 5 + (index % 4)*145
        top = y + (index // 4)*16
        draw.rectangle((x, top, x+9, top+9), outline=color)
        draw.text((x+14, top), label, fill=color)


def error_sheets(dataset):
    records = evaluate_setting(dataset, 0.25)
    output = DATA / "overlays"
    output.mkdir(exist_ok=True)
    examples = defaultdict(list)
    for r in records:
        image = overlay(r)
        canvas = Image.new("RGB", (max(image.width, 590), image.height+36), "#20252d")
        canvas.paste(image)
        legend(ImageDraw.Draw(canvas), image.height+3)
        canvas.save(output / f"{r['image_id']}.png")
        boxes = r["entry"]["boxes"]
        for idx in r["matches"]:
            examples["Successful detection"].append((r, r["predictions"][idx]["xyxy"]))
        for idx in r["missed"]:
            box = boxes[idx]["xyxy"]
            label = "Missed small sign (<16 px)" if dimensions(box)["shorter_side"] < 16 else "Missed larger sign"
            examples[label].append((r, box))
        for idx in r["fp"]:
            label = "Duplicate prediction" if idx in r["duplicates"] else "Incorrect detection"
            examples[label].append((r, r["predictions"][idx]["xyxy"]))
            if r["entry"]["status"] == "reviewed_no_signs":
                examples["Reviewed negative with FP"].append((r, r["predictions"][idx]["xyxy"]))
        for idx in r["excluded"]:
            if not r["ignored"]:
                examples["Excluded rear or uncertain"].append((r, boxes[idx]["xyxy"]))
        for idx in r["ignored"]:
            examples["Excluded rear or uncertain"].append((r, r["predictions"][idx]["xyxy"]))
    labels = sorted(examples)
    sheet = Image.new("RGB", (900, 45+len(labels)*145), "#20252d")
    draw = ImageDraw.Draw(sheet)
    legend(draw, 5)
    for row, label in enumerate(labels):
        # Prefer an actual ignored prediction for the excluded category.
        pool = examples[label]
        if label == "Excluded rear or uncertain" and any(r["ignored"] for r, _ in pool):
            pool = [(r, box) for r, box in pool if r["ignored"]]
        for col, (record, box) in enumerate(Random(20261221+row).sample(pool, min(2, len(pool)))):
            y = 45 + row*145
            x = col*450
            thumb = ImageOps.contain(overlay(record), (245, 112))
            zoom = ImageOps.contain(overlay(record, box), (196, 112))
            sheet.paste(thumb, (x, y+28))
            sheet.paste(zoom, (x+248, y+28))
            draw.text((x+5, y), label, fill="white")
            draw.text((x+5, y+13), record["image_id"], fill="white")
    sheet.save(FIGURES / "error_analysis_contact_sheet.png")


def crop_sheet(dataset):
    boundaries = (0, 5, 10, 16, 20, 24, 32, 48)
    groups = defaultdict(list)
    for record in dataset:
        for box in record["entry"]["boxes"]:
            if category(box) == "front":
                shorter = dimensions(box["xyxy"])["shorter_side"]
                group = max(edge for edge in boundaries if shorter >= edge)
                groups[group].append((record, box["xyxy"]))
    sheet = Image.new("RGB", (880, 38+len(boundaries)*150), "#20252d")
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 9), "Confirmed front panels | native at left; nearest-neighbor enlargement at right", fill="white")
    for row, lower in enumerate(boundaries):
        label = f"{lower} to <{boundaries[row+1]} px" if row+1 < len(boundaries) else f"{lower}+ px"
        y = 38+row*150
        draw.text((8, y), label, fill="white")
        samples = Random(20261221+row).sample(groups[lower], min(2, len(groups[lower])))
        if not samples:
            draw.text((100, y), "No confirmed front-facing panels in this group", fill="white")
        for col, (record, box) in enumerate(samples):
            x = 12+col*440
            with Image.open(DATA / record["image_path"]) as source:
                native = source.crop(box).convert("RGB")
            sheet.paste(native, (x, y+28))
            enlarged = ImageOps.contain(native, (250, 108), Image.Resampling.NEAREST)
            sheet.paste(enlarged, (x+175, y+28))
            draw.text((x, y+13), f"{native.width} x {native.height} px | {record['image_id']}", fill="white")
    sheet.save(FIGURES / "native_crop_contact_sheet.png")


def adjacent_sheet(dataset, losses):
    examples = {case["image_id"]: case for case in reversed(losses)}
    records = {r["image_id"]: r for r in dataset}
    if not examples:
        return
    sheet = Image.new("RGB", (600, len(examples)*195), "#20252d")
    draw = ImageDraw.Draw(sheet)
    for i, (image_id, case) in enumerate(sorted(examples.items())):
        r = records[image_id]
        gt = r["entry"]["boxes"][case["lost_gt"]]["xyxy"]
        removed = r["predictions"][case["removed_prediction"]]["xyxy"]
        suppressor = r["predictions"][case["suppressor_prediction"]]["xyxy"]
        with Image.open(DATA / r["image_path"]) as source:
            x1, y1, x2, y2 = gt
            margin = max(18, int(x2-x1), int(y2-y1))
            left, top = max(0, x1-margin), max(0, y1-margin)
            patch = source.crop((left, top, min(source.width, x2+margin), min(source.height, y2+margin))).convert("RGB")
        enlarged = ImageOps.contain(patch, (390, 160), Image.Resampling.NEAREST)
        scale = enlarged.width/patch.width, enlarged.height/patch.height
        block = ImageDraw.Draw(enlarged)
        for box, color in ((suppressor, COLORS["fp"]), (removed, COLORS["matched"]), (gt, COLORS["missed"])):
            draw_box(block, [(edge-(left, top)[j % 2])*scale[j % 2] for j, edge in enumerate(box)], color)
        draw.text((4, i*195), f"{image_id}: NMS {case['nms']}; yellow GT, green removed, red suppressor", fill="white")
        sheet.paste(enlarged, (4, i*195+20))
    sheet.save(FIGURES / "suppression_loss_audit.png")


def generate_figures(dataset, thresholds, suppression, crops, losses):
    FIGURES.mkdir(parents=True, exist_ok=True)
    plots(dataset, thresholds, suppression, crops)
    crop_sheet(dataset)
    error_sheets(dataset)
    adjacent_sheet(dataset, losses)
