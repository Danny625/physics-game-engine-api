from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=28,
        pattern=r"^[\p{L}\p{N} ._!'-]+$",
    ),
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Pig(Input):
    x: float = Field(ge=0, lt=1500)
    y: float = Field(ge=0, lt=670)
    angle: float = Field(default=0, ge=-360, le=360)


class Block(Pig):
    kind: Literal["box", "wheel", "column"]
    material: Literal["wood", "stone"]

    @model_validator(mode="after")
    def above_floor(self):
        height = {
            "box": 82,
            "wheel": 75,
            "column": 160 if self.material == "wood" else 159,
        }
        if self.y >= 700 - height[self.kind] / 2:
            raise ValueError("Block below floor")
        return self


class Stars(Input):
    one: int = Field(ge=0, le=30000)
    two: int = Field(ge=0, le=30000)
    three: int = Field(ge=0, le=30000)


class Layout(Input):
    birds: list[Literal["red", "yellow", "blue", "eagle"]] = Field(
        min_length=1, max_length=20
    )
    pigs: list[Pig] = Field(min_length=1, max_length=40)
    objects: list[Block] = Field(max_length=100)
    stars: Stars


class Publish(Input):
    name: Name
    author: Name
    layout: Layout


class Start(Input):
    player: Name


class Finish(Input):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    score: int = Field(ge=0, le=30000, multiple_of=100)
