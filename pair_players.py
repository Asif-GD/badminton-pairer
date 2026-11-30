import random
from typing import Final

PLAYERS_PER_DOUBLES_GAME: Final[int] = 4


def generate_pairs(player_list: list[str]) -> dict[str, str]:
    """
        IMPLEMENTATION: ->
            - Players from the list are split into groups of two, consecutively.

        NOTE: assumes an even-length player_list; the caller is responsible for handling any odd one out.

    :param player_list: The list of players that has to be paired.
    :return: A dict() of players sorted into teams of two.
    """
    team_number: int = 1
    pairs: dict[str, str] = dict()
    for i in range(0, len(player_list), 2):
        pairs[str(team_number)] = f"{player_list[i]}, {player_list[i + 1]}"
        team_number += 1

    return pairs


def split(player_list: list[str]) -> tuple[dict[str, str], str | None]:
    """
        IMPLEMENTATION: -> No priority. No saved session or tracked.
            - Players are paired in random order.
            - If there are odd number of players, one player is chosen at random and remains unpaired.

    :param player_list: The list of players that has to be paired.
    :return: A tuple() of dict(players sorted into teams of two), and an unpaired player if any.
    """
    # random.shuffle + list.pop is cheaper compared to random.choice + list.remove
    player_list_copy: list[str] = player_list.copy()
    random.shuffle(player_list_copy)  # O(n), one pass

    unpaired_player: str | None = None
    if len(player_list_copy) % 2 == 1:
        unpaired_player = player_list_copy.pop()  # O(1) from the end

    teams: dict[str, str] = generate_pairs(player_list_copy)

    return teams, unpaired_player


def pair_4_6_or_8_players(player_list: list[str]) -> dict[str, str]:
    """
        IMPLEMENTATION: -> no priority.
                    - players are paired in random order.

    :param player_list: The list of players that has to be paired.
    :return: A dict() of players sorted into teams of two.
    """
    player_list_copy: list[str] = player_list.copy()
    random.shuffle(player_list_copy)

    teams: dict[str, str] = generate_pairs(player_list_copy)

    return teams


def pair_5_9_10_or_11_players(player_list: list[str], benched_player_list: list[str]) \
        -> tuple[dict[str, str], list[str]]:
    """
        IMPLEMENTATION:
                - bench a random player not already in benched_player_list this cycle;
                    reset when everyone's had a turn.
                - in case of
                    5 or 9 players -> 1 player is benched
                    10 players -> 2 players are benched
                    11 players -> 3 players are benched
                - the remaining four players are paired at random.

    :param player_list: The list of players that has to be paired.
    :param benched_player_list: The list of players who have been benched in previous pairings.
    :return: A tuple() of dict(players sorted into teams of two), list(benched players).
    """

    player_list_copy: list[str] = player_list.copy()
    benched_players: list[str] = benched_player_list.copy()

    # set number of players to be benched
    """
    - in case of
        5 or 9 players -> 1 player is benched
        10 players -> 2 players are benched
        11 players -> 3 players are benched
    """
    # a doubles game is always four players, no matter the number of courts.
    no_of_players_to_be_benched: int = len(player_list_copy) % PLAYERS_PER_DOUBLES_GAME

    """
    - after every player has been benched at least once, the cycle starts over.
    - in case of 
        5 players -> after 5th iteration
        9 players -> after 9th iteration
        10 players -> after 5th iteration
        11 players -> at 4th iteration
    """
    while no_of_players_to_be_benched != 0:
        player_to_be_benched: str = random.choice(player_list_copy)

        # to ensure every player gets benched at least once
        while player_to_be_benched in benched_players:  # reject-sampling
            player_to_be_benched = random.choice(player_list_copy)

        benched_players.append(player_to_be_benched)
        player_list_copy.remove(player_to_be_benched)

        """
        - after every player has been benched at least once, the cycle starts over.
        - caps benched_players below N so the reject-sampling above always has ≥1 candidate
        """
        if len(player_list) == len(benched_players):  # -> note: we use player_list and not player_list_copy
            benched_players.pop(0)

        no_of_players_to_be_benched -= 1

    random.shuffle(player_list_copy)

    teams: dict[str, str] = generate_pairs(player_list_copy)

    return teams, benched_players


def pair_7_players(player_list: list[str], lucky_player_list: list[str], seventh_player: str | None) \
        -> tuple[dict[str, str], list[str], str]:
    """
        IMPLEMENTATION:
            - since there are 7 players, one player a.k.a. lucky_player will play 2 matches in succession
            - lucky_player will be paired with 2nd player and the seventh_player,
                in team 1 and team 4 respectively.
            - the lucky_player will become the seventh_player for next pairing
                as he would have played two matches consecutively.
            - lucky_player & seventh_player will be retrieved from db.
            - a lucky_player list is maintained to ensure everyone gets fair number of games in a session.

    :param player_list: The list of players that has to be paired.
    :param lucky_player_list: The list of players who have been lucky players in previous pairings.
    :param seventh_player: The seventh player of the previous pairing, can be None in case of first pairing.
    :return: A tuple() of dict(players sorted into teams of two), list(lucky players), and seventh player.
    """
    player_list_copy: list[str] = player_list.copy()
    lucky_players: list[str] = lucky_player_list.copy()

    """
    - if every player has been a lucky_player at least once, the cycle starts over.
    - the very first player in the lucky_players list becomes the lucky player again in this pairing.
    - else, a random player becomes a lucky player
    """
    if len(player_list) == len(lucky_players):
        lucky_player_this_pairing: str = lucky_players.pop(0)

    else:
        lucky_player_this_pairing = random.choice(player_list_copy)

        # to ensure every player gets to be lucky_player at least once
        while lucky_player_this_pairing in lucky_players:  # reject-sampling
            lucky_player_this_pairing = random.choice(player_list_copy)

    lucky_players.append(lucky_player_this_pairing)
    player_list_copy.remove(lucky_player_this_pairing)

    if seventh_player is None:  # -> usually in case of first pairing
        seventh_player = random.choice(player_list_copy)

    player_list_copy.remove(seventh_player)

    """
    - the lucky_player and seventh_player positions have to be preserved for proper pairings
    - the lucky_player_this_pairing is inserted twice, at the start and at the end of the list
        to prevent generate_pairs() from running into list index out of range error.
    """
    # todo -> this needs a separate test case.
    random.shuffle(player_list_copy)
    player_list_copy.insert(0, lucky_player_this_pairing)
    player_list_copy.append(seventh_player)
    player_list_copy.append(lucky_player_this_pairing)

    teams: dict[str, str] = generate_pairs(player_list_copy)

    # after the teams are generated, the lucky_player_this_pairing becomes seventh_player for next pairing
    seventh_player = lucky_player_this_pairing

    return teams, lucky_players, seventh_player


def pair_12_players(player_list: list[str]) -> dict[str, str]:
    """
        IMPLEMENTATION: -> no priority.
            - players are paired in random order.

    :param player_list: The list of players that has to be paired.
    :return: A dict() of players sorted into teams of two.
    """
    """
    - NOTE: Although the core logic is the same as pair_4_6_or_8_players(), 
        in the future the return response would change based on number of courts available. 
    - So, keeping it separate for now.
    """
    player_list_copy: list[str] = player_list.copy()
    random.shuffle(player_list_copy)

    teams: dict[str, str] = generate_pairs(player_list_copy)

    return teams
