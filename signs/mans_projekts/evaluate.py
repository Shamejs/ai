"""Gala testa novērtējums un HTML atskaites izveide."""
import html,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import accuracy_score,confusion_matrix,f1_score
from mans_projekts_signs import *


def save(fig,name): REPORT_DIR.mkdir(parents=True,exist_ok=True); fig.savefig(REPORT_DIR/name,dpi=140,bbox_inches="tight"); plt.close(fig)


def plot_counts(train_df):
    counts=train_df["ClassId"].value_counts().sort_index(); fig,ax=plt.subplots(figsize=(12,4))
    ax.bar(counts.index,counts.values,color="#3977ad"); ax.set(title="Attēlu skaits klasē",xlabel="ClassId",ylabel="attēlu skaits"); ax.set_xticks(range(NUM_CLASSES)); ax.grid(axis="y",alpha=.25); save(fig,"class_sizes.png")


def plot_confusion(labels,predicted):
    matrix=confusion_matrix(labels,predicted,labels=range(NUM_CLASSES)); fig,ax=plt.subplots(figsize=(9,8)); image=ax.imshow(matrix,cmap="Blues",norm="log" if matrix.max()>1 else None)
    ax.set(title="Kļūdu matrica",xlabel="prognozētā klase",ylabel="īstā klase"); ax.set_xticks(range(NUM_CLASSES)); ax.set_yticks(range(NUM_CLASSES)); ax.tick_params(labelsize=6); fig.colorbar(image,ax=ax); save(fig,"confusion_matrix.png")


def plot_predictions(test_df,probs,labels):
    predicted=probs.argmax(axis=1); wrong=np.flatnonzero(predicted!=labels); rng=np.random.default_rng(42); picks=list(rng.choice(len(test_df),16,replace=False))
    if len(wrong): picks[0]=int(wrong[np.argmax(probs[wrong,predicted[wrong]])])
    fig,axes=plt.subplots(4,4,figsize=(12,12))
    for ax,index in zip(axes.flat,picks):
        row=test_df.iloc[index]; true=int(labels[index]); guess=int(predicted[index]); ax.imshow(load_image(row,96)); ax.set_title(f"īstā: {CLASS_NAMES[true]}\nminējums: {CLASS_NAMES[guess]}\n{probs[index,guess]:.0%}",fontsize=7)
        for edge in ax.spines.values(): edge.set_visible(True); edge.set_edgecolor("#168341" if true==guess else "#c62828"); edge.set_linewidth(3)
        ax.set_xticks([]); ax.set_yticks([])
    fig.suptitle("Testa zīmju minējumi"); save(fig,"test_predictions.png")


def plot_features(model,test_df,device,mean,std):
    row=test_df[test_df["ClassId"]==14].iloc[0]; image=load_image(row,32); tensor=torch.from_numpy(image.copy()).float().div_(255).permute(2,0,1).unsqueeze(0)
    tensor=(tensor.to(device)-mean.view(1,3,1,1))/std.view(1,3,1,1); model.eval()
    with torch.no_grad(): maps=model.first_layer_maps(tensor)[0].cpu()
    chosen=torch.argsort(maps.flatten(1).var(dim=1),descending=True)[:8]; fig,axes=plt.subplots(1,9,figsize=(13,2.2)); axes[0].imshow(image); axes[0].set_title("STOP",fontsize=8)
    for ax,index in zip(axes[1:],chosen): ax.imshow(maps[index],cmap="gray"); ax.set_title(f"filtrs {int(index)}",fontsize=8)
    for ax in axes: ax.set_xticks([]); ax.set_yticks([])
    save(fig,"feature_maps.png")


def plot_curves(history):
    rows=history["final"]["history"]; epochs=[x["epoch"] for x in rows]; fig,axes=plt.subplots(1,2,figsize=(11,4))
    axes[0].plot(epochs,[x["train_loss"] for x in rows],marker="o",label="treniņš"); axes[0].plot(epochs,[x["val_loss"] for x in rows],marker="o",label="validācija"); axes[0].set_title("Loss")
    axes[1].plot(epochs,[x["train_acc"] for x in rows],marker="o",label="treniņš"); axes[1].plot(epochs,[x["val_acc"] for x in rows],marker="o",label="validācija"); axes[1].set_title("Accuracy")
    for ax in axes: ax.set_xlabel("epoha"); ax.grid(alpha=.25); ax.legend()
    fig.tight_layout(); save(fig,"training_curves.png")


