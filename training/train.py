"""Step 2: train the model (transfer learning).

python -m training.train --config training/config.yaml
python -m training.train --config training/config.yaml --resume    # continue a stopped run

Saves in run_dir: best.pt (the model), last.pt (to continue), config.yaml, metrics.csv, info.json
"""
import argparse
import random
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torchvision
import yaml
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.transforms import v2

from training.common import MEAN, STD, UNKNOWN, file_sha256, load_photo, preprocess
from training.common import read_csv, write_csv, write_json

MODELS = ("mobilenet_v3_small", "mobilenet_v3_large", "efficientnet_b0")


def augment(size):
    """Changes that also happen in a real field: distance, angle, light, a little blur.

    We change the colour tone (hue) only a little, because colour is a sign of disease.
    """
    return v2.Compose([
        v2.ToImage(),
        v2.RandomResizedCrop(size, scale=(0.6, 1.0), ratio=(0.75, 1.33), antialias=True),
        v2.RandomHorizontalFlip(),
        v2.RandomVerticalFlip(),
        v2.RandomRotation(25),
        v2.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2, hue=0.02),
        v2.RandomApply([v2.GaussianBlur(5, sigma=(0.1, 1.5))], p=0.2),
        v2.ToDtype(torch.float32, scale=True),
        v2.Normalize(MEAN.tolist(), STD.tolist()),
    ])


class Photos(Dataset):
    def __init__(self, rows, classes, image_root, size, training=False):
        self.rows, self.root, self.size = rows, Path(image_root), size
        self.number = {label: i for i, label in enumerate(classes)}
        self.augment = augment(size) if training else None

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        row = self.rows[i]
        photo = load_photo(self.root / row["path"])
        if self.augment:
            pixels = self.augment(photo)
        else:
            pixels = torch.from_numpy(preprocess(photo, self.size))
        return pixels, self.number[row["label"]]


def build_model(name, class_count, pretrained):
    if name not in MODELS:
        raise SystemExit(f"Unknown model '{name}'. Choose one of: {', '.join(MODELS)}")
    try:
        model = getattr(torchvision.models, name)(weights="DEFAULT" if pretrained else None)
    except OSError as exc:  # no internet, or the download site is blocked
        raise SystemExit(f"Could not download the pretrained weights ({exc}).\n"
                         "Check your internet and try again. 'pretrained: false' also works, "
                         "but the result is much weaker.") from exc
    old = model.classifier[-1]
    model.classifier[-1] = nn.Linear(old.in_features, class_count)
    return model


def set_frozen(model, frozen):
    """Frozen = only the new last layer learns."""
    for parameter in model.parameters():
        parameter.requires_grad = not frozen
    for parameter in model.classifier[-1].parameters():
        parameter.requires_grad = True


def class_weights(rows, classes, limit):
    """Rare classes count more, so the model cannot ignore them."""
    counts = Counter(row["label"] for row in rows)
    weights = [len(rows) / (len(classes) * counts[label]) for label in classes]
    return torch.tensor([min(w, limit) for w in weights], dtype=torch.float32)


def macro_f1(truth, guess, class_count):
    """Average F1 of all classes. A rare disease counts as much as a common one."""
    scores = []
    for c in range(class_count):
        hits = int(((guess == c) & (truth == c)).sum())
        total = int((guess == c).sum() + (truth == c).sum())
        scores.append(2 * hits / total if total else 0.0)
    return float(np.mean(scores))


@torch.no_grad()
def predict(model, loader, device):
    """Return (raw scores, true classes) for all photos."""
    model.eval()
    logits, truth = [], []
    for pixels, labels in loader:
        logits.append(model(pixels.to(device)).cpu().numpy())
        truth.append(labels.numpy())
    return np.concatenate(logits), np.concatenate(truth)


def train_one_epoch(model, loader, loss_function, optimizer, device, frozen):
    model.train()
    if frozen:  # keep the pretrained part exactly as it is
        model.features.eval()
    total = 0.0
    for pixels, labels in loader:
        pixels, labels = pixels.to(device), labels.to(device)
        optimizer.zero_grad()
        loss = loss_function(model(pixels), labels)
        loss.backward()
        optimizer.step()
        total += loss.item() * len(labels)
    return total / len(loader.dataset)


