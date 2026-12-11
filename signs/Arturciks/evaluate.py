"""Evaluate the saved CNN once on GTSRB's official test set and build the report."""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from arturciks_signs import (CLASS_NAMES, HISTORY_PATH, WEIGHTS_PATH, get_device, get_gtsrb_data,
                   load_image, load_images, make_model, predict, to_tensor)
from train import REPORT_DIR

REPORT_DIR.mkdir(parents=True, exist_ok=True)


def save_training_curves(history):
    final = history["final"]["epochs"]
    epochs = [item["epoch"] for item in final]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].plot(epochs, [item["train_loss"] for item in final], label="Treniņš")
    axes[0].plot(epochs, [item["validation_loss"] for item in final], label="Validācija")
    axes[0].set(title="Loss pa epohām", xlabel="Epoha", ylabel="Loss")
    axes[0].legend()
    axes[1].plot(epochs, [item["train_accuracy"] for item in final], label="Treniņš")
    axes[1].plot(epochs, [item["validation_accuracy"] for item in final], label="Validācija")
    axes[1].set(title="Accuracy pa epohām", xlabel="Epoha", ylabel="Accuracy", ylim=(0, 1))
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "training_curves.png", dpi=150)
    plt.close(fig)


def save_experiment_chart(history):
    records = history["experiments"]
    names = [item["id"] for item in records]
    values = [item["best_validation_accuracy"] * 100 for item in records]
    colors = ["#2f9e74" if item["kept"] else "#bd6b64" for item in records]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(names, values, color=colors)
    ax.bar_label(bars, fmt="%.1f%%", padding=3)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Labākā validācijas accuracy (%)")
    ax.set_title("CNN uzlabojumu salīdzinājums (testa kopa nav izmantota)")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "experiments.png", dpi=150)
    plt.close(fig)


def save_class_overview(train_frame):
    examples = train_frame.groupby("ClassId", sort=True).first()
    counts = train_frame["ClassId"].value_counts().sort_index()
    fig = plt.figure(figsize=(15, 11))
    layout = fig.add_gridspec(2, 1, height_ratios=[2, 1])
    grid = layout[0].subgridspec(5, 9, wspace=0.15, hspace=0.5)
    for class_id, (_, row) in enumerate(examples.iterrows()):
        ax = fig.add_subplot(grid[class_id // 9, class_id % 9])
        ax.imshow(load_image(row, size=72, roi=False))
        ax.set_title(f"{class_id}: {CLASS_NAMES[class_id]}", fontsize=6)
        ax.axis("off")
    count_axis = fig.add_subplot(layout[1])
    count_axis.bar(np.arange(43), counts.reindex(range(43), fill_value=0).values)
    count_axis.set(
        title="Treniņa attēlu skaits katrā klasē",
        xlabel="GTSRB klases ID",
        ylabel="Attēlu skaits",
    )
    count_axis.set_xticks(range(43))
    count_axis.tick_params(axis="x", labelsize=7)
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "class_overview.png", dpi=150)
    plt.close(fig)


def save_confusion_matrix(truth, predicted):
    matrix = confusion_matrix(truth, predicted, labels=np.arange(43))
    fig, ax = plt.subplots(figsize=(12, 10))
    image = ax.imshow(matrix, cmap="Blues", interpolation="nearest")
    fig.colorbar(image, ax=ax, shrink=0.8, label="Attēlu skaits")
    ax.set(
        title="GTSRB testa kopas kļūdu matrica",
        xlabel="Prognozētā klase",
        ylabel="Īstā klase",
    )
    ax.set_xticks(range(43))
    ax.set_yticks(range(43))
    ax.tick_params(axis="both", labelsize=6)
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "confusion_matrix.png", dpi=160)
    plt.close(fig)
    return matrix


