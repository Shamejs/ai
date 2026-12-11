"""Evaluate the saved model once on the test set and generate the HTML report."""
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

from karlis_signs import (
    CLASS_NAMES, HISTORY_PATH, NUM_CLASSES, REPORT_DIR, WEIGHTS_PATH,
    build_model, get_device, get_gtsrb_data, load_image, load_images, predict,
)


def _save(fig, filename):
    fig.savefig(REPORT_DIR / filename, dpi=140, bbox_inches="tight")
    plt.close(fig)


def _readable(name, limit=26):
    return name if len(name) <= limit else name[:limit - 1] + "…"


def _plot_samples(train_df):
    rng = np.random.default_rng(42)
    fig, axes = plt.subplots(5, 9, figsize=(13, 6))
    for class_id, axis in enumerate(axes.flat[:NUM_CLASSES]):
        rows = train_df[train_df["ClassId"] == class_id]
        chosen = rows.iloc[rng.choice(len(rows), min(3, len(rows)), replace=False)]
        tile = np.concatenate([
            load_image(row, 42) for row in chosen.to_dict("records")
        ], axis=1)
        axis.imshow(tile)
        axis.set_title(f"{class_id}: {_readable(CLASS_NAMES[class_id], 18)}", fontsize=7)
        axis.axis("off")
    for axis in axes.flat[NUM_CLASSES:]:
        axis.axis("off")
    fig.suptitle("Trīs treniņa attēlu piemēri no katras klases")
    _save(fig, "class_examples.png")


def _plot_counts(train_df):
    counts = train_df["ClassId"].value_counts().sort_index()
    fig, axis = plt.subplots(figsize=(12, 4))
    axis.bar(counts.index, counts.values, color="#2878b5")
    axis.set(title="Treniņa attēlu skaits katrā klasē", xlabel="ClassId", ylabel="attēlu skaits")
    axis.set_xticks(range(NUM_CLASSES))
    axis.tick_params(axis="x", labelsize=7)
    axis.grid(axis="y", alpha=0.25)
    _save(fig, "class_sizes.png")
    return int(counts.min()), int(counts.max())


def _plot_curves(history):
    epochs = [item["epoch"] for item in history]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for axis, key, title in (
        (axes[0], "loss", "Loss"),
        (axes[1], "acc", "Accuracy"),
    ):
        axis.plot(epochs, [item[f"train_{key}"] for item in history],
                  marker="o", label="treniņš")
        axis.plot(epochs, [item[f"val_{key}"] for item in history],
                  marker="o", label="validācija")
        axis.set(title=title, xlabel="epoha")
        axis.legend()
        axis.grid(alpha=0.25)
    marker = _overfit_epoch(history)
    for axis in axes:
        axis.axvline(marker, color="#b44343", linestyle="--", label="pārmācīšanās sākums")
    axes[0].annotate(
        f"iespējamā pārmācīšanās: {marker}. epoha",
        xy=(marker, history[marker - 1]["val_loss"]),
        xytext=(8, 15), textcoords="offset points", fontsize=8,
    )
    fig.suptitle("Gala modeļa apmācības un validācijas līknes")
    _save(fig, "training_curves.png")
    return marker


def _overfit_epoch(history):
    if len(history) < 3:
        return history[-1]["epoch"]
    best_loss = min(item["val_loss"] for item in history)
    for item in history:
        if item["val_loss"] <= best_loss * 1.2:
            return item["epoch"]
    return history[-1]["epoch"]


def _plot_experiments(experiments):
    fig, axis = plt.subplots(figsize=(9, 4))
    names = [f"{item['id']} {item['title']}" for item in experiments]
    values = [item["val_acc"] * 100 for item in experiments]
    axis.barh(names, values, color="#3787bb")
    axis.invert_yaxis()
    axis.set(xlabel="labākā validācijas accuracy (%)", xlim=(0, 100))
    axis.grid(axis="x", alpha=0.25)
    for index, value in enumerate(values):
        axis.text(min(value + 0.4, 97), index, f"{value:.2f}%", va="center", fontsize=8)
    _save(fig, "experiments.png")


