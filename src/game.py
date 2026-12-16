from typing import List, Tuple
import random
import copy

from src.llm_wrapper import LLMModel
from src.schemas import (
    Results, 
    Code, 
    Choice, 
    Teams, 
    BoardInfo, 
    TeamWords,
    Words, 
    RoundTeamData,
    Round,
    TeamData,
    PlayerData,
    TeamColor,
    AllTeamColors,
    Role
)
from src.tools import indicate_secret_code, choose_words
from src.prompts import (
    captain_system_prompt, 
    guesser_system_prompt, 
    captain_round_message, 
    guesser_round_message
)
from src.words import WORDS


class Board:

    words: list[str]
    first_team_color: TeamColor
    second_team_color: TeamColor
    board_info: BoardInfo
    known_words: list[str]

    def __init__(self, words: List[str] = [w.lower().strip() for w in WORDS]):
        self._set_up_board(words)
        return
    
    def _set_up_board(self, words: List[str]) -> None:
        self.words: List[str] = self.generate_game_words(words)
        self._set_teams_order()
        self._split_team_words()
        return

    def _set_teams_order(self) -> None:
        team_order = random.sample([TeamColor.RED, TeamColor.BLUE], 2)
        self.first_team_color = team_order[0]
        self.second_team_color = team_order[1]
        return
    
    def generate_game_words(self, words: List[str]) -> List[str]:
        return random.sample(words, 25)
    
    def _split_team_words(self):

        if self.first_team_color == TeamColor.RED:
            red_words = self.words[:9]
            blue_words = self.words[9:17]
        else:
            blue_words = self.words[:9]
            red_words = self.words[9:17]

        neutral_words = self.words[17:-1]
        self.board_info = BoardInfo(
            game_words = Words(
                separatedly = TeamWords(red=red_words, blue=blue_words, neutral=neutral_words),
                mixed = copy.deepcopy(self.words)
            ),
            black_word = self.words[-1],
            words_to_play = Words(
                separatedly = TeamWords(red=red_words, blue=blue_words, neutral=neutral_words),
                mixed = copy.deepcopy(self.words)
            )
        )
        return

    def remove_guessed_word(self, word: str, team_color: AllTeamColors | TeamColor) -> None:
        self.board_info.words_to_play.mixed.remove(word)
        self.board_info.words_to_play.separatedly[team_color.value].remove(word)
        self.board_info.known_words.append(word)
        return
     


class Player:

    name: str
    role: Role
    temperature: float
    seed: int | None
    tools: List
    model: LLMModel
    team: TeamColor
    model_name: str

    def __init__(
            self, 
            name: str,
            model: LLMModel,
            tools: List,
            role: Role
        ):
        self.name = name
        self.role = role
        self.model = model
        self.model.tools = tools
        self.temperature = self.model.temperature
        self.seed = self.model.seed
        self.tools = tools
        self.model_name = self.model.model_name
        return
    
    def set_team(self, color: TeamColor) -> None:
        self.team = color
        return
    

class Captain(Player):

    name: str
    role: Role
    temperature: float
    seed: int | None
    tools: List
    model: LLMModel
    team: TeamColor
    model_name: str

    def __init__(
            self, 
            name: str,
            model: LLMModel,
            tools: List = [indicate_secret_code],
            role: Role = Role.CAPTAIN,
        ) -> None:
        super().__init__(
            name,  
            model,
            tools,
            role
        )
    
    def say_secret_code(
            self, 
            game_history, 
            red_words, 
            blue_words, 
            neutral_words, 
            black_word
        ) -> tuple[Code, str]:
        msg = captain_round_message.format(
                team_color=self.team.value, 
                game_history=game_history,
                red_words=red_words,
                blue_words=blue_words,
                neutral_words=neutral_words,
                black_word=black_word
            )
        system_prompt = dict(role="system", content=captain_system_prompt)
        round_message = dict(role="user", content=msg)
        response = self.model.chat([system_prompt, round_message])
        args = response.tool_call.args
        return Code(
            word=args["word"], 
            number=args["number"], 
            justification=args["justification"],
            words_related=eval(args["words_related"]) if type(args["words_related"]) == str else args["words_related"]
        ), msg
    

