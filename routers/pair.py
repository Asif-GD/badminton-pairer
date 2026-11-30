from typing import Final, Any

from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError
from pymongo.results import InsertOneResult, UpdateResult
from starlette import status

from database.models import UserSession, user_sessions_dependency
from database.req_res_models import NewPlayersResponse, NewPlayersRequest, PairingsResponse, \
    PairingsWithBenchedPlayerResponse, SplitPlayersRequest, SplitPlayersResponse
from pair_players import pair_4_6_or_8_players, pair_5_9_10_or_11_players, pair_7_players, pair_12_players, split, \
    PLAYERS_PER_DOUBLES_GAME
from session_utils import create_session_id

pair_router = APIRouter(
    prefix="/pair",
    tags=["pair"],
)

# test accounts -> placeholders
FOUR_PLAYERS: Final[str] = "place_holder_4"
FIVE_PLAYERS: Final[str] = "place_holder_5"
SIX_PLAYERS: Final[str] = "place_holder_6"
SEVEN_PLAYERS: Final[str] = "place_holder_7"
EIGHT_PLAYERS: Final[str] = "place_holder_8"
NINE_PLAYERS: Final[str] = "place_holder_9"
TEN_PLAYERS: Final[str] = "place_holder_10"
ELEVEN_PLAYERS: Final[str] = "place_holder_11"
TWELVE_PLAYERS: Final[str] = "place_holder_12"


@pair_router.post(
    "/register",
    response_description="The new record’s id, the registered players and a success status.",
    response_model=NewPlayersResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"description": "The user has the same set of players already registered under them."},
    },
)
async def register_players(
        new_players: NewPlayersRequest,
        user_sessions: user_sessions_dependency
) -> NewPlayersResponse:
    """
        Creates a new user record with the list of players under the user in the 'user_sessions' Collection.\f

    :param new_players: Incoming request body containing the new list of players.
    :param user_sessions: Injected user_sessions collection dependency.
    :return: The '_id' from the db, the list of players, and a status message 'Players registered successfully.'
        wrapped in NewPlayersResponse model.
    :raises HTTPException 409: In case the user has the same set of players already registered under them.
    """
    # TODO: hardcoded for now -- will come from the discord bot.
    username: str = f"place_holder_{len(new_players.players)}"
    # session_id is indexed and unique, we sort players into a new list before passing to create_session_id()
    sorted_player_list: list[str] = sorted(new_players.players)  # sort list for uniformity

    session_id: str = create_session_id(username=username, player_list=sorted_player_list)

    new_user_session: UserSession = UserSession(
        username=username,
        session_id=session_id,
        no_of_players=len(new_players.players),
        players=sorted_player_list,
    )

    # we insert only when the user hasn't already registered the same set of players.
    try:
        # model_dump() converts the Pydantic model instance to a plain dict
        # insert_one() requires a dict/Mapping, not a model instance
        result: InsertOneResult = await user_sessions.insert_one(
            new_user_session.model_dump(by_alias=True, exclude={"id"})
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You've already registered this exact set of players. "
                   "Use command '/list_players' to view your registered set of players. "
                   "Use command '/help' for more information."
        ) from None

    registered_players: str = ", ".join(new_players.players)  # -> converts list[str] to str

    response: NewPlayersResponse = NewPlayersResponse(
        id=str(result.inserted_id),
        players=registered_players,
        status="Players registered successfully."
    )

    return response


@pair_router.patch(
    "/shuffle",
    response_description="The list of players paired with benched players (if any).",
    response_model=PairingsResponse | PairingsWithBenchedPlayerResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"description": "No user record exists."},
        500: {"description": "If the stored player count is outside the supported range."},
    },
)
async def shuffle_players(
        user_sessions: user_sessions_dependency
) -> PairingsResponse | PairingsWithBenchedPlayerResponse:
    """
        Shuffles players and pairs them into teams and returns it to user.\f

    :param user_sessions: Injected user_sessions collection dependency.
    :return: The players paired into teams wrapped in a PairingsResponse or PairingsWithBenchedPlayerResponse model.
    :raises HTTPException 404: If no user record exists.
    :raises HTTPException 500: If the stored player count is outside the supported range (data-integrity issue).
    """
    # TODO: hardcoded for now -- will come from the discord bot.
    username: str = FIVE_PLAYERS
    filter_query: dict[str, Any] = {
        "username": username
    }
    # fields to include, '_id' is always included by default (can't combine include & exclude, except for '_id')
    projection: dict[str, int] = {
        "no_of_players": 1,
        "players": 1,
        "benched_players": 1,
        "lucky_players": 1,
        "seventh_player": 1,
        "_id": 0
    }

    # find_one() because user will have at most one session (for now)

    # doc : {
    #     "no_of_players" : int,
    #     "players" : list[str],
    #     "benched_players": list[str],
    #     "lucky_players": list[str],
    #     "seventh_player": str
    # }

    doc: dict[str, Any] | None = await user_sessions.find_one(filter_query, projection)

    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No session found for user '{username}'. Please register."
        )

    db_player_count: int = doc["no_of_players"]
    db_players: list[str] = doc["players"]
    db_benched_players: list[str] = doc["benched_players"]
    db_lucky_players: list[str] = doc["lucky_players"]
    db_seventh_player: str | None = doc["seventh_player"]

    if db_player_count in {4, 6, 8}:
        return await handle_4_6_or_8_player_pairings(players=db_players)
    elif db_player_count in {5, 9, 10, 11}:
        return await handle_5_9_10_or_11_player_pairings(username=username, players=db_players,
                                                         benched_players=db_benched_players,
                                                         user_sessions=user_sessions)
    elif db_player_count == 7:
        return await handle_7_player_pairings(username=username, players=db_players, lucky_players=db_lucky_players,
                                              seventh_player=db_seventh_player, user_sessions=user_sessions)
    elif db_player_count == 12:
        return await handle_12_player_pairings(players=db_players)
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process this request. Please try again. "
                   "Use command '/help' for more information."
        )