def _choose_grid(test_df, images, labels, probabilities):
    predicted = probabilities.argmax(axis=1)
    gray = images.astype(np.float32) @ np.asarray([0.299, 0.587, 0.114], dtype=np.float32)
    brightness = gray.mean(axis=(1, 2))
    laplace = (
        -4 * gray[:, 1:-1, 1:-1] + gray[:, :-2, 1:-1] + gray[:, 2:, 1:-1]
        + gray[:, 1:-1, :-2] + gray[:, 1:-1, 2:]
    )
    sharpness = laplace.var(axis=(1, 2))
    width = (test_df["Roi.X2"] - test_df["Roi.X1"] + 1).to_numpy()
    height = (test_df["Roi.Y2"] - test_df["Roi.Y1"] + 1).to_numpy()
    slant = np.abs(np.log(np.maximum(width, 1) / np.maximum(height, 1)))
    selected = []
    used = set()
    wrong = np.flatnonzero(predicted != labels)
    for label, scores in (
        ("tumšs", brightness),
        ("izplūdis", sharpness),
        ("slīps", -slant),
    ):
        pool = [int(i) for i in np.argsort(scores) if int(i) not in used]
        for index in pool[:3]:
            selected.append((index, label))
            used.add(index)
    for index in wrong[np.argsort(-probabilities[wrong, predicted[wrong]])][:3]:
        if int(index) not in used:
            selected.append((int(index), "kļūda"))
            used.add(int(index))
        if len([item for item in selected if item[1] == "kļūda"]) == 3:
            break
    rng = np.random.default_rng(42)
    rest = np.asarray([i for i in range(len(test_df)) if i not in used])
    for index in rng.choice(rest, size=16 - len(selected), replace=False):
        selected.append((int(index), "piemērs"))
    return selected[:16], brightness, sharpness


def _plot_predictions(test_df, probabilities, labels, picks):
    fig, axes = plt.subplots(4, 4, figsize=(12, 14))
    for axis, (index, tag) in zip(axes.flat, picks):
        row = test_df.iloc[index]
        axis.imshow(load_image(row, 96))
        guess = int(probabilities[index].argmax())
        correct = guess == int(labels[index])
        for edge in axis.spines.values():
            edge.set_visible(True)
            edge.set_color("#168341" if correct else "#c62828")
            edge.set_linewidth(3)
        top = np.argsort(probabilities[index])[-2:][::-1]
        axis.set_title(
            f"{tag} · īstā: {_readable(CLASS_NAMES[int(labels[index])], 16)}",
            fontsize=6.5, loc="left",
        )
        axis.set_xlabel("\n".join(
            f"{_readable(CLASS_NAMES[int(class_id)], 16)}: {probabilities[index][class_id]:.0%}"
            for class_id in top
        ), fontsize=6)
        axis.set_xticks([])
        axis.set_yticks([])
    fig.suptitle("Testa zīmju minējumi (zaļš — pareizi, sarkans — kļūdaini)")
    fig.tight_layout(rect=(0, 0.01, 1, 0.97), h_pad=2.5, w_pad=1.5)
    _save(fig, "test_predictions.png")


def _plot_confusion(labels, predicted):
    matrix = confusion_matrix(labels, predicted, labels=range(NUM_CLASSES))
    off_diagonal = matrix.copy()
    np.fill_diagonal(off_diagonal, 0)
    pairs = sorted(
        ((int(off_diagonal[true, guess]), int(true), int(guess))
         for true, guess in zip(*np.nonzero(off_diagonal))),
        reverse=True,
    )[:5]
    fig, axis = plt.subplots(figsize=(9, 8))
    image = axis.imshow(matrix, cmap="Blues", norm="log" if matrix.max() > 1 else None)
    axis.set(title="Testa kopas kļūdu matrica", xlabel="prognozētā klase", ylabel="īstā klase")
    axis.set_xticks(range(NUM_CLASSES))
    axis.set_yticks(range(NUM_CLASSES))
    axis.tick_params(axis="both", labelsize=6)
    fig.colorbar(image, ax=axis, label="attēlu skaits (logaritmiska krāsu skala)")
    _save(fig, "confusion_matrix.png")
    return pairs


def _filter_description(weights, index):
    spatial = weights[index].sum(dim=0)
    horizontal = (spatial[:, -1].sum() - spatial[:, 0].sum()).item()
    vertical = (spatial[-1, :].sum() - spatial[0, :].sum()).item()
    if abs(horizontal) > 1.5 * abs(vertical):
        return "reaģē uz vertikālām malu pārejām"
    if abs(vertical) > 1.5 * abs(horizontal):
        return "reaģē uz horizontālām malu pārejām"
    return "reaģē uz krāsu vai slīpu malu rakstiem"


