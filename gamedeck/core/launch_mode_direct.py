"""When nothing is left to choose, the wrapper is answered without a dialog. Never a default among real choices."""
import re
from .launch_modes import LaunchModeError

SERVICE_MODES = frozenset({'connect'})  # A launcher's sign-in/update entry is not a way to play.
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,179}')


class DirectChoice:
    def __init__(self, clock, ttl=60.0):
        self.clock, self.ttl, self.armed = clock, ttl, {}

    def arm(self, game_id, mode):
        """One-shot choice made in GameDeck just before it starts the shortcut; checked against the plan when used."""
        if not all(isinstance(value, str) and NAME.fullmatch(value) for value in (game_id, mode)):
            raise LaunchModeError('invalid_request')
        self.armed = {game_id: (mode, self.clock() + self.ttl)}

    @staticmethod
    def sole(modes):
        """The only mode that plays the game, or None when there is a choice."""
        play = [row['id'] for row in modes if row['id'] not in SERVICE_MODES]
        return play[0] if len(play) == 1 else None

    def take(self, game_id, modes, sole=True):
        """The armed mode if it is still valid for this plan, else the only mode that plays the game, else None.

        `sole=False`: one way to play, yet something else is offered at launch (the game's public servers): ask."""
        mode, expires = self.armed.pop(game_id, (None, 0.0))
        if mode is not None and self.clock() < expires and any(row['id'] == mode for row in modes):
            return mode
        return self.sole(modes) if sole else None
