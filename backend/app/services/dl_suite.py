"""Unified Heatwise Deep Learning Suite (PyTorch) covering all 8 requested architectures."""
from __future__ import annotations

from typing import Any

import numpy as np

try:
    import torch
    import torch.nn as nn

    TORCH_AVAILABLE = True
except ImportError:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    TORCH_AVAILABLE = False


if TORCH_AVAILABLE:

    class LSTMForecaster(nn.Module):
        def __init__(self, input_dim: int, hidden_dim: int = 16):
            super().__init__()
            self.lstm = nn.LSTM(input_dim, hidden_dim, batch_first=True)
            self.head = nn.Linear(hidden_dim, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            out, _ = self.lstm(x)
            return self.head(out[:, -1, :])

    class GRUForecaster(nn.Module):
        def __init__(self, input_dim: int, hidden_dim: int = 16):
            super().__init__()
            self.gru = nn.GRU(input_dim, hidden_dim, batch_first=True)
            self.head = nn.Linear(hidden_dim, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            out, _ = self.gru(x)
            return self.head(out[:, -1, :])

    class SpatialCNN(nn.Module):
        def __init__(self, in_channels: int = 3):
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv2d(in_channels, 8, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.AdaptiveAvgPool2d((1, 1)),
                nn.Flatten(),
                nn.Linear(8, 1),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.net(x)

    class CNNLSTM(nn.Module):
        def __init__(self, in_channels: int = 3, hidden_dim: int = 16):
            super().__init__()
            self.cnn = nn.Sequential(
                nn.Conv2d(in_channels, 8, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.AdaptiveAvgPool2d((1, 1)),
                nn.Flatten(),
            )
            self.lstm = nn.LSTM(8, hidden_dim, batch_first=True)
            self.head = nn.Linear(hidden_dim, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            # x: (B, T, C, H, W)
            b, t, c, h, w = x.shape
            feats = self.cnn(x.view(b * t, c, h, w)).view(b, t, -1)
            out, _ = self.lstm(feats)
            return self.head(out[:, -1, :])

    class ConvLSTMCell(nn.Module):
        def __init__(self, in_channels: int, hidden_channels: int):
            super().__init__()
            self.hidden_channels = hidden_channels
            self.conv = nn.Conv2d(in_channels + hidden_channels, 4 * hidden_channels, kernel_size=3, padding=1)

        def forward(self, x: torch.Tensor, h: torch.Tensor, c: torch.Tensor):
            gates = self.conv(torch.cat([x, h], dim=1))
            i, f, o, g = torch.chunk(gates, 4, dim=1)
            i, f, o, g = torch.sigmoid(i), torch.sigmoid(f), torch.sigmoid(o), torch.tanh(g)
            c_next = f * c + i * g
            h_next = o * torch.tanh(c_next)
            return h_next, c_next

    class ConvLSTMForecaster(nn.Module):
        def __init__(self, in_channels: int = 3, hidden_channels: int = 8):
            super().__init__()
            self.cell = ConvLSTMCell(in_channels, hidden_channels)
            self.head = nn.Conv2d(hidden_channels, 1, kernel_size=1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            b, t, _, h, w = x.shape
            hs = torch.zeros(b, self.cell.hidden_channels, h, w, device=x.device)
            cs = torch.zeros(b, self.cell.hidden_channels, h, w, device=x.device)
            for step in range(t):
                hs, cs = self.cell(x[:, step], hs, cs)
            return self.head(hs)

    class ThermalAutoencoder(nn.Module):
        def __init__(self, input_dim: int, latent_dim: int = 4):
            super().__init__()
            self.encoder = nn.Sequential(nn.Linear(input_dim, 8), nn.ReLU(), nn.Linear(8, latent_dim))
            self.decoder = nn.Sequential(nn.Linear(latent_dim, 8), nn.ReLU(), nn.Linear(8, input_dim))

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.decoder(self.encoder(x))

    class MiniUNet(nn.Module):
        def __init__(self, in_channels: int = 3, out_channels: int = 1):
            super().__init__()
            self.enc = nn.Sequential(nn.Conv2d(in_channels, 8, 3, padding=1), nn.ReLU())
            self.dec = nn.Sequential(nn.Conv2d(8, 8, 3, padding=1), nn.ReLU(), nn.Conv2d(8, out_channels, 1))

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            e = self.enc(x)
            return self.dec(e)

    class TemporalTransformer(nn.Module):
        def __init__(self, input_dim: int, d_model: int = 16, nhead: int = 2):
            super().__init__()
            self.proj = nn.Linear(input_dim, d_model)
            layer = nn.TransformerEncoderLayer(d_model=d_model, nhead=nhead, dim_feedforward=32, batch_first=True)
            self.encoder = nn.TransformerEncoder(layer, num_layers=1)
            self.head = nn.Linear(d_model, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            h = self.encoder(self.proj(x))
            return self.head(h[:, -1, :])


AVAILABLE_MODELS = [
    "lstm",
    "gru",
    "cnn",
    "cnn_lstm",
    "conv_lstm",
    "autoencoder",
    "unet",
    "transformer",
]


def get_dl_suite_status() -> dict[str, Any]:
    return {
        "torch_available": TORCH_AVAILABLE,
        "torch_version": torch.__version__ if TORCH_AVAILABLE else None,
        "cuda_available": bool(torch.cuda.is_available()) if TORCH_AVAILABLE else False,
        "models": AVAILABLE_MODELS,
    }


def run_dl_forward_check(model_name: str, input_dim: int = 3, seq_len: int = 6, grid_size: int = 8) -> dict[str, Any]:
    """Run a deterministic real-time shape & inference check for any of the 8 PyTorch DL architectures."""
    if not TORCH_AVAILABLE:
        return {
            "status": "unavailable",
            "reason": "PyTorch (torch) is not installed in this environment.",
            "model": model_name,
        }
    if model_name not in AVAILABLE_MODELS:
        raise ValueError(f"Unknown model '{model_name}'. Expected one of {AVAILABLE_MODELS}.")

    torch.manual_seed(42)
    with torch.no_grad():
        if model_name == "lstm":
            m = LSTMForecaster(input_dim)
            out = m(torch.zeros(2, seq_len, input_dim))
        elif model_name == "gru":
            m = GRUForecaster(input_dim)
            out = m(torch.zeros(2, seq_len, input_dim))
        elif model_name == "cnn":
            m = SpatialCNN(input_dim)
            out = m(torch.zeros(2, input_dim, grid_size, grid_size))
        elif model_name == "cnn_lstm":
            m = CNNLSTM(input_dim)
            out = m(torch.zeros(2, seq_len, input_dim, grid_size, grid_size))
        elif model_name == "conv_lstm":
            m = ConvLSTMForecaster(input_dim)
            out = m(torch.zeros(2, seq_len, input_dim, grid_size, grid_size))
        elif model_name == "autoencoder":
            m = ThermalAutoencoder(input_dim)
            out = m(torch.zeros(2, input_dim))
        elif model_name == "unet":
            m = MiniUNet(input_dim)
            out = m(torch.zeros(2, input_dim, grid_size, grid_size))
        else:
            m = TemporalTransformer(input_dim)
            out = m(torch.zeros(2, seq_len, input_dim))

    return {
        "status": "ready",
        "model": model_name,
        "output_shape": list(out.shape),
        "sample_mean": float(np.mean(out.numpy())),
    }
