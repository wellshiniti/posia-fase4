import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple, List

import cv2
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, models, transforms


@dataclass
class Config:
    data_root: str = "sample_data/Violencia Domestica"
    video_path: str = "sample_data/sample_video.mp4"
    epochs: int = 10
    batch_size: int = 4
    imgsz: int = 224
    lr: float = 1e-4
    interval: int = 15
    threshold: float = 0.2
    max_frames: int = 60
    best_model_path: str = "video_classifier_best.pt"


def get_device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def build_model(num_classes: int = 2, freeze_backbone: bool = True) -> nn.Module:
    try:
        weights = models.ResNet18_Weights.IMAGENET1K_V1
        model = models.resnet18(weights=weights)
    except Exception:
        model = models.resnet18(pretrained=True)

    if freeze_backbone:
        for p in model.parameters():
            p.requires_grad = False

    in_features = model.fc.in_features
    model.fc = nn.Linear(in_features, num_classes)
    return model


def get_transforms(img_size: int = 224):
    common_norm = transforms.Normalize([0.485, 0.456, 0.406],
                                       [0.229, 0.224, 0.225])
    train = transforms.Compose([
        transforms.RandomResizedCrop(img_size, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(0.5),
        transforms.RandomVerticalFlip(0.2),
        transforms.RandomRotation(15),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.1),
        transforms.GaussianBlur(kernel_size=(3, 3), sigma=(0.1, 2.0)),
        transforms.ToTensor(),
        common_norm,
    ])
    val = transforms.Compose([
        transforms.Resize(int(img_size * 1.14)),
        transforms.CenterCrop(img_size),
        transforms.ToTensor(),
        common_norm,
    ])
    return {"train": train, "val": val}


def get_dataloaders(data_root: str, batch_size: int = 8, img_size: int = 224) -> Tuple[DataLoader, DataLoader, List[str]]:
    data_root = Path(data_root)
    train_dir = data_root / "train"
    val_dir = data_root / "val"

    transforms_map = get_transforms(img_size)
    train_ds = datasets.ImageFolder(train_dir, transform=transforms_map["train"])
    val_ds = datasets.ImageFolder(val_dir, transform=transforms_map["val"])

    num_workers = max(0, (os.cpu_count() or 1) - 1)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=num_workers)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=num_workers)
    return train_loader, val_loader, train_ds.classes


def run_epoch(model: nn.Module, loader: DataLoader, criterion, optimizer, device: torch.device, mode: str = "train"):
    is_train = mode == "train"
    model.train() if is_train else model.eval()

    running_loss = 0.0
    running_correct = 0
    running_total = 0

    for inputs, labels in loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        if is_train:
            optimizer.zero_grad()

        with torch.set_grad_enabled(is_train):
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            if is_train:
                loss.backward()
                optimizer.step()

        batch_size = inputs.size(0)
        running_loss += loss.item() * batch_size
        preds = outputs.argmax(dim=1)
        running_correct += (preds == labels).sum().item()
        running_total += batch_size

    avg_loss = running_loss / running_total if running_total else 0.0
    accuracy = running_correct / running_total if running_total else 0.0
    return avg_loss, accuracy


def classify_frame(model: nn.Module, transform, frame, device: torch.device):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    pil = transforms.ToPILImage()(rgb)
    tensor = transform(pil).unsqueeze(0).to(device)
    model.eval()
    with torch.no_grad():
        out = model(tensor)
        probs = torch.softmax(out, dim=1)[0]
        conf, pred = torch.max(probs, 0)
    return int(pred.item()), float(conf.item())


def infer_video(model: nn.Module, video_path: str, transform, class_names: List[str],
                interval: int = 15, threshold: float = 0.5, max_frames: int = 60):
    video_path = Path(video_path)
    if not video_path.is_file():
        raise FileNotFoundError(f"Vídeo não encontrado: {video_path}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Não foi possível abrir o vídeo: {video_path}")

    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    idx = 0
    sampled = 0
    detections = []
    positive_scores = []

    device = get_device()
    while sampled < max_frames and idx < frame_count:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            break

        cls_idx, conf = classify_frame(model, transform, frame, device)
        label = class_names[cls_idx]
        detections.append((idx, label, conf))
        if label == "positivo" and conf >= threshold:
            positive_scores.append(conf)

        sampled += 1
        idx += interval

    cap.release()
    return len(positive_scores) > 0, detections


def run_training(cfg: Config):
    device = get_device()
    train_loader, val_loader, class_names = get_dataloaders(cfg.data_root, batch_size=cfg.batch_size, img_size=cfg.imgsz)

    if len(class_names) != 2:
        raise ValueError(f"Esperado 2 classes em {cfg.data_root}/train, encontrado: {class_names}")

    model = build_model(num_classes=2, freeze_backbone=True).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.fc.parameters(), lr=cfg.lr)

    best_acc = 0.0
    best_path = cfg.best_model_path

    for epoch in range(1, cfg.epochs + 1):
        train_loss, train_acc = run_epoch(model, train_loader, criterion, optimizer, device, mode="train")
        val_loss, val_acc = run_epoch(model, val_loader, criterion, optimizer, device, mode="eval")
        print(f"Epoch {epoch}/{cfg.epochs} | train_loss={train_loss:.4f} train_acc={train_acc:.4f} | val_loss={val_loss:.4f} val_acc={val_acc:.4f}")
        if val_acc > best_acc:
            best_acc = val_acc
            torch.save(model.state_dict(), best_path)

    print(f"Melhor acurácia de validação: {best_acc:.4f}")
    model.load_state_dict(torch.load(best_path, map_location=device))
    return model, class_names


def parse_args() -> Config:
    p = argparse.ArgumentParser(description="Classificação de vídeo de violência doméstica")
    p.add_argument("--data-root", default=Config.data_root)
    p.add_argument("--video", default=Config.video_path)
    p.add_argument("--epochs", type=int, default=Config.epochs)
    p.add_argument("--batch", type=int, default=Config.batch_size)
    p.add_argument("--imgsz", type=int, default=Config.imgsz)
    p.add_argument("--interval", type=int, default=Config.interval)
    p.add_argument("--threshold", type=float, default=Config.threshold)
    args = p.parse_args()
    return Config(
        data_root=args.data_root,
        video_path=args.video,
        epochs=args.epochs,
        batch_size=args.batch,
        imgsz=args.imgsz,
        interval=args.interval,
        threshold=args.threshold,
    )


def main():
    cfg = parse_args()
    data_root = Path(cfg.data_root)
    if not data_root.exists():
        raise FileNotFoundError(f"Pasta de dados não encontrada: {data_root}")

    model, class_names = run_training(cfg)
    transforms_map = get_transforms(cfg.imgsz)
    frame_transform = transforms_map["val"]

    video_path = Path(cfg.video_path)
    if not video_path.exists():
        print(f"Vídeo para inferência não encontrado: {video_path}")
        return

    violence, detections = infer_video(model, str(video_path), frame_transform, class_names,
                                       interval=cfg.interval, threshold=cfg.threshold, max_frames=cfg.max_frames)

    print("\nResultado do vídeo:")
    print("Violência doméstica detectada no vídeo." if violence else "Nenhuma violência doméstica detectada no vídeo.")
    print("Detecções por frame:")
    for idx, label, conf in detections:
        print(f"  frame {idx}: {label} ({conf:.2f})")


if __name__ == "__main__":
    main()
