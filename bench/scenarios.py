"""Benchmark scenarios: what the 'user' says, what the camera shows, what a correct answer contains."""
from __future__ import annotations

from dataclasses import dataclass, field

from .scenes import BLANK, Scene


@dataclass
class Scenario:
    id: str
    question: str
    timeline: list[tuple[float, Scene]]  # (seconds after the question audio starts, scene)
    expect_any: list[str] = field(default_factory=list)  # at least one must appear in the reply
    expect_all: list[str] = field(default_factory=list)  # every one must appear
    lead_in_s: float = 1.5  # show the first scene this long before speaking
    barge_in: str | None = None  # if set, interrupt the reply with this utterance
    tests: str = ""


SCENARIOS: list[Scenario] = [
    Scenario(
        "number_card", "What number is written on the card I'm holding up?",
        [(0, Scene(bg="white", shape="card", color="blue", text="7", text_color="white"))],
        expect_any=["7", "seven"], tests="OCR on a static scene",
    ),
    Scenario(
        "shape_color", "What color is the circle?",
        [(0, Scene(bg="gray", shape="circle", color="red"))],
        expect_any=["red"], tests="colour grounding",
    ),
    Scenario(
        "read_word", "Can you read the word on the screen?",
        [(0, Scene(bg="white", text="BANANA", text_color="black"))],
        expect_any=["banana"], tests="OCR of a word",
    ),
    Scenario(
        "scene_change", "Now what shape am I showing you right now?",
        [(0, Scene(bg="gray", shape="square", color="green")),
         (0.9, Scene(bg="gray", shape="triangle", color="yellow"))],
        expect_any=["triangle"], tests="recency: the view changed while the user was talking",
    ),
    Scenario(
        "two_views", "Which two colors did the shapes I just showed you have?",
        [(0, Scene(bg="gray", shape="circle", color="red")),
         (1.6, Scene(bg="gray", shape="square", color="blue"))],
        expect_all=["red", "blue"], lead_in_s=1.5,
        tests="retention: an earlier view must survive frame filtering",
    ),
    Scenario(
        "memory_set", "Please remember the number on this card.",
        [(0, Scene(bg="white", shape="card", color="orange", text="42", text_color="black"))],
        expect_any=["42", "forty-two", "forty two"], tests="sets up a cross-turn memory check",
    ),
    Scenario(
        "memory_recall", "What number did I show you a moment ago?",
        [(0, BLANK)],
        expect_any=["42", "forty-two", "forty two"], tests="conversation context across turns",
    ),
    Scenario(
        "barge_in", "Please describe everything you can see, in as much detail as possible.",
        [(0, Scene(bg="white", shape="triangle", color="purple", text="HELLO", text_color="black"))],
        barge_in="Okay, stop. Thank you.", tests="interruption while the agent is speaking",
    ),
]

BY_ID = {s.id: s for s in SCENARIOS}
