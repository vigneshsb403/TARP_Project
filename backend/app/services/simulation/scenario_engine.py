"""
Scenario engine for generating and running simulation scenarios.

Supports configurable difficulty levels and custom events.
Event-driven simulation with interpolation for smooth playback.
"""
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession

from .vitals_generator import VitalsGenerator, PatientState
from .patient_generator import PatientGenerator
from .admission_generator import AdmissionGenerator


class DifficultyPreset(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    CHAOS = "chaos"


@dataclass
class DifficultyConfig:
    """Configuration for scenario difficulty."""
    chaos_level: float = 0.5
    surge_frequency: str = "medium"
    staff_availability_rate: float = 0.85
    acuity_variance: float = 0.5
    admission_spike_probability: float = 0.1
    equipment_failure_rate: float = 0.02
    seasonal_intensity: float = 0.5

    @classmethod
    def from_preset(cls, preset: DifficultyPreset) -> "DifficultyConfig":
        """Create config from difficulty preset."""
        presets = {
            DifficultyPreset.EASY: cls(
                chaos_level=0.2,
                surge_frequency="low",
                staff_availability_rate=0.95,
                acuity_variance=0.2,
                admission_spike_probability=0.02,
                equipment_failure_rate=0.0,
                seasonal_intensity=0.3,
            ),
            DifficultyPreset.MEDIUM: cls(
                chaos_level=0.5,
                surge_frequency="medium",
                staff_availability_rate=0.85,
                acuity_variance=0.5,
                admission_spike_probability=0.1,
                equipment_failure_rate=0.02,
                seasonal_intensity=0.5,
            ),
            DifficultyPreset.HARD: cls(
                chaos_level=0.8,
                surge_frequency="high",
                staff_availability_rate=0.70,
                acuity_variance=0.8,
                admission_spike_probability=0.2,
                equipment_failure_rate=0.05,
                seasonal_intensity=0.8,
            ),
            DifficultyPreset.CHAOS: cls(
                chaos_level=1.0,
                surge_frequency="high",
                staff_availability_rate=0.60,
                acuity_variance=1.0,
                admission_spike_probability=0.3,
                equipment_failure_rate=0.08,
                seasonal_intensity=1.0,
            ),
        }
        return presets.get(preset, presets[DifficultyPreset.MEDIUM])


@dataclass
class ScenarioEvent:
    """An event that occurs during scenario playback."""
    time: datetime
    event_type: str
    description: str
    affected_departments: List[str]
    severity: float = 0.5
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ScenarioState:
    """Current state of a running scenario."""
    scenario_id: str
    status: str  # idle, running, paused
    simulated_time: datetime
    real_start_time: datetime
    speed: int
    events_triggered: List[str] = field(default_factory=list)


class ScenarioEngine:
    """
    Engine for generating and running simulation scenarios.

    Supports:
    - Configurable difficulty levels
    - Custom events injection
    - Event-driven simulation with interpolation
    - Playback at variable speeds
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.vitals_gen = VitalsGenerator()
        self.patient_gen = PatientGenerator()
        self.admission_gen = AdmissionGenerator()

        self._current_scenario: Optional[ScenarioState] = None
        self._scenario_data: Dict[str, Any] = {}
        self._stop_flag = False
        self._pause_flag = False

    async def generate(
        self,
        difficulty: str,
        duration_hours: int,
        departments: Optional[List[str]],
        custom_events: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Generate a new scenario with synthetic data.

        Args:
            difficulty: Difficulty preset name
            duration_hours: Duration of scenario
            departments: List of department types (None = all)
            custom_events: Custom events to inject

        Returns:
            Scenario metadata
        """
        scenario_id = str(uuid.uuid4())

        # Get difficulty configuration
        try:
            preset = DifficultyPreset(difficulty)
        except ValueError:
            preset = DifficultyPreset.MEDIUM
        config = DifficultyConfig.from_preset(preset)

        # Default to all departments
        if not departments:
            departments = [
                "icu", "emergency", "general_ward", "operating_room",
                "nicu", "labor_delivery", "outpatient", "radiology"
            ]

        # Generate base data
        start_time = datetime.utcnow()
        end_time = start_time + timedelta(hours=duration_hours)

        # Generate patients for each department
        patients_data = []
        total_patients = 0

        # Base patient counts per department
        dept_patient_counts = {
            "icu": 15,
            "emergency": 20,
            "general_ward": 40,
            "operating_room": 8,
            "nicu": 10,
            "labor_delivery": 8,
            "outpatient": 25,
            "radiology": 5,
        }

        for dept in departments:
            base_count = dept_patient_counts.get(dept, 10)
            # Adjust based on chaos level
            count = int(base_count * (0.8 + config.chaos_level * 0.4))
            patients = self.patient_gen.generate_batch(
                department_type=dept,
                count=count,
                start_date=start_time - timedelta(days=7),
                end_date=start_time,
                discharge_rate=0.3,  # 70% still admitted
            )
            patients_data.extend(patients)
            total_patients += count

        # Generate scheduled events based on difficulty
        events = self._generate_events(
            config=config,
            start_time=start_time,
            end_time=end_time,
            departments=departments,
        )

        # Add custom events
        for custom in custom_events:
            event_time = start_time + timedelta(
                hours=int(custom.get("time", "12:00").split(":")[0]),
                minutes=int(custom.get("time", "12:00").split(":")[1]),
            )
            events.append(ScenarioEvent(
                time=event_time,
                event_type=custom.get("type", "custom"),
                description=custom.get("description", "Custom event"),
                affected_departments=custom.get("departments", departments[:2]),
                severity={"low": 0.3, "medium": 0.6, "high": 0.9}.get(
                    custom.get("severity", "medium"), 0.6
                ),
            ))

        # Sort events by time
        events.sort(key=lambda e: e.time)

        # Generate staff roster
        staff_count = self._generate_staff_roster(
            departments=departments,
            availability_rate=config.staff_availability_rate,
        )

        # Store scenario data
        self._scenario_data[scenario_id] = {
            "config": config,
            "patients": patients_data,
            "events": events,
            "departments": departments,
            "start_time": start_time,
            "end_time": end_time,
        }

        return {
            "id": scenario_id,
            "patient_count": total_patients,
            "staff_count": staff_count,
            "events": [
                {
                    "time": e.time,
                    "type": e.event_type,
                    "description": e.description,
                    "affected_departments": e.affected_departments,
                }
                for e in events
            ],
        }

    def _generate_events(
        self,
        config: DifficultyConfig,
        start_time: datetime,
        end_time: datetime,
        departments: List[str],
    ) -> List[ScenarioEvent]:
        """Generate scenario events based on difficulty."""
        import random
        events = []

        duration_hours = (end_time - start_time).total_seconds() / 3600

        # Surge events
        surge_counts = {"low": 1, "medium": 2, "high": 4}.get(
            config.surge_frequency, 2
        )
        surge_counts = int(surge_counts * duration_hours / 24)

        for _ in range(surge_counts):
            event_time = start_time + timedelta(
                hours=random.uniform(1, duration_hours - 1)
            )
            events.append(ScenarioEvent(
                time=event_time,
                event_type="admission_surge",
                description="Unexpected surge in emergency admissions",
                affected_departments=["emergency", random.choice(departments)],
                severity=config.chaos_level * random.uniform(0.5, 1.0),
            ))

        # Staff callouts
        callout_prob = 1 - config.staff_availability_rate
        callout_count = int(callout_prob * 10 * duration_hours / 24)
        for _ in range(callout_count):
            event_time = start_time + timedelta(
                hours=random.uniform(0, duration_hours)
            )
            events.append(ScenarioEvent(
                time=event_time,
                event_type="staff_callout",
                description="Staff member called in sick",
                affected_departments=[random.choice(departments)],
                severity=0.3,
            ))

        # Equipment issues (realistic extremes only)
        if config.equipment_failure_rate > 0:
            failure_count = int(config.equipment_failure_rate * 5 * duration_hours / 24)
            failure_count = min(failure_count, 3)  # Cap at 3 per scenario
            for _ in range(failure_count):
                event_time = start_time + timedelta(
                    hours=random.uniform(2, duration_hours - 2)
                )
                events.append(ScenarioEvent(
                    time=event_time,
                    event_type="equipment_issue",
                    description="Equipment requiring maintenance",
                    affected_departments=[random.choice(["icu", "operating_room", "radiology"])],
                    severity=0.4,
                ))

        # High acuity patient events
        acuity_events = int(config.acuity_variance * 5 * duration_hours / 24)
        for _ in range(acuity_events):
            event_time = start_time + timedelta(
                hours=random.uniform(0, duration_hours)
            )
            events.append(ScenarioEvent(
                time=event_time,
                event_type="patient_deterioration",
                description="Patient condition deteriorating",
                affected_departments=[random.choice(["icu", "emergency", "general_ward"])],
                severity=random.uniform(0.5, 0.9),
            ))

        return events

    def _generate_staff_roster(
        self,
        departments: List[str],
        availability_rate: float,
    ) -> int:
        """Generate staff roster and return count."""
        # Base staff counts per department
        staff_per_dept = {
            "icu": 25,
            "emergency": 30,
            "general_ward": 40,
            "operating_room": 20,
            "nicu": 15,
            "labor_delivery": 15,
            "outpatient": 20,
            "radiology": 10,
        }

        total = 0
        for dept in departments:
            base = staff_per_dept.get(dept, 15)
            # Adjust available staff
            available = int(base * availability_rate)
            total += available

        return total

    async def run_playback(
        self,
        scenario_id: str,
        speed: int,
        start_from: Optional[datetime],
    ) -> None:
        """
        Run scenario playback at specified speed.

        Args:
            scenario_id: ID of scenario to run
            speed: Simulation speed (1 real second = speed simulated seconds)
            start_from: Starting point in simulation
        """
        if scenario_id not in self._scenario_data:
            return

        data = self._scenario_data[scenario_id]
        start_time = start_from or data["start_time"]
        end_time = data["end_time"]
        events = data["events"]

        self._current_scenario = ScenarioState(
            scenario_id=scenario_id,
            status="running",
            simulated_time=start_time,
            real_start_time=datetime.utcnow(),
            speed=speed,
        )

        self._stop_flag = False
        self._pause_flag = False

        # Event-driven simulation loop
        event_index = 0
        while event_index < len(events):
            # Find next events
            event = events[event_index]

            # Wait until event time (in real time)
            time_until_event = (event.time - self._current_scenario.simulated_time).total_seconds()
            real_wait_seconds = time_until_event / speed

            if real_wait_seconds > 0:
                # Wait in small increments to check for pause/stop
                waited = 0
                while waited < real_wait_seconds:
                    if self._stop_flag:
                        return
                    if self._pause_flag:
                        await asyncio.sleep(0.1)
                        continue

                    await asyncio.sleep(min(0.1, real_wait_seconds - waited))
                    waited += 0.1

                    # Update simulated time
                    self._current_scenario.simulated_time += timedelta(seconds=speed * 0.1)

            # Trigger event
            await self._trigger_event(event)
            self._current_scenario.events_triggered.append(event.event_type)
            event_index += 1

        self._current_scenario.status = "completed"

    async def _trigger_event(self, event: ScenarioEvent) -> None:
        """Trigger a scenario event and update state."""
        from app.services.realtime.websocket_manager import WebSocketManager

        # Broadcast event via WebSocket
        # ws_manager = WebSocketManager()
        # await ws_manager.broadcast_to_channel(
        #     f"alerts",
        #     {
        #         "type": "scenario_event",
        #         "event_type": event.event_type,
        #         "description": event.description,
        #         "departments": event.affected_departments,
        #         "severity": event.severity,
        #         "time": event.time.isoformat(),
        #     }
        # )

        # Generate event-specific data changes
        if event.event_type == "patient_deterioration":
            # Update patient vitals for affected department
            pass

        elif event.event_type == "admission_surge":
            # Generate new patient admissions
            pass

    async def resume_playback(self) -> None:
        """Resume paused playback."""
        self._pause_flag = False
        if self._current_scenario:
            self._current_scenario.status = "running"

    async def reset(self) -> None:
        """Reset scenario to initial state."""
        self._stop_flag = True
        self._pause_flag = False
        self._current_scenario = None
