"""

Application-level Journey state.



Owns the active Journey and coordinates persistent storage without

placing application lifecycle responsibilities inside individual views.

"""



from __future__ import annotations

from ui.viewmodels.battle_compass_vm import (

    ReferenceData,
    load_reference_data,

)



from copy import deepcopy

import json

from pathlib import Path

from typing import Any, Literal





from ui.storage.storage_backend import StorageBackend

from ui.storage.journey_storage import (

    DEFAULT_TEAM_STRATEGY,

    VALID_TEAM_STRATEGIES,

    JourneyLoadResult,

    clear_journey,

    create_journey,

    load_journey,

    save_journey,
    ensure_owned_member_ids,

)





DATA_DIR = Path(__file__).resolve().parents[2] / "data"





AppStartupState = Literal[

    "needs_onboarding",

    "ready",

    "invalid_save",

]





class AppState:

    """Own the active Journey and shared application data."""



    def __init__(

        self,

        *,

        storage: StorageBackend,

        reference_data: ReferenceData | None = None,

    ) -> None:

        import asyncio
        self._progress_lock = asyncio.Lock()
        self.storage = storage

        self._references: dict[str, ReferenceData] = {}
        if reference_data is not None:
            self._references["Sword"] = reference_data



        self.journey: dict | None = None

        self.startup_state: AppStartupState = (

            "needs_onboarding"

        )

        self.load_error: str | None = None

        self.recovered_from_backup = False



    @property

    def game(self) -> str:

        """Return the Journey game; default legacy or empty saves to Sword."""

        from engine.game_support import SUPPORTED_GAMES

        if not isinstance(self.journey, dict):
            return "Sword"
        game = self.journey.get("game", "Sword")
        return game if game in SUPPORTED_GAMES else "Sword"



    def references_for_game(self, game: str) -> ReferenceData:
        """Load and cache references by exact game, including pending onboarding."""
        if game not in self._references:
            self._references[game] = load_reference_data(game=game)
        return self._references[game]

    @property
    def reference_data(self) -> ReferenceData:
        """References always follow the active Journey, never a pending selection."""
        return self.references_for_game(self.game)

    @property

    def starter(self) -> str | None:

        """Return the active Journey's selected starter."""



        if self.journey is None:

            return None



        starter = self.journey.get("starter")



        if isinstance(starter, str):

            return starter



        return None



    @property

    def team_strategy(self) -> str:

        """Return the active Journey's saved Team Strategy."""

        if self.journey is None:

            return DEFAULT_TEAM_STRATEGY

        strategy = self.journey.get(

            "team_strategy",

            DEFAULT_TEAM_STRATEGY,

        )

        if (

            isinstance(strategy, str)

            and strategy in VALID_TEAM_STRATEGIES

        ):

            return strategy

        return DEFAULT_TEAM_STRATEGY



    @property

    def battle_compass_selection(

        self,

    ) -> dict[str, str | None]:

        """Return the saved Battle Compass selection."""



        empty_selection: dict[

            str,

            str | None,

        ] = {

            "trainer": None,

            "battle": None,

            "opponent": None,

        }



        if self.journey is None:

            return empty_selection



        selection = self.journey.get(

            "battle_compass_selection"

        )



        if not isinstance(selection, dict):

            return empty_selection



        return {

            "trainer": (

                selection.get("trainer")

                if isinstance(

                    selection.get("trainer"),

                    str,

                )

                else None

            ),

            "battle": (

                selection.get("battle")

                if isinstance(

                    selection.get("battle"),

                    str,

                )

                else None

            ),

            "opponent": (

                selection.get("opponent")

                if isinstance(

                    selection.get("opponent"),

                    str,

                )

                else None

            ),

        }



    @property

    def active_view(self) -> str:

        """Return the last primary application view saved in the Journey."""



        if self.journey is None:

            return "battle_compass"



        active_view = self.journey.get("active_view")



        if isinstance(active_view, str) and active_view:

            return active_view



        return "battle_compass"



    @property

    def my_journey_data(self) -> dict:

        """Return normalized player-owned My Journey state."""



        default_state = {

            "earned_badges": 0,

            "checklist_initialized": False,

            "planner_initialized": False,

            "planned_pokemon_ids": [],
            "planned_pokemon_forms": {},

            "planned_moves": {},
            "show_nicknames": False,

            "aegislash_stat_guidance_dismissed": False,

            "item_objectives": [],

            "pokemon_objectives": [],

            "hide_obtained_items": False,

            "hide_obtained_pokemon": False,

        }



        if self.journey is None:

            return default_state



        my_journey = self.journey.get("my_journey")

        if not isinstance(my_journey, dict):

            return default_state



        earned_badges = my_journey.get("earned_badges", 0)

        if (

            not isinstance(earned_badges, int)

            or isinstance(earned_badges, bool)

            or not 0 <= earned_badges <= 8

        ):

            earned_badges = 0



        checklist_initialized = my_journey.get(

            "checklist_initialized",

            False,

        )

        if not isinstance(checklist_initialized, bool):

            checklist_initialized = False



        planner_initialized = my_journey.get(

            "planner_initialized",

            False,

        )

        if not isinstance(planner_initialized, bool):

            planner_initialized = False



        planned_pokemon_ids = my_journey.get(

            "planned_pokemon_ids",

            [],

        )

        if not isinstance(planned_pokemon_ids, list):

            planned_pokemon_ids = []

        planned_pokemon_ids = [

            pokemon_id

            for pokemon_id in planned_pokemon_ids

            if isinstance(pokemon_id, str) and pokemon_id.strip()

        ]



        raw_planned_forms = my_journey.get("planned_pokemon_forms", {})
        planned_pokemon_forms: dict[str, dict[str, str]] = {}
        if isinstance(raw_planned_forms, dict):
            for pokemon_id, preference in raw_planned_forms.items():
                if not isinstance(pokemon_id, str) or not isinstance(preference, dict):
                    continue
                fields = {
                    key: val for key, val in preference.items()
                    if key in {"form", "gender", "ability"} and isinstance(val, str)
                }
                if fields:
                    planned_pokemon_forms[pokemon_id] = fields
        raw_planned_moves = my_journey.get("planned_moves", {})

        planned_moves: dict[str, list[dict[str, str | None] | None]] = {}



        if isinstance(raw_planned_moves, dict):

            for raw_pokemon_id, raw_slots in raw_planned_moves.items():

                if not isinstance(raw_pokemon_id, str):

                    continue



                pokemon_id = raw_pokemon_id.strip()

                if not pokemon_id or not isinstance(raw_slots, list):

                    continue



                normalized_slots: list[dict[str, str | None] | None] = []

                for raw_slot in raw_slots[:4]:

                    if raw_slot is None:

                        normalized_slots.append(None)

                        continue



                    if not isinstance(raw_slot, dict):

                        normalized_slots.append(None)

                        continue



                    move_name = raw_slot.get("move_name")

                    source_item_id = raw_slot.get("source_item_id")



                    if not isinstance(move_name, str) or not move_name.strip():

                        normalized_slots.append(None)

                        continue



                    if source_item_id is not None and not isinstance(

                        source_item_id,

                        str,

                    ):

                        source_item_id = None



                    normalized_slots.append({

                        "move_name": move_name.strip(),

                        "source_item_id": (

                            source_item_id.strip()

                            if isinstance(source_item_id, str)

                            and source_item_id.strip()

                            else None

                        ),

                    })



                while len(normalized_slots) < 4:

                    normalized_slots.append(None)



                planned_moves[pokemon_id] = normalized_slots



        aegislash_stat_guidance_dismissed = my_journey.get(

            "aegislash_stat_guidance_dismissed",

            False,

        )

        if not isinstance(aegislash_stat_guidance_dismissed, bool):

            aegislash_stat_guidance_dismissed = False



        item_objectives = my_journey.get("item_objectives", [])

        if not isinstance(item_objectives, list):

            item_objectives = []



        pokemon_objectives = my_journey.get(

            "pokemon_objectives",

            [],

        )

        if not isinstance(pokemon_objectives, list):

            pokemon_objectives = []



        hide_obtained_items = my_journey.get(

            "hide_obtained_items",

            False,

        )

        if not isinstance(hide_obtained_items, bool):

            hide_obtained_items = False



        hide_obtained_pokemon = my_journey.get(

            "hide_obtained_pokemon",

            False,

        )

        if not isinstance(hide_obtained_pokemon, bool):

            hide_obtained_pokemon = False



        return {

            **({"paldea_badges": list(my_journey["paldea_badges"])}
               if self.game in ("Scarlet", "Violet") and "paldea_badges" in my_journey else {}),
            "earned_badges": earned_badges,

            "checklist_initialized": checklist_initialized,

            "planner_initialized": planner_initialized,

            "planned_pokemon_ids": planned_pokemon_ids,
            "planned_pokemon_forms": planned_pokemon_forms,

            "planned_moves": planned_moves,
            "show_nicknames": my_journey.get("show_nicknames") is True,

            "aegislash_stat_guidance_dismissed": (

                aegislash_stat_guidance_dismissed

            ),

            "item_objectives": item_objectives,

            "pokemon_objectives": pokemon_objectives,

            "hide_obtained_items": hide_obtained_items,

            "hide_obtained_pokemon": hide_obtained_pokemon,

        }



    @property

    def earned_badges(self) -> int:

        """Return the number of earned Galar badges."""



        return int(self.my_journey_data["earned_badges"])





    def get_item_quantity_obtained(

        self,

        item_id: str,

    ) -> int:

        """Return saved obtained quantity for a Journey item objective."""



        for record in self.my_journey_data["item_objectives"]:

            if (

                isinstance(record, dict)

                and record.get("id") == item_id

            ):

                quantity = record.get("quantity_obtained", 0)

                if (

                    isinstance(quantity, int)

                    and not isinstance(quantity, bool)

                    and quantity >= 0

                ):

                    return quantity

        return 0



    def is_pokemon_obtained(

        self,

        pokemon_id: str,

    ) -> bool:

        """Return whether a planned Pokémon has been marked caught."""



        for record in self.my_journey_data["pokemon_objectives"]:

            if (

                isinstance(record, dict)

                and record.get("id") == pokemon_id

            ):

                return record.get("obtained") is True

        return False



    @property

    def team_data(self) -> list[dict]:

        """Return the active Journey's mutable team list."""



        if self.journey is None:

            return []



        team = self.journey.get("team")



        if not isinstance(team, list):

            return []



        return team



    @property

    def box_data(self) -> list[dict]:

        """Return the active Journey's boxed Pokémon list."""



        if self.journey is None:

            return []



        box = self.journey.get("box")



        if not isinstance(box, list):

            box = []

            self.journey["box"] = box



        return box



    @property

    def moves_data(self) -> list[dict]:

        """Return bundled move reference data."""



        return self.reference_data["moves_data"]



    @property

    def has_journey(self) -> bool:

        """Return whether a Journey currently exists."""



        return self.journey is not None



    @property

    def has_team_member(self) -> bool:

        """Return whether the Journey has a named Pokémon."""



        return any(

            isinstance(pokemon, dict)

            and isinstance(

                pokemon.get("Pokemon"),

                str,

            )

            and bool(

                pokemon["Pokemon"].strip()

            )

            for pokemon in self.team_data

        )



    @property

    def is_ready(self) -> bool:

        """Return whether the normal application may be shown."""



        return (

            self.startup_state == "ready"

            and self.has_journey

            and self.has_team_member

        )



    async def initialize(self) -> AppStartupState:

        """Load persistent Journey state during application startup."""



        result = await load_journey(

            self.storage

        )



        self._apply_load_result(result)



        return self.startup_state



    def _apply_load_result(

        self,

        result: JourneyLoadResult,

    ) -> None:

        """Apply a Journey storage result to application state."""



        self.load_error = result.error

        self.recovered_from_backup = (

            result.recovered_from_backup

        )



        if (

            result.status == "valid"

            and result.journey is not None

        ):

            self.references_for_game(result.journey.get("game", "Sword"))
            self.journey = result.journey



            self.startup_state = (

                "ready"

                if self.has_team_member

                else "needs_onboarding"

            )



            return



        self.journey = None



        if result.status == "invalid":

            self.startup_state = "invalid_save"

        else:

            self.startup_state = (

                "needs_onboarding"

            )



    def use_example_journey(

        self,

        *,

        starter: str,

        team_data: list[dict],

    ) -> None:

        """

        Load bundled example data for the current session.



        This temporary bridge does not write to persistent storage.

        """



        self.journey = create_journey(

            starter=starter,

            team=team_data,

        )



        self.startup_state = (

            "ready"

            if self.has_team_member

            else "needs_onboarding"

        )



        self.load_error = None

        self.recovered_from_backup = False



    async def replace_journey(

        self,

        *,

        starter: str,

        team_data: list[dict],
        game: str = "Sword",

    ) -> bool:

        """

        Persist a complete replacement Journey.



        The current Journey remains active unless the replacement is

        saved successfully.

        """



        replacement_journey = create_journey(

            starter=starter,

            team=deepcopy(team_data),
            game=game,

        )



        self.references_for_game(game)
        save_succeeded = await save_journey(

            self.storage,

            replacement_journey,

        )



        if not save_succeeded:

            return False



        self.journey = replacement_journey

        self.startup_state = (

            "ready"

            if self.has_team_member

            else "needs_onboarding"

        )

        self.load_error = None

        self.recovered_from_backup = False



        return True



    def _sync_sv_planner_owned(self, journey: dict) -> None:
        if self.game not in ("Scarlet", "Violet"):
            return
        from engine.data_loader import load_json
        from engine.game_support import matches_game, resolve_game_record
        from engine.paldea_planning import owned_objectives
        state = deepcopy(journey.get("my_journey") or {})
        catalog = [resolve_game_record(r, self.game) for r in load_json("journey_pokemon") if matches_game(r, self.game)]
        state["pokemon_objectives"] = owned_objectives(catalog, state, [*journey.get("team", []), *journey.get("box", [])])
        journey["my_journey"] = state

    async def save_gen9_tracker(self, team_data: list[dict], box_data: list[dict]) -> bool:
        """Store Gen IX tracking data and synchronize the saved Paldea planner."""
        if self.game not in ("Scarlet", "Violet") or self.journey is None:
            return False
        from ui.storage.journey_storage import save_journey
        current = self.journey
        replacement = deepcopy(current)
        old_records = list(current.get("team", [])) + list(current.get("box", []))
        def merge_history(pokemon: dict, old: dict | None) -> dict:
            updated = deepcopy(pokemon)
            history = deepcopy((old or {}).get("_gen9_stat_history", []))
            if not isinstance(history, list):
                history = []
            snapshot = {k: updated.get(k) for k in ("Level", "HP", "ATK", "DEF", "SPA", "SPD", "SPE")}
            if snapshot["Level"] is not None and all(snapshot[k] is not None for k in ("HP", "ATK", "DEF", "SPA", "SPD", "SPE")):
                if not history or any(history[-1].get(k) != v for k,v in snapshot.items()):
                    history.append(snapshot)
            updated["_gen9_stat_history"] = history
            return updated
        # Reuse the app's existing stable party/box identity. A newly added
        # species gets an ID before its first stat snapshot is persisted.
        old_by_id = {row.get("MemberID"): row for row in old_records if row.get("MemberID")}
        from uuid import uuid4
        def prepare(records: list[dict]) -> list[dict]:
            output = []
            for row in records:
                record = deepcopy(row)
                record.setdefault("MemberID", f"pkm_{uuid4().hex}")
                previous = old_by_id.get(record["MemberID"])
                output.append(merge_history(record, previous))
            return output
        replacement["team"] = prepare(team_data)
        replacement["box"] = prepare(box_data)
        self._sync_sv_planner_owned(replacement)
        try:
            ok = await save_journey(self.storage, replacement)
        except Exception:
            return False
        if ok:
            self.journey = replacement
        return bool(ok)

    def get_journey_export_copy(self) -> dict:

        """

        Return an isolated copy of the active saved Journey.



        Unsaved My Team editor changes are intentionally excluded.

        """



        if self.journey is None:

            raise RuntimeError(

                "No Journey is currently available to export."

            )



        return deepcopy(self.journey)



    async def import_journey(

        self,

        journey: dict,

    ) -> bool:

        """

        Persist and activate a complete imported Journey.



        The currently active Journey remains unchanged unless the imported

        Journey is saved successfully.

        """



        imported_journey = deepcopy(journey)
        self.references_for_game(imported_journey.get("game", "Sword"))



        save_succeeded = await save_journey(

            self.storage,

            imported_journey,

        )



        if not save_succeeded:

            return False



        self.journey = imported_journey

        self.startup_state = (

            "ready"

            if self.has_team_member

            else "needs_onboarding"

        )

        self.load_error = None



        return True



    async def begin_journey(

        self,

        starter: str,

    ) -> bool:

        """

        Create and persist a new empty Journey.



        Retained for compatibility. Onboarding should prefer

        replace_journey() after starter details have been completed.

        """



        return await self.replace_journey(

            starter=starter,

            team_data=[],

        )



    async def save_team(

        self,

        team_data: list[dict],

    ) -> bool:

        """Save team data into the active Journey."""



        if self.journey is None:

            raise RuntimeError(

                "A Journey must exist before a team can be saved."

            )



        previous_team = deepcopy(

            self.team_data

        )



        updated_team = deepcopy(

            team_data

        )



        ensure_owned_member_ids({"team": updated_team, "box": self.box_data})
        self.journey["team"] = updated_team



        save_succeeded = await save_journey(

            self.storage,

            self.journey,

        )



        if not save_succeeded:

            self.journey["team"] = previous_team

            return False



        self.startup_state = (

            "ready"

            if self.has_team_member

            else "needs_onboarding"

        )



        return True





    @staticmethod

    def _normalize_pokemon_name(value: object) -> str:

        """Return a comparison-safe Pokémon name."""



        normalized = str(value or "").strip().casefold()

        for prefix in ("galarian ", "alolan ", "hisuian ", "paldean "):

            if normalized.startswith(prefix):

                normalized = normalized[len(prefix):]

                break

        return normalized



    @classmethod

    def _planned_pokemon_matches_owned_record(

        cls,

        planned: dict[str, Any],

        owned: dict[str, Any],

    ) -> bool:

        """Return whether a party/Box record satisfies a Journey plan."""



        owned_name = cls._normalize_pokemon_name(owned.get("Pokemon"))

        if not owned_name:

            return False



        valid_names = {

            cls._normalize_pokemon_name(planned.get("pokemon")),

            cls._normalize_pokemon_name(planned.get("acquire_as")),

        }



        for step in planned.get("evolution_steps", []):

            if not isinstance(step, dict):

                continue

            valid_names.add(cls._normalize_pokemon_name(step.get("from")))

            valid_names.add(cls._normalize_pokemon_name(step.get("to")))



        valid_names.discard("")

        if owned_name not in valid_names:

            return False



        requirement = str(

            planned.get("acquisition_requirement", "")

        ).strip().casefold()

        if "female" in requirement:

            return str(owned.get("Gender", "")).strip().casefold() == "female"



        return True



    def _sync_pokemon_objectives_from_owned_pokemon(

        self,

        team_data: list[dict],

        box_data: list[dict],

    ) -> None:

        """Synchronize acquired objectives to Pokémon currently owned."""



        journey = self.journey

        if journey is None:

            return



        try:

            with (DATA_DIR / "journey_pokemon.json").open(

                "r",

                encoding="utf-8",

            ) as file:

                planned_pokemon = json.load(file)

        except (OSError, json.JSONDecodeError):

            return



        if not isinstance(planned_pokemon, list):

            return



        owned_pokemon = [

            record

            for record in [*team_data, *box_data]

            if isinstance(record, dict)

        ]



        # Catalog IDs identify species; planned IDs identify *individuals*.
        # The first planned member keeps the historical catalog ID, while extra
        # members use catalog_id~2, catalog_id~3, etc. Match owned Pokémon
        # one-to-one, preferring gender/form-specific objectives over generic ones.
        by_catalog = {
            str(record.get("id") or "").strip(): record
            for record in planned_pokemon if isinstance(record, dict)
        }
        journey_state = self.my_journey_data
        forms = journey_state.get("planned_pokemon_forms", {})
        pending: list[tuple[str, dict, dict]] = []
        for planned_id in journey_state.get("planned_pokemon_ids", []):
            catalog_id = planned_id.split("~", 1)[0]
            record = by_catalog.get(catalog_id)
            if record is not None:
                pending.append((planned_id, record, forms.get(planned_id, {})))

        # First allocate owned Pokémon to rows with explicit gender or form.
        pending.sort(key=lambda entry: bool(entry[2].get("gender") or entry[2].get("form")), reverse=True)
        available_owned = list(owned_pokemon)
        acquired_by_id: set[str] = set()
        for planned_id, planned, preferences in pending:
            for index, owned in enumerate(available_owned):
                if not self._planned_pokemon_matches_owned_record(planned, owned):
                    continue
                expected_gender = str(preferences.get("gender") or "").strip().casefold()
                if expected_gender and str(owned.get("Gender") or "").strip().casefold() != expected_gender:
                    continue
                expected_form = str(preferences.get("form") or "").strip()
                if expected_form and expected_form not in {"Amped", "Low Key"}:
                    # Regional variants have distinct canonical names or Form fields.
                    owned_form = str(owned.get("Form") or "").strip()
                    owned_name = str(owned.get("Pokemon") or "").strip()
                    if (expected_form.casefold() not in {owned_form.casefold(), owned_name.casefold()}
                            and expected_form.casefold() != str(planned.get("pokemon") or "").casefold()):
                        continue
                acquired_by_id.add(planned_id)
                available_owned.pop(index)
                break

        acquired_records: list[dict[str, object]] = [
            {"id": planned_id, "obtained": True}
            for planned_id in journey_state.get("planned_pokemon_ids", [])
            if planned_id in acquired_by_id
        ]

        updated_my_journey = deepcopy(self.my_journey_data)

        updated_my_journey["pokemon_objectives"] = acquired_records

        journey["my_journey"] = updated_my_journey



    async def save_team_and_box(

        self,

        team_data: list[dict],

        box_data: list[dict],

    ) -> bool:

        """Atomically save active-party and boxed Pokémon data."""



        if self.journey is None:

            raise RuntimeError(

                "A Journey must exist before Pokémon can be saved."

            )



        previous_team = deepcopy(self.team_data)

        previous_box = deepcopy(self.box_data)

        previous_my_journey = deepcopy(self.journey.get("my_journey"))



        owned = {"team": deepcopy(team_data), "box": deepcopy(box_data)}
        ensure_owned_member_ids(owned)
        self.journey["team"] = owned["team"]
        self.journey["box"] = owned["box"]

        self._sync_pokemon_objectives_from_owned_pokemon(

            team_data,

            box_data,

        )



        save_succeeded = await save_journey(

            self.storage,

            self.journey,

        )



        if not save_succeeded:

            self.journey["team"] = previous_team

            self.journey["box"] = previous_box

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            return False



        self.startup_state = (

            "ready"

            if self.has_team_member

            else "needs_onboarding"

        )

        return True



    async def save_team_strategy(

        self,

        strategy: str,

    ) -> bool:

        """Persist the Journey's Team Strategy."""

        if self.journey is None:

            return False

        if strategy not in VALID_TEAM_STRATEGIES:

            raise ValueError(

                f"Unsupported Team Strategy: {strategy}"

            )

        had_previous = "team_strategy" in self.journey

        previous_strategy = self.journey.get("team_strategy")

        self.journey["team_strategy"] = strategy

        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if had_previous:

                self.journey["team_strategy"] = previous_strategy

            else:

                self.journey.pop("team_strategy", None)

            raise

        if not save_succeeded:

            if had_previous:

                self.journey["team_strategy"] = previous_strategy

            else:

                self.journey.pop("team_strategy", None)

        return save_succeeded



    async def save_battle_compass_selection(

        self,

        *,

        trainer: str,

        battle: str,

        opponent: str,

    ) -> bool:

        """Persist the current Battle Compass dropdown selection."""



        if self.journey is None:

            return False



        previous_selection = deepcopy(

            self.journey.get(

                "battle_compass_selection"

            )

        )



        self.journey[

            "battle_compass_selection"

        ] = {

            "trainer": trainer,

            "battle": battle,

            "opponent": opponent,

        }



        save_succeeded = await save_journey(

            self.storage,

            self.journey,

        )



        if not save_succeeded:

            if previous_selection is None:

                self.journey.pop(

                    "battle_compass_selection",

                    None,

                )

            else:

                self.journey[

                    "battle_compass_selection"

                ] = previous_selection



        return save_succeeded



    async def save_active_view(self, view_name: str) -> bool:
        # Navigation and badge toggles can arrive together on desktop.
        async with self._progress_lock:
            return await self._save_active_view(view_name)

    async def _save_active_view(

        self,

        view_name: str,

    ) -> bool:

        """Persist primary-page navigation independently of team drafts."""



        if self.journey is None:

            return False



        previous_view = self.journey.get("active_view")

        self.journey["active_view"] = view_name



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_view is None:

                self.journey.pop("active_view", None)

            else:

                self.journey["active_view"] = previous_view

            raise



        if not save_succeeded:

            if previous_view is None:

                self.journey.pop("active_view", None)

            else:

                self.journey["active_view"] = previous_view



        return save_succeeded



    async def save_nickname_column_preference(self, visible: bool) -> bool:
        """Save a UI preference without changing the team or its dirty state."""
        if self.journey is None:
            return False
        previous = deepcopy(self.journey.get("my_journey"))
        state = deepcopy(self.my_journey_data)
        state["show_nicknames"] = bool(visible)
        self.journey["my_journey"] = state
        try:
            saved = await save_journey(self.storage, self.journey)
        except (TypeError, ValueError):
            if previous is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous
            raise
        if not saved:
            if previous is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous
        return saved

    async def save_journey_filter_preferences(

        self,

        *,

        hide_obtained_items: bool,

        hide_obtained_pokemon: bool,

    ) -> bool:

        """Persist My Journey display-filter preferences."""



        if self.journey is None:

            return False



        if not isinstance(hide_obtained_items, bool):

            raise ValueError(

                "Hide Obtained Items preference must be boolean."

            )

        if not isinstance(hide_obtained_pokemon, bool):

            raise ValueError(

                "Hide Obtained Pokémon preference must be boolean."

            )



        previous_my_journey = deepcopy(

            self.journey.get("my_journey")

        )

        updated_my_journey = deepcopy(self.my_journey_data)

        updated_my_journey["hide_obtained_items"] = (

            hide_obtained_items

        )

        updated_my_journey["hide_obtained_pokemon"] = (

            hide_obtained_pokemon

        )

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey



        return save_succeeded





    async def save_aegislash_stat_guidance_dismissed(

        self,

        dismissed: bool,

    ) -> bool:

        """Persist whether the Aegislash stat-entry guidance was dismissed."""



        if self.journey is None:

            return False



        if not isinstance(dismissed, bool):

            raise ValueError(

                "Aegislash stat-guidance preference must be boolean."

            )



        previous_my_journey = deepcopy(

            self.journey.get("my_journey")

        )

        updated_my_journey = deepcopy(self.my_journey_data)

        updated_my_journey[

            "aegislash_stat_guidance_dismissed"

        ] = dismissed

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey



        return save_succeeded





    @property
    def paldea_badges(self) -> frozenset[str]:
        if self.game not in {"Scarlet", "Violet"}:
            return frozenset()
        return frozenset((self.journey.get("my_journey") or {}).get("paldea_badges", ()))

    async def set_paldea_badge(self, badge: str, earned: bool) -> bool:
        """Save only a confirmed change. Keep party, box and planner fields intact."""
        from engine.paldea_progress import BADGES, gym_progress
        if badge not in BADGES or type(earned) is not bool:
            raise ValueError("Invalid Paldea badge change.")
        async with self._progress_lock:
            if self.game not in {"Scarlet", "Violet"}:
                return False
            current = self.journey
            badges = set(self.paldea_badges)
            if earned == (badge in badges):
                return True
            if earned:
                badges.add(badge)
            else:
                badges.remove(badge)
            replacement = deepcopy(current)
            progress = replacement.setdefault("my_journey", {})
            progress["paldea_badges"] = [key for key in BADGES if key in badges]
            # A count-only preview save cannot identify individual Gyms.
            # Keep that count until the player identifies all earned badges.
            old_count = progress.get("earned_badges", 0)
            count = gym_progress(badges)[0]
            if old_count > gym_progress(self.paldea_badges)[0]:
                count = max(old_count, count)
            progress["earned_badges"] = count
            try:
                saved = await save_journey(self.storage, replacement)
            except (OSError, TypeError, ValueError):
                return False
            if not saved or self.journey is not current:
                return False
            self.journey = replacement
            return True

    async def save_earned_badges(

        self,

        earned_badges: int,

    ) -> bool:

        """Persist sequential Galar badge progress."""
        if self.game in {"Scarlet", "Violet"}:
            return False



        if self.journey is None:

            return False



        if (

            not isinstance(earned_badges, int)

            or isinstance(earned_badges, bool)

            or not 0 <= earned_badges <= 8

        ):

            raise ValueError(

                "Earned badges must be an integer from 0 through 8."

            )



        previous_my_journey = deepcopy(

            self.journey.get("my_journey")

        )

        updated_my_journey = deepcopy(

            self.my_journey_data

        )

        updated_my_journey["earned_badges"] = earned_badges

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = (

                    previous_my_journey

                )

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = (

                    previous_my_journey

                )



        return save_succeeded





    async def save_item_objective_quantity(

        self,

        *,

        item_id: str,

        quantity_obtained: int,

    ) -> bool:

        """Persist quantity progress for one Journey item objective."""



        if self.journey is None:

            return False

        if not item_id.strip():

            raise ValueError("Item objective ID cannot be empty.")

        if (

            not isinstance(quantity_obtained, int)

            or isinstance(quantity_obtained, bool)

            or quantity_obtained < 0

        ):

            raise ValueError("Item quantity must be a non-negative integer.")



        previous_my_journey = deepcopy(self.journey.get("my_journey"))

        updated_my_journey = deepcopy(self.my_journey_data)

        records = [

            record

            for record in updated_my_journey["item_objectives"]

            if not (isinstance(record, dict) and record.get("id") == item_id)

        ]

        if quantity_obtained > 0:

            records.append({

                "id": item_id,

                "quantity_obtained": quantity_obtained,

            })

        updated_my_journey["item_objectives"] = records

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(self.storage, self.journey)

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

        return save_succeeded



    async def save_item_checklist(

        self,

        records: list[dict],

    ) -> bool:

        """Persist the complete editable Journey Checklist state."""



        if self.journey is None:

            return False

        if not isinstance(records, list):

            raise ValueError("Item objectives must be a list.")



        normalized_records: list[dict] = []

        seen_ids: set[str] = set()



        for record in records:

            if not isinstance(record, dict):

                raise ValueError("Each item objective must be an object.")



            item_id = str(record.get("id", "")).strip()

            if not item_id or item_id in seen_ids:

                raise ValueError("Item objective IDs must be unique.")



            quantity_obtained = record.get("quantity_obtained", 0)

            manual_quantity_required = record.get(

                "manual_quantity_required",

                0,

            )



            for value, label in (

                (quantity_obtained, "obtained quantity"),

                (manual_quantity_required, "manual required quantity"),

            ):

                if (

                    not isinstance(value, int)

                    or isinstance(value, bool)

                    or value < 0

                ):

                    raise ValueError(

                        f"Item objective {label} must be a "

                        "non-negative integer."

                    )



            normalized_records.append({

                "id": item_id,

                "quantity_obtained": quantity_obtained,

                "manual_quantity_required": manual_quantity_required,

            })

            seen_ids.add(item_id)



        previous_my_journey = deepcopy(

            self.journey.get("my_journey")

        )

        updated_my_journey = deepcopy(self.my_journey_data)

        updated_my_journey["checklist_initialized"] = True

        updated_my_journey["item_objectives"] = normalized_records

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey



        return save_succeeded





    async def add_manual_item_objective(

        self,

        *,

        item_id: str,

        quantity: int = 1,

    ) -> bool:

        """Add or increment one manually selected Journey Checklist item."""



        if self.journey is None:

            return False

        if not item_id.strip():

            raise ValueError("Item objective ID cannot be empty.")

        if (

            not isinstance(quantity, int)

            or isinstance(quantity, bool)

            or quantity <= 0

        ):

            raise ValueError("Item quantity must be a positive integer.")



        journey_items_path = DATA_DIR / "journey_items.json"

        journey_pokemon_path = DATA_DIR / "journey_pokemon.json"



        try:

            journey_items = json.loads(

                journey_items_path.read_text(encoding="utf-8")

            )

            journey_pokemon = json.loads(

                journey_pokemon_path.read_text(encoding="utf-8")

            )

        except (OSError, UnicodeError, json.JSONDecodeError) as error:

            raise RuntimeError(

                "Journey reference data could not be loaded."

            ) from error



        if not isinstance(journey_items, list):

            raise RuntimeError("Journey item reference data is invalid.")

        if not isinstance(journey_pokemon, list):

            raise RuntimeError("Journey Pokémon reference data is invalid.")



        from engine.game_support import matches_game

        catalog_by_id = {

            str(item.get("id", "")).strip(): item

            for item in journey_items

            if isinstance(item, dict)

            and matches_game(item, self.game)

            and str(item.get("id", "")).strip()

        }

        if item_id not in catalog_by_id:

            raise ValueError(

                "That held item is not yet available in the Journey catalog."

            )



        derived_requirements: dict[str, int] = {}

        for pokemon in journey_pokemon:

            if not isinstance(pokemon, dict) or not matches_game(pokemon, self.game):

                continue

            for requirement in pokemon.get("required_items", []):

                if not isinstance(requirement, dict):

                    continue

                required_item_id = str(

                    requirement.get("item_id", "")

                ).strip()

                required_quantity = requirement.get("quantity", 0)

                if (

                    required_item_id

                    and isinstance(required_quantity, int)

                    and not isinstance(required_quantity, bool)

                    and required_quantity > 0

                ):

                    derived_requirements[required_item_id] = (

                        derived_requirements.get(required_item_id, 0)

                        + required_quantity

                    )



        if self.game in ("Scarlet", "Violet"):
            from engine.paldea_planning import item_requirements
            from engine.game_support import resolve_game_record
            derived_requirements = item_requirements(
                [resolve_game_record(r, self.game) for r in journey_pokemon if isinstance(r, dict) and matches_game(r, self.game)],
                list(catalog_by_id.values()), self.my_journey_data,
            )

        previous_my_journey = deepcopy(

            self.journey.get("my_journey")

        )

        updated_my_journey = deepcopy(self.my_journey_data)

        initialized = (

            updated_my_journey.get("checklist_initialized") is True

        )

        existing_records = updated_my_journey.get(

            "item_objectives",

            [],

        )

        records_by_id: dict[str, dict] = {

            str(record.get("id", "")).strip(): deepcopy(record)

            for record in existing_records

            if isinstance(record, dict)

            and str(record.get("id", "")).strip()

        }



        if not initialized and self.game not in ("Scarlet", "Violet"):

            for catalog_id, item in catalog_by_id.items():

                catalog_required = item.get("quantity_required", 1)

                if (

                    not isinstance(catalog_required, int)

                    or isinstance(catalog_required, bool)

                    or catalog_required < 1

                ):

                    catalog_required = 1



                legacy = records_by_id.get(catalog_id, {})

                obtained = legacy.get("quantity_obtained", 0)

                if (

                    not isinstance(obtained, int)

                    or isinstance(obtained, bool)

                    or obtained < 0

                ):

                    obtained = 0



                records_by_id[catalog_id] = {

                    "id": catalog_id,

                    "quantity_obtained": obtained,

                    "manual_quantity_required": max(

                        0,

                        catalog_required

                        - derived_requirements.get(catalog_id, 0),

                    ),

                }



        target = records_by_id.setdefault(

            item_id,

            {

                "id": item_id,

                "quantity_obtained": 0,

                "manual_quantity_required": 0,

            },

        )

        manual_quantity = target.get(

            "manual_quantity_required",

            0,

        )

        if (

            not isinstance(manual_quantity, int)

            or isinstance(manual_quantity, bool)

            or manual_quantity < 0

        ):

            manual_quantity = 0

        target["manual_quantity_required"] = manual_quantity + quantity



        normalized_records: list[dict] = []

        for record_id, record in records_by_id.items():

            obtained = record.get("quantity_obtained", 0)

            manual = record.get("manual_quantity_required", 0)

            if (

                not isinstance(obtained, int)

                or isinstance(obtained, bool)

                or obtained < 0

            ):

                obtained = 0

            if (

                not isinstance(manual, int)

                or isinstance(manual, bool)

                or manual < 0

            ):

                manual = 0



            required_total = (

                manual + derived_requirements.get(record_id, 0)

            )

            if required_total <= 0:

                continue



            normalized_records.append({

                "id": record_id,

                "quantity_obtained": min(obtained, required_total),

                "manual_quantity_required": manual,

            })



        updated_my_journey["checklist_initialized"] = True

        updated_my_journey["item_objectives"] = normalized_records

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey



        return save_succeeded





    async def remove_planned_pokemon_completely(self, pokemon_id: str) -> bool:
        """Atomically remove one *planner* instance. Never modify team or box."""
        if self.journey is None:
            return False
        state = deepcopy(self.my_journey_data)
        if pokemon_id not in state["planned_pokemon_ids"]:
            return False
        state["planned_pokemon_ids"] = [pid for pid in state["planned_pokemon_ids"]
                                         if pid != pokemon_id]
        state["planned_moves"].pop(pokemon_id, None)
        state["planned_pokemon_forms"].pop(pokemon_id, None)
        state["pokemon_objectives"] = [row for row in state["pokemon_objectives"]
                                        if not (isinstance(row, dict) and row.get("id") == pokemon_id)]
        old_state = deepcopy(self.journey.get("my_journey"))
        self.journey["my_journey"] = state
        self._sync_sv_planner_owned(self.journey)
        try:
            saved = await save_journey(self.storage, self.journey)
        except (ValueError, TypeError):
            self.journey["my_journey"] = old_state
            raise
        if not saved:
            self.journey["my_journey"] = old_state
        return saved

    async def save_planned_pokemon_ids(

        self,

        pokemon_ids: list[str],

    ) -> bool:

        """Persist the ordered Pokémon IDs selected for Team Planner."""



        if self.journey is None:

            return False

        if not isinstance(pokemon_ids, list):

            raise ValueError("Planned Pokémon IDs must be a list.")



        normalized_ids: list[str] = []

        seen_ids: set[str] = set()

        for raw_id in pokemon_ids:

            if not isinstance(raw_id, str):

                raise ValueError("Each planned Pokémon ID must be text.")

            pokemon_id = raw_id.strip()

            if not pokemon_id:

                raise ValueError("Planned Pokémon IDs cannot be empty.")

            if pokemon_id in seen_ids:

                raise ValueError("Planned Pokémon IDs must be unique.")

            normalized_ids.append(pokemon_id)

            seen_ids.add(pokemon_id)



        previous_my_journey = deepcopy(

            self.journey.get("my_journey")

        )

        updated_my_journey = deepcopy(self.my_journey_data)

        updated_my_journey["planner_initialized"] = True

        updated_my_journey["planned_pokemon_ids"] = normalized_ids

        self.journey["my_journey"] = updated_my_journey
        self._sync_sv_planner_owned(self.journey)



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey



        return save_succeeded



    async def save_planned_pokemon_forms(
        self, preferences: dict[str, dict[str, str]],
    ) -> bool:
        """Persist optional planned form, gender, and Ability preferences."""
        if self.journey is None:
            return False
        if not isinstance(preferences, dict):
            raise ValueError("Planned Pokémon form preferences must be an object.")
        clean: dict[str, dict[str, str]] = {}
        for pokemon_id, preference in preferences.items():
            if not isinstance(pokemon_id, str) or not pokemon_id.strip():
                raise ValueError("Invalid Pokémon form preference ID.")
            if not isinstance(preference, dict):
                raise ValueError("Form preference must be an object.")
            fields: dict[str, str] = {}
            for key, value in preference.items():
                if key not in {"form", "gender", "ability"} or not isinstance(value, str):
                    raise ValueError("Invalid Pokémon form preference.")
                fields[key] = value.strip()
            if fields:
                clean[pokemon_id.strip()] = fields

        previous = deepcopy(self.journey.get("my_journey"))
        updated = deepcopy(self.my_journey_data)
        updated["planned_pokemon_forms"] = clean
        self.journey["my_journey"] = updated
        self._sync_sv_planner_owned(self.journey)
        try:
            saved = await save_journey(self.storage, self.journey)
        except (TypeError, ValueError):
            if previous is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous
            raise
        if not saved:
            if previous is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous
        return saved

    async def add_strategy_plan_to_journey(
        self,
        *,
        pokemon_id: str,
        moves: list[dict[str, str | None]] | None = None,
    ) -> bool:
        """Atomically add a strategy recommendation to Team/Move Planner.

        ``moves`` entries use the same ``move_name`` / ``source_item_id`` shape as
        Move Planner. Existing planned moves are preserved; new recommendations fill
        empty slots and duplicates are ignored.
        """
        if self.journey is None:
            return False

        pokemon_id = str(pokemon_id or "").strip()
        if not pokemon_id:
            raise ValueError("Strategy recommendation requires a Pokémon ID.")

        try:
            catalog = json.loads(
                (DATA_DIR / "journey_pokemon.json").read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise RuntimeError(
                "Journey Pokémon reference data could not be loaded."
            ) from error

        if not isinstance(catalog, list) or not any(
            isinstance(record, dict)
            and str(record.get("id") or "").strip() == pokemon_id
            for record in catalog
        ):
            raise ValueError(
                "That Pokémon is not available in the current Journey catalog."
            )

        normalized_moves: list[dict[str, str | None]] = []
        for raw in moves or []:
            if not isinstance(raw, dict):
                continue
            move_name = str(raw.get("move_name") or "").strip()
            if not move_name:
                continue
            source_item_id = raw.get("source_item_id")
            if source_item_id is not None:
                source_item_id = str(source_item_id).strip() or None
            normalized_moves.append({
                "move_name": move_name,
                "source_item_id": source_item_id,
            })

        previous_my_journey = deepcopy(self.journey.get("my_journey"))
        updated = deepcopy(self.my_journey_data)

        planned_ids = list(updated.get("planned_pokemon_ids", []))
        if pokemon_id not in planned_ids:
            planned_ids.append(pokemon_id)
        updated["planner_initialized"] = True
        updated["planned_pokemon_ids"] = planned_ids

        planned_moves = deepcopy(updated.get("planned_moves", {}))
        slots = list(
            planned_moves.get(pokemon_id, [None, None, None, None])
        )[:4]
        while len(slots) < 4:
            slots.append(None)

        existing_names = {
            str(slot.get("move_name") or "").strip().casefold()
            for slot in slots
            if isinstance(slot, dict)
            and str(slot.get("move_name") or "").strip()
        }
        # Validate required capacity before changing anything. The view performs
        # the same check for helpful feedback, but this remains the authoritative
        # guard against stale dialogs and duplicate submissions.
        unique_new = {move["move_name"].casefold() for move in normalized_moves
                      if move["move_name"].casefold() not in existing_names}
        if len(unique_new) > slots.count(None):
            raise ValueError(
                f"Only {slots.count(None)} free Move Planner slot(s) remain; "
                f"this recommendation needs {len(unique_new)}. Review existing moves "
                "in My Journey and select which to replace."
            )
        for move in normalized_moves:
            folded = move["move_name"].casefold()
            if folded in existing_names:
                continue
            try:
                empty_index = slots.index(None)
            except ValueError as error:
                raise ValueError(
                    "The Move Planner row is already full. Remove or replace a "
                    "planned move before adding this recommendation."
                ) from error
            slots[empty_index] = deepcopy(move)
            existing_names.add(folded)

        if any(slot is not None for slot in slots):
            planned_moves[pokemon_id] = slots
        updated["planned_moves"] = planned_moves
        self.journey["my_journey"] = updated

        try:
            saved = await save_journey(self.storage, self.journey)
        except (TypeError, ValueError):
            if previous_my_journey is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous_my_journey
            raise

        if not saved:
            if previous_my_journey is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous_my_journey
        return saved


    async def replace_strategy_plan_moves(self, *, pokemon_id: str,
                                          expected_slots: list,
                                          slots: list) -> bool:
        """Atomically replace four Journey slots, rejecting stale dialog snapshots."""
        if self.journey is None:
            return False
        pokemon_id = str(pokemon_id or "").strip()
        if not pokemon_id or len(slots) != 4 or len(expected_slots) != 4:
            raise ValueError("Invalid four-slot strategy move plan.")
        catalog = json.loads((DATA_DIR / "journey_pokemon.json").read_text(encoding="utf-8"))
        if not any(isinstance(row, dict) and str(row.get("id") or "").strip() == pokemon_id.split("~", 1)[0]
                   for row in catalog):
            raise ValueError("Pokémon is not in the Journey catalog.")
        normalized = []
        seen = set()
        for slot in slots:
            if slot is None:
                normalized.append(None)
                continue
            if not isinstance(slot, dict):
                raise ValueError("Invalid move slot.")
            name = str(slot.get("move_name") or "").strip()
            source = slot.get("source_item_id")
            if not name or name.casefold() in seen:
                raise ValueError("Move names must be nonempty and unique.")
            if source is not None and (not isinstance(source, str) or not source.strip()):
                raise ValueError("Invalid Move Planner source item.")
            seen.add(name.casefold())
            normalized.append({"move_name": name, "source_item_id": source})
        current = self.my_journey_data
        old_slots = current.get("planned_moves", {}).get(pokemon_id, [None]*4)
        if old_slots != expected_slots:
            raise ValueError("This Pokémon's move plan changed while the dialog was open. Reopen it to review the latest moves.")
        previous = deepcopy(self.journey.get("my_journey"))
        updated = deepcopy(current)
        ids = list(updated.get("planned_pokemon_ids", []))
        if pokemon_id not in ids:
            ids.append(pokemon_id)
        updated["planned_pokemon_ids"] = ids
        updated["planner_initialized"] = True
        planned_moves = deepcopy(updated.get("planned_moves", {}))
        if any(slot is not None for slot in normalized):
            planned_moves[pokemon_id] = normalized
        else:
            planned_moves.pop(pokemon_id, None)
        updated["planned_moves"] = planned_moves
        self.journey["my_journey"] = updated
        try:
            saved = await save_journey(self.storage, self.journey)
        except (TypeError, ValueError):
            if previous is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous
            raise
        if not saved:
            if previous is None:
                self.journey.pop("my_journey", None)
            else:
                self.journey["my_journey"] = previous
        return saved

    async def save_planned_moves(

        self,

        planned_moves: dict[str, list[dict[str, str | None] | None]],

    ) -> bool:

        """Persist Move Planner slots keyed by Team Planner Pokémon ID."""



        if self.journey is None:

            return False

        if not isinstance(planned_moves, dict):

            raise ValueError("Planned moves must be an object keyed by Pokémon ID.")



        normalized: dict[str, list[dict[str, str | None] | None]] = {}



        for raw_pokemon_id, raw_slots in planned_moves.items():

            if not isinstance(raw_pokemon_id, str) or not raw_pokemon_id.strip():

                raise ValueError("Move Planner Pokémon IDs must be non-empty text.")

            if not isinstance(raw_slots, list) or len(raw_slots) != 4:

                raise ValueError("Each Move Planner row must contain exactly four slots.")



            pokemon_id = raw_pokemon_id.strip()

            normalized_slots: list[dict[str, str | None] | None] = []



            for raw_slot in raw_slots:

                if raw_slot is None:

                    normalized_slots.append(None)

                    continue

                if not isinstance(raw_slot, dict):

                    raise ValueError("Each Move Planner slot must be an object or empty.")



                move_name = raw_slot.get("move_name")

                source_item_id = raw_slot.get("source_item_id")



                if not isinstance(move_name, str) or not move_name.strip():

                    raise ValueError("Planned move names must be non-empty text.")

                if source_item_id is not None and (

                    not isinstance(source_item_id, str)

                    or not source_item_id.strip()

                ):

                    raise ValueError("Move source item IDs must be text or empty.")



                normalized_slots.append({

                    "move_name": move_name.strip(),

                    "source_item_id": (

                        source_item_id.strip()

                        if isinstance(source_item_id, str)

                        else None

                    ),

                })



            normalized[pokemon_id] = normalized_slots



        previous_my_journey = deepcopy(self.journey.get("my_journey"))

        updated_my_journey = deepcopy(self.my_journey_data)

        updated_my_journey["planned_moves"] = normalized

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey



        return save_succeeded





    async def save_pokemon_objective(

        self,

        *,

        pokemon_id: str,

        obtained: bool,

    ) -> bool:

        """Persist caught status for one planned Pokémon objective."""



        if self.journey is None:

            return False

        if not pokemon_id.strip():

            raise ValueError("Pokémon objective ID cannot be empty.")

        if not isinstance(obtained, bool):

            raise ValueError("Pokémon obtained state must be boolean.")



        previous_my_journey = deepcopy(self.journey.get("my_journey"))

        updated_my_journey = deepcopy(self.my_journey_data)

        records = [

            record

            for record in updated_my_journey["pokemon_objectives"]

            if not (isinstance(record, dict) and record.get("id") == pokemon_id)

        ]

        if obtained:

            records.append({

                "id": pokemon_id,

                "obtained": True,

            })

        updated_my_journey["pokemon_objectives"] = records

        self.journey["my_journey"] = updated_my_journey



        try:

            save_succeeded = await save_journey(self.storage, self.journey)

        except ValueError:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

            raise



        if not save_succeeded:

            if previous_my_journey is None:

                self.journey.pop("my_journey", None)

            else:

                self.journey["my_journey"] = previous_my_journey

        return save_succeeded



    async def set_starter(

        self,

        starter: str,

    ) -> bool:

        """Update the active Journey's selected starter."""



        if self.journey is None:

            return await self.begin_journey(

                starter

            )



        previous_starter = self.journey.get(

            "starter"

        )



        self.journey["starter"] = starter



        try:

            save_succeeded = await save_journey(

                self.storage,

                self.journey,

            )

        except ValueError:

            self.journey["starter"] = (

                previous_starter

            )

            raise



        if not save_succeeded:

            self.journey["starter"] = (

                previous_starter

            )



        return save_succeeded



    async def start_new_journey(

        self,

        starter: str,

    ) -> bool:

        """

        Replace the current Journey with a new empty Journey.



        Call this only after the player has confirmed that the existing

        Journey should be replaced.

        """



        return await self.replace_journey(

            starter=starter,

            team_data=[],

        )



    async def clear_current_journey(self) -> bool:

        """Clear persistent and in-memory Journey state."""



        clear_succeeded = await clear_journey(

            self.storage

        )



        if not clear_succeeded:

            return False



        self.journey = None

        self.startup_state = (

            "needs_onboarding"

        )

        self.load_error = None



        return True