#!/usr/bin/env python3
"""
Train ML models using synthetic historical data.

Trains the LSTM demand predictor model on generated admission patterns.
"""
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.services.ml.predictor import DemandPredictorModel, DemandPredictorTrainer
from app.services.simulation.admission_generator import AdmissionGenerator


def generate_training_data(
    days: int = 90,
    sequence_length: int = 168,
    forecast_horizons: int = 12,
) -> tuple:
    """
    Generate training data from synthetic admission patterns.

    Returns:
        Tuple of (X_train, y_train, X_val, y_val)
    """
    print("Generating synthetic training data...")

    generator = AdmissionGenerator(base_daily_admissions=50)

    # Generate historical admissions
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    admissions = generator.generate_historical_data(days=days, end_date=end_date)

    # Department mapping
    dept_types = [
        "icu", "emergency", "operating_room", "general_ward",
        "nicu", "labor_delivery", "outpatient", "radiology"
    ]

    # Create hourly admission counts per department
    total_hours = days * 24
    admission_counts = np.zeros((total_hours, len(dept_types)))
    acuity_sums = np.zeros((total_hours, len(dept_types)))
    acuity_counts = np.zeros((total_hours, len(dept_types)))

    for admission in admissions:
        hour_idx = int((admission.timestamp - start_date).total_seconds() / 3600)
        if 0 <= hour_idx < total_hours:
            dept_idx = dept_types.index(admission.department_type) if admission.department_type in dept_types else 0
            admission_counts[hour_idx, dept_idx] += 1
            acuity_sums[hour_idx, dept_idx] += admission.acuity
            acuity_counts[hour_idx, dept_idx] += 1

    # Calculate average acuity
    with np.errstate(divide='ignore', invalid='ignore'):
        avg_acuity = np.where(acuity_counts > 0, acuity_sums / acuity_counts, 0.5)

    # Create sequences
    X_list = []
    y_list = []

    input_size = 24  # Features per timestep

    for i in range(sequence_length, total_hours - forecast_horizons):
        # Input features
        features = np.zeros((sequence_length, input_size))

        for j in range(sequence_length):
            hour_idx = i - sequence_length + j
            hour_time = start_date + timedelta(hours=hour_idx)

            # Time features
            features[j, 0] = hour_time.hour / 24.0
            features[j, 1] = hour_time.weekday() / 7.0
            features[j, 2] = hour_time.month / 12.0

            # Admission counts per department
            for dept_idx in range(min(8, len(dept_types))):
                features[j, 3 + dept_idx] = admission_counts[hour_idx, dept_idx] / 10.0
                features[j, 11 + dept_idx] = avg_acuity[hour_idx, dept_idx]

        # Target: admissions and acuity for next forecast_horizons
        target = np.zeros((len(dept_types), forecast_horizons, 2))

        for h in range(forecast_horizons):
            for dept_idx in range(len(dept_types)):
                target[dept_idx, h, 0] = admission_counts[i + h, dept_idx]
                target[dept_idx, h, 1] = avg_acuity[i + h, dept_idx]

        X_list.append(features)
        y_list.append(target)

    X = np.array(X_list, dtype=np.float32)
    y = np.array(y_list, dtype=np.float32)

    # Split into train/val (80/20)
    split_idx = int(len(X) * 0.8)
    X_train, X_val = X[:split_idx], X[split_idx:]
    y_train, y_val = y[:split_idx], y[split_idx:]

    print(f"Generated {len(X_train)} training samples, {len(X_val)} validation samples")

    return X_train, y_train, X_val, y_val


def train_model(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    epochs: int = 50,
    batch_size: int = 32,
) -> DemandPredictorModel:
    """Train the demand predictor model."""

    # Create model
    model = DemandPredictorModel(
        input_size=24,
        hidden_size=128,
        num_layers=2,
        num_departments=8,
        forecast_horizons=12,
        dropout=0.2,
    )

    trainer = DemandPredictorTrainer(model, learning_rate=0.001)

    # Create data loaders
    train_dataset = TensorDataset(
        torch.tensor(X_train),
        torch.tensor(y_train),
    )
    val_dataset = TensorDataset(
        torch.tensor(X_val),
        torch.tensor(y_val),
    )

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size)

    print(f"\nTraining model for {epochs} epochs...")
    print("-" * 50)

    best_val_loss = float('inf')
    patience_counter = 0
    patience = 10

    for epoch in range(epochs):
        train_loss = trainer.train_epoch(train_loader)
        val_loss, val_mae = trainer.validate(val_loader)

        trainer.scheduler.step(val_loss)

        if epoch % 5 == 0 or epoch == epochs - 1:
            print(f"Epoch {epoch + 1:3d}: train_loss={train_loss:.4f}, "
                  f"val_loss={val_loss:.4f}, val_mae={val_mae:.4f}")

        # Early stopping
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            # Save best model
            trainer.save_model(settings.demand_model_path)
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print(f"\nEarly stopping at epoch {epoch + 1}")
                break

    return model


def main():
    """Main training function."""
    print("=" * 60)
    print("Staffing Scheduler - ML Model Training")
    print("=" * 60)

    # Ensure model directory exists
    Path(settings.ml_models_dir).mkdir(parents=True, exist_ok=True)

    # Generate training data
    X_train, y_train, X_val, y_val = generate_training_data(
        days=90,  # 90 days of history
        sequence_length=168,  # 7 days input
        forecast_horizons=12,  # 12 hours prediction
    )

    # Train model
    model = train_model(
        X_train, y_train, X_val, y_val,
        epochs=50,
        batch_size=32,
    )

    print("\n" + "=" * 60)
    print("Training completed!")
    print(f"Model saved to: {settings.demand_model_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
