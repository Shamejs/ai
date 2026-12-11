"""GTSRB ceļa zīmju datu kopas lejupielāde un ielāde.

Pirmā palaišana lejupielādē ap 365 MB un izveido:

    signs/data/gtsrb/
        Train.csv, Test.csv        (Width, Height, Roi.X1 ... ClassId, Path)
        Train/<klase>/*.png
        Test/*.png

Nākamās palaišanas lasa tikai no diska.

    pip install pandas pillow
    python signs/load_data.py
"""
import csv
import hashlib
import io
import random
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd
from PIL import Image

SEED = 42
NUM_CLASSES = 43

# Ceļš tiek rēķināts no šī faila, tāpēc skriptu var palaist no jebkuras mapes
DATA_DIR = Path(__file__).resolve().parent / "data" / "gtsrb"
TRAIN_CSV = DATA_DIR / "Train.csv"
TEST_CSV = DATA_DIR / "Test.csv"

COLUMNS = ["Width", "Height", "Roi.X1", "Roi.Y1", "Roi.X2", "Roi.Y2", "ClassId", "Path"]
TRAIN_COUNT = 39209
TEST_COUNT = 12630

BASE_URL = "https://sid.erda.dk/public/archives/daaeac0d7ce1152aea9b61d9f1e19370/"
# Arhīvs -> SHA-256 kontrolsumma
TRAIN_ZIP = "GTSRB_Final_Training_Images.zip"
TEST_ZIP = "GTSRB_Final_Test_Images.zip"
TEST_GT_ZIP = "GTSRB_Final_Test_GT.zip"
SHA256 = {
    TRAIN_ZIP: "d32ac4b5fa9a1cbd1994768413902e8193599d9434cf0a8eb9cfd00a6d3a290c",
    TEST_ZIP: "48ba6fab7e877eb64eaf8de99035b0aaecfbc279bee23e35deca4ac1d0a837fa",
    TEST_GT_ZIP: "f94e5a7614d75845c74c04ddb26b8796b9e483f43541dd95dd5b726504e16d6d",
}

