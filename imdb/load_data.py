import html
import os
import random
import re
import pandas as pd

# Ceļš tiek rēķināts no šī faila, tāpēc skriptu var palaist no jebkuras mapes
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DATA_PATH = os.path.join(DATA_DIR, "imdb.parquet")

NEGATIVE_KEYWORDS = (
    "awful", "bad", "boring", "dreadful", "fails", "hate", "hated",
    "horrible", "disappointing", "disappointed", "poor", "rubbish",
    "stupid", "terrible", "unwatchable", "waste", "worst", "pointless",
    "dull", "flat", "grouchy", "ridiculous", "annoying", "overrated",
    "weak", "trash", "garbage", "cringe", "sucks", "sucked", "mid",
    "meh", "junk", "flop", "lame", "hate", "cheesy", "nonsense",
    "painful", "ugh", "yawn", "sucked",
    "atrocious", "unbearable", "unfunny", "underwhelming", "crappy",
    "disaster", "disastrous", "unimpressive", "lazy", "pretentious",
    "forgettable", "tedious", "annoyed", "scam", "cap", "dogwater",
    "dry", "wack", "sus", "zombie", "sluggish", "insulting",
    "regret", "ripoff", "rip-off", "low-budget", "toxic",
)

POSITIVE_KEYWORDS = (
    "amazing", "brilliant", "excellent", "fantastic", "favorite", "fun",
    "funny", "masterpiece", "outstanding", "perfect", "wonderful", "great",
    "enjoyable", "entertained", "entertaining", "loved", "love",
    "touching", "recommend", "enjoyed", "best", "believable",
    "lit", "fire", "dope", "goated", "banger", "impressed", "classic",
    "gem", "peak", "must watch", "worth watching", "beautiful",
    "awesome", "epic",
    "underrated", "cinematic", "chef's kiss", "chef kiss",
    "slaps", "bop", "vibes", "iconic", "certified", "glorious",
    "hype", "satisfying", "rewatchable", "chill", "stellar",
    "immaculate", "flawless", "queen", "king", "elite",
    "must-see", "worth every minute", "time well spent",
)

NEGATIVE_PHRASES = (
    ("not good", "__negative_not_good__"),
    ("not funny", "__negative_not_funny__"),
    ("not very funny", "__negative_not_funny__"),
    ("not worth", "__negative_not_worth__"),
    ("did not like", "__negative_did_not_like__"),
    ("didn't like", "__negative_did_not_like__"),
    ("do not recommend", "__negative_not_recommend__"),
    ("don't recommend", "__negative_not_recommend__"),
    ("waste of time", "__negative_waste_of_time__"),
    ("so bad", "__negative_so_bad__"),
    ("very bad", "__negative_very_bad__"),
    ("sucks", "__negative_sucks__"),
    ("one star", "__negative_one_star__"),
    ("1 star", "__negative_one_star__"),
    ("not worth watching", "__negative_not_worth__"),
    ("could not finish", "__negative_could_not_finish__"),
    ("couldn't finish", "__negative_could_not_finish__"),
    ("fell asleep", "__negative_fell_asleep__"),
    ("walked out", "__negative_walked_out__"),
    ("save your time", "__negative_save_your_time__"),
    ("what a joke", "__negative_what_a_joke__"),
)


def clean_text(text):
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    text = text.strip().lower()

    sentiment_markers = []
    for keyword in NEGATIVE_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}\b", text):
            sentiment_markers.append(f"__negative_{keyword}__")
    for keyword in POSITIVE_KEYWORDS:
        if keyword == "funny" and re.search(r"\bnot\s+(?:very\s+)?funny\b", text):
            continue
        if keyword == "recommend" and re.search(r"\b(?:do\s+not|don't)\s+recommend\b", text):
            continue
        if re.search(rf"\b{re.escape(keyword)}\b", text):
            sentiment_markers.append(f"__positive_{keyword}__")
    for phrase, marker in NEGATIVE_PHRASES:
        if re.search(rf"\b{re.escape(phrase)}\b", text):
            sentiment_markers.append(marker)

    if sentiment_markers:
        text = f"{text} {' '.join(sentiment_markers)}"
    return text


def get_imdb_data():
    # 1. Ja fails jau saglabāts lokāli, ielādējam uzreiz no diska
    if os.path.exists(DATA_PATH):
        print("Ielādē datus no lokālā faila...")
        df = pd.read_parquet(DATA_PATH)
    else:
        # 2. Tikai pirmajā reizē novelkam no interneta un saglabājam
        print("Lejupielādē IMDB datu kopu (notiek tikai vienreiz)...")
        from datasets import load_dataset  # vajadzīgs tikai lejupielādei

        dataset = load_dataset("stanfordnlp/imdb")

        train_df = pd.DataFrame({
            "split": "train",
            "text": dataset["train"]["text"],
            "label": dataset["train"]["label"]
        })
        test_df = pd.DataFrame({
            "split": "test",
            "text": dataset["test"]["text"],
            "label": dataset["test"]["label"]
        })

        df = pd.concat([train_df, test_df], ignore_index=True)
        os.makedirs(DATA_DIR, exist_ok=True)
        df.to_parquet(DATA_PATH, index=False)
        print(f"Dati saglabāti: {DATA_PATH}")

    train = df[df["split"] == "train"]
    test = df[df["split"] == "test"]

    return (
        train["text"].tolist(),
        train["label"].tolist(),
        test["text"].tolist(),
        test["label"].tolist(),
    )


if __name__ == "__main__":
    train_texts, train_labels, test_texts, test_labels = get_imdb_data()
    print(f"Gatavs! Treniņam: {len(train_texts)}, Testam: {len(test_texts)}")

    # Daži nejauši treniņa piemēri (dati sakārtoti pēc klases, tāpēc neņemam pirmos)
    print("=== Datu paraugs ===")
    for nr, i in enumerate(random.sample(range(len(train_texts)), 3), start=1):
        klase = "POZITĪVA (1)" if train_labels[i] == 1 else "NEGATĪVA (0)"
        # Saīsinām garu tekstu līdz 250 simboliem, lai pārskatāmi izskatās konsolē
        fragments = train_texts[i][:250].replace("\n", " ")
        print(f"[{nr}] Klase: {klase}")
        print(f"    Teksts: {fragments}...")
        print("-" * 60)
