from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import joblib
from sklearn.pipeline import Pipeline

from IMBD import MODEL_PATH, predict_review


class SentimentApp:
    def __init__(self, root: tk.Tk, model: Pipeline) -> None:
        self.root = root
        self.model = model

        root.title("IMDB atsauksmju sentimenta analizators")
        root.geometry("720x640")
        root.minsize(600, 540)
        root.configure(background="#f3f5f8")

        style = ttk.Style(root)
        style.configure("App.TFrame", background="#f3f5f8")
        style.configure(
            "Title.TLabel",
            background="#f3f5f8",
            foreground="#172033",
            font=("Segoe UI", 22, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background="#f3f5f8",
            foreground="#586174",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Section.TLabel",
            background="#f3f5f8",
            foreground="#172033",
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "Result.TLabel",
            background="#ffffff",
            foreground="#172033",
            font=("Segoe UI", 16, "bold"),
        )
        style.configure(
            "App.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(16, 9),
        )
        style.configure(
            "Positive.Horizontal.TProgressbar",
            troughcolor="#e8ecef",
            background="#2e9d55",
        )
        style.configure(
            "Negative.Horizontal.TProgressbar",
            troughcolor="#e8ecef",
            background="#c44e52",
        )

        container = ttk.Frame(root, padding=28, style="App.TFrame")
        container.pack(fill="both", expand=True)

        ttk.Label(
            container,
            text="Filmu atsauksmju analizators",
            style="Title.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            container,
            text="Ievadi atsauksmi angļu valodā, un modelis noteiks tās noskaņojumu.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(5, 22))

        ttk.Label(
            container,
            text="Tava atsauksme",
            style="Section.TLabel",
        ).pack(anchor="w", pady=(0, 8))

        self.review_input = tk.Text(
            container,
            height=12,
            wrap="word",
            font=("Segoe UI", 11),
            padx=12,
            pady=12,
            relief="solid",
            borderwidth=1,
            undo=True,
        )
        self.review_input.pack(fill="both", expand=True)
        self.review_input.bind("<Control-Return>", self._on_shortcut)

        buttons = ttk.Frame(container, style="App.TFrame")
        buttons.pack(fill="x", pady=14)
        ttk.Button(
            buttons,
            text="Analizēt atsauksmi",
            style="App.TButton",
            command=self.analyze,
        ).pack(side="left")
        ttk.Button(
            buttons,
            text="Notīrīt",
            command=self.clear,
        ).pack(side="left", padx=(8, 0))
        ttk.Label(
            buttons,
            text="Ctrl + Enter",
            style="Subtitle.TLabel",
        ).pack(side="right", pady=8)

        result_card = ttk.Frame(
            container,
            padding=18,
            style="App.TFrame",
            relief="solid",
            borderwidth=1,
        )
        result_card.pack(fill="x", pady=(4, 0))

        self.result_label = ttk.Label(
            result_card,
            text="Prognoze parādīsies šeit",
            style="Result.TLabel",
        )
        self.result_label.pack(anchor="w", pady=(0, 12))

        self.negative_label = ttk.Label(
            result_card,
            text="Negatīva: —",
            style="Subtitle.TLabel",
        )
        self.negative_label.pack(anchor="w")
        self.negative_bar = ttk.Progressbar(
            result_card,
            maximum=100,
            style="Negative.Horizontal.TProgressbar",
        )
        self.negative_bar.pack(fill="x", pady=(4, 10))

        self.positive_label = ttk.Label(
            result_card,
            text="Pozitīva: —",
            style="Subtitle.TLabel",
        )
        self.positive_label.pack(anchor="w")
        self.positive_bar = ttk.Progressbar(
            result_card,
            maximum=100,
            style="Positive.Horizontal.TProgressbar",
        )
        self.positive_bar.pack(fill="x", pady=(4, 0))

    def _on_shortcut(self, _event: tk.Event) -> str:
        self.analyze()
        return "break"

    def analyze(self) -> None:
        review = self.review_input.get("1.0", "end").strip()
        if not review:
            messagebox.showinfo(
                "Ievadi atsauksmi",
                "Lai veiktu analīzi, vispirms ievadi filmas atsauksmi angļu valodā.",
                parent=self.root,
            )
            return

        sentiment, confidence, scores = predict_review(self.model, review)
        is_positive = sentiment.endswith("(1)")
        color = "#238443" if is_positive else "#b4232f"
        result_text = "Pozitīva atsauksme" if is_positive else "Negatīva atsauksme"
        self.result_label.configure(
            text=f"{result_text}  ·  pārliecība {confidence:.1%}",
            foreground=color,
        )
        self.negative_label.configure(text=f"Negatīva: {scores['negative']:.1%}")
        self.negative_bar.configure(value=scores["negative"] * 100)
        self.positive_label.configure(text=f"Pozitīva: {scores['positive']:.1%}")
        self.positive_bar.configure(value=scores["positive"] * 100)

    def clear(self) -> None:
        self.review_input.delete("1.0", "end")
        self.result_label.configure(
            text="Prognoze parādīsies šeit",
            foreground="#172033",
        )
        self.negative_label.configure(text="Negatīva: —")
        self.negative_bar.configure(value=0)
        self.positive_label.configure(text="Pozitīva: —")
        self.positive_bar.configure(value=0)
        self.review_input.focus_set()


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    if not MODEL_PATH.is_file():
        messagebox.showerror(
            "Modelis nav atrasts",
            "Apmācītais modelis nav atrasts.\n\n"
            "Vispirms palaid imdb\\Karlis\\IMBD.py ar --no-interactive, "
            "lai apmācītu modeli un izveidotu atskaites.",
            parent=root,
        )
        root.destroy()
        return

    model = joblib.load(MODEL_PATH)
    root.deiconify()
    SentimentApp(root, model)
    root.mainloop()


if __name__ == "__main__":
    main()