class Guesser(Player):

    name: str
    role: Role
    temperature: float
    seed: int | None
    tools: List
    model: LLMModel
    team: TeamColor
    model_name: str

    def __init__(
            self, 
            name: str,
            model: LLMModel,
            tools: List = [choose_words],
            role: Role = Role.GUESSER
        ) -> None:
        super().__init__(
            name, 
            model, 
            tools,
            role
        )

    def say_chosen_words(self, game_history, words, secret_code: Tuple) -> tuple[Choice, str]:
        msg = guesser_round_message.format(
                team_color=self.team.value, 
                game_history=game_history,
                words=words,
                secret_code=secret_code
            )
        system_prompt = dict(role="system", content=guesser_system_prompt)
        round_message = dict(role="user", content=msg)
        response = self.model.chat([system_prompt, round_message])
        args = response.tool_call.args
        return Choice(
            words = eval(args["words"]) if type(args["words"]) == str else args["words"],
            justification = args["justification"]
        ), msg


class Team:

    color: TeamColor
    players: List[Captain | Guesser]
    captain: Captain
    guesser: Guesser

    def __init__(
            self, 
            color: TeamColor,
            players: List[Captain | Guesser]
        ) -> None:
        self.color = color
        self.players = players
        self._set_player_roles()
        self._set_players_teams()
        return
    
    def _set_players_teams(self):
        for player in self.players:
            player.set_team(self.color)

    def _set_player_roles(self) -> None:
        if isinstance(self.players[0], Captain) and isinstance(self.players[1], Guesser):
            self.captain = self.players[0]
            self.guesser = self.players[1]
        elif isinstance(self.players[1], Captain) and isinstance(self.players[0], Guesser):
            self.captain = self.players[1]
            self.guesser = self.players[0]
        else:
            raise Exception(f"Wrong player roles for {self.players}")
    
    @staticmethod
    def get_opposite_team_color(color: TeamColor) -> TeamColor:
        return TeamColor.RED if color == TeamColor.BLUE else TeamColor.BLUE 


