"""Gala modeļa novērtējums tikai testa kopā un HTML atskaites izveide."""
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from mans_projekts_signs import (
    CLASS_NAMES, GTSRBCNN, HISTORY_PATH, NUM_CLASSES, REPORT_DIR, WEIGHTS_PATH,
    get_device, get_gtsrb_data, load_image, load_images, predict,
)


def save_figure(fig, name):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(REPORT_DIR / name, dpi=140, bbox_inches="tight")
    plt.close(fig)


def plot_counts(train_df):
    counts = train_df["ClassId"].value_counts().sort_index()
    fig, axis = plt.subplots(figsize=(12, 4))
    axis.bar(counts.index, counts.values, color="#3977ad")
    axis.set_title("Attēlu skaits klasē")
    axis.set_xlabel("ClassId")
    axis.set_ylabel("attēlu skaits")
    axis.set_xticks(range(NUM_CLASSES))
    axis.grid(axis="y", alpha=0.25)
    save_figure(fig, "class_sizes.png")


def plot_confusion(labels, predicted):
    matrix = confusion_matrix(labels, predicted, labels=range(NUM_CLASSES))
    fig, axis = plt.subplots(figsize=(9, 8))
    image = axis.imshow(matrix, cmap="Blues", norm="log" if matrix.max() > 1 else None)
    axis.set_title("Kļūdu matrica")
    axis.set_xlabel("prognozētā klase")
    axis.set_ylabel("īstā klase")
    axis.set_xticks(range(NUM_CLASSES)); axis.set_yticks(range(NUM_CLASSES))
    axis.tick_params(labelsize=6)
    fig.colorbar(image, ax=axis)
    save_figure(fig, "confusion_matrix.png")


def plot_predictions(test_df, probabilities, labels):
    predicted = probabilities.argmax(axis=1)
    wrong = np.flatnonzero(predicted != labels)
    rng = np.random.default_rng(42)
    picks = list(rng.choice(len(test_df), size=16, replace=False))
    for index in wrong[:4]:
        if int(index) not in picks:
            picks[0] = int(index)
            break

    fig, axes = plt.subplots(4, 4, figsize=(12, 12))
    for axis, index in zip(axes.flat, picks):
        row = test_df.iloc[index]
        true_id = int(labels[index]); guess = int(predicted[index])
        axis.imshow(load_image(row, 96))
        axis.set_title(
            f"īstā: {CLASS_NAMES[true_id]}\nminējums: {CLASS_NAMES[guess]}\n{probabilities[index, guess]:.0%}",
            fontsize=7,
        )
        for edge in axis.spines.values():
            edge.set_visible(True)
            edge.set_edgecolor("#168341" if true_id == guess else "#c62828")
            edge.set_linewidth(3)
        axis.set_xticks([]); axis.set_yticks([])
    fig.suptitle("Testa zīmju minējumi")
    save_figure(fig, "test_predictions.png")


def plot_feature_maps(model, test_df, config, device, mean, std):
    row = test_df[test_df["ClassId"] == 14].iloc[0]
    image = load_image(row, 32)
    tensor = torch.from_numpy(image.copy()).float().div_(255).permute(2, 0, 1).unsqueeze(0)
    tensor = ((tensor.to(device) - mean.view(1, 3, 1, 1)) / std.view(1, 3, 1, 1))
    model.eval()
    with torch.no_grad():
        maps = model.first_layer_maps(tensor)[0].cpu()
    chosen = torch.argsort(maps.flatten(1).var(dim=1), descending=True)[:8]
    fig, axes = plt.subplots(1, 9, figsize=(13, 2.2))
    axes[0].imshow(image); axes[0].set_title("STOP", fontsize=8)
    for axis, index in zip(axes[1:], chosen):
        axis.imshow(maps[index], cmap="gray")
        axis.set_title(f"filtrs {int(index)}", fontsize=8)
    for axis in axes:
        axis.set_xticks([]); axis.set_yticks([])
    save_figure(fig, "feature_maps.png")


