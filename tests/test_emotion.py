from littleq.emotion.state import EmotionState
from littleq.protocol import Mood


def test_emotion_state_defaults():
    state = EmotionState()
    assert state.mood == Mood.CALM
    assert state.energy == 0.5
    assert state.affinity == 0.5


def test_emotion_state_clamps_values():
    state = EmotionState(mood=Mood.HAPPY, energy=1.7, affinity=-0.3)
    assert state.energy == 1.0
    assert state.affinity == 0.0


def test_emotion_state_to_event():
    state = EmotionState(mood=Mood.CURIOUS, energy=0.4, affinity=0.9)
    event = state.to_event("s-1")
    assert event.type == "emotion"
    assert event.session_id == "s-1"
    assert event.mood == Mood.CURIOUS
    assert event.energy == 0.4
    assert event.affinity == 0.9


def test_emotion_state_apply_updates_and_clamps():
    state = EmotionState(mood=Mood.CALM, energy=0.95, affinity=0.05)
    state.apply("happy", energy_delta=0.2, affinity_delta=-0.1)
    assert state.mood == Mood.HAPPY
    assert state.energy == 1.0
    assert state.affinity == 0.0
    assert "mood=happy" in state.describe()