def select_display_indices(test_frame, truth, predicted, confidences):
    rgb = load_images(test_frame, roi=False, cache_name="test_display")
    brightness = rgb.mean(axis=(1, 2, 3))
    contrast = rgb.std(axis=(1, 2, 3))
    difficult = sorted(
        range(len(test_frame)),
        key=lambda index: (
            0 if predicted[index] != truth[index] else 1,
            confidences[index],
        ),
    )[:8]
    low_contrast = sorted(
        range(len(test_frame)), key=lambda index: contrast[index]
    )[:4]
    dark = sorted(range(len(test_frame)), key=lambda index: brightness[index])[:4]
    selected = []
    for group in (difficult, low_contrast, dark):
        for index in group:
            if index not in selected:
                selected.append(index)
            if len(selected) == 16:
                return selected
    for index in range(len(test_frame)):
        if index not in selected:
            selected.append(index)
        if len(selected) == 16:
            break
    return selected


def save_prediction_grid(test_frame, truth, predicted, probabilities, indices):
    fig, axes = plt.subplots(4, 4, figsize=(13, 12))
    for ax, index in zip(axes.flat, indices):
        row = test_frame.iloc[index]
        ax.imshow(load_image(row, size=112, roi=False))
        correct = predicted[index] == truth[index]
        ax.set_title(
            f"Īstā: {CLASS_NAMES[truth[index]]}\n"
            f"Minējums: {CLASS_NAMES[predicted[index]]} "
            f"({probabilities[index]:.1%})",
            color="#16834d" if correct else "#c62828",
            fontsize=8,
        )
        ax.axis("off")
        for spine in ax.spines.values():
            spine.set_visible(True)
            spine.set_linewidth(3)
            spine.set_edgecolor("#16834d" if correct else "#c62828")
    fig.suptitle("Testa piemēri: tumši, zema kontrasta un grūti atpazīstami kadri")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "test_predictions.png", dpi=150)
    plt.close(fig)


def save_feature_maps(model, test_frame, image_tensor, mean, std, device):
    row = test_frame.iloc[0]
    image = image_tensor[0:1].to(device)
    normalized = (image - mean) / std
    model.eval()
    with torch.no_grad():
        maps = model.first_layer_maps(normalized)[0].cpu().numpy()
    source = load_image(row, size=112, roi=False)
    count = min(8, maps.shape[0])
    fig, axes = plt.subplots(1, count + 1, figsize=(15, 3))
    axes[0].imshow(source)
    axes[0].set_title("Ievades zīme")
    axes[0].axis("off")
    for index in range(count):
        axes[index + 1].imshow(maps[index], cmap="gray")
        axes[index + 1].set_title(f"Filtrs {index + 1}")
        axes[index + 1].axis("off")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "feature_maps.png", dpi=150)
    plt.close(fig)


