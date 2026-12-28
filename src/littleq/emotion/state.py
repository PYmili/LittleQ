from dataclasses import dataclass

from littleq.protocol import Emotion, Mood


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class EmotionState:
    mood: Mood = Mood.CALM
    energy: float = 0.5
    affinity: float = 0.5

    def __post_init__(self) -> None:
        self.energy = _clamp(self.energy)
        self.affinity = _clamp(self.affinity)

    def to_event(self, session_id: str) -> Emotion:
        return Emotion(
            session_id=session_id,
            mood=self.mood,
            energy=self.energy,
            affinity=self.affinity,
        )
