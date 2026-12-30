"""Optional CPU PyTorch experiment; never imported by the serving application."""

from copy import deepcopy
import time

import numpy as np
import torch
from torch import nn

from triptime.features import TripFeatures

CONFIGS = {
    "mlp_small": {"embedding_dim": 8, "hidden": [64, 32], "dropout": 0.0},
    "mlp_small_regularized": {"embedding_dim": 8, "hidden": [64, 32], "dropout": 0.1},
    "mlp_medium": {"embedding_dim": 16, "hidden": [128, 64], "dropout": 0.0},
    "mlp_medium_regularized": {"embedding_dim": 16, "hidden": [128, 64], "dropout": 0.1},
}


def deterministic(seed):
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)


class ZoneVocabulary:
    """Training-only lookup; zero denotes an unseen but valid zone."""

    def __init__(self, zones):
        self.zones = [list(map(int, values)) for values in zones]

    @classmethod
    def fit(cls, requests):
        frame = TripFeatures().transform(requests)
        return cls([sorted(frame[name].unique()) for name in ("pickup_zone", "dropoff_zone")])

    def transform(self, requests):
        frame = TripFeatures().transform(requests)
        indices = []
        for name, values in zip(("pickup_zone", "dropoff_zone"), self.zones, strict=True):
            lookup = {zone: index + 1 for index, zone in enumerate(values)}
            indices.append(frame[name].map(lookup).fillna(0).to_numpy(dtype=np.int64))
        time_values = np.column_stack((frame.departure_hour / 23, (frame.departure_weekday - 1) / 6))
        return torch.tensor(np.column_stack(indices), dtype=torch.long), torch.tensor(time_values, dtype=torch.float64)


class DurationMLP(nn.Module):
    def __init__(self, sizes, config):
        super().__init__()
        width = config["embedding_dim"]
        self.pickup = nn.Embedding(sizes[0], width, padding_idx=0)
        self.destination = nn.Embedding(sizes[1], width, padding_idx=0)
        layers = []
        previous = width * 2 + 2
        for hidden in config["hidden"]:
            layers.extend([nn.Linear(previous, hidden), nn.ReLU(), nn.Dropout(config["dropout"])])
            previous = hidden
        layers.extend([nn.Linear(previous, 1), nn.Softplus()])
        self.regressor = nn.Sequential(*layers)
        # Float64 keeps the preregistered CPU single/batch tolerance meaningful.
        self.double()

    def forward(self, zones, times):
        values = torch.cat((self.pickup(zones[:, 0]), self.destination(zones[:, 1]), times), dim=1)
        return self.regressor(values).squeeze(1) + 1e-6


class NeuralPredictor:
    def __init__(self, vocabulary, config, model):
        self.vocabulary, self.config, self.model = vocabulary, deepcopy(config), model

    def predict(self, requests):
        zones, times = self.vocabulary.transform(requests)
        self.model.eval()
        with torch.inference_mode():
            predictions = torch.cat([self.model(zones[i:i + 4096], times[i:i + 4096])
                                     for i in range(0, len(zones), 4096)]).numpy()
        if not np.isfinite(predictions).all() or not (predictions > 0).all():
            raise ValueError("Non-finite or non-positive neural prediction")
        return predictions

    def save(self, path):
        torch.save({"format": 1, "zones": self.vocabulary.zones, "config": self.config,
                    "state_dict": self.model.state_dict()}, path)

    @classmethod
    def load(cls, path):
        payload = torch.load(path, map_location="cpu", weights_only=True)
        if payload["format"] != 1:
            raise ValueError("Unsupported neural checkpoint format")
        vocabulary = ZoneVocabulary(payload["zones"])
        model = DurationMLP([len(zones) + 1 for zones in vocabulary.zones], payload["config"])
        model.load_state_dict(payload["state_dict"])
        for embedding in (model.pickup, model.destination):
            if torch.count_nonzero(embedding.weight[0]).item():
                raise ValueError("Unknown embedding must remain zero")
        return cls(vocabulary, payload["config"], model)


def fit_neural(training, validation, config, seed, epochs=50, seconds=1800, patience=5):
    """Fit on training only; validation selects checkpoints, never vocabulary."""
    deterministic(seed)
    vocabulary = ZoneVocabulary.fit(training)
    zones, times = vocabulary.transform(training)
    labels = torch.tensor(training.duration_minutes.to_numpy(), dtype=torch.float64)
    if not torch.isfinite(labels).all() or not ((labels >= 1) & (labels <= 120)).all():
        raise ValueError("Training labels must be finite durations in scope")
    model = DurationMLP([len(values) + 1 for values in vocabulary.zones], config)
    predictor = NeuralPredictor(vocabulary, config, model)
    optimizer = torch.optim.Adam(model.parameters(), lr=.001, weight_decay=.0001)
    validation_tensors = vocabulary.transform(validation) if validation is not None else None
    validation_labels = (torch.tensor(validation.duration_minutes.to_numpy(), dtype=torch.float64)
                         if validation is not None else None)
    history, best_state = [], None
    best, significant_best, stale, best_epoch = float("inf"), float("inf"), 0, 0
    start = time.monotonic()
    timed_out = False
    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.randperm(len(labels))
        total = 0.0
        for batch in order.split(512):
            optimizer.zero_grad(set_to_none=True)
            loss = torch.mean(torch.abs(model(zones[batch], times[batch]) - labels[batch]))
            if not torch.isfinite(loss):
                raise ValueError("Non-finite loss")
            loss.backward()
            optimizer.step()
            total += loss.item() * len(batch)
            if time.monotonic() - start >= seconds:
                timed_out = True
                break
        if timed_out:
            break
        score = total / len(labels)
        row = {"epoch": epoch, "train_mae": score}
        if validation is not None:
            model.eval()
            with torch.inference_mode():
                error_sum = sum(torch.abs(model(validation_tensors[0][i:i + 4096],
                                                validation_tensors[1][i:i + 4096])
                                          - validation_labels[i:i + 4096]).sum().item()
                                for i in range(0, len(validation_labels), 4096))
            score = error_sum / len(validation_labels)
            row["validation_mae"] = score
        if not np.isfinite(score):
            raise ValueError("Non-finite epoch metric")
        history.append(row)
        if score < best:
            best, best_epoch, best_state = score, epoch, deepcopy(model.state_dict())
        if score < significant_best - .001:
            significant_best, stale = score, 0
        else:
            stale += 1
        if time.monotonic() - start >= seconds:
            timed_out = True
            break
        if validation is not None and stale >= patience:
            break
    if best_state is not None:
        model.load_state_dict(best_state)
    return predictor, {"history": history, "best_epoch": best_epoch,
                       "elapsed_seconds": time.monotonic() - start, "eligible": not timed_out and bool(history),
                       "parameters": sum(p.numel() for p in model.parameters()), "seed": seed,
                       "config": config, "dtype": "float64", "threads": 2}
