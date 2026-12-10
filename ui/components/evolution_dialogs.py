"""Shared evolution confirmations and celebration from the Gen VIII UI."""
from __future__ import annotations
import asyncio
import flet as ft
from ui.diagnostics import log_event
from ui.theme import PRIMARY_BLUE, TEXT_PRIMARY, TEXT_SECONDARY


def _debug_log(message):
    log_event("TEAM", message)


class EvolutionDialogs:
    def _evolution_options_for_record(self, pokemon):
        return self._evolution_options_for(pokemon.get("Pokemon"))

    @staticmethod
    def _evolution_pronouns(pokemon: dict) -> tuple[str, str, str]:
        """Return subject, object, and possessive pronouns for one Pokémon."""

        gender = str(pokemon.get("Gender") or "").strip().casefold()
        if gender == "male":
            return ("he", "him", "his")
        if gender == "female":
            return ("she", "her", "her")
        if gender == "genderless":
            return ("it", "it", "its")
        return ("they", "them", "their")


    @staticmethod
    def _safe_level(value: object) -> int:
        """Return a non-negative integer level for evolution checks."""

        if isinstance(value, bool):
            return 0
        try:
            return max(0, int(str(value).strip()))
        except (TypeError, ValueError):
            return 0


    def _show_evolution_choice_dialog(
        self,
        row_index: int,
        pokemon: dict,
        options: list[dict],
        *,
        skip_standard_confirmation: bool,
    ) -> None:
        """Ask which branch was taken when several evolutions are possible."""

        pokemon_name = str(pokemon.get("Pokemon") or "this Pokémon")
        controls: list[ft.Control] = [
            ft.Text(
                f"What did {pokemon_name} evolve into?",
                color=TEXT_SECONDARY,
            )
        ]

        for option in options:
            evolved_name = str(option.get("into") or "").strip()
            if not evolved_name:
                continue
            requirement = str(
                option.get("display_text") or ""
            ).strip()
            label = (
                f"{evolved_name} · {requirement}"
                if requirement
                else evolved_name
            )
            controls.append(
                ft.Button(
                    content=label,
                    on_click=(
                        lambda event, chosen=option:
                        self._choose_evolution_option(
                            event,
                            row_index,
                            pokemon,
                            chosen,
                            skip_standard_confirmation=skip_standard_confirmation,
                        )
                    ),
                )
            )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Choose Evolution",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Column(
            controls=controls,
            spacing=10,
            tight=True,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=lambda: self.page.pop_dialog(),
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _choose_evolution_option(
        self,
        event: ft.Event[ft.Button],
        row_index: int,
        pokemon: dict,
        option: dict,
        *,
        skip_standard_confirmation: bool,
    ) -> None:
        """Continue from a branching-evolution choice."""

        del event
        self.page.pop_dialog()
        self._request_evolution_option(
            row_index,
            pokemon,
            option,
            skip_standard_confirmation=skip_standard_confirmation,
        )


    def _request_evolution_option(
        self,
        row_index: int,
        pokemon: dict,
        option: dict,
        *,
        skip_standard_confirmation: bool = False,
    ) -> None:
        """Confirm an evolution, applying deterministic item/level warnings."""

        pokemon_name = str(pokemon.get("Pokemon") or "this Pokémon").strip()
        evolved_name = str(option.get("into") or "").strip()
        if not evolved_name:
            return

        held_item = self._normalize_item_name(
            str(pokemon.get("Held Item") or "")
        )
        subject, object_pronoun, possessive_pronoun = (
            self._evolution_pronouns(pokemon)
        )

        if held_item == "everstone":
            self._show_everstone_evolution_reminder(
                pokemon,
                evolved_name,
                continue_queue=False,
            )
            return

        step = self._evolution_step_for(
            pokemon_name,
            evolved_name,
        )
        current_level = self._safe_level(pokemon.get("Level"))
        required_level = 0
        is_pure_level = False
        if isinstance(step, dict):
            is_pure_level = (
                str(step.get("method") or "").strip().casefold()
                == "level"
            )
            if is_pure_level:
                required_level = self._safe_level(step.get("level"))

        warning_lines: list[str] = []
        if (
            is_pure_level
            and required_level > 0
            and current_level < required_level
        ):
            warning_lines.append(
                (
                    f"{pokemon_name} normally evolves into {evolved_name} "
                    f"at Lv. {required_level}, but {subject} is currently "
                    f"Lv. {current_level}. Evolve anyway?"
                )
            )

        if (
            held_item == "eviolite"
            and self._is_final_evolution_stage(evolved_name)
        ):
            warning_lines.append(
                (
                    f"{pokemon_name} is holding Eviolite. If {subject} evolves "
                    f"into {evolved_name}, Eviolite will no longer boost "
                    f"{possessive_pronoun} defenses because {evolved_name} is the "
                    "final evolutionary stage."
                )
            )

        if skip_standard_confirmation and not warning_lines:
            self._apply_evolution_to_editor(
                row_index,
                pokemon_name,
                evolved_name,
                pokemon,
            )
            return

        if not warning_lines:
            requirement = str(option.get("display_text") or "").strip()
            warning_lines.append(
                f"Evolve {pokemon_name} into {evolved_name}?"
            )
            if requirement:
                warning_lines.append(
                    f"Evolution requirement: {requirement}."
                )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Ready to evolve?",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(line, color=TEXT_SECONDARY)
                for line in warning_lines
            ],
            spacing=8,
            tight=True,
        )
        dialog.actions = [
            ft.Button(
                content="Not Yet",
                on_click=(
                    self._dismiss_save_evolution_prompt
                    if skip_standard_confirmation
                    else lambda: self.page.pop_dialog()
                ),
            ),
            ft.Button(
                content="Evolve!",
                icon=ft.Icons.AUTO_AWESOME_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=(
                    lambda event:
                    self._confirm_evolution(
                        event,
                        row_index,
                        pokemon_name,
                        evolved_name,
                        pokemon,
                    )
                ),
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _confirm_evolution(
        self,
        event: ft.Event[ft.Button],
        row_index: int,
        old_name: str,
        evolved_name: str,
        pokemon: dict,
    ) -> None:
        """Close confirmation and apply the evolved species to the editor."""

        del event
        self.page.pop_dialog()
        self._apply_evolution_to_editor(
            row_index,
            old_name,
            evolved_name,
            pokemon,
        )


    def _show_evolution_celebration(
        self,
        row_index: int,
        old_name: str,
        evolved_name: str,
        pokemon: dict,
    ) -> None:
        """Show a small Pokémon-style evolution celebration."""

        _debug_log(
            f"EVO celebration build: row={row_index} {old_name} -> {evolved_name}"
        )
        gender = pokemon.get("Gender")
        held_item = pokemon.get("Held Item")
        nature = pokemon.get("Nature")
        old_artwork = self._evolution_artwork(
            old_name,
            gender,
            held_item=held_item,
            nature=nature,
        )
        new_artwork = self._evolution_artwork(
            evolved_name,
            gender,
            held_item=held_item,
            nature=nature,
        )

        self._evolution_celebration_target = ft.Container(
            content=new_artwork,
            width=122,
            height=122,
            alignment=ft.Alignment.CENTER,
            opacity=0.28,
            scale=0.74,
            animate_opacity=ft.Animation(
                240,
                ft.AnimationCurve.EASE_OUT,
            ),
            animate_scale=ft.Animation(
                360,
                ft.AnimationCurve.EASE_OUT_BACK,
            ),
        )

        sparkle_specs = [
            (ft.Icons.AUTO_AWESOME_ROUNDED, 18),
            (ft.Icons.STAR_ROUNDED, 15),
            (ft.Icons.AUTO_AWESOME_ROUNDED, 14),
        ]
        self._evolution_celebration_sparkles = [
            ft.Container(
                content=ft.Icon(
                    icon,
                    size=size,
                    color=ft.Colors.AMBER_200,
                ),
                opacity=0.0,
                scale=0.6,
                animate_opacity=ft.Animation(
                    180,
                    ft.AnimationCurve.EASE_IN_OUT,
                ),
                animate_scale=ft.Animation(
                    240,
                    ft.AnimationCurve.EASE_OUT_BACK,
                ),
            )
            for icon, size in sparkle_specs
        ]
        self._evolution_celebration_row_index = row_index

        evolved_stack = ft.Stack(
            controls=[
                self._evolution_celebration_target,
                ft.Container(
                    content=self._evolution_celebration_sparkles[0],
                    left=4,
                    top=12,
                ),
                ft.Container(
                    content=self._evolution_celebration_sparkles[1],
                    right=8,
                    top=6,
                ),
                ft.Container(
                    content=self._evolution_celebration_sparkles[2],
                    right=2,
                    bottom=14,
                ),
            ],
            width=132,
            height=132,
            clip_behavior=ft.ClipBehavior.NONE,
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "What?",
            weight=ft.FontWeight.BOLD,
            text_align=ft.TextAlign.CENTER,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        old_artwork,
                        ft.Icon(
                            ft.Icons.ARROW_FORWARD_ROUNDED,
                            size=30,
                            color=PRIMARY_BLUE,
                        ),
                        evolved_stack,
                    ],
                    spacing=10,
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Text(
                    (
                        f"Your {old_name} has evolved into {evolved_name}! "
                        "Congratulations!"
                    ),
                    size=19,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    (
                        "Battle Compass will now return you to the Team Editor "
                        f"so you can update {evolved_name}'s stats."
                    ),
                    size=14,
                    color=TEXT_SECONDARY,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=12,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        dialog.actions = [
            ft.Button(
                content="Awesome!",
                icon=ft.Icons.CELEBRATION_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=(
                    lambda event:
                    self.page.run_task(
                        self._dismiss_evolution_celebration,
                        event,
                    )
                ),
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.CENTER
        self.page.show_dialog(dialog)
        _debug_log("EVO celebration dialog shown")
        self.page.run_task(self._animate_evolution_celebration)
        _debug_log("EVO animation task scheduled")


    async def _animate_evolution_celebration(self) -> None:
        """Pop in the evolved texture with a short sparkle burst."""

        _debug_log("EVO animation task start")
        try:
            await asyncio.sleep(0.08)
            target = self._evolution_celebration_target
            if target is None:
                _debug_log("EVO animation exited: target already cleared")
                return

            target.opacity = 1.0
            target.scale = 1.0
            for sparkle in self._evolution_celebration_sparkles:
                sparkle.opacity = 1.0
                sparkle.scale = 1.0
            self.page.update()
            _debug_log("EVO animation pop update complete")

            await asyncio.sleep(0.42)
            for sparkle in self._evolution_celebration_sparkles:
                sparkle.opacity = 0.0
                sparkle.scale = 0.72
            self.page.update()
            _debug_log("EVO animation sparkle fade complete")
        except Exception as error:
            _debug_log(
                f"EVO animation FAILED: {type(error).__name__}: {error}"
            )
            raise
        finally:
            _debug_log("EVO animation task exit")


    async def _dismiss_evolution_celebration(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Return to Team Editor and focus the evolved Pokémon's HP field."""

        del event
        row_index = self._evolution_celebration_row_index
        _debug_log(
            f"EVO dismiss task start: row={row_index}"
        )
        self.page.pop_dialog()
        self._evolution_celebration_target = None
        self._evolution_celebration_sparkles = []
        self._evolution_celebration_row_index = None
        self.page.update()
        _debug_log("EVO celebration dialog cleared")

        await self._scroll_to_team_editor(
            offset=350,
            delay=0.05,
        )
        _debug_log("EVO return-to-editor scroll complete")

        if row_index is not None:
            hp_control = self.editor_controls.get((row_index, "HP"))
            if isinstance(hp_control, ft.TextField):
                await asyncio.sleep(0.05)
                await hp_control.focus()
                _debug_log(
                    f"EVO HP focus complete: row={row_index}"
                )
            else:
                _debug_log(
                    f"EVO HP focus skipped: no mounted HP field for row={row_index}"
                )

        if self._pending_save_evolution_prompts:
            await asyncio.sleep(0.10)
            self._show_next_save_evolution_prompt()
            _debug_log("EVO next queued save prompt shown")

        _debug_log("EVO dismiss task exit")


    def _show_next_save_evolution_prompt(self) -> None:
        """Show the next queued post-save evolution question or reminder."""

        if not self._pending_save_evolution_prompts:
            return

        prompt = self._pending_save_evolution_prompts.pop(0)
        row_index = int(prompt.get("row_index", -1))
        pokemon = prompt.get("pokemon")
        steps = prompt.get("steps")
        reason = str(prompt.get("reason") or "")
        if not isinstance(pokemon, dict) or not isinstance(steps, list):
            self._show_next_save_evolution_prompt()
            return

        valid_steps = [step for step in steps if isinstance(step, dict)]
        if not valid_steps:
            self._show_next_save_evolution_prompt()
            return


        pokemon_name = str(pokemon.get("Pokemon") or "this Pokémon")
        subject, object_pronoun, _ = self._evolution_pronouns(pokemon)
        held_item = self._normalize_item_name(
            str(pokemon.get("Held Item") or "")
        )
        required_level = self._safe_level(valid_steps[0].get("level"))

        if held_item == "everstone":
            target_names = [
                str(step.get("to") or "").strip()
                for step in valid_steps
                if str(step.get("to") or "").strip()
            ]
            evolved_name = target_names[0] if len(target_names) == 1 else None
            self._show_everstone_evolution_reminder(
                pokemon,
                evolved_name,
                required_level=required_level,
                continue_queue=True,
            )
            return

        options = []
        available_options = self._evolution_options_for_record(pokemon)
        target_names = {
            self._normalize_pokemon_name(step.get("to"))
            for step in valid_steps
        }
        for option in available_options:
            if (
                self._normalize_pokemon_name(option.get("into"))
                in target_names
            ):
                options.append(option)

        if not options:
            options = [
                {
                    "into": str(step.get("to") or "").strip(),
                    "display_text": (
                        f"Reach Lv. {self._safe_level(step.get('level'))}"
                    ),
                }
                for step in valid_steps
                if str(step.get("to") or "").strip()
            ]

        if not options:
            self._show_next_save_evolution_prompt()
            return

        if reason == "everstone_removed":
            intro = (
                f"{pokemon_name} is no longer holding an Everstone. "
                f"At Lv. {required_level}, {subject} can evolve now."
            )
        else:
            intro = f"Looks like {pokemon_name} hit level {required_level}!"

        if len(options) == 1:
            evolved_name = str(options[0].get("into") or "").strip()
            question = f"Has {subject} evolved into {evolved_name}?"
        else:
            question = f"Has {subject} evolved?"

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Evolution check",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(intro, color=TEXT_SECONDARY),
                ft.Text(question, color=TEXT_SECONDARY),
            ],
            spacing=8,
            tight=True,
        )
        dialog.actions = [
            ft.Button(
                content="Not Yet",
                on_click=(
                    lambda event:
                    self._dismiss_save_evolution_prompt(event)
                ),
            ),
            ft.Button(
                content=(
                    "Yes — choose evolution"
                    if len(options) > 1
                    else "Yes — evolve!"
                ),
                icon=ft.Icons.AUTO_AWESOME_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=(
                    lambda event:
                    self._accept_save_evolution_prompt(
                        event,
                        row_index,
                        pokemon,
                        options,
                    )
                ),
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _dismiss_save_evolution_prompt(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Dismiss one post-save prompt and continue any queued checks."""

        del event
        self.page.pop_dialog()
        self.page.update()
        if self._pending_save_evolution_prompts:
            _debug_log(
                f"TEAM save queued {len(self._pending_save_evolution_prompts)} evolution prompt(s)"
            )
            self._show_next_save_evolution_prompt()
        else:
            _debug_log("TEAM save complete: no evolution prompts")


    def _accept_save_evolution_prompt(
        self,
        event: ft.Event[ft.Button],
        row_index: int,
        pokemon: dict,
        options: list[dict],
    ) -> None:
        """Continue an accepted post-save evolution question."""

        del event
        self.page.pop_dialog()

        if len(options) > 1:
            self._show_evolution_choice_dialog(
                row_index,
                pokemon,
                options,
                skip_standard_confirmation=True,
            )
            return

        self._request_evolution_option(
            row_index,
            pokemon,
            options[0],
            skip_standard_confirmation=True,
        )


    def _show_everstone_evolution_reminder(
        self,
        pokemon: dict,
        evolved_name: str | None,
        *,
        required_level: int = 0,
        continue_queue: bool,
    ) -> None:
        """Explain that Everstone is currently preventing evolution."""

        pokemon_name = str(pokemon.get("Pokemon") or "this Pokémon")
        _, object_pronoun, _ = self._evolution_pronouns(pokemon)

        if required_level > 0:
            intro = (
                f"Looks like {pokemon_name} hit level {required_level}, "
                "but it's holding an Everstone!"
            )
        else:
            intro = f"{pokemon_name} is holding an Everstone!"

        if evolved_name:
            guidance = (
                f"If you'd like {pokemon_name} to evolve into {evolved_name}, "
                f"take the Everstone from {object_pronoun}."
            )
        else:
            guidance = (
                f"If you'd like {pokemon_name} to evolve, take the Everstone "
                f"from {object_pronoun}."
            )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Everstone reminder",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(intro, color=TEXT_SECONDARY),
                ft.Text(guidance, color=TEXT_SECONDARY),
            ],
            spacing=8,
            tight=True,
        )
        dialog.actions = [
            ft.Button(
                content="Got it",
                on_click=(
                    (
                        lambda event:
                        self._dismiss_save_evolution_prompt(event)
                    )
                    if continue_queue
                    else lambda: self.page.pop_dialog()
                ),
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

