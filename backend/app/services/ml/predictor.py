"""
LSTM/GRU based demand prediction model.

Single multi-output model that predicts demand for all departments.
Includes confidence intervals for fan chart visualization.
"""
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings


class DemandPredictorModel(nn.Module):
    """
    Multi-output LSTM model for hospital demand prediction.

    Architecture:
    - Shared LSTM encoder
    - Department-specific prediction heads
    - Outputs mean and std for confidence intervals
    """

    def __init__(
        self,
        input_size: int = 24,  # Features per timestep
        hidden_size: int = 128,
        num_layers: int = 2,
        num_departments: int = 8,
        forecast_horizons: int = 12,  # Hours to predict
        dropout: float = 0.2,
    ):
        super().__init__()

        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.num_departments = num_departments
        self.forecast_horizons = forecast_horizons

        # Shared LSTM encoder
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0,
            bidirectional=False,
        )

        # Output layers for each department
        # Predicts: admissions_mean, admissions_std, acuity_mean, acuity_std
        self.output_heads = nn.ModuleList([
            nn.Sequential(
                nn.Linear(hidden_size, 64),
                nn.ReLU(),
                nn.Dropout(dropout),
                nn.Linear(64, forecast_horizons * 4),  # 4 outputs per horizon
            )
            for _ in range(num_departments)
        ])

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Forward pass.

        Args:
            x: Input tensor of shape (batch, seq_len, input_size)

        Returns:
            Tuple of (predictions, uncertainties) both of shape
            (batch, num_departments, forecast_horizons, 2)
        """
        # LSTM encoding
        lstm_out, (hidden, cell) = self.lstm(x)

        # Use last hidden state
        last_hidden = hidden[-1]  # (batch, hidden_size)

        predictions = []
        uncertainties = []

        for head in self.output_heads:
            out = head(last_hidden)  # (batch, horizons * 4)
            out = out.view(-1, self.forecast_horizons, 4)

            # Split into mean and std
            pred_mean = out[:, :, :2]  # admissions, acuity means
            pred_std = torch.exp(out[:, :, 2:])  # Ensure positive std

            predictions.append(pred_mean)
            uncertainties.append(pred_std)

        # Stack across departments
        predictions = torch.stack(predictions, dim=1)  # (batch, depts, horizons, 2)
        uncertainties = torch.stack(uncertainties, dim=1)

        return predictions, uncertainties


class DemandPredictor:
    """
    Service for demand prediction using trained LSTM model.
    """

    def __init__(self, model_path: Optional[str] = None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # Model configuration
        self.input_size = 24  # Hour of day + historical features
        self.hidden_size = 128
        self.num_layers = 2
        self.num_departments = 8
        self.forecast_horizons = 12
        self.sequence_length = 168  # 7 days of hourly data

        # Initialize model
        self.model = DemandPredictorModel(
            input_size=self.input_size,
            hidden_size=self.hidden_size,
            num_layers=self.num_layers,
            num_departments=self.num_departments,
            forecast_horizons=self.forecast_horizons,
        ).to(self.device)

        # Load weights if available
        if model_path is None:
            model_path = settings.demand_model_path

        if os.path.exists(model_path):
            self.model.load_state_dict(torch.load(model_path, map_location=self.device))
            self.model.eval()
            self._model_loaded = True
        else:
            self._model_loaded = False

        # Department mapping
        self.department_types = [
            "icu", "emergency", "operating_room", "general_ward",
            "nicu", "labor_delivery", "outpatient", "radiology"
        ]

    async def predict(
        self,
        department_ids: Optional[List[int]],
        horizon_hours: int,
        db: AsyncSession,
    ) -> List[Dict[str, Any]]:
        """
        Generate demand predictions for specified departments.

        Args:
            department_ids: List of department IDs (None = all)
            horizon_hours: Number of hours to predict
            db: Database session

        Returns:
            List of prediction dictionaries
        """
        from app.models.department import Department

        # Get departments
        if department_ids:
            result = await db.execute(
                select(Department).where(Department.id.in_(department_ids))
            )
        else:
            result = await db.execute(select(Department))

        departments = result.scalars().all()
        dept_map = {d.type: d.id for d in departments}

        # Get historical data for feature generation
        features = await self._prepare_features(db, departments)

        # Generate predictions
        predictions = []
        current_time = datetime.utcnow()

        # Scale uncertainty for wider horizons (no retraining needed)
        std_scale = max(1.0, horizon_hours / 12.0)

        if self._model_loaded:
            # Use model for predictions
            with torch.no_grad():
                x = torch.tensor(features, dtype=torch.float32).unsqueeze(0).to(self.device)
                pred_mean, pred_std = self.model(x)

                pred_mean = pred_mean.cpu().numpy()[0]
                pred_std = pred_std.cpu().numpy()[0] * std_scale
        else:
            # Generate baseline predictions if no model
            pred_mean, pred_std = self._generate_baseline_predictions(
                departments, horizon_hours
            )
            # Apply std scaling to baseline predictions too
            pred_std = pred_std * std_scale

        # Format predictions — output all requested hours, wrapping model steps if needed
        ci_factor_90 = 1.645
        ci_factor_50 = 0.674

        for hour in range(horizon_hours):
            pred_time = current_time + timedelta(hours=hour + 1)
            # Re-use last model step when horizon exceeds model output length
            model_hour = min(hour, self.forecast_horizons - 1)

            for dept_idx, dept_type in enumerate(self.department_types):
                if dept_type not in dept_map:
                    continue

                dept_id = dept_map[dept_type]

                admissions_mean = float(pred_mean[dept_idx, model_hour, 0])
                acuity_mean = float(pred_mean[dept_idx, model_hour, 1])
                admissions_std = float(pred_std[dept_idx, model_hour, 0])
                acuity_std = float(pred_std[dept_idx, model_hour, 1])  # noqa: F841

                predictions.append({
                    "time": pred_time,
                    "department_id": dept_id,
                    "predicted_admissions": max(0, admissions_mean),
                    "predicted_acuity_avg": max(0, min(1, acuity_mean)),
                    "confidence_lower": max(0, admissions_mean - ci_factor_90 * admissions_std),
                    "confidence_upper": admissions_mean + ci_factor_90 * admissions_std,
                    "confidence_25": max(0, admissions_mean - ci_factor_50 * admissions_std),
                    "confidence_75": admissions_mean + ci_factor_50 * admissions_std,
                })

        return predictions

    async def _prepare_features(
        self,
        db: AsyncSession,
        departments: List[Any],
    ) -> np.ndarray:
        """Prepare input features from historical data."""
        from app.models.patient import Patient, AcuityScore

        # Initialize feature array
        features = np.zeros((self.sequence_length, self.input_size))

        current_time = datetime.utcnow()

        for i in range(self.sequence_length):
            hour_time = current_time - timedelta(hours=self.sequence_length - i)

            # Time features
            features[i, 0] = hour_time.hour / 24.0  # Hour of day
            features[i, 1] = hour_time.weekday() / 7.0  # Day of week
            features[i, 2] = hour_time.month / 12.0  # Month (seasonality)

            # Query historical data for this hour
            hour_start = hour_time.replace(minute=0, second=0, microsecond=0)
            hour_end = hour_start + timedelta(hours=1)

            # Get admission count for each department
            for dept_idx, dept in enumerate(departments[:8]):  # Max 8 departments
                result = await db.execute(
                    select(func.count(Patient.id)).where(
                        Patient.department_id == dept.id,
                        Patient.admission_date >= hour_start,
                        Patient.admission_date < hour_end,
                    )
                )
                count = result.scalar() or 0
                features[i, 3 + dept_idx] = count / 10.0  # Normalize

        return features

    def _generate_baseline_predictions(
        self,
        departments: List[Any],
        horizon_hours: int,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Generate baseline predictions without trained model."""
        # Use simple statistical patterns
        current_hour = datetime.utcnow().hour

        # Hourly admission patterns (normalized)
        hourly_pattern = np.array([
            0.3, 0.2, 0.15, 0.15, 0.2, 0.3,  # 00:00 - 05:00
            0.5, 0.8, 1.2, 1.4, 1.5, 1.4,     # 06:00 - 11:00
            1.2, 1.3, 1.4, 1.3, 1.2, 1.1,     # 12:00 - 17:00
            1.0, 1.1, 1.0, 0.8, 0.6, 0.4,     # 18:00 - 23:00
        ])

        # Base rates per department
        base_rates = {
            "icu": 0.5,
            "emergency": 2.5,
            "operating_room": 0.8,
            "general_ward": 2.0,
            "nicu": 0.3,
            "labor_delivery": 0.5,
            "outpatient": 1.5,
            "radiology": 0.3,
        }

        pred_mean = np.zeros((self.num_departments, self.forecast_horizons, 2))
        pred_std = np.zeros((self.num_departments, self.forecast_horizons, 2))

        for dept_idx, dept_type in enumerate(self.department_types):
            base_rate = base_rates.get(dept_type, 1.0)

            for hour in range(self.forecast_horizons):
                pred_hour = (current_hour + hour + 1) % 24

                # Predicted admissions
                pred_mean[dept_idx, hour, 0] = base_rate * hourly_pattern[pred_hour]
                pred_std[dept_idx, hour, 0] = pred_mean[dept_idx, hour, 0] * 0.3

                # Predicted acuity (0-1 scale)
                if dept_type in ["icu", "nicu"]:
                    pred_mean[dept_idx, hour, 1] = 0.7
                elif dept_type == "emergency":
                    pred_mean[dept_idx, hour, 1] = 0.5
                else:
                    pred_mean[dept_idx, hour, 1] = 0.3

                pred_std[dept_idx, hour, 1] = 0.1

        return pred_mean, pred_std


