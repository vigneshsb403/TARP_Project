"""
Physiologically correlated vital signs generator.

Generates realistic vital signs with proper correlations between parameters:
- If SpO2 drops, HR tends to increase (compensatory tachycardia)
- If temp increases, HR increases (~10 bpm per degree Celsius)
- Hypotension triggers increased HR
- Respiratory distress affects both RR and SpO2
"""
import random
from dataclasses import dataclass
from typing import Optional, Dict, Any
from enum import Enum
import math


class PatientState(str, Enum):
    STABLE = "stable"
    DETERIORATING = "deteriorating"
    IMPROVING = "improving"
    CRITICAL = "critical"
    SEPTIC = "septic"


@dataclass
class VitalRanges:
    """Normal ranges for vital signs."""
    hr_min: float = 60
    hr_max: float = 100
    sbp_min: float = 100
    sbp_max: float = 140
    dbp_min: float = 60
    dbp_max: float = 90
    spo2_min: float = 95
    spo2_max: float = 100
    rr_min: float = 12
    rr_max: float = 20
    temp_min: float = 36.1
    temp_max: float = 37.2


class VitalsGenerator:
    """
    Generates physiologically correlated vital signs.

    Supports different patient states and event-driven simulation.
    """

    def __init__(self):
        self.normal_ranges = VitalRanges()
        self._patient_states: Dict[int, Dict[str, Any]] = {}

    def initialize_patient(
        self,
        patient_id: int,
        state: PatientState = PatientState.STABLE,
        acuity_level: float = 0.5,
    ) -> Dict[str, Any]:
        """
        Initialize a patient's baseline vital signs.

        Args:
            patient_id: Unique patient identifier
            state: Initial patient state
            acuity_level: 0.0 (healthy) to 1.0 (critical)
        """
        # Generate baseline vitals based on acuity
        baseline = self._generate_baseline(acuity_level)

        self._patient_states[patient_id] = {
            "state": state,
            "acuity": acuity_level,
            "baseline": baseline,
            "current": baseline.copy(),
            "trend": 0.0,  # -1 to 1, deteriorating to improving
            "events": [],
        }

        return baseline

    def _generate_baseline(self, acuity: float) -> Dict[str, float]:
        """Generate baseline vitals based on acuity level."""
        # Higher acuity = more abnormal values
        ranges = self.normal_ranges

        # Interpolate between normal and abnormal based on acuity
        def interpolate(normal_val: float, abnormal_val: float) -> float:
            noise = random.gauss(0, 0.1)
            return normal_val + (abnormal_val - normal_val) * acuity + noise

        hr_normal = random.uniform(ranges.hr_min, ranges.hr_max)
        hr_abnormal = random.uniform(100, 140) if acuity > 0.5 else random.uniform(50, 70)

        sbp_normal = random.uniform(ranges.sbp_min, ranges.sbp_max)
        sbp_abnormal = random.uniform(80, 95) if acuity > 0.6 else random.uniform(145, 180)

        spo2_normal = random.uniform(96, 100)
        spo2_abnormal = random.uniform(85, 94)

        temp_normal = random.uniform(ranges.temp_min, ranges.temp_max)
        temp_abnormal = random.uniform(38.0, 40.0) if acuity > 0.5 else random.uniform(35.0, 36.0)

        rr_normal = random.uniform(ranges.rr_min, ranges.rr_max)
        rr_abnormal = random.uniform(22, 35) if acuity > 0.5 else random.uniform(6, 10)

        return {
            "hr": interpolate(hr_normal, hr_abnormal),
            "sbp": interpolate(sbp_normal, sbp_abnormal),
            "dbp": interpolate(sbp_normal * 0.6, sbp_abnormal * 0.6),
            "spo2": interpolate(spo2_normal, spo2_abnormal),
            "rr": interpolate(rr_normal, rr_abnormal),
            "temp": interpolate(temp_normal, temp_abnormal),
            "gcs": max(3, min(15, int(15 - acuity * 8 + random.randint(-1, 1)))),
        }

    def generate_vitals(
        self,
        patient_id: int,
        elapsed_minutes: int = 0,
    ) -> Dict[str, Any]:
        """
        Generate next vital signs reading with physiological correlations.

        Args:
            patient_id: Patient identifier
            elapsed_minutes: Minutes since last reading
        """
        if patient_id not in self._patient_states:
            self.initialize_patient(patient_id)

        state = self._patient_states[patient_id]
        current = state["current"].copy()
        baseline = state["baseline"]
        trend = state["trend"]

        # Apply state-based modifications
        current = self._apply_state_effects(current, state["state"], trend)

        # Apply physiological correlations
        current = self._apply_correlations(current)

        # Add realistic variation
        current = self._add_variation(current, elapsed_minutes)

        # Clamp to valid ranges
        current = self._clamp_vitals(current)

        # Update state
        state["current"] = current

        return {
            "hr": round(current["hr"], 1),
            "sbp": round(current["sbp"], 0),
            "dbp": round(current["dbp"], 0),
            "spo2": round(current["spo2"], 1),
            "rr": round(current["rr"], 0),
            "temp": round(current["temp"], 1),
            "gcs": int(current["gcs"]),
        }

    def _apply_state_effects(
        self,
        vitals: Dict[str, float],
        state: PatientState,
        trend: float,
    ) -> Dict[str, float]:
        """Apply effects based on patient state."""
        if state == PatientState.DETERIORATING:
            # Gradual worsening
            vitals["hr"] += random.uniform(1, 3)
            vitals["sbp"] -= random.uniform(1, 3)
            vitals["spo2"] -= random.uniform(0.2, 0.5)
            vitals["rr"] += random.uniform(0.5, 1)

        elif state == PatientState.CRITICAL:
            # Severe abnormalities
            vitals["hr"] = random.uniform(110, 150)
            vitals["sbp"] = random.uniform(70, 90)
            vitals["spo2"] = random.uniform(80, 90)
            vitals["rr"] = random.uniform(25, 40)
            vitals["gcs"] = random.randint(3, 10)

        elif state == PatientState.SEPTIC:
            # Sepsis pattern: fever, tachycardia, hypotension, tachypnea
            vitals["temp"] = random.uniform(38.5, 40.5)
            vitals["hr"] = random.uniform(100, 140)
            vitals["sbp"] = random.uniform(80, 100)
            vitals["rr"] = random.uniform(22, 35)

        elif state == PatientState.IMPROVING:
            # Gradual normalization
            ranges = self.normal_ranges
            vitals["hr"] += (ranges.hr_min + ranges.hr_max) / 2 - vitals["hr"] * 0.1
            vitals["spo2"] += (100 - vitals["spo2"]) * 0.1

        return vitals

    def _apply_correlations(self, vitals: Dict[str, float]) -> Dict[str, float]:
        """
        Apply physiological correlations between vital signs.
        """
        # Hypoxia compensation: low SpO2 -> increased HR
        if vitals["spo2"] < 92:
            compensation = (92 - vitals["spo2"]) * 2
            vitals["hr"] += compensation

        # Fever effect: increased temp -> increased HR (~10 bpm per °C above 37)
        if vitals["temp"] > 37:
            fever_effect = (vitals["temp"] - 37) * 10
            vitals["hr"] += fever_effect

        # Hypotension compensation: low BP -> increased HR
        if vitals["sbp"] < 100:
            compensation = (100 - vitals["sbp"]) * 0.5
            vitals["hr"] += compensation

        # Respiratory distress: high RR often correlates with lower SpO2
        if vitals["rr"] > 25:
            vitals["spo2"] -= (vitals["rr"] - 25) * 0.3

        # DBP is typically 60-65% of SBP
        vitals["dbp"] = vitals["sbp"] * random.uniform(0.58, 0.68)

        return vitals

    def _add_variation(
        self,
        vitals: Dict[str, float],
        elapsed_minutes: int,
    ) -> Dict[str, float]:
        """Add realistic random variation."""
        # Variation scales with time since last reading
        time_factor = min(elapsed_minutes / 60, 1.0) * 0.5 + 0.5

        vitals["hr"] += random.gauss(0, 3 * time_factor)
        vitals["sbp"] += random.gauss(0, 5 * time_factor)
        vitals["spo2"] += random.gauss(0, 0.5 * time_factor)
        vitals["rr"] += random.gauss(0, 1 * time_factor)
        vitals["temp"] += random.gauss(0, 0.1 * time_factor)

        return vitals

    def _clamp_vitals(self, vitals: Dict[str, float]) -> Dict[str, float]:
        """Clamp vitals to valid physiological ranges."""
        vitals["hr"] = max(30, min(200, vitals["hr"]))
        vitals["sbp"] = max(60, min(220, vitals["sbp"]))
        vitals["dbp"] = max(40, min(140, vitals["dbp"]))
        vitals["spo2"] = max(70, min(100, vitals["spo2"]))
        vitals["rr"] = max(4, min(50, vitals["rr"]))
        vitals["temp"] = max(34, min(42, vitals["temp"]))
        vitals["gcs"] = max(3, min(15, vitals["gcs"]))
        return vitals

    def set_patient_state(
        self,
        patient_id: int,
        state: PatientState,
        trend: float = 0.0,
    ) -> None:
        """
        Update patient state for future vital generation.

        Args:
            patient_id: Patient identifier
            state: New patient state
            trend: -1.0 (deteriorating) to 1.0 (improving)
        """
        if patient_id not in self._patient_states:
            self.initialize_patient(patient_id)

        self._patient_states[patient_id]["state"] = state
        self._patient_states[patient_id]["trend"] = max(-1, min(1, trend))

    def trigger_event(
        self,
        patient_id: int,
        event_type: str,
        severity: float = 0.5,
    ) -> Dict[str, float]:
        """
        Trigger a clinical event that affects vitals.

        Args:
            patient_id: Patient identifier
            event_type: Type of event (e.g., "hemorrhage", "respiratory_failure")
            severity: 0.0 to 1.0

        Returns:
            Updated vital signs
        """
        if patient_id not in self._patient_states:
            self.initialize_patient(patient_id)

        state = self._patient_states[patient_id]
        current = state["current"]

        if event_type == "hemorrhage":
            current["hr"] += 30 * severity
            current["sbp"] -= 40 * severity
            current["spo2"] -= 5 * severity

        elif event_type == "respiratory_failure":
            current["spo2"] -= 15 * severity
            current["rr"] += 15 * severity
            current["hr"] += 20 * severity

        elif event_type == "cardiac_arrest":
            current["hr"] = random.choice([0, 150, 180])  # Asystole or VT/VF
            current["sbp"] = random.uniform(0, 50)
            current["spo2"] = random.uniform(60, 80)
            current["gcs"] = 3

        elif event_type == "fever_spike":
            current["temp"] += 2 * severity
            current["hr"] += 20 * severity

        elif event_type == "pain":
            current["hr"] += 15 * severity
            current["sbp"] += 20 * severity
            current["rr"] += 5 * severity

        state["current"] = self._clamp_vitals(current)
        state["events"].append({"type": event_type, "severity": severity})

        return self.generate_vitals(patient_id)

    def interpolate_vitals(
        self,
        start_vitals: Dict[str, float],
        end_vitals: Dict[str, float],
        progress: float,
    ) -> Dict[str, float]:
        """
        Interpolate between two vital sign readings.

        Args:
            start_vitals: Starting vital signs
            end_vitals: Ending vital signs
            progress: 0.0 to 1.0

        Returns:
            Interpolated vital signs
        """
        result = {}
        for key in start_vitals:
            if key in end_vitals:
                # Smooth interpolation with slight noise
                diff = end_vitals[key] - start_vitals[key]
                # Use smoothstep for natural progression
                smooth_progress = progress * progress * (3 - 2 * progress)
                result[key] = start_vitals[key] + diff * smooth_progress
                # Add small noise
                if key != "gcs":
                    result[key] += random.gauss(0, abs(diff) * 0.05)
                else:
                    result[key] = int(result[key])

        return self._clamp_vitals(result)
