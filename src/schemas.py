from typing import TypedDict, Any, Optional
from pydantic import BaseModel, Field
from enum import Enum

class TeamColor(Enum):
    RED = "red"
    BLUE = "blue"

class AllTeamColors(Enum):
    RED = "red"
    BLUE = "blue"
    NEUTRAL = "neutral"


class Role(Enum):
    CAPTAIN = "captain"
    GUESSER = "guesser"

class TeamWords(TypedDict):
    red: list[str]
    blue: list[str]
    neutral: list[str]

class Words(BaseModel):
    separatedly: TeamWords = Field(
        description = "Words still to be guessed but separated by team colors (Captain´s view)"
    )
    mixed: list[str] = Field(
        description = "Words still to be guessed but mixed all together (Guesser´s view)"
    )

class BoardInfo(BaseModel):
    game_words: Words
    black_word: str
    right_guessed_words: TeamWords = Field(
        default = TeamWords(red=[], blue=[], neutral=[])
    )
    words_to_play: Words
    known_words: list[str] = Field(default_factory=list)


class LeftTeamWords(TypedDict):
    red: list[str]
    blue: list[str]
    neutral: list[str]
    black: str
    left_words: list[str]
    known: list[str]


class Code(BaseModel):
    model_config = {"str_to_python": True, "validate_assignment": True}
    word: str
    number: int
    justification: str
    words_related: list[str]


class Choice(BaseModel):
    model_config = {"str_to_python": True, "validate_assignment": True}
    words: list[str]
    justification: str


class PlayerData(BaseModel):
    model_name: str
    temperature: float
    seed: int | None


class TeamData(BaseModel):
    captain: PlayerData
    guesser: PlayerData


class Teams(BaseModel):
    blue: TeamData
    red: TeamData


class RoundTeamData(BaseModel):
    secret_code: Code
    guesser_choice: Choice
    captain_prompt: Optional[str]
    guesser_prompt: Optional[str]


class Round(BaseModel):
    round: int
    blue_team: RoundTeamData
    red_team: RoundTeamData


class Results(BaseModel):
    words: TeamWords
    team_order: list[TeamColor]
    teams: Teams
    num_rounds: int
    rounds_info: list[Round]
    winner_team: TeamColor


class ToolCall(BaseModel):
    tool_name: str
    args: dict[str, Any]


class LLMMessage(BaseModel):
    model_name: str
    content: Optional[str]
    tool_call: Optional[ToolCall]