def _plot_feature_maps(model, test_df, config, device, mean, std):
    stop_rows = test_df[test_df["ClassId"] == 14]
    row = stop_rows.iloc[0]
    image = load_image(row, config.get("size", 32), bool(config.get("roi")))
    tensor = torch.from_numpy(image.copy()).float().div_(255).permute(2, 0, 1).unsqueeze(0)
    tensor = (tensor.to(device) - mean) / std
    model.eval()
    with torch.no_grad():
        maps = model.first_layer_maps(tensor)[0].cpu()
    selected = torch.argsort(maps.flatten(1).var(dim=1), descending=True)[:8].tolist()
    fig, axes = plt.subplots(1, 9, figsize=(13, 2))
    axes[0].imshow(image)
    axes[0].set_title("STOP ievade", fontsize=8)
    for axis, index in zip(axes[1:], selected):
        axis.imshow(maps[index], cmap="gray")
        axis.set_title(f"filtrs {index}", fontsize=8)
    for axis in axes:
        axis.set_xticks([])
        axis.set_yticks([])
    fig.suptitle("Pirmā Conv2D slāņa feature maps")
    _save(fig, "feature_maps.png")
    weights = model.features[0].weight.detach().cpu()
    return [(int(index), _filter_description(weights, int(index))) for index in selected]


def _error_reason(brightness, sharpness, index, true_class, predicted_class):
    traits = []
    if brightness[index] < 75:
        traits.append("attēls ir tumšs")
    if sharpness[index] < np.median(sharpness):
        traits.append("attēls ir salīdzinoši izplūdis")
    if true_class in (0, 1, 2, 3, 4, 5, 7, 8) and predicted_class in (0, 1, 2, 3, 4, 5, 7, 8):
        traits.append("līdzīgas apaļās ātruma ierobežojuma zīmes atšķiras ar cipariem")
    if not traits:
        traits.append("zīmē ir mazs simbols vai detaļa, ko samazināšana līdz 32×32 var aizsegt")
    return "; ".join(traits).capitalize() + "."


def _plot_errors(test_df, probabilities, labels, brightness, sharpness):
    predicted = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    wrong = np.flatnonzero(predicted != labels)
    worst = wrong[np.argsort(-confidence[wrong])[:3]]
    if len(worst) < 3:
        raise RuntimeError(
            f"Testa kopā atrastas tikai {len(worst)} kļūdas; "
            "nevar izveidot noteikumos prasīto trīs kļūdu analīzi."
        )
    fig, axes = plt.subplots(1, 3, figsize=(10, 4))
    notes = []
    for axis, index in zip(axes, worst):
        row = test_df.iloc[index]
        true_class, guess = int(labels[index]), int(predicted[index])
        axis.imshow(load_image(row, 128))
        axis.set_title(
            f"īstā: {_readable(CLASS_NAMES[true_class], 20)}\n"
            f"minējums: {_readable(CLASS_NAMES[guess], 20)} ({confidence[index]:.1%})",
            fontsize=8,
        )
        axis.axis("off")
        notes.append({
            "index": int(index),
            "true": true_class,
            "predicted": guess,
            "confidence": float(confidence[index]),
            "reason": _error_reason(brightness, sharpness, index, true_class, guess),
        })
    fig.suptitle("Trīs kļūdainie minējumi ar lielāko pārliecību")
    _save(fig, "confident_errors.png")
    return notes


