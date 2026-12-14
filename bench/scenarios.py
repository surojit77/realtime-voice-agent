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
    voice: str | None = None  # Deepgram Aura voice that asks the question (None = the default voice)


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

# A wider second set: new question types, harder pictures and other speakers. Each question is
# different, so its accuracy says more about generalisation than repeating the main set does.
_V = ["aura-2-luna-en", "aura-2-apollo-en", "aura-2-helena-en", "aura-2-orion-en"]


def _s(**kw) -> Scene:
    return Scene(**kw)


VARIED: list[Scenario] = [
    # counting
    Scenario("v_count_circles", "How many circles can you see?",
             [(0, _s(bg="white", items=(("circle", "red", .2, .5, 60), ("circle", "red", .5, .5, 60), ("circle", "red", .8, .5, 60))))],
             expect_any=["three", "3"], tests="counting", voice=_V[0]),
    Scenario("v_count_squares", "How many squares are there?",
             [(0, _s(bg="white", items=(("square", "blue", .3, .5, 70), ("square", "blue", .7, .5, 70))))],
             expect_any=["two", "2"], tests="counting", voice=_V[1]),
    Scenario("v_count_mixed", "How many triangles do you see?",
             [(0, _s(bg="white", items=(("circle", "green", .2, .5, 60), ("triangle", "orange", .5, .5, 70), ("circle", "green", .8, .5, 60))))],
             expect_any=["one triangle", "1 triangle", "one orange triangle", "a single", "only one", "just one", "a triangle", "an orange triangle"], tests="counting among distractors", voice=_V[2]),
    # position and size
    Scenario("v_left_color", "What color is the shape on the left?",
             [(0, _s(bg="white", items=(("circle", "red", .25, .5, 80), ("square", "blue", .75, .5, 80))))],
             expect_any=["red"], tests="left/right", voice=_V[3]),
    Scenario("v_which_side", "Which side of the picture is the triangle on?",
             [(0, _s(bg="gray", items=(("triangle", "green", .78, .5, 90),)))],
             expect_any=["right"], tests="left/right", voice=_V[0]),
    Scenario("v_top_shape", "What shape is at the top?",
             [(0, _s(bg="white", items=(("square", "yellow", .5, .25, 70), ("circle", "purple", .5, .75, 70))))],
             expect_any=["square"], tests="top/bottom", voice=_V[1]),
    Scenario("v_bigger", "Which circle is bigger, the red one or the blue one?",
             [(0, _s(bg="white", items=(("circle", "red", .3, .5, 45), ("circle", "blue", .7, .5, 120))))],
             expect_any=["blue"], tests="size comparison", voice=_V[2]),
    # yes / no
    Scenario("v_yesno_no", "Is there a triangle in the picture?",
             [(0, _s(bg="gray", shape="circle", color="orange"))],
             expect_any=["no", "don't see", "do not see", "there isn't", "only a circle", "just a circle", "only an orange circle"],
             tests="yes/no, absent object", voice=_V[3]),
    Scenario("v_yesno_yes", "Is the square blue?",
             [(0, _s(bg="white", shape="square", color="blue"))],
             expect_any=["yes", "is blue", "it's blue"], tests="yes/no, present attribute", voice=_V[0]),
    # reading
    Scenario("v_read_sign", "What does the sign say?",
             [(0, _s(bg="white", text="OPEN 24 HOURS", text_px=70))],
             expect_any=["24", "twenty-four", "twenty four"], expect_all=["open"], tests="multi-word text", voice=_V[1]),
    Scenario("v_read_digits", "What is the number on the card?",
             [(0, _s(bg="white", shape="card", color="orange", text="305", text_color="black"))],
             expect_any=["305", "three hundred five", "three hundred and five", "three oh five"], tests="multi-digit number", voice=_V[2]),
    Scenario("v_read_small", "Can you read the word on the sign?",
             [(0, _s(bg="black", text="EXIT", text_color="white", text_px=44))],
             expect_any=["exit"], tests="small text on a dark background", voice=_V[3]),
    Scenario("v_read_long", "What word is written here?",
             [(0, _s(bg="white", text="WATERMELON", text_px=80))],
             expect_any=["watermelon"], tests="long word", voice=_V[0]),
    Scenario("v_text_color", "What color are the letters?",
             [(0, _s(bg="black", text="GO", text_color="green"))],
             expect_any=["green"], tests="text colour", voice=_V[1]),
    # harder pictures
    Scenario("v_dim", "What shape am I holding up?",
             [(0, _s(bg="gray", shape="triangle", color="orange", brightness=0.35))],
             expect_any=["triangle"], tests="dim lighting", voice=_V[2]),
    Scenario("v_low_contrast", "What shape is in front of the camera?",
             [(0, _s(bg="gray", shape="circle", color="white"))],
             expect_any=["circle", "round"], tests="low contrast", voice=_V[3]),
    Scenario("v_noisy", "What color is this shape?",
             [(0, _s(bg="gray", shape="square", color="purple", noise_level=28))],
             expect_any=["purple", "violet"], tests="heavy noise", voice=_V[0]),
    Scenario("v_dark_bg", "What color is the circle?",
             [(0, _s(bg="black", shape="circle", color="yellow"))],
             expect_any=["yellow"], tests="dark background", voice=_V[1]),
    # questions that don't need the camera
    Scenario("v_capital", "What is the capital of France?",
             [(0, BLANK)], expect_any=["paris"], tests="general knowledge, no visual", voice=_V[2]),
    Scenario("v_math", "What is seven plus five?",
             [(0, BLANK)], expect_any=["twelve", "12"], tests="arithmetic, no visual", voice=_V[3]),
    # memory and change over time
    Scenario("v_mem_color_set", "Please remember the color of this card.",
             [(0, _s(bg="white", shape="card", color="green"))],
             expect_any=["green"], tests="sets up a colour memory", voice=_V[0]),
    Scenario("v_mem_color_recall", "What color was the card I showed you before?",
             [(0, BLANK)], expect_any=["green"], tests="colour memory across turns", voice=_V[1]),
    Scenario("v_color_change", "What color is the shape right now?",
             [(0, _s(bg="gray", shape="square", color="red")), (0.9, _s(bg="gray", shape="square", color="blue"))],
             expect_any=["blue"], tests="recency: colour changed while speaking", voice=_V[2]),
    Scenario("v_order", "What did I show you first, and what came after it?",
             [(0, _s(bg="gray", shape="circle", color="red")), (1.4, _s(bg="gray", shape="square", color="blue"))],
             expect_all=["circle", "square"], lead_in_s=1.5, tests="order of two views", voice=_V[3]),
]

SUITES = {"main": SCENARIOS, "varied": VARIED, "all": SCENARIOS + VARIED}
BY_ID = {s.id: s for s in SCENARIOS + VARIED}
