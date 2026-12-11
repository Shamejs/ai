"""Desktop aplikācija IMDb sentimenta klasifikatora demonstrēšanai."""

from __future__ import annotations

import json
import re
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from pathlib import Path
import webbrowser
from datetime import datetime

import joblib
from PIL import Image, ImageTk

from classifier import clean_text, predict_with_context

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "model.joblib"
RESULTS_PATH = HERE / "results.json"
OUTPUT_DIR = HERE / "output"
HISTORY_PATH = HERE / "saved_reviews.json"

COLORS = {
    "bg": "#0b0b0b", "panel": "#171717", "panel2": "#232323",
    "surface": "#2b2b2b", "text": "#f5f5f5", "muted": "#b3b3b3",
    "gold": "#f5c518", "gold2": "#e4b80f", "positive": "#57d68d",
    "negative": "#f08080", "border": "#3a3a3a", "blue": "#5799ef",
    "accent": "#f5c518",
}

POSITIVE_CONTEXT = (
    "masterpiece", "excellent", "brilliant", "amazing", "wonderful", "great",
    "favorite", "must watch", "worth watching", "best", "beautiful", "perfect",
    "love", "loved", "enjoyed", "entertaining", "funny", "touching", "recommend",
)
NEGATIVE_CONTEXT = (
    "terrible", "awful", "horrible", "boring", "dull", "worst", "waste",
    "disappointing", "disappointed", "hate", "hated", "poor", "ridiculous",
    "pointless", "unwatchable", "unfunny", "annoying", "didn't like", "did not like",
)
NEGATIONS = ("not", "never", "no", "hardly", "barely", "don't", "doesn't", "didn't", "isn't")
CONTRASTS = ("but", "however", "although", "yet", "unfortunately", "despite")
INTENSIFIERS = ("very", "really", "extremely", "absolutely", "completely", "totally")


def context_adjustment(text: str) -> tuple[float, list[str]]:
    """Simple phrase and negation analysis used as a transparent supplement to ML."""
    lower = clean_text(text)
    sentences = [part.strip() for part in re.split(r"[.!?]+", lower) if part.strip()]
    score = 0.0
    evidence: list[str] = []

    for sentence in sentences:
        sentence_weight = 1.25 if sentence == sentences[-1] else 1.0
        words = sentence.split()
        for phrase in POSITIVE_CONTEXT:
            if phrase in sentence:
                first = phrase.split()[0]
                position = words.index(first) if first in words else -1
                preceding = words[max(0, position - 3):position] if position >= 0 else []
                weight = -0.24 if any(word in NEGATIONS for word in preceding) else 0.24
                score += weight * sentence_weight
                evidence.append(f"{phrase}: {'negatīvs konteksts' if weight < 0 else 'pozitīvs konteksts'}")
        for phrase in NEGATIVE_CONTEXT:
            if phrase in sentence:
                first = phrase.split()[0]
                position = words.index(first) if first in words else -1
                preceding = words[max(0, position - 3):position] if position >= 0 else []
                weight = 0.24 if any(word in NEGATIONS for word in preceding) else -0.24
                score += weight * sentence_weight
                evidence.append(f"{phrase}: {'pozitīvs konteksts' if weight > 0 else 'negatīvs konteksts'}")
        for marker in CONTRASTS:
            if re.search(rf"\b{re.escape(marker)}\b", sentence):
                score -= 0.04
                evidence.append(f"{marker}: konteksta maiņa")

    return max(-0.55, min(0.55, score)), evidence[:12]


def rating_from_probability(probability: float) -> float:
    """Convert positive probability to an IMDb-style 1–10 user rating."""
    return round(1.0 + (9.0 * probability), 1)


class SentimentApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("IMDb Review Analyzer")
        self.root.geometry("1280x820")
        self.root.minsize(900, 620)
        self.root.configure(bg=COLORS["bg"])

        self.model = None
        self.results = {}
        self.image_refs: list[ImageTk.PhotoImage] = []
        self.last_analysis = {}
        self._load_data()
        self._configure_styles()
        self._build_layout()

    def _load_data(self) -> None:
        if not MODEL_PATH.exists():
            messagebox.showwarning(
                "Modelis nav atrasts",
                "Vispirms palaid classifier.py, lai apmācītu modeli.",
            )
        else:
            self.model = joblib.load(MODEL_PATH)
        if RESULTS_PATH.exists():
            self.results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Card.TFrame", background=COLORS["panel"])
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
        style.configure("Card.TLabel", background=COLORS["panel"], foreground=COLORS["text"])
        style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=("Segoe UI", 24, "bold"))
        style.configure("Subtitle.TLabel", background=COLORS["bg"], foreground=COLORS["muted"], font=("Segoe UI", 10))
        style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", background=COLORS["panel2"], foreground=COLORS["text"], padding=(18, 10), font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", COLORS["gold"])], foreground=[("selected", "#111111")])

    def _build_layout(self) -> None:
        header = tk.Frame(self.root, bg=COLORS["bg"], height=74)
        header.pack(fill="x", padx=24, pady=(10, 8))
        tk.Label(header, text="IMDb", bg=COLORS["gold"], fg="#111111", font=("Segoe UI", 20, "bold"), padx=10, pady=3).pack(side="left", pady=8)
        tk.Label(header, text="  Review Analyzer", bg=COLORS["bg"], fg=COLORS["text"], font=("Segoe UI", 20, "bold")).pack(side="left", pady=8)
        tk.Label(header, text="AI sentimenta analīze", bg=COLORS["bg"], fg=COLORS["muted"], font=("Segoe UI", 10)).pack(side="right", pady=18)

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=18, pady=(4, 18))
        self.predict_tab = ttk.Frame(notebook)
        self.results_tab = ttk.Frame(notebook)
        self.graph_tab = ttk.Frame(notebook)
        notebook.add(self.predict_tab, text="  Prognoze  ")
        notebook.add(self.results_tab, text="  Rezultāti  ")
        notebook.add(self.graph_tab, text="  Grafiki  ")

        self._build_predict_tab()
        self._build_results_tab()
        self._build_graph_tab()

    def _build_predict_tab(self) -> None:
        left = ttk.Frame(self.predict_tab, style="Card.TFrame", padding=18)
        left.pack(side="left", fill="both", expand=True, padx=(8, 7), pady=8)

        ttk.Label(left, text="Filmas nosaukums", style="Card.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.movie_title = tk.Entry(left, bg=COLORS["surface"], fg=COLORS["text"], insertbackground=COLORS["text"], relief="flat", font=("Segoe UI", 11))
        self.movie_title.pack(fill="x", pady=(6, 12), ipady=7)

        ttk.Label(left, text="Filmas atsauksme", style="Card.TLabel", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.review_text = tk.Text(left, height=12, wrap="word", bg=COLORS["surface"], fg=COLORS["text"], insertbackground=COLORS["text"], relief="flat", font=("Segoe UI", 11), padx=12, pady=12)
        self.review_text.pack(fill="both", expand=True, pady=(10, 12))

        button_row = ttk.Frame(left, style="Card.TFrame")
        button_row.pack(fill="x")
        analyze = tk.Button(button_row, text="Analizēt atsauksmi", command=self.analyze_review,
                            bg=COLORS["accent"], fg="#07111f", activebackground="#7dd3fc",
                            relief="flat", padx=16, pady=9, font=("Segoe UI", 10, "bold"), cursor="hand2")
        analyze.pack(side="left")
        clear = tk.Button(button_row, text="Notīrīt", command=lambda: (self.review_text.delete("1.0", "end"), self.movie_title.delete(0, "end")),
                          bg=COLORS["panel2"], fg=COLORS["text"], relief="flat", padx=14, pady=9,
                          font=("Segoe UI", 10), cursor="hand2")
        clear.pack(side="left", padx=8)
        save = tk.Button(button_row, text="Saglabāt atsauksmi", command=self.save_review,
                         bg=COLORS["gold"], fg="#111111", relief="flat", padx=14, pady=9,
                         font=("Segoe UI", 10, "bold"), cursor="hand2")
        save.pack(side="right")
        history = tk.Button(button_row, text="Saglabātās atsauksmes", command=self.open_history_window,
                            bg=COLORS["panel2"], fg=COLORS["text"], relief="flat", padx=14, pady=9,
                            font=("Segoe UI", 10), cursor="hand2")
        history.pack(side="right", padx=8)

        right = ttk.Frame(self.predict_tab, style="Card.TFrame", padding=18)
        right.pack(side="right", fill="both", expand=True, padx=(7, 8), pady=8)
        ttk.Label(right, text="Rezultāts", style="Card.TLabel",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")

        self.result_label = tk.Label(right, text="Gaida atsauksmi", bg=COLORS["panel"], fg=COLORS["muted"],
                                     font=("Segoe UI", 18, "bold"), pady=16)
        self.result_label.pack(fill="x", pady=(12, 8))
        self.confidence_label = tk.Label(right, text="Pārliecība: —", bg=COLORS["panel"], fg=COLORS["text"],
                                         font=("Segoe UI", 11), pady=4)
        self.confidence_label.pack(fill="x")
        self.rating_scale_label = tk.Label(right, text="Vērtējums: — / 10", bg=COLORS["panel"], fg=COLORS["gold"], font=("Segoe UI", 14, "bold"), pady=8)
        self.rating_scale_label.pack(fill="x")

        self.positive_bar = ttk.Progressbar(right, length=300, maximum=100)
        self.positive_bar.pack(fill="x", pady=(18, 4))
        ttk.Label(right, text="Pozitīvā klase (1)", style="Card.TLabel", foreground=COLORS["muted"],
                  font=("Segoe UI", 9)).pack(anchor="w")
        self.negative_bar = ttk.Progressbar(right, length=300, maximum=100)
        self.negative_bar.pack(fill="x", pady=(12, 4))
        ttk.Label(right, text="Negatīvā klase (0)", style="Card.TLabel", foreground=COLORS["muted"],
                  font=("Segoe UI", 9)).pack(anchor="w")

        ttk.Label(right, text="Ietekmīgākie vārdi/frāzes", style="Card.TLabel",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(20, 8))
        self.features_text = tk.Text(right, height=7, wrap="word", bg=COLORS["surface"], fg=COLORS["text"],
                                     relief="flat", font=("Segoe UI", 10), padx=10, pady=8)
        self.features_text.pack(fill="both", expand=True)

    def analyze_review(self) -> None:
        text = self.review_text.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Trūkst atsauksmes", "Ievadi filmu atsauksmes tekstu.")
            return
        if self.model is None:
            messagebox.showerror("Modelis nav atrasts", "Pirmo reizi palaid: python classifier.py")
            return

        cleaned = clean_text(text)
        result = predict_with_context(self.model, text)
        positive_probability = result["probability"]
        negative_probability = 1.0 - positive_probability
        label = result["label"]
        rating = result["rating"]
        sentence_details = result["sentences"]

        title = self.movie_title.get().strip() or "Bez filmas nosaukuma"
        if label:
            name, color = "POZITĪVA (1)", COLORS["positive"]
            confidence = positive_probability
        else:
            name, color = "NEGATĪVA (0)", COLORS["negative"]
            confidence = negative_probability

        self.last_analysis = {
            "title": title,
            "review": text,
            "probability": positive_probability,
            "label": label,
            "confidence": confidence,
            "rating": rating,
        }
        if label:
            name, color = "POZITĪVA (1)", COLORS["positive"]
            confidence = positive_probability
        else:
            name, color = "NEGATĪVA (0)", COLORS["negative"]
            confidence = negative_probability

        self.result_label.config(text=f"{title}\n{name}\n★ {rating:.1f}/10", fg=color)
        self.confidence_label.config(text=f"Pārliecība: {confidence:.1%}  •  konteksta + ML")
        stars = "★" * min(10, max(1, round(rating))) + "☆" * (10 - min(10, max(1, round(rating))))
        self.rating_scale_label.config(text=f"{rating:.1f} / 10  {stars}")
        self.positive_bar["value"] = positive_probability * 100
        self.negative_bar["value"] = negative_probability * 100

        matrix = self.model[0].transform([cleaned])
        coefficients = self.model[-1].coef_[0]
        terms = self.model[0].get_feature_names_out()
        contributions = [(terms[i], matrix[0, i] * coefficients[i])
                         for i in matrix[0].indices]
        top = sorted(contributions, key=lambda item: abs(item[1]), reverse=True)[:8]
        self.features_text.delete("1.0", "end")
        self.features_text.insert("end", "ML / TF-IDF:\n")
        if top:
            for term, weight in top:
                direction = "pozitīvs" if weight > 0 else "negatīvs"
                self.features_text.insert("end", f"• {term}  ({weight:+.3f}, {direction})\n")
        else:
            self.features_text.insert("end", "• Nav atpazīta spēcīga TF-IDF pazīme.\n")
        self.features_text.insert("end", "\nKonteksts:\n")
        if sentence_details:
            for item in sentence_details:
                if item["text"].startswith("Explicit rating"):
                    self.features_text.insert("end", f"• {item['text']}\n")
                else:
                    self.features_text.insert("end", f"• {item['probability']:.2f}, svars {item['weight']:.2f}: {item['text']}\n")
        else:
            self.features_text.insert("end", "• Specifiski negācijas vai kontrasta signāli netika atrasti.")

    def _build_results_tab(self) -> None:
        frame = ttk.Frame(self.results_tab, style="TFrame")
        frame.pack(fill="both", expand=True, padx=8, pady=8)

        test = self.results.get("test", {})
        cards = (
            ("Accuracy", f"{test.get('accuracy', 0):.2%}"),
            ("F1-score", f"{test.get('f1', 0):.2%}"),
            ("ROC-AUC", f"{test.get('roc_auc', 0):.4f}"),
            ("Treniņa dati", str(self.results.get("train_count", "—"))),
        )
        card_row = ttk.Frame(frame, style="TFrame")
        card_row.pack(fill="x", pady=(0, 12))
        for title, value in cards:
            card = ttk.Frame(card_row, style="Card.TFrame", padding=14)
            card.pack(side="left", fill="x", expand=True, padx=5)
            ttk.Label(card, text=title.upper(), style="Card.TLabel", foreground=COLORS["muted"],
                      font=("Segoe UI", 9, "bold")).pack(anchor="w")
            ttk.Label(card, text=value, style="Card.TLabel",
                      font=("Segoe UI", 18, "bold")).pack(anchor="w", pady=(5, 0))

        columns = ("Eksperiments", "Accuracy", "F1")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=10)
        tree.pack(fill="both", expand=True)
        for column in columns:
            tree.heading(column, text=column)
            tree.column(column, width=220, anchor="center" if column != "Eksperiments" else "w")
        for row in self.results.get("experiments", []):
            tree.insert("", "end", values=(row["name"], f"{row['accuracy']:.2%}", f"{row['f1']:.2%}"))

        actions = ttk.Frame(frame, style="TFrame")
        actions.pack(fill="x", pady=(10, 0))
        tk.Button(actions, text="Atvērt HTML atskaiti", command=lambda: webbrowser.open((OUTPUT_DIR / "report.html").as_uri()),
                  bg=COLORS["accent"], fg="#07111f", relief="flat", padx=14, pady=8,
                  font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Button(actions, text="Trīs lielākās kļūdas", command=lambda: webbrowser.open((OUTPUT_DIR / "top_errors.html").as_uri()),
                  bg=COLORS["panel2"], fg=COLORS["text"], relief="flat", padx=14, pady=8,
                  font=("Segoe UI", 10)).pack(side="left", padx=8)

    def _build_graph_tab(self) -> None:
        canvas = tk.Canvas(self.graph_tab, bg=COLORS["bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.graph_tab, orient="vertical", command=canvas.yview)
        content = ttk.Frame(canvas, style="TFrame")
        content.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        for name in ("experiments.png", "confusion_matrix.png", "feature_importance.png",
                     "confidence.png", "diagnostics.png"):
            path = OUTPUT_DIR / name
            if not path.exists():
                continue
            image = Image.open(path)
            image.thumbnail((1000, 520))
            photo = ImageTk.PhotoImage(image)
            self.image_refs.append(photo)
            label = tk.Label(content, image=photo, bg=COLORS["bg"])
            label.pack(padx=12, pady=(12, 4))

    def save_review(self) -> None:
        title = self.movie_title.get().strip()
        review = self.review_text.get("1.0", "end").strip()
        if not review:
            messagebox.showinfo("Trūkst atsauksmes", "Ievadi atsauksmi pirms saglabāšanas.")
            return
        if not hasattr(self, "last_analysis"):
            messagebox.showinfo("Nav analīzes", "Vispirms nospied \"Analizēt atsauksmi\".")
            return

        records = []
        if HISTORY_PATH.exists():
            try:
                records = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                records = []

        record = dict(self.last_analysis)
        record["title"] = title or "Bez filmas nosaukuma"
        record["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        records.insert(0, record)
        HISTORY_PATH.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        messagebox.showinfo("Saglabāts", f"Atsauksme saglabāta failā:\n{HISTORY_PATH.name}")

    def open_history_window(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Saglabātās filmas atsauksmes")
        window.geometry("980x620")
        window.configure(bg=COLORS["bg"])

        ttk.Label(window, text="Saglabātās atsauksmes", style="TLabel",
                  font=("Segoe UI", 18, "bold"), background=COLORS["bg"],
                  foreground=COLORS["text"]).pack(anchor="w", padx=18, pady=(14, 8))

        left = tk.Frame(window, bg=COLORS["panel"])
        left.pack(side="left", fill="both", expand=True, padx=(18, 8), pady=(0, 18))
        columns = ("Datums", "Filma", "Vērtējums", "Klase")
        tree = ttk.Treeview(left, columns=columns, show="headings", height=22)
        tree.pack(fill="both", expand=True, padx=8, pady=8)
        for column in columns:
            tree.heading(column, text=column)
            tree.column(column, width=150 if column != "Filma" else 260,
                        anchor="w" if column == "Filma" else "center")

        records = []
        if HISTORY_PATH.exists():
            try:
                records = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                records = []

        for index, record in enumerate(records):
            sentiment = "Pozitīva" if record.get("label") == 1 else "Negatīva"
            tree.insert("", "end", iid=str(index), values=(
                record.get("saved_at", "—"), record.get("title", "—"),
                f"{record.get('rating', 0):.1f}/10", sentiment
            ))

        right = tk.Frame(window, bg=COLORS["panel"])
        right.pack(side="right", fill="both", expand=True, padx=(8, 18), pady=(0, 18))
        detail = ScrolledText(right, wrap="word", bg=COLORS["surface"], fg=COLORS["text"],
                              relief="flat", font=("Segoe UI", 10), padx=12, pady=12)
        detail.pack(fill="both", expand=True, padx=8, pady=8)

        def show_record(event=None):
            selection = tree.selection()
            if not selection:
                return
            record = records[int(selection[0])]
            sentiment = "Pozitīva (1)" if record.get("label") == 1 else "Negatīva (0)"
            detail.delete("1.0", "end")
            detail.insert("end", f"FILMA: {record.get('title', '—')}\n")
            detail.insert("end", f"SAGLABĀTS: {record.get('saved_at', '—')}\n")
            detail.insert("end", f"VĒRTĒJUMS: {record.get('rating', 0):.1f}/10\n")
            detail.insert("end", f"KLASE: {sentiment}\n")
            detail.insert("end", f"PĀRLIECĪBA: {record.get('confidence', 0):.1%}\n\n")
            detail.insert("end", record.get("review", ""))

        tree.bind("<<TreeviewSelect>>", show_record)

        def delete_selected():
            selection = tree.selection()
            if not selection:
                return
            if not messagebox.askyesno("Dzēst", "Dzēst izvēlēto atsauksmi?", parent=window):
                return
            del records[int(selection[0])]
            HISTORY_PATH.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
            for item in tree.get_children():
                tree.delete(item)
            detail.delete("1.0", "end")

        tk.Button(window, text="Dzēst izvēlēto", command=delete_selected,
                  bg=COLORS["negative"], fg="#111111", relief="flat", padx=12, pady=7,
                  font=("Segoe UI", 9, "bold")).pack(side="bottom", pady=(0, 14), padx=18)

def main() -> None:
    root = tk.Tk()
    app = SentimentApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