def make_optimizer(model, config, frozen):
    rate = config["learning_rate"] if frozen else config["finetune_learning_rate"]
    return torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=rate,
                             weight_decay=config["weight_decay"])


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def main():
    parser = argparse.ArgumentParser(description="Train the crop disease model")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--resume", action="store_true", help="continue from last.pt")
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))

    run_dir = Path(config["run_dir"])
    if (run_dir / "last.pt").exists() and not args.resume:
        raise SystemExit(f"{run_dir} already has a run. Use --resume, or change run_dir.")

    rows = read_csv(config["splits"])
    train_rows = [r for r in rows if r["split"] == "train"]
    val_rows = [r for r in rows if r["split"] == "val"]
    classes = sorted({r["label"] for r in train_rows})
    if UNKNOWN not in classes:
        raise SystemExit("There are no 'unknown' photos in the training set.")
    if not val_rows or not {r["label"] for r in val_rows} <= set(classes):
        raise SystemExit("The validation set is empty or has a class that is not in training.")

    set_seed(config["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"
    resuming = args.resume and (run_dir / "last.pt").exists()
    splits_id = file_sha256(config["splits"])
    model = build_model(config["model"], len(classes), config["pretrained"] and not resuming)
    if not config["pretrained"]:
        # From zero, the running averages inside the model must follow faster. With the normal
        # slow setting, a short training looks fine but the saved model gives poor answers.
        for layer in model.modules():
            if isinstance(layer, nn.BatchNorm2d):
                layer.momentum = 0.1
    model.to(device)
    weights = class_weights(train_rows, classes, config["max_class_weight"])
    loss_function = nn.CrossEntropyLoss(weight=weights.to(device))

    size, batch = config["image_size"], config["batch_size"]
    train_loader = DataLoader(Photos(train_rows, classes, config["images"], size, training=True),
                              batch, shuffle=True, num_workers=config["workers"],
                              drop_last=len(train_rows) > batch)
    val_loader = DataLoader(Photos(val_rows, classes, config["images"], size), batch,
                            num_workers=config["workers"])

    start, best, waiting, history = 0, -1.0, 0, []
    frozen = config["frozen_epochs"] > 0
    set_frozen(model, frozen)
    optimizer = make_optimizer(model, config, frozen)
    if resuming:
        last = torch.load(run_dir / "last.pt", map_location=device, weights_only=True)
        if last["classes"] != classes or last["splits_sha256"] != splits_id:
            raise SystemExit("The photos or classes changed since this run started. "
                             "Start a new run with another run_dir.")
        start, best, waiting = last["epoch"], last["best"], last["waiting"]
        history = last["history"]
        model.load_state_dict(last["model"])
        frozen = last["frozen"]
        set_frozen(model, frozen)
        optimizer = make_optimizer(model, config, frozen)
        optimizer.load_state_dict(last["optimizer"])
        print(f"Continuing after epoch {start}")

    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    write_json(run_dir / "info.json", {
        "device": device, "torch": torch.__version__, "torchvision": torchvision.__version__,
        "seed": config["seed"], "splits_sha256": splits_id, "classes": classes,
        "train_photos": len(train_rows), "val_photos": len(val_rows),
        "class_weights": dict(zip(classes, weights.tolist())),
    })

    for epoch in range(start + 1, config["epochs"] + 1):
        if waiting >= config["patience"]:
            print("Stopped early: no more improvement.")
            break
        if frozen and epoch > config["frozen_epochs"]:
            frozen = False
            set_frozen(model, frozen)
            optimizer = make_optimizer(model, config, frozen)
        set_seed(config["seed"] + epoch)  # a resumed run uses the same random numbers
        loss = train_one_epoch(model, train_loader, loss_function, optimizer, device, frozen)
        logits, truth = predict(model, val_loader, device)
        score = macro_f1(truth, logits.argmax(axis=1), len(classes))
        history.append({"epoch": epoch, "train_loss": round(loss, 4), "val_macro_f1": round(score, 4)})
        print(f"epoch {epoch}: train loss {loss:.3f}, validation macro F1 {score:.3f}")

        if score > best:
            best, waiting = score, 0
            torch.save({"model": model.state_dict(), "classes": classes, "config": config,
                        "epoch": epoch}, run_dir / "best.pt")
        else:
            waiting += 1
        torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                    "classes": classes, "splits_sha256": splits_id, "epoch": epoch, "best": best,
                    "waiting": waiting, "frozen": frozen, "history": history}, run_dir / "last.pt")
        write_csv(run_dir / "metrics.csv", history, ("epoch", "train_loss", "val_macro_f1"))
    print(f"Best model: {run_dir / 'best.pt'}")


if __name__ == "__main__":
    main()
