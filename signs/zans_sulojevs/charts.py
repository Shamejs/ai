"""Chart style and the training curve figure. train.py and evaluate.py use this module."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from ui_kit import DARK as T  # noqa: E402

SERIES = [T["series-1"], T["series-2"], T["series-3"], T["series-4"]]
# One hue from the surface color to a light blue: a light cell means a large value.
BLUES = LinearSegmentedColormap.from_list("blues", [T["panel"], "#0e3d7e", "#338ced", "#cce3fd"])

plt.rcParams.update({
    "figure.facecolor": T["panel"], "axes.facecolor": T["panel"], "savefig.facecolor": T["panel"],
    "text.color": T["text"], "axes.labelcolor": T["muted"], "axes.edgecolor": T["line-strong"],
    "xtick.color": T["muted"], "ytick.color": T["muted"], "grid.color": T["line"],
    "axes.grid": True, "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": T["text"],
    "legend.frameon": False, "legend.labelcolor": T["text-2"], "figure.dpi": 130,
})


def lv(value, digits=2):
    """Format a number with a decimal comma."""
    return f"{value:.{digits}f}".replace(".", ",")


def overfit_epoch(history):
    """First epoch where the validation loss is within 20 % of its lowest value.

    From this epoch the validation loss stays almost flat while the training loss
    continues to fall. This is the start of overfitting.
    """
    lowest = min(record["val_loss"] for record in history)
    return next(record["epoch"] for record in history if record["val_loss"] <= 1.2 * lowest)


def plot_curves(history, path, title=""):
    """Draw training and validation loss and accuracy. Mark the start of overfitting."""
    epochs = [record["epoch"] for record in history]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, key, label in ((axes[0], "loss", "Loss"), (axes[1], "acc", "Accuracy")):
        ax.plot(epochs, [record[f"train_{key}"] for record in history], color=SERIES[0], lw=2,
                marker="o", ms=3, label="treniņš")
        ax.plot(epochs, [record[f"val_{key}"] for record in history], color=SERIES[1], lw=2,
                marker="o", ms=3, label="validācija")
        ax.set_xlabel("epoha")
        ax.set_title(f"{label} {title}".strip(), loc="left")
        ax.legend(loc="best")
    if len(history) > 2:
        mark = overfit_epoch(history)
        for ax in axes:
            ax.axvline(mark, color=T["muted"], lw=1, ls="--")
        axes[0].annotate(f"no {mark}. epohas validācijas loss vairs nekrīt",
                         xy=(mark, history[mark - 1]["val_loss"]),
                         xytext=(10, 40), textcoords="offset points", fontsize=8,
                         color=T["text-2"], arrowprops={"arrowstyle": "-", "color": T["muted"]})
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
