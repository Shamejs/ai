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

from signs.Undine.mans_projekts_signs import (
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
    final_history = history["final"]["history"]
    epochs = [row["epoch"] for row in final_history]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].plot(epochs, [row["train_loss"] for row in final_history], marker="o", label="treniņš")
    axes[0].plot(epochs, [row["val_loss"] for row in final_history], marker="o", label="validācija")
    axes[0].set_title("Zaudējumu līknes")
    axes[0].set_xlabel("Epohas")
    axes[0].set_ylabel("Zaudējumi")
    axes[0].grid(alpha=0.25)
    axes[0].legend()

    axes[1].plot(epochs, [row["train_acc"] for row in final_history], marker="o", label="treniņš")
    axes[1].plot(epochs, [row["val_acc"] for row in final_history], marker="o", label="validācija")
    axes[1].set_title("Precizitātes līknes")
    axes[1].set_xlabel("Epohas")
    axes[1].set_ylabel("Precizitāte")
    axes[1].grid(alpha=0.25)
    axes[1].legend()

    save_figure(fig, "training_curves.png")


def plot_class_examples(train_df):
    rng = np.random.default_rng(42)
    fig, axes = plt.subplots(5, 9, figsize=(13, 7))
    for class_id, axis in enumerate(axes.flat[:NUM_CLASSES]):
        rows = train_df[train_df["ClassId"] == class_id]
        chosen = rows.iloc[rng.choice(len(rows), size=min(3, len(rows)), replace=False)]
        tile = np.concatenate([load_image(row, 42) for row in chosen.to_dict("records")], axis=1)
        axis.imshow(tile)
        name = CLASS_NAMES[class_id]
        axis.set_title(f"{class_id}: {name[:18]}", fontsize=7)
        axis.axis("off")
    for axis in axes.flat[NUM_CLASSES:]:
        axis.axis("off")
    fig.suptitle("Trīs treniņa attēlu piemēri no katras klases")
    fig.tight_layout()
    save_figure(fig, "class_examples.png")


def plot_experiments(experiments):
    fig, axis = plt.subplots(figsize=(9, 4))
    names = [f"{item['id']} {item['title']}" for item in experiments]
    values = [item["val_acc"] * 100 for item in experiments]
    axis.barh(names, values, color="#3977ad")
    axis.invert_yaxis()
    axis.set_xlim(0, 100)
    axis.set_xlabel("labākā validācijas accuracy (%)")
    axis.grid(axis="x", alpha=0.25)
    for index, value in enumerate(values):
        axis.text(min(value + 0.5, 97), index, f"{value:.2f}%", va="center", fontsize=8)
    save_figure(fig, "experiments.png")


def plot_confident_errors(test_df, probabilities, labels):
    predicted = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    wrong = np.flatnonzero(predicted != labels)
    worst = wrong[np.argsort(-confidence[wrong])[:3]]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4))
    notes = []
    for axis, index in zip(axes, worst):
        index = int(index)
        true_id = int(labels[index])
        guess = int(predicted[index])
        axis.imshow(load_image(test_df.iloc[index], 128))
        axis.set_title(
            f"īstā: {CLASS_NAMES[true_id]}\nminējums: {CLASS_NAMES[guess]} ({confidence[index]:.1%})",
            fontsize=8,
        )
        axis.axis("off")
        notes.append((CLASS_NAMES[true_id], CLASS_NAMES[guess], float(confidence[index])))
    fig.suptitle("Trīs pārliecinātākās testa kļūdas")
    save_figure(fig, "confident_errors.png")
    return notes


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

    plot_class_examples(train_df)
    plot_counts(train_df)
    plot_confusion(labels, predicted)
    plot_predictions(test_df, probabilities, labels)
    plot_feature_maps(model, test_df, config, device, mean, std)

    history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    plot_training_curves(history)
    plot_experiments(history["experiments"])
    confident_errors = plot_confident_errors(test_df, probabilities, labels)

    matrix = confusion_matrix(labels, predicted, labels=range(NUM_CLASSES))
    np.fill_diagonal(matrix, 0)
    pairs = sorted(
        ((int(matrix[true, guess]), int(true), int(guess))
         for true, guess in zip(*np.nonzero(matrix))),
        reverse=True,
    )[:5]

    experiment_rows = "".join(
        f"<tr><td>{html.escape(item['id'])}</td><td>{html.escape(item['title'])}</td>"
        f"<td>{item['val_acc']:.2%}</td></tr>"
        for item in history["experiments"]
    )
    pair_rows = "".join(
        f"<tr><td>{html.escape(CLASS_NAMES[true])}</td>"
        f"<td>{html.escape(CLASS_NAMES[guess])}</td><td>{count}</td></tr>"
        for count, true, guess in pairs
    )
    error_rows = "".join(
        f"<tr><td>{html.escape(true)}</td><td>{html.escape(guess)}</td><td>{confidence:.1%}</td></tr>"
        for true, guess, confidence in confident_errors
    )

    html_text = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>GTSRB ceļa zīmju atpazīšana — atskaite</title>