def plot_training_curves(history):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    axes[0].plot(history["loss"], label="zaudējumi")
    axes[0].plot(history["val_loss"], label="validācijas zaudējumi")
    axes[0].set_title("Zaudējumu līknes")
    axes[0].set_xlabel("Epohas")
    axes[0].set_ylabel("Zaudējumi")
    axes[0].legend()
    
    axes[1].plot(history["acc"], label="precizitāte")
    axes[1].plot(history["val_acc"], label="validācijas precizitāte")
    axes[1].set_title("Precizitātes līknes")
    axes[1].set_xlabel("Epohas")
    axes[1].set_ylabel("Precizitāte")
    axes[1].legend()
    
    save_figure(fig, "training_curves.png")


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    device = get_device()
    train_df, test_df = get_gtsrb_data()
    checkpoint = torch.load(WEIGHTS_PATH, map_location=device)
    config = checkpoint["config"]
    mean, std = checkpoint["mean"].to(device), checkpoint["std"].to(device)
    model = GTSRBCNN(dropout=config.get("dropout", 0.25),
                     batch_norm=config.get("batch_norm", True)).to(device)
    model.load_state_dict(checkpoint["state_dict"])

    test_images = load_images(test_df, 32, roi=False)
    labels = test_df["ClassId"].to_numpy()
    probabilities = predict(model, test_images, mean, std, device)
    predicted = probabilities.argmax(axis=1)
    accuracy = accuracy_score(labels, predicted)
    macro_f1 = f1_score(labels, predicted, average="macro")

    plot_counts(train_df)
    plot_confusion(labels, predicted)
    plot_predictions(test_df, probabilities, labels)
    plot_feature_maps(model, test_df, config, device, mean, std)

    history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    plot_training_curves(history)

    rows = "".join(
        f"<tr><td>{html.escape(item['id'])}</td><td>{html.escape(item['title'])}</td>"
        f"<td>{item['val_acc']:.2%}</td></tr>"
        for item in history["experiments"]
    )
    html_text = f"""<!doctype html>
<html lang="lv"><meta charset="utf-8"><title>GTSRB atskaite</title>
<style>body{{font-family:Segoe UI,Arial;max-width:1100px;margin:auto;padding:24px}}
img{{max-width:100%}} nav a{{margin-right:16px}} table{{border-collapse:collapse}}
td,th{{border:1px solid #ccc;padding:6px}} section{{margin-bottom:30px}}</style>
<h1>Ceļa zīmju atpazīšana — GTSRB</h1>
<nav><a href="#1">1. Dati</a><a href="#2">2. Eksperimenti</a><a href="#3">3. Rezultāti</a><a href="#4">4. Kļūdu matrica</a><a href="#5">5. Filtru redze</a><a href="#6">6. Treniņa līknes</a></nav>
<section id="1"><h2>1. att. — Klašu izplatījums</h2><img src="class_sizes.png"><p>Klases nav līdzsvarotas.</p></section>
<section id="2"><h2>2. att. — Eksperimentu tabula</h2><table><tr><th>ID</th><th>Variants</th><th>Validācijas accuracy</th></tr>{rows}</table></section>
<section id="3"><h2>3. att. — Testa zīmju minējumi</h2><img src="test_predictions.png"><p>Zaļš rāmis nozīmē pareizu minējumu, sarkans — kļūdu.</p><p><b>Testa accuracy:</b> {accuracy:.2%}; <b>macro F1:</b> {macro_f1:.4f}. Mērķis ≥95%: {'sasniegts' if accuracy >= 0.95 else 'nesasniegts'}.</p></section>
<section id="4"><h2>4. att. — Kļūdu matrica</h2><img src="confusion_matrix.png"><p>Matricas pozīcijas ārpus diagonāles rāda biežākās pārlikšanas starp klasēm.</p></section>
<section id="5"><h2>5. att. — Pirmā Conv2D slāņa filtru redze</h2><img src="feature_maps.png"><p>Filtri reaģē uz dažādiem malu, krāsu un formas rakstiem STOP zīmē.</p></section>
<section id="6"><h2>6. att. — Treniņa zaudējumu un precizitātes līknes</h2><img src="training_curves.png"><p>Zaudējumi un precizitāte tiek vērtēti katrā epohā uz treniņa un validācijas datiem.</p></section>
</html>"""
    (REPORT_DIR / "report.html").write_text(html_text, encoding="utf-8")
    print(f"Testa accuracy: {accuracy:.2%}")
    print(f"Testa macro F1: {macro_f1:.4f}")
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