async def handle_4_6_or_8_player_pairings(players: list[str]) -> PairingsResponse:
    """
        Pairs the players and wraps it into the PairingsResponse model.

    :param players: The list of players to be paired.
    :return: The paired players wrapped in a PairingsResponse model.
    """
    pairings: dict[str, str] = pair_4_6_or_8_players(player_list=players)

    response: PairingsResponse = PairingsResponse(
        teams=pairings
    )

    return response


async def handle_5_9_10_or_11_player_pairings(
        username: str, players: list[str], benched_players: list[str],
        user_sessions: user_sessions_dependency
) -> PairingsWithBenchedPlayerResponse:
    """
        Pairs the players and wraps it into the PairingsWithBenchedPlayerResponse model. Also updates db.

    :param username: The username under whom the players are registered.
    :param players: The list of players to be paired.
    :param benched_players: The list of players already benched, if any.
    :param user_sessions: Injected user_sessions collections dependency.
    :return: The paired players and benched players wrapped in a PairingsWithBenchedPlayerResponse model.
    :raises HTTPException 404: If the user's session was not found during the update (e.g. deleted concurrently).
    """
    pairings, benched_players = pair_5_9_10_or_11_players(player_list=players, benched_player_list=benched_players)

    filter_query: dict[str, Any] = {
        "username": username
    }
    fields_to_update: dict[str, Any] = {
        "benched_players": benched_players
    }

    # update_one() because a user can have at most one registered set of players i.e. one record of players.
    result: UpdateResult = await user_sessions.update_one(
        filter_query,
        update={
            "$set": fields_to_update
        },
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No session found for user '{username}'. Please register."
        )

    # we only return the players benched this turn and not the entire list
    # a doubles game is always four players, no matter the number of courts.
    no_of_players_to_be_benched: int = len(players) % PLAYERS_PER_DOUBLES_GAME
    # players benched this pairing are appended to the end of the list
    # so, extracting only them using list slice
    benched_players_this_turn: list[str] = benched_players[- no_of_players_to_be_benched:]
    players_display: str = ", ".join(benched_players_this_turn)  # converts the list[str] to str

    response: PairingsWithBenchedPlayerResponse = PairingsWithBenchedPlayerResponse(
        teams=pairings,
        benched_players=players_display
    )

    return response


async def handle_7_player_pairings(
        username: str, players: list[str], lucky_players: list[str],
        seventh_player: str | None, user_sessions: user_sessions_dependency
) -> PairingsResponse:
    """
        Pairs the players and wraps it into the PairingsResponse model. Also updates db.

    :param username: The username under whom the players are registered.
    :param players: The list of players to be paired.
    :param lucky_players: The list of players who was a lucky player at previous pairings, if any.
    :param seventh_player: The lucky player from the previous pairing stored as seventh player in the db.
    :param user_sessions: Injected user_sessions collections dependency.
    :return: The paired players wrapped in a PairingsResponse model.
    :raises HTTPException 404: If the user's session was not found during the update (e.g. deleted concurrently).
    """
    pairings, lucky_players, seventh_player = pair_7_players(player_list=players, lucky_player_list=lucky_players,
                                                             seventh_player=seventh_player)

    filter_query: dict[str, Any] = {
        "username": username
    }
    fields_to_update: dict[str, Any] = {
        "lucky_players": lucky_players,
        "seventh_player": seventh_player
    }

    # update_one() because a user can have at most one registered set of players i.e. one record of players.
    result: UpdateResult = await user_sessions.update_one(
        filter_query,
        update={
            "$set": fields_to_update
        },
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No session found for user '{username}'. Please register."
        )

    response: PairingsResponse = PairingsResponse(
        teams=pairings
    )

    return response


async def handle_12_player_pairings(players: list[str]) -> PairingsResponse:
    """
        Pairs the players and wraps it into the PairingsResponse model.

    :param players: The list of players to be paired.
    :return: The paired players wrapped in a PairingsResponse model.
    """
    pairings: dict[str, str] = pair_12_players(player_list=players)

    response: PairingsResponse = PairingsResponse(
        teams=pairings
    )

    return response


@pair_router.post(
    "/split",
    response_description="The list of players in pairs of two.",
    response_model=SplitPlayersResponse,
    status_code=status.HTTP_200_OK,
)
async def split_players(new_players: SplitPlayersRequest) -> SplitPlayersResponse:
    """
        Split the players in pairs of two given by the user, randomly.\f

    :param new_players: The list of players to be paired.
    :return: The pairings of players and unpaired player, if any wrapped in a SplitPlayersResponse.
    """

    pairings, unpaired_player = split(player_list=new_players.players)

    response: SplitPlayersResponse = SplitPlayersResponse(
        teams=pairings,
        unpaired_player=unpaired_player
    )

    return response