<style>
body{{font:16px/1.55 Segoe UI,Arial,sans-serif;max-width:1050px;margin:2rem auto;padding:0 1rem;color:#20242a}}
img{{display:block;max-width:100%;height:auto;margin:1rem auto}}section{{padding:1rem 0;border-top:1px solid #ddd}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}td,th{{border:1px solid #ccc;padding:.4rem;text-align:left}}
a{{color:#1769aa}}.metric{{font-size:1.15rem;font-weight:600}}
</style></head><body>
<h1>Ceļa zīmju atpazīšana ar CNN (GTSRB)</h1>
<p class="metric">Testa accuracy: {accuracy:.2%} · macro F1: {macro_f1:.4f} ({len(labels)} attēli)</p>
<p>Modelis ir konvolūciju tīkls, kas trenēts no nulles. Treniņa un validācijas kopas dalītas pa zīmju fotografēšanas sērijām ar seed=42. Testa kopa izmantota tikai gala novērtējumam.</p>
<h2>Satura rādītājs</h2>
<ol>
<li><a href="#fig1">1. att. Klašu piemēri</a></li>
<li><a href="#fig2">2. att. Klašu lielums</a></li>
<li><a href="#fig3">3. att. Treniņa līknes</a></li>
<li><a href="#fig4">4. att. Eksperimentu salīdzinājums</a></li>
<li><a href="#fig5">5. att. Testa minējumu režģis</a></li>
<li><a href="#fig6">6. att. Kļūdu matrica</a></li>
<li><a href="#fig7">7. att. Filtru redze</a></li>
<li><a href="#fig8">8. att. Pārliecinātākās kļūdas</a></li>
</ol>

<section id="fig1"><h2>1. att. Klašu piemēri</h2><img src="class_examples.png" alt="Klašu piemēri"><p>Katrā klasē parādīti trīs dažādi treniņa attēli; vienas zīmes izskats mainās apgaismojuma un leņķa dēļ.</p></section>
<section id="fig2"><h2>2. att. Klašu lielums</h2><img src="class_sizes.png" alt="Klašu lielums"><p>Treniņa klašu skaits ir nevienmērīgs, tādēļ accuracy jāpapildina ar macro F1.</p></section>
<section id="fig3"><h2>3. att. Treniņa līknes</h2><img src="training_curves.png" alt="Treniņa līknes"><p>Treniņa un validācijas loss/accuracy salīdzinājums parāda pārākā treniņa un pārmācīšanās tendences.</p></section>
<section id="fig4"><h2>4. att. Eksperimentu salīdzinājums</h2><img src="experiments.png" alt="Eksperimentu salīdzinājums"><table><tr><th>ID</th><th>Variants</th><th>Validācijas accuracy</th></tr>{experiment_rows}</table><p>Eksperimenti salīdzināti pēc validācijas precizitātes; testa kopa netika izmantota modeļa izvēlei.</p></section>
<section id="fig5"><h2>5. att. Testa minējumu režģis</h2><img src="test_predictions.png" alt="Testa minējumu režģis"><p>Zaļš rāmis — pareizs minējums, sarkans — kļūda. Režģī izvēlētas zīmes ar dažādu apgaismojumu un izskatu.</p></section>
<section id="fig6"><h2>6. att. Kļūdu matrica</h2><img src="confusion_matrix.png" alt="Kļūdu matrica"><table><tr><th>Īstā klase</th><th>Minētā klase</th><th>Skaits</th></tr>{pair_rows}</table><p>Matricas pozīcijas ārpus diagonāles rāda biežāk jauktās “dvīņu zīmes”.</p></section>
<section id="fig7"><h2>7. att. Filtru redze</h2><img src="feature_maps.png" alt="Filtru redze"><p>Pirmā konvolūcijas slāņa filtri reaģē uz zīmes malām, krāsu pārejām un kontrastiem.</p></section>
<section id="fig8"><h2>8. att. Pārliecinātākās kļūdas</h2><img src="confident_errors.png" alt="Pārliecinātākās kļūdas"><table><tr><th>Īstā klase</th><th>Minējums</th><th>Uzticība</th></tr>{error_rows}</table><p>Softmax pārliecība nav pareizības garantija; kļūdas bieži saistītas ar tumšu attēlu, izplūdumu vai līdzīgām zīmēm.</p></section>
</body></html>"""
    (REPORT_DIR / "report.html").write_text(html_text, encoding="utf-8")
    print(f"Testa accuracy: {accuracy:.2%}")
    print(f"Testa macro F1: {macro_f1:.4f}")
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
