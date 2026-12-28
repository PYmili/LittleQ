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

    def apply(
        self, mood: Mood | str, energy_delta: float = 0.0, affinity_delta: float = 0.0
    ) -> None:
        """应用一次情感分析结果：更新 mood，并在边界内累加 energy / affinity。"""
        self.mood = Mood(mood)
        self.energy = _clamp(self.energy + energy_delta)
        self.affinity = _clamp(self.affinity + affinity_delta)

    def describe(self) -> str:
        return f"mood={self.mood.value}, energy={self.energy:.2f}, affinity={self.affinity:.2f}"

    def to_event(self, session_id: str) -> Emotion:
        return Emotion(
            session_id=session_id,
            mood=self.mood,
            energy=self.energy,
            affinity=self.affinity,
        )