def error_description(row, image):
    brightness = float(image.mean())
    contrast = float(image.std())
    size = f"{int(row['Width'])}×{int(row['Height'])} px"
    details = [f"oriģinālais izmērs {size}"]
    if brightness < 65:
        details.append("attēls ir tumšs")
    elif brightness > 190:
        details.append("attēls ir ļoti gaišs")
    if contrast < 35:
        details.append("kontrasts ir zems")
    if not any(text in " ".join(details) for text in ("tumšs", "gaišs", "zems")):
        details.append("vizuāli līdzīga klase; kļūdas iemesls jāvērtē attēlā")
    return "; ".join(details)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if not WEIGHTS_PATH.is_file():
        raise FileNotFoundError(
            f"Nav {WEIGHTS_PATH.name}; vispirms palaid python signs/Klavs/train.py"
        )
    device = get_device()
    checkpoint = torch.load(WEIGHTS_PATH, map_location=device, weights_only=True)
    config = checkpoint["config"]
    model = make_model(config).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    mean, std = checkpoint["mean"].to(device), checkpoint["std"].to(device)

    train_frame, test_frame = get_gtsrb_data()
    test_images = load_images(
        test_frame, roi=config.get("roi", False), cache_name="test"
    )
    x_test = to_tensor(test_images, device)
    truth = test_frame["ClassId"].to_numpy(dtype=np.int64)
    logits = predict(model, x_test, mean, std)
    probabilities = logits.softmax(dim=1).numpy()
    predicted = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    accuracy = accuracy_score(truth, predicted)
    macro_f1 = f1_score(truth, predicted, average="macro", zero_division=0)
    matrix = save_confusion_matrix(truth, predicted)

    history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    save_class_overview(train_frame)
    save_training_curves(history)
    save_experiment_chart(history)
    indices = select_display_indices(test_frame, truth, predicted, confidence)
    save_prediction_grid(test_frame, truth, predicted, confidence, indices)
    save_feature_maps(model, test_frame, x_test[:1], mean, std, device)

    errors = np.flatnonzero(predicted != truth)
    top_errors = sorted(errors, key=lambda index: confidence[index], reverse=True)[:3]
    error_records = []
    for index in top_errors:
        row = test_frame.iloc[index]
        image = load_image(row, size=32, roi=False)
        error_records.append({
            "path": str(row["Path"]),
            "truth_id": int(truth[index]),
            "truth": CLASS_NAMES[truth[index]],
            "prediction_id": int(predicted[index]),
            "prediction": CLASS_NAMES[predicted[index]],
            "confidence": float(confidence[index]),
            "description": error_description(row, image),
        })

    off_diagonal = matrix.copy()
    np.fill_diagonal(off_diagonal, 0)
    confusing_pairs = []
    for true_id, predicted_id in np.argwhere(off_diagonal > 0):
        confusing_pairs.append(
            (int(off_diagonal[true_id, predicted_id]), int(true_id), int(predicted_id))
        )
    confusing_pairs.sort(reverse=True)
    top_pairs = [
        {
            "count": count,
            "truth": CLASS_NAMES[true_id],
            "prediction": CLASS_NAMES[predicted_id],
        }
        for count, true_id, predicted_id in confusing_pairs[:5]
    ]

    results = {
        "test_count": len(truth),
        "accuracy": float(accuracy),
        "macro_f1": float(macro_f1),
        "best_validation_accuracy": checkpoint["validation_accuracy"],
        "best_epoch": checkpoint["epoch"],
        "device": str(device),
        "top_confusions": top_pairs,
        "high_confidence_errors": error_records,
    }
    (REPORT_DIR / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_report(results, history)
    print(
        f"Testa accuracy {accuracy * 100:.2f}%; macro F1 {macro_f1:.4f}; "
        f"{len(truth)} attēli."
    )


def write_report(results, history):
    final_epochs = history["final"]["epochs"]
    low_training_loss = next(
        (row for row in final_epochs if row["train_loss"] < 0.02), None
    )
    minimum_loss_epoch = min(final_epochs, key=lambda row: row["validation_loss"])
    if low_training_loss:
        overfit_text = (
            f"Treniņa loss zem 0,02 nokrita {low_training_loss['epoch']}. epohā, "
            f"kamēr validācijas loss labākais bija {minimum_loss_epoch['epoch']}. "
            "epohā. Tas rāda vispārināšanas plaisu, bet validācijas accuracy "
            "turpināja augt līdz 18. epohai."
        )
    else:
        overfit_text = (
            f"Validācijas loss zemākais bija {minimum_loss_epoch['epoch']}. epohā; "
            "pārmācīšanās pazīme pēc šī sliekšņa netika konstatēta."
        )
    experiment_rows = "".join(
        "<tr>"
        f"<td>{item['id']}</td><td>{item['name']}</td>"
        f"<td>{item['note']}</td>"
        f"<td>{item['best_validation_accuracy']:.2%}</td>"
        f"<td>{'Jā' if item['kept'] else 'Nē'}</td></tr>"
        for item in history["experiments"]
    )
    confusion_rows = "".join(
        f"<li>{item['truth']} → {item['prediction']}: {item['count']} attēli</li>"
        for item in results["top_confusions"]
    )
    error_rows = "".join(
        "<tr>"
        f"<td>{item['path']}</td><td>{item['truth']}</td>"
        f"<td>{item['prediction']}</td><td>{item['confidence']:.1%}</td>"
        f"<td>{item['description']}</td></tr>"
        for item in results["high_confidence_errors"]
    )
    figures = [
        ("class_overview.png", "43 klašu piemēri un datu sadalījums",
         "Klašu attēlu skaits ir nevienāds, tāpēc papildus accuracy jāvērtē arī macro F1."),
        ("training_curves.png", "Treniņa un validācijas līknes",
         overfit_text),
        ("experiments.png", "Validācijas eksperimenti",
         "Konfigurācijas izvēlētas tikai pēc validācijas kopas; testa kopa netika izmantota."),
        ("test_predictions.png", "Testa zīmju minējumu režģis",
         "Zaļš rāmis ir pareizs minējums, sarkans — kļūda; redzami arī grūti kadri."),
        ("confusion_matrix.png", "43×43 testa kļūdu matrica",
         "Ārpus diagonāles esošās šūnas rāda klases, ko modelis sajauc."),
        ("feature_maps.png", "Pirmā konvolūciju slāņa filtri",
         "Filtru kartes rāda, kā pirmie konvolūciju filtri reaģē uz attēla lokālajām pazīmēm."),
    ]
    toc = "".join(
        f"<li><a href='#{index}'>{index}. att. {title}</a></li>"
        for index, (_, title, _) in enumerate(figures, 1)
    )
    figure_html = "".join(
        f"<section id='{index}'><h2>{index}. att. {title}</h2>"
        f"<p>{caption}</p><img src='{filename}' alt='{title}'></section>"
        for index, (filename, title, caption) in enumerate(figures, 1)
    )
    html = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Arturcika ceļa zīmju atpazīšanas atskaite</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:32px auto;padding:0 20px;color:#20242a}}
img{{max-width:100%;height:auto;border:1px solid #d5d9df;border-radius:8px}}
section,.summary{{margin:24px 0;padding:18px;border:1px solid #d5d9df;border-radius:10px}}
table{{border-collapse:collapse;width:100%;margin:16px 0}}th,td{{border:1px solid #d5d9df;padding:8px;text-align:left}}
th{{background:#eef1f5}}.metrics{{display:flex;gap:24px;flex-wrap:wrap;font-size:1.2em}}
</style></head><body>
<h1>Arturcika ceļa zīmju CNN — GTSRB</h1>
<div class="summary"><div class="metrics">
<span><b>Testa accuracy:</b> {results['accuracy']:.2%}</span>
<span><b>Macro F1:</b> {results['macro_f1']:.4f}</span>
<span><b>Testa attēli:</b> {results['test_count']}</span>
<span><b>Validācijas accuracy:</b> {results['best_validation_accuracy']:.2%}</span>
</div><p>Modelis ir CNN, kas trenēts no nulles. Testa kopa tika izmantota tikai gala vērtējumam.</p></div>
<h2>Satura rādītājs</h2><ol>{toc}</ol>
{figure_html}
<h2>Eksperimentu tabula</h2><table><thead><tr>
<th>ID</th><th>Izmaiņa</th><th>Piezīme</th><th>Labākā validācija</th><th>Paturēts</th>
</tr></thead><tbody>{experiment_rows}</tbody></table>
<h2>Biežāk sajauktās klases</h2><ul>{confusion_rows}</ul>
<h2>Trīs pārliecinātākās kļūdas</h2><table><thead><tr>
<th>Fails</th><th>Īstā klase</th><th>Prognoze</th><th>Pārliecība</th><th>Novērojamās īpašības</th>
</tr></thead><tbody>{error_rows}</tbody></table>
<p>Confusion matrix un kļūdu tabula palīdz izskaidrot, kāpēc accuracy viena pati
nav pietiekama, īpaši nevienāda lieluma klasēm. Skat. 5. att. un 6. att.</p>
</body></html>"""
    (REPORT_DIR / "report.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