def _write_report(metrics, counts, overfit, pairs, filters, errors, experiments):
    figures = [
        ("1", "Klašu piemēri", "class_examples.png",
         "Katrā klasē parādīti trīs dažādi treniņa attēli; vienas zīmes izskats mainās apgaismojuma un leņķa dēļ."),
        ("2", "Klašu lielums", "class_sizes.png",
         f"Treniņa klašu skaits svārstās no {counts[0]} līdz {counts[1]}, tādēļ kopas nav līdzsvarotas."),
        ("3", "Treniņa līknes", "training_curves.png",
         f"Ar vertikālo svītru atzīmēta iespējamā pārmācīšanās sākuma epoha ({overfit}); atlasot svarus, izmantota validācija."),
        ("4", "Eksperimentu salīdzinājums", "experiments.png",
         "Modeļa variantus salīdzina pēc validācijas accuracy; testa kopa modeļa izvēlē netiek izmantota."),
        ("5", "Testa minējumu režģis", "test_predictions.png",
         "Redzami arī tumši, izplūduši un slīpi testa attēli; rāmis norāda, vai prognoze ir pareiza."),
        ("6", "Kļūdu matrica", "confusion_matrix.png",
         "Spilgtākās ārpus diagonāles esošās šūnas rāda biežāk sajauktās klases."),
        ("7", "Filtru redze", "feature_maps.png",
         "Pirmā konvolūcijas slāņa aktivācijas izceļ attēla lokālās malas un kontrasta rakstus."),
        ("8", "Pārliecinātākās kļūdas", "confident_errors.png",
         "Softmax pārliecība nav garantija, ka prognoze ir pareiza; apskatīti trīs pārliecinātākie testa kļūdu gadījumi."),
    ]
    index = "".join(
        f'<li><a href="#fig{number}">{number}. att. {html.escape(title)}</a></li>'
        for number, title, _, _ in figures
    )
    body = []
    for number, title, filename, conclusion in figures:
        body.append(
            f'<section id="fig{number}"><h2>{number}. att. {html.escape(title)}</h2>'
            f'<img src="{filename}" alt="{html.escape(title)}">'
            f'<p>{html.escape(conclusion)}</p></section>'
        )
    experiment_rows = "".join(
        f"<tr><td>{html.escape(item['id'])}</td><td>{html.escape(item['title'])}</td>"
        f"<td>{html.escape(item['note'])}</td><td>{item['val_acc']:.2%}</td></tr>"
        for item in experiments
    )
    pair_rows = "".join(
        f"<tr><td>{html.escape(CLASS_NAMES[true])}</td>"
        f"<td>{html.escape(CLASS_NAMES[pred])}</td><td>{count}</td></tr>"
        for count, true, pred in pairs
    )
    error_rows = "".join(
        f"<tr><td>{html.escape(CLASS_NAMES[item['true']])}</td>"
        f"<td>{html.escape(CLASS_NAMES[item['predicted']])}</td>"
        f"<td>{item['confidence']:.1%}</td><td>{html.escape(item['reason'])}</td></tr>"
        for item in errors
    )
    filters_text = ", ".join(
        f"filtrs {index}: {html.escape(description)}" for index, description in filters[:4]
    )
    document = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>GTSRB ceļa zīmju atpazīšana — atskaite</title>