class SecretCodeGame:

    team_blue: Team
    team_red: Team
    board: Board
    round: int
    game_over: bool
    game_history: List
    winner_team: TeamColor

    def __init__(
            self,
            team_blue: Team,
            team_red: Team,
            board: Board
    ):
        self.team_blue = team_blue
        self.team_red = team_red
        self.board = board
        self.round = 0
        self.game_over = False
        self.game_history = []
        return
    
    def get_teams_order(self) -> List[Team]:
        teams = {
            TeamColor.RED: self.team_red,
            TeamColor.BLUE: self.team_blue
        }
        first_team = teams[self.board.first_team_color]
        second_team = teams[self.board.second_team_color]
        return [first_team, second_team]
    
    def play(self) -> None:
        total_rounds_info = []
        while not self.game_over:
            # print("\n\n\nGame History")
            # print(self.game_history)
            self.game_history.append(f"\n**Round {self.round}**")
            first_team, second_team = self.get_teams_order()
            first_team_round_info = self._play_round(first_team)
            second_team_round_info = self._play_round(second_team)
            self.round += 1
            round_info = Round(
                round = self.round,
                blue_team = first_team_round_info if first_team.color == "blue" else second_team_round_info,
                red_team = second_team_round_info if second_team.color == "red" else first_team_round_info
            )
            total_rounds_info.append(round_info)
        self.save_results(total_rounds_info)
        return
    
    def _play_round(self, team: Team) -> RoundTeamData:
        secret_code, captain_prompt = team.captain.say_secret_code(
            game_history="\n".join(self.game_history),
            red_words=self.board.board_info.words_to_play.separatedly[AllTeamColors.RED.value],
            blue_words=self.board.board_info.words_to_play.separatedly[AllTeamColors.BLUE.value],
            neutral_words=self.board.board_info.words_to_play.separatedly[AllTeamColors.NEUTRAL.value],
            black_word=self.board.board_info.black_word
        )
        guesser_choice, guesser_prompt = team.guesser.say_chosen_words(
            game_history="\n".join(self.game_history),
            words=self.board.board_info.words_to_play.mixed,
            secret_code=(secret_code.word, secret_code.number)
        ) # TODO: implement chosen words validation?

        msg = f"""Team {team.color} turn.
            Captain said the following secret code: {secret_code.word}, {secret_code.number}."""
        self.game_history.append(msg)

        self._evaluate_guessed_words(guesser_choice.words, team)
        return RoundTeamData(
            secret_code = secret_code,
            guesser_choice = guesser_choice,
            captain_prompt = captain_prompt,
            guesser_prompt = guesser_prompt
        )
            
    def _evaluate_guessed_words(self, guessed_words: List[str], team: Team):
        opposite_team_color: TeamColor = team.get_opposite_team_color(team.color)
        for word in guessed_words:
            # TODO: save chosen word if previous word was correct: valid_words.append(word)

            if word.lower() == self.board.board_info.black_word:
                self.game_over = True
                self.winner_team: TeamColor = opposite_team_color
                break

            elif word.lower() in self.board.board_info.words_to_play.separatedly[team.color.value]:
                self.board.remove_guessed_word(word.lower(), team.color)
                self.game_history.append(
                    f"""{team.color.value} team Guesser chooses the word '{word}' which belongs to the group '{team.color.value}'"""
                )
                if len(self.board.board_info.words_to_play.separatedly[team.color.value]) == 0:
                    self.game_over = True
                    self.winner_team: TeamColor = team.color
                    break

            elif word.lower() in self.board.board_info.words_to_play.separatedly[opposite_team_color.value]:
                self.board.remove_guessed_word(word.lower(), opposite_team_color)
                self.game_history.append(
                    f"""{team.color.value} team Guesser chooses the word '{word}' which belongs to the group '{opposite_team_color.value}'"""
                )
                break
            
            elif word.lower() in self.board.board_info.words_to_play.separatedly[AllTeamColors.NEUTRAL.value]:
                self.board.remove_guessed_word(word.lower(), AllTeamColors.NEUTRAL)
                self.game_history.append(
                    f"""{team.color} team Guesser chooses the word '{word}' which belongs to the group 'neutral'"""
                )
                break

            else:
                raise Exception("Guessed word does not exist")
        
    def save_results(self, rounds_info: List[Round]) -> None:
        self.results = Results(
            words = self.board.board_info.game_words.separatedly,
            team_order = [self.board.first_team_color, self.board.second_team_color],
            teams = Teams(
                blue = TeamData(
                    captain = PlayerData(
                        model_name = self.team_blue.captain.model_name,
                        temperature = self.team_blue.captain.temperature,
                        seed = self.team_blue.captain.seed
                    ),
                    guesser = PlayerData(
                        model_name = self.team_blue.guesser.model_name,
                        temperature = self.team_blue.guesser.temperature,
                        seed = self.team_blue.guesser.seed
                    ),
                ),
                red = TeamData(
                    captain = PlayerData(
                        model_name = self.team_red.captain.model_name,
                        temperature = self.team_red.captain.temperature,
                        seed = self.team_red.captain.seed
                    ),
                    guesser = PlayerData(
                        model_name = self.team_red.guesser.model_name,
                        temperature = self.team_red.guesser.temperature,
                        seed = self.team_red.guesser.seed
                    )
                ),
            ),
            num_rounds = self.round,
            rounds_info = rounds_info,
            winner_team = self.winner_team
        )
        return