# Saraksta indekss = ClassId
CLASS_NAMES = [
    "20 km/h", "30 km/h", "50 km/h", "60 km/h", "70 km/h", "80 km/h",
    "80 km/h beigas", "100 km/h", "120 km/h", "Apdzīt aizliegts",
    "Apdzīt aizliegts kravas auto", "Krustojums ar mazāk svarīgu ceļu",
    "Galvenais ceļš", "Dodiet ceļu", "STOP", "Braukt aizliegts",
    "Kravas auto aizliegts", "Iebraukt aizliegts", "Citas briesmas",
    "Bīstams pagrieziens pa kreisi", "Bīstams pagrieziens pa labi",
    "Bīstami pagriezieni", "Nelīdzens ceļš", "Slidens ceļš",
    "Ceļš sašaurinās no labās", "Ceļa darbi", "Luksofors", "Gājēji", "Bērni",
    "Velosipēdisti", "Sniegs / apledojums", "Savvaļas dzīvnieki",
    "Visu ierobežojumu beigas", "Pa labi", "Pa kreisi", "Taisni",
    "Taisni vai pa labi", "Taisni vai pa kreisi", "Apbraukt pa labi",
    "Apbraukt pa kreisi", "Apļveida kustība", "Apdzīšanas aizlieguma beigas",
    "Apdzīšanas aizlieguma beigas kravas auto",
]


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _download(name, folder):
    """Lejupielādē arhīvu un pārbauda kontrolsummu. Gatavu arhīvu nevelk vēlreiz."""
    target = folder / name
    if target.exists() and _sha256(target) == SHA256[name]:
        return target

    part = folder / (name + ".part")
    print(f"Lejupielādē {name} ...")
    with urllib.request.urlopen(BASE_URL + name, timeout=60) as response, open(part, "wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        next_report = 10
        while chunk := response.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            if total and done * 100 // total >= next_report:
                print(f"  {done * 100 // total}%")
                next_report += 10

    if _sha256(part) != SHA256[name]:
        part.unlink()
        raise RuntimeError(f"{name}: nepareiza kontrolsumma. Palaid skriptu vēlreiz.")
    part.replace(target)
    return target


def _read_gt(archive, member):
    text = io.TextIOWrapper(archive.open(member), encoding="utf-8")
    return list(csv.DictReader(text, delimiter=";"))


def _save_image(archive, member, path):
    """Pārveido PPM attēlu par PNG (bez kvalitātes zuduma)."""
    target = DATA_DIR / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(member) as source, Image.open(source) as image:
        image.save(target)


def _to_row(gt, path):
    return {**{column: gt[column] for column in COLUMNS[:-1]}, "Path": path}


def _build_train(archive_path):
    rows = []
    with zipfile.ZipFile(archive_path) as archive:
        for class_id in range(NUM_CLASSES):
            print(f"  Train: klase {class_id + 1}/{NUM_CLASSES}", end="\r", flush=True)
            folder = f"GTSRB/Final_Training/Images/{class_id:05d}/"
            for gt in _read_gt(archive, f"{folder}GT-{class_id:05d}.csv"):
                stem = gt["Filename"].removesuffix(".ppm")
                path = f"Train/{class_id}/{class_id:05d}_{stem}.png"
                _save_image(archive, folder + gt["Filename"], path)
                rows.append(_to_row(gt, path))
    print()
    return rows


def _build_test(images_path, gt_path):
    rows = []
    with zipfile.ZipFile(gt_path) as archive:
        labels = _read_gt(archive, "GT-final_test.csv")
    with zipfile.ZipFile(images_path) as archive:
        for i, gt in enumerate(labels, start=1):
            if i % 500 == 0 or i == len(labels):
                print(f"  Test: {i}/{len(labels)}", end="\r", flush=True)
            path = "Test/" + gt["Filename"].removesuffix(".ppm") + ".png"
            _save_image(archive, "GTSRB/Final_Test/Images/" + gt["Filename"], path)
            rows.append(_to_row(gt, path))
    print()
    return rows


def _write_csv(rows, expected, target):
    """CSV raksta pēdējo: ja tas eksistē, visi attēli jau ir diskā."""
    if len(rows) != expected:
        raise RuntimeError(f"{target.name}: gaidīti {expected} attēli, atrasti {len(rows)}.")
    part = target.with_suffix(".part")
    pd.DataFrame(rows, columns=COLUMNS).to_csv(part, index=False)
    part.replace(target)


def _local_data_ready():
    """Pārbauda, vai CSV un attēlu faili ir pilnībā saglabāti diskā."""
    if not TRAIN_CSV.exists() or not TEST_CSV.exists():
        return False
    try:
        train_df = pd.read_csv(TRAIN_CSV)
        test_df = pd.read_csv(TEST_CSV)
        if len(train_df) != TRAIN_COUNT or len(test_df) != TEST_COUNT:
            return False
        paths = pd.concat((train_df["Path"], test_df["Path"]), ignore_index=True)
        return bool(paths.map(lambda path: (DATA_DIR / path).is_file()).all())
    except (FileNotFoundError, pd.errors.EmptyDataError, pd.errors.ParserError):
        return False


def download(allow_download=True):
    """Sagotavo lokālo datu kopu; pilnīgā kešatmiņā tīkls netiek izmantots."""
    if _local_data_ready():
        print(f"Dati jau ir lokāli: {DATA_DIR}")
        return
    if not allow_download:
        raise RuntimeError(
            f"Lokālā GTSRB datu kopa nav pilnīga: {DATA_DIR}. "
            "Vispirms palaid `python signs/load_data.py` ar interneta pieslēgumu."
        )
    if TRAIN_CSV.exists() and TEST_CSV.exists():
        return
    zips = DATA_DIR / "_zip"
    zips.mkdir(parents=True, exist_ok=True)

    if TRAIN_CSV.exists():
        try:
            train_df = pd.read_csv(TRAIN_CSV)
            train_ready = (len(train_df) == TRAIN_COUNT and
                           train_df["Path"].map(lambda path: (DATA_DIR / path).is_file()).all())
        except (pd.errors.EmptyDataError, pd.errors.ParserError):
            train_ready = False
        if not train_ready:
            TRAIN_CSV.unlink(missing_ok=True)

    if TEST_CSV.exists():
        try:
            test_df = pd.read_csv(TEST_CSV)
            test_ready = (len(test_df) == TEST_COUNT and
                          test_df["Path"].map(lambda path: (DATA_DIR / path).is_file()).all())
        except (pd.errors.EmptyDataError, pd.errors.ParserError):
            test_ready = False
        if not test_ready:
            TEST_CSV.unlink(missing_ok=True)

    if not TRAIN_CSV.exists():
        archive = _download(TRAIN_ZIP, zips)
        print("Izpako treniņa attēlus ...")
        _write_csv(_build_train(archive), TRAIN_COUNT, TRAIN_CSV)
    if not TEST_CSV.exists():
        images, gt = _download(TEST_ZIP, zips), _download(TEST_GT_ZIP, zips)
        print("Izpako testa attēlus ...")
        _write_csv(_build_test(images, gt), TEST_COUNT, TEST_CSV)
    shutil.rmtree(zips, ignore_errors=True)  # arhīvi vairs nav vajadzīgi
    print(f"Dati saglabāti: {DATA_DIR}")


def get_gtsrb_data(allow_download=True):
    """Atgriež (train_df, test_df). Attēls atrodas DATA_DIR / Path.

    `allow_download=False` aizliedz tīkla lejupielādi un izmanto tikai lokālos failus.
    """
    download(allow_download=allow_download)
    return pd.read_csv(TRAIN_CSV), pd.read_csv(TEST_CSV)


def split_train_val(train_df, val_fraction=0.2, seed=SEED):
    """Sadala treniņa datus treniņam un validācijai PA SĒRIJĀM.

    Katra fiziskā zīme nofotografēta ap 30 reižu pēc kārtas (sērija). Ja dalītu
    pa attēliem, gandrīz vienādi kadri nonāktu abās pusēs un validācijas
    precizitāte būtu maldīgi augsta.
    """
    # Train/14/00014_00003_00007.png -> 00014_00003
    track = train_df["Path"].str.extract(r"(\d+_\d+)_\d+\.png$")[0]
    rng = random.Random(seed)
    val_tracks = set()
    for _, tracks in track.groupby(train_df["ClassId"]):  # katrā klasē atsevišķi
        unique = sorted(tracks.unique())
        val_tracks.update(rng.sample(unique, max(1, round(len(unique) * val_fraction))))
    in_val = track.isin(val_tracks)
    return (train_df[~in_val].reset_index(drop=True),
            train_df[in_val].reset_index(drop=True))


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")  # vecāka Windows konsole var nemācēt ā, ē, ķ
    train_df, test_df = get_gtsrb_data()
    tr, va = split_train_val(train_df)
    print(f"Treniņam: {len(tr)}, validācijai: {len(va)}, testam: {len(test_df)}")
    counts = train_df["ClassId"].value_counts()
    print(f"Attēlu skaits klasē: no {counts.min()} līdz {counts.max()}")
    print(f"Attēla platums: no {train_df['Width'].min()} līdz {train_df['Width'].max()} px")
    print(train_df.sample(3, random_state=SEED).to_string(index=False))
