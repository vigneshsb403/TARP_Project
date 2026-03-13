"""
Clinical acuity score calculators.

Implements standard scoring systems:
- NEWS (National Early Warning Score)
- MEWS (Modified Early Warning Score)
- SOFA (Sequential Organ Failure Assessment) - simplified
- APACHE II - simplified

All formulas based on published clinical guidelines.
"""
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class VitalsInput:
    """Input vital signs for acuity calculation."""
    hr: Optional[float] = None  # Heart rate
    sbp: Optional[float] = None  # Systolic BP
    dbp: Optional[float] = None  # Diastolic BP
    rr: Optional[float] = None  # Respiratory rate
    spo2: Optional[float] = None  # Oxygen saturation
    temp: Optional[float] = None  # Temperature (Celsius)
    gcs: Optional[int] = None  # Glasgow Coma Scale
    on_oxygen: bool = False
    consciousness: str = "alert"  # alert, voice, pain, unresponsive


class AcuityCalculator:
    """
    Calculator for clinical acuity scores.

    All scores are calculated based on vital signs input.
    """

    def calculate_all(
        self,
        vitals: Dict[str, Any],
        ews_configs: Optional[list] = None,
    ) -> Dict[str, Optional[int]]:
        """
        Calculate all acuity scores from vital signs.

        Args:
            vitals: Dictionary with vital sign values
            ews_configs: Optional list of EWSConfig ORM objects for configurable EWS score

        Returns:
            Dictionary with NEWS, MEWS, SOFA, APACHE, and EWS scores
        """
        scores = {
            "news": self.calculate_news(vitals),
            "mews": self.calculate_mews(vitals),
            "sofa": self.calculate_sofa(vitals),
            "apache": self.calculate_apache(vitals),
        }
        if ews_configs is not None:
            scores["ews"] = self.calculate_ews(vitals, ews_configs)
        return scores

    def calculate_ews(self, vitals: Dict[str, Any], configs: list) -> int:
        """
        Calculate configurable EWS score from EWSConfig DB rows.

        Each EWSConfig row defines thresholds for one vital sign parameter.
        Tiers are evaluated from most severe to least; first match wins.

        Args:
            vitals: Dictionary of vital sign values
            configs: List of EWSConfig ORM objects (one per parameter)

        Returns:
            Integer EWS point total
        """
        total = 0
        for cfg in configs:
            if not cfg.is_active:
                continue

            param = cfg.parameter
            value = vitals.get(param)
            if value is None:
                continue

            # Map consciousness string to numeric for threshold comparison
            if param == "consciousness":
                mapping = {"alert": 0, "voice": 1, "pain": 2, "unresponsive": 3}
                value = mapping.get(str(value).lower(), 0)

            # Severe: below severe_low_max OR above severe_high_min
            if cfg.severe_low_max is not None and value <= cfg.severe_low_max:
                total += cfg.severe_points
                continue
            if cfg.severe_high_min is not None and value >= cfg.severe_high_min:
                total += cfg.severe_points
                continue

            # Moderate low range
            if (
                cfg.moderate_low_min is not None
                and cfg.moderate_low_max is not None
                and cfg.moderate_low_min <= value <= cfg.moderate_low_max
            ):
                total += cfg.moderate_points
                continue
            # Moderate high range
            if (
                cfg.moderate_high_min is not None
                and cfg.moderate_high_max is not None
                and cfg.moderate_high_min <= value <= cfg.moderate_high_max
            ):
                total += cfg.moderate_points
                continue

            # Mild low range
            if (
                cfg.mild_low_min is not None
                and cfg.mild_low_max is not None
                and cfg.mild_low_min <= value <= cfg.mild_low_max
            ):
                total += cfg.mild_points
                continue
            # Mild high range
            if (
                cfg.mild_high_min is not None
                and cfg.mild_high_max is not None
                and cfg.mild_high_min <= value <= cfg.mild_high_max
            ):
                total += cfg.mild_points
                continue

            # Normal range → 0 points (no action needed)

        return total

    def apply_outbreak_acuity_modifier(
        self, scores: Dict[str, Optional[int]], multiplier: float
    ) -> Dict[str, Optional[int]]:
        """
        Scale all numeric acuity scores by an outbreak acuity multiplier.

        Args:
            scores: Dict of score_name -> integer value (or None)
            multiplier: Outbreak-derived multiplier (e.g. 1.2); >= 1.0

        Returns:
            New dict with scaled integer scores
        """
        if multiplier <= 1.0:
            return scores
        return {
            k: int(round(v * multiplier)) if v is not None else None
            for k, v in scores.items()
        }

    def calculate_news(self, vitals: Dict[str, Any]) -> Optional[int]:
        """
        Calculate NEWS2 (National Early Warning Score).

        Score range: 0-20
        Risk levels:
        - 0-4: Low risk
        - 5-6 or 3 in single parameter: Low-medium risk
        - 7+: High risk
        """
        score = 0

        # Respiratory rate
        rr = vitals.get("rr")
        if rr is not None:
            if rr <= 8:
                score += 3
            elif rr <= 11:
                score += 1
            elif rr <= 20:
                score += 0
            elif rr <= 24:
                score += 2
            else:
                score += 3

        # SpO2 (Scale 1 - normal patients)
        spo2 = vitals.get("spo2")
        if spo2 is not None:
            if spo2 <= 91:
                score += 3
            elif spo2 <= 93:
                score += 2
            elif spo2 <= 95:
                score += 1
            else:
                score += 0

        # Supplemental oxygen
        on_oxygen = vitals.get("on_oxygen", 0)
        if on_oxygen:
            score += 2

        # Systolic blood pressure
        sbp = vitals.get("sbp")
        if sbp is not None:
            if sbp <= 90:
                score += 3
            elif sbp <= 100:
                score += 2
            elif sbp <= 110:
                score += 1
            elif sbp <= 219:
                score += 0
            else:
                score += 3

        # Heart rate
        hr = vitals.get("hr")
        if hr is not None:
            if hr <= 40:
                score += 3
            elif hr <= 50:
                score += 1
            elif hr <= 90:
                score += 0
            elif hr <= 110:
                score += 1
            elif hr <= 130:
                score += 2
            else:
                score += 3

        # Consciousness (AVPU)
        consciousness = vitals.get("consciousness", "alert").lower()
        if consciousness == "alert":
            score += 0
        else:  # voice, pain, unresponsive, or new confusion
            score += 3

        # Temperature
        temp = vitals.get("temp")
        if temp is not None:
            if temp <= 35.0:
                score += 3
            elif temp <= 36.0:
                score += 1
            elif temp <= 38.0:
                score += 0
            elif temp <= 39.0:
                score += 1
            else:
                score += 2

        return score

    def calculate_mews(self, vitals: Dict[str, Any]) -> Optional[int]:
        """
        Calculate MEWS (Modified Early Warning Score).

        Score range: 0-14
        Risk levels:
        - 0-2: Low risk
        - 3-4: Medium risk
        - 5+: High risk
        """
        score = 0

        # Systolic blood pressure
        sbp = vitals.get("sbp")
        if sbp is not None:
            if sbp <= 70:
                score += 3
            elif sbp <= 80:
                score += 2
            elif sbp <= 100:
                score += 1
            elif sbp <= 199:
                score += 0
            else:
                score += 2

        # Heart rate
        hr = vitals.get("hr")
        if hr is not None:
            if hr <= 40:
                score += 2
            elif hr <= 50:
                score += 1
            elif hr <= 100:
                score += 0
            elif hr <= 110:
                score += 1
            elif hr <= 129:
                score += 2
            else:
                score += 3

        # Respiratory rate
        rr = vitals.get("rr")
        if rr is not None:
            if rr <= 8:
                score += 2
            elif rr <= 14:
                score += 0
            elif rr <= 20:
                score += 1
            elif rr <= 29:
                score += 2
            else:
                score += 3

        # Temperature
        temp = vitals.get("temp")
        if temp is not None:
            if temp <= 35.0:
                score += 2
            elif temp <= 38.4:
                score += 0
            else:
                score += 2

        # AVPU (consciousness)
        consciousness = vitals.get("consciousness", "alert").lower()
        avpu_scores = {"alert": 0, "voice": 1, "pain": 2, "unresponsive": 3}
        score += avpu_scores.get(consciousness, 0)

        return score

    def calculate_sofa(self, vitals: Dict[str, Any]) -> Optional[int]:
        """
        Calculate simplified SOFA score based on available vitals.

        Full SOFA requires lab values (PaO2/FiO2, platelets, bilirubin, creatinine).
        This simplified version uses available bedside parameters.

        Score range: 0-24 (full), 0-8 (simplified)
        """
        score = 0

        # Cardiovascular - using MAP (Mean Arterial Pressure)
        sbp = vitals.get("sbp")
        dbp = vitals.get("dbp")
        if sbp is not None and dbp is not None:
            map_value = (sbp + 2 * dbp) / 3
            if map_value >= 70:
                score += 0
            elif map_value >= 65:
                score += 1
            else:
                score += 2

        # CNS - Glasgow Coma Scale
        gcs = vitals.get("gcs")
        if gcs is not None:
            if gcs == 15:
                score += 0
            elif gcs >= 13:
                score += 1
            elif gcs >= 10:
                score += 2
            elif gcs >= 6:
                score += 3
            else:
                score += 4

        # Respiratory - using SpO2 as proxy
        spo2 = vitals.get("spo2")
        if spo2 is not None:
            if spo2 >= 96:
                score += 0
            elif spo2 >= 92:
                score += 1
            elif spo2 >= 88:
                score += 2
            else:
                score += 3

        return score

    def calculate_apache(self, vitals: Dict[str, Any]) -> Optional[int]:
        """
        Calculate simplified APACHE II score.

        Full APACHE II requires age points, chronic health points, and many lab values.
        This simplified version uses available physiological parameters.

        Score range: 0-71 (full), 0-32 (simplified)
        """
        score = 0

        # Temperature (rectal, we use measured)
        temp = vitals.get("temp")
        if temp is not None:
            if temp >= 41:
                score += 4
            elif temp >= 39:
                score += 3
            elif temp >= 38.5:
                score += 1
            elif temp >= 36:
                score += 0
            elif temp >= 34:
                score += 1
            elif temp >= 32:
                score += 2
            elif temp >= 30:
                score += 3
            else:
                score += 4

        # Mean Arterial Pressure
        sbp = vitals.get("sbp")
        dbp = vitals.get("dbp")
        if sbp is not None and dbp is not None:
            map_value = (sbp + 2 * dbp) / 3
            if map_value >= 160:
                score += 4
            elif map_value >= 130:
                score += 3
            elif map_value >= 110:
                score += 2
            elif map_value >= 70:
                score += 0
            elif map_value >= 50:
                score += 2
            else:
                score += 4

        # Heart rate
        hr = vitals.get("hr")
        if hr is not None:
            if hr >= 180:
                score += 4
            elif hr >= 140:
                score += 3
            elif hr >= 110:
                score += 2
            elif hr >= 70:
                score += 0
            elif hr >= 55:
                score += 2
            elif hr >= 40:
                score += 3
            else:
                score += 4

        # Respiratory rate
        rr = vitals.get("rr")
        if rr is not None:
            if rr >= 50:
                score += 4
            elif rr >= 35:
                score += 3
            elif rr >= 25:
                score += 1
            elif rr >= 12:
                score += 0
            elif rr >= 10:
                score += 1
            elif rr >= 6:
                score += 2
            else:
                score += 4

        # GCS score (15 - GCS for APACHE)
        gcs = vitals.get("gcs")
        if gcs is not None:
            score += (15 - gcs)

        return score

    def get_risk_level(self, score_type: str, score: int) -> str:
        """
        Get risk level description for a score.

        Args:
            score_type: Type of score (news, mews, sofa, apache)
            score: The calculated score

        Returns:
            Risk level string
        """
        if score_type == "news":
            if score <= 4:
                return "low"
            elif score <= 6:
                return "low_medium"
            elif score <= 8:
                return "medium"
            else:
                return "high"

        elif score_type == "mews":
            if score <= 2:
                return "low"
            elif score <= 4:
                return "medium"
            else:
                return "high"

        elif score_type == "sofa":
            if score <= 2:
                return "low"
            elif score <= 4:
                return "moderate"
            elif score <= 6:
                return "high"
            else:
                return "very_high"

        elif score_type == "apache":
            if score <= 10:
                return "low"
            elif score <= 20:
                return "moderate"
            elif score <= 30:
                return "high"
            else:
                return "very_high"

        return "unknown"
