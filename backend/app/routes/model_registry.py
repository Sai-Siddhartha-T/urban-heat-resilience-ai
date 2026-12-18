"""Authoritative Heatwise module-to-model wiring registry (/api/models/registry)."""
from __future__ import annotations

from fastapi import APIRouter

from app.services.dl_suite import TORCH_AVAILABLE

router = APIRouter(prefix="/api/models/registry", tags=["models"])


def _has_pkg(name: str) -> bool:
    try:
        __import__(name)
        return True
    except ImportError:
        return False


@router.get("")
def get_model_registry():
    lime_ok = _has_pkg("lime")
    pysal_ok = _has_pkg("libpysal") and _has_pkg("esda")
    return {
        "modules": [
            {
                "module": "Thermal Intelligence Map",
                "models": ["CNN", "U-Net", "Hotspot Detection", "DBSCAN"],
                "endpoints": ["/api/india/city/observations", "/api/models/dl-suite/check", "/api/models/suite"],
                "status": "ready" if TORCH_AVAILABLE else "partial (CNN/U-Net require PyTorch)",
            },
            {
                "module": "Heat Analytics",
                "models": ["Random Forest", "XGBoost", "LightGBM", "LSTM"],
                "endpoints": ["/api/models/suite", "/api/models/dl-suite/check"],
                "status": "ready" if TORCH_AVAILABLE else "partial (LSTM requires PyTorch)",
            },
            {
                "module": "Environmental Drivers",
                "models": ["SHAP", "TreeSHAP", "PySAL", "Spatial Regression / Local Moran's I"],
                "endpoints": ["/api/explanations/suite"],
                "status": "ready" if pysal_ok else "partial (PySAL missing; built-in NumPy/SciPy active)",
            },
            {
                "module": "Heat Risk Intelligence",
                "models": ["Random Forest Classifier", "K-Means Clustering", "Exposure-Risk Scoring"],
                "endpoints": ["/api/models/suite", "/api/risk/summary"],
                "status": "ready",
            },
            {
                "module": "AI Explanations",
                "models": ["SHAP", "TreeSHAP", "LIME", "Permutation Importance", "Partial Dependence"],
                "endpoints": ["/api/explanations/suite"],
                "status": "ready" if lime_ok else "partial (LIME missing)",
            },
            {
                "module": "Mitigation Planning",
                "models": ["Scenario Modelling", "Sensitivity Analysis"],
                "endpoints": ["/api/simulation/run"],
                "status": "ready",
            },
            {
                "module": "Intervention Optimization",
                "models": ["OR-Tools CP-SAT", "Spatial Constraints"],
                "endpoints": ["/api/optimization/run"],
                "status": "ready",
            },
            {
                "module": "Historical Heat Monitoring",
                "models": ["LSTM", "GRU", "Temporal Observation Comparison"],
                "endpoints": ["/api/india/city/observations", "/api/models/dl-suite/check"],
                "status": "ready" if TORCH_AVAILABLE else "partial (LSTM/GRU require PyTorch)",
            },
            {
                "module": "Anomaly Detection",
                "models": ["Isolation Forest", "Autoencoder"],
                "endpoints": ["/api/models/suite", "/api/models/dl-suite/check"],
                "status": "ready" if TORCH_AVAILABLE else "partial (Autoencoder requires PyTorch)",
            },
        ]
    }