<style>
body{{font:16px/1.55 Segoe UI,Arial,sans-serif;max-width:1050px;margin:2rem auto;padding:0 1rem;color:#20242a}}
img{{display:block;max-width:100%;height:auto;margin:1rem auto}}section{{padding:1rem 0;border-top:1px solid #ddd}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}td,th{{border:1px solid #ccc;padding:.4rem;text-align:left}}
a{{color:#1769aa}}.metric{{font-size:1.15rem;font-weight:600}}
</style></head><body>
<h1>Ceļa zīmju atpazīšana ar CNN (GTSRB)</h1>
<p class="metric">Testa accuracy: {metrics['accuracy']:.2%} · macro F1: {metrics['macro_f1']:.4f}
({metrics['test_count']} attēli)</p>
<p>Modelis ir konvolūciju tīkls, kas trenēts no nulles. Datu dalīšana validācijai notika pa zīmju
fotografēšanas sērijām ar seed=42. Eksperimentu atlase balstījās tikai uz validācijas kopu;
testa kopa izmantota tikai šim gala vērtējumam.</p>
<p>Klašu attēlu paraugus un sadalījumu skat. 1. un 2. att.; apmācības līknes un variantu
salīdzinājumu — 3. un 4. att.; testa minējumus, sajauktās klases, filtrus un pārliecinātākās
kļūdas — 5.–8. att.</p>
<h2>Satura rādītājs</h2><ol>{index}</ol>
<h2>Eksperimentu rezultāti</h2><table><thead><tr><th>ID</th><th>Variants</th>
<th>Izmaiņa</th><th>Validācijas accuracy</th></tr></thead><tbody>{experiment_rows}</tbody></table>
<p>Biežāk jauktās zīmju klases:</p><table><thead><tr><th>Īstā klase</th><th>Prognoze</th>
<th>Skaits</th></tr></thead><tbody>{pair_rows}</tbody></table>
<p>Filtru novērojumi: {filters_text}.</p>
<p>Trīs pārliecinātākās kļūdas:</p><table><thead><tr><th>Īstā klase</th><th>Prognoze</th>
<th>Pārliecība</th><th>Iespējamais skaidrojums</th></tr></thead><tbody>{error_rows}</tbody></table>
{''.join(body)}
<p>Attēli tiek ielādēti ar relatīviem ceļiem, tāpēc atskaite darbojas arī pēc mapes pārvietošanas.</p>
</body></html>"""
    (REPORT_DIR / "report.html").write_text(document, encoding="utf-8")


def _update_readme(metrics, history_data, pairs, errors):
    readme = HERE / "README.md"
    text = readme.read_text(encoding="utf-8")
    start_marker = "<!-- GENERATED_RESULTS_START -->"
    end_marker = "<!-- GENERATED_RESULTS_END -->"
    if start_marker not in text or end_marker not in text:
        raise RuntimeError("README.md trūkst rezultātu sadaļas marķieru.")
    experiments = history_data["experiments"]
    table = [
        "| Variants | Izmaiņa | Validācijas accuracy | Lēmums |",
        "|---|---|---:|---|",
    ]
    for experiment in experiments:
        best = experiment["val_acc"]
        kept = best == max(item["val_acc"] for item in experiments)
        table.append(
            f"| {experiment['id']} | {experiment['note']} | {best:.2%} | "
            f"{'izvēlēts' if kept else 'salīdzināts'} |"
        )
    final = history_data["final"]
    lines = [
        f"**Testa accuracy:** {metrics['accuracy']:.2%}  ",
        f"**Testa macro F1:** {metrics['macro_f1']:.4f}  ",
        f"**Validācijas accuracy:** {final['val_acc']:.2%} (labākā epoha {final['best_epoch']})  ",
        f"**Mērķis ≥95%:** {'sasniegts' if metrics['accuracy'] >= 0.95 else 'nav sasniegts'}",
        "",
        *table,
        "",
        "Biežāk sajauktās testa klases:",
        "",
        "| Īstā klase | Prognoze | Attēli |",
        "|---|---|---:|",
    ]
    lines.extend(
        f"| {CLASS_NAMES[true]} | {CLASS_NAMES[pred]} | {count} |"
        for count, true, pred in pairs[:5]
    )
    lines.extend(("", "Trīs pārliecinātākās kļūdas:", "",
                  "| Īstā klase | Prognoze | Pārliecība | Iespējamais skaidrojums |",
                  "|---|---|---:|---|"))
    lines.extend(
        f"| {CLASS_NAMES[item['true']]} | {CLASS_NAMES[item['predicted']]} | "
        f"{item['confidence']:.1%} | {item['reason']} |"
        for item in errors
    )
    generated = "\n".join(lines)
    before, remainder = text.split(start_marker, 1)
    _, after = remainder.split(end_marker, 1)
    readme.write_text(
        before + start_marker + "\n" + generated + "\n" + end_marker + after,
        encoding="utf-8",
    )


def main():
    if not WEIGHTS_PATH.exists() or not HISTORY_PATH.exists():
        raise FileNotFoundError("Vispirms palaid signs/Karlis/train.py, lai izveidotu modeli un vēsturi.")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    device = get_device()
    checkpoint = torch.load(WEIGHTS_PATH, map_location=device, weights_only=True)
    history_data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    train_df, test_df = get_gtsrb_data()
    model = build_model(checkpoint["config"]).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    mean, std = checkpoint["mean"].to(device), checkpoint["std"].to(device)
    test_images = load_images(
        test_df,
        checkpoint["config"].get("size", 32),
        bool(checkpoint["config"].get("roi", False)),
    )
    logits = predict(model, test_images, mean, std, device)
    probabilities = torch.softmax(torch.from_numpy(logits), dim=1).numpy()
    labels = test_df["ClassId"].to_numpy()
    predicted = probabilities.argmax(axis=1)
    metrics = {
        "accuracy": float(accuracy_score(labels, predicted)),
        "macro_f1": float(f1_score(labels, predicted, average="macro")),
        "test_count": len(labels),
    }

    _plot_samples(train_df)
    class_limits = _plot_counts(train_df)
    overfit = _plot_curves(history_data["final"]["history"])
    experiments = history_data["experiments"]
    _plot_experiments(experiments)
    picks, brightness, sharpness = _choose_grid(test_df, test_images, labels, probabilities)
    _plot_predictions(test_df, probabilities, labels, picks)
    twin_pairs = _plot_confusion(labels, predicted)
    filters = _plot_feature_maps(
        model, test_df, history_data["final"]["config"], device, mean, std
    )
    errors = _plot_errors(test_df, probabilities, labels, brightness, sharpness)
    _write_report(metrics, class_limits, overfit, twin_pairs, filters, errors, experiments)
    _update_readme(metrics, history_data, twin_pairs, errors)
    results = {
        **metrics,
        "validation_accuracy": history_data["final"]["val_acc"],
        "best_epoch": history_data["final"]["best_epoch"],
        "confident_errors": errors,
        "top_confusions": twin_pairs,
    }
    (REPORT_DIR / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"Testa accuracy: {metrics['accuracy']:.2%}; macro F1: {metrics['macro_f1']:.4f}"
    )
    print(f"Atskaite izveidota: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