class DemandPredictorTrainer:
    """
    Training pipeline for demand prediction model.
    """

    def __init__(
        self,
        model: DemandPredictorModel,
        learning_rate: float = 0.001,
        device: Optional[torch.device] = None,
    ):
        self.model = model
        self.device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)

        self.optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
        self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer, mode='min', patience=5, factor=0.5
        )

    def train_epoch(
        self,
        train_loader: torch.utils.data.DataLoader,
    ) -> float:
        """Train for one epoch."""
        self.model.train()
        total_loss = 0

        for batch_x, batch_y in train_loader:
            batch_x = batch_x.to(self.device)
            batch_y = batch_y.to(self.device)

            self.optimizer.zero_grad()

            pred_mean, pred_std = self.model(batch_x)

            # Negative log-likelihood loss for Gaussian output
            loss = self._gaussian_nll_loss(pred_mean, pred_std, batch_y)

            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            self.optimizer.step()

            total_loss += loss.item()

        return total_loss / len(train_loader)

    def _gaussian_nll_loss(
        self,
        mean: torch.Tensor,
        std: torch.Tensor,
        target: torch.Tensor,
    ) -> torch.Tensor:
        """Gaussian negative log-likelihood loss."""
        variance = std ** 2
        log_variance = torch.log(variance + 1e-6)

        loss = 0.5 * (log_variance + (target - mean) ** 2 / (variance + 1e-6))
        return loss.mean()

    def validate(
        self,
        val_loader: torch.utils.data.DataLoader,
    ) -> Tuple[float, float]:
        """Validate model and return loss and MAE."""
        self.model.eval()
        total_loss = 0
        total_mae = 0

        with torch.no_grad():
            for batch_x, batch_y in val_loader:
                batch_x = batch_x.to(self.device)
                batch_y = batch_y.to(self.device)

                pred_mean, pred_std = self.model(batch_x)

                loss = self._gaussian_nll_loss(pred_mean, pred_std, batch_y)
                mae = torch.abs(pred_mean - batch_y).mean()

                total_loss += loss.item()
                total_mae += mae.item()

        return total_loss / len(val_loader), total_mae / len(val_loader)

    def save_model(self, path: str) -> None:
        """Save model weights."""
        torch.save(self.model.state_dict(), path)

    def load_model(self, path: str) -> None:
        """Load model weights."""
        self.model.load_state_dict(torch.load(path, map_location=self.device))