def main():
    REPORT_DIR.mkdir(parents=True,exist_ok=True); device=get_device(); train_df,test_df=get_gtsrb_data(); checkpoint=torch.load(WEIGHTS_PATH,map_location=device)
    config=checkpoint["config"]; mean,std=checkpoint["mean"].to(device),checkpoint["std"].to(device)
    model=GTSRBCNN(dropout=config.get("dropout",.25),batch_norm=config.get("batch_norm",True)).to(device); model.load_state_dict(checkpoint["state_dict"])
    test_images=load_images(test_df,32,False); labels=test_df["ClassId"].to_numpy(); probs=predict(model,test_images,mean,std,device); predicted=probs.argmax(axis=1)
    accuracy=accuracy_score(labels,predicted); macro_f1=f1_score(labels,predicted,average="macro")
    plot_counts(train_df); plot_confusion(labels,predicted); plot_predictions(test_df,probs,labels); plot_features(model,test_df,device,mean,std)
    history=json.loads(HISTORY_PATH.read_text(encoding="utf-8")); plot_curves(history)
    rows="".join(f"<tr><td>{html.escape(x['id'])}</td><td>{html.escape(x['title'])}</td><td>{x['val_acc']:.2%}</td></tr>" for x in history["experiments"])
    text=f'''<!doctype html><html lang="lv"><meta charset="utf-8"><title>GTSRB atskaite</title>
<style>body{{font-family:Segoe UI,Arial;max-width:1100px;margin:auto;padding:24px}}img{{max-width:100%}}nav a{{margin-right:16px}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:6px}}section{{margin-bottom:30px}}</style>
<h1>Ceļa zīmju atpazīšana — GTSRB</h1>
<nav><a href="#1">1. Dati</a><a href="#2">2. Eksperimenti</a><a href="#3">3. Rezultāti</a><a href="#4">4. Kļūdu matrica</a><a href="#5">5. Filtru redze</a><a href="#6">6. Līknes</a></nav>
<section id="1"><h2>1. att. — Klašu izplatījums</h2><img src="class_sizes.png"><p>Klases nav līdzsvarotas.</p></section>
<section id="2"><h2>2. att. — Eksperimenti</h2><table><tr><th>ID</th><th>Variants</th><th>Validācijas accuracy</th></tr>{rows}</table></section>
<section id="3"><h2>3. att. — Testa zīmju minējumi</h2><img src="test_predictions.png"><p>Zaļš rāmis — pareizi, sarkans — kļūda.</p><p><b>Accuracy:</b> {accuracy:.2%}; <b>macro F1:</b> {macro_f1:.4f}; mērķis ≥95%: {'sasniegts' if accuracy>=.95 else 'nesasniegts'}.</p></section>
<section id="4"><h2>4. att. — Kļūdu matrica</h2><img src="confusion_matrix.png"><p>Ārpus diagonāles redzamās pozīcijas rāda biežāk jauktās klases.</p></section>
<section id="5"><h2>5. att. — Pirmā slāņa filtri</h2><img src="feature_maps.png"><p>Filtri reaģē uz malu, krāsu pāreju un formas rakstiem.</p></section>
<section id="6"><h2>6. att. — Treniņa līknes</h2><img src="training_curves.png"><p>Līknes parāda treniņa un validācijas loss un accuracy katrā epohā.</p></section>
</html>'''
    (REPORT_DIR/"report.html").write_text(text,encoding="utf-8"); print(f"Testa accuracy: {accuracy:.2%}"); print(f"Testa macro F1: {macro_f1:.4f}"); print(f"Atskaite: {REPORT_DIR/'report.html'}")

if __name__=="__main__": main()
