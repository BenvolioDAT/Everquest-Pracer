"""Current encounter dashboard."""

from __future__ import annotations

from collections import Counter

from PySide6.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QTableWidget, QVBoxLayout, QWidget

from eql_journal.encounters.encounter_manager import EncounterSnapshot

from .common import MetricCard, configure_table, replace_rows


class LivePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        heading = QHBoxLayout()
        self.creature = QLabel("Waiting for combat")
        self.creature.setObjectName("pageTitle")
        self.zone = QLabel("Unknown Zone")
        self.zone.setObjectName("muted")
        heading.addWidget(self.creature)
        heading.addStretch()
        heading.addWidget(self.zone)
        root.addLayout(heading)

        cards = QGridLayout()
        self.metrics = {
            "duration": MetricCard("Fight Duration"),
            "player": MetricCard("Player DPS"),
            "pet": MetricCard("Pet DPS"),
            "combined": MetricCard("Combined DPS"),
            "hps": MetricCard("Healing / HPS"),
            "incoming": MetricCard("Damage Taken / DTPS"),
            "accuracy": MetricCard("Accuracy / Critical"),
            "casting": MetricCard("Resists / Fizzles"),
        }
        for index, card in enumerate(self.metrics.values()):
            cards.addWidget(card, index // 4, index % 4)
        root.addLayout(cards)

        tables = QHBoxLayout()
        self.player_table = QTableWidget()
        self.pet_table = QTableWidget()
        headers = ["Ability", "Type", "Damage", "Hits", "Avg", "Max", "Crits", "DPS", "% Total"]
        configure_table(self.player_table, headers)
        configure_table(self.pet_table, headers)
        player_group = QGroupBox("Player Ability Breakdown")
        player_layout = QVBoxLayout(player_group)
        player_layout.addWidget(self.player_table)
        pet_group = QGroupBox("Pet Ability Breakdown")
        pet_layout = QVBoxLayout(pet_group)
        pet_layout.addWidget(self.pet_table)
        tables.addWidget(player_group)
        tables.addWidget(pet_group)
        root.addLayout(tables, 1)

    @staticmethod
    def _ability_rows(encounter: EncounterSnapshot, owner: str) -> list[tuple[object, ...]]:
        combatant = encounter.player if owner == "player" else encounter.pet
        total = combatant.total_damage
        return [
            (
                ability.ability, ability.category.value, (f"{ability.damage:,}", ability.damage),
                (f"{ability.hits:,}", ability.hits), (f"{ability.average:,.1f}", ability.average),
                (f"{ability.maximum:,}", ability.maximum), (str(ability.critical_hits), ability.critical_hits),
                (f"{ability.damage / encounter.calculation_seconds:,.1f}", ability.damage / encounter.calculation_seconds),
                (f"{ability.damage / total:.1%}" if total else "0.0%", ability.damage / total if total else 0),
            )
            for ability in sorted(combatant.abilities.values(), key=lambda item: item.damage, reverse=True)
        ]

    def refresh(self, encounter: EncounterSnapshot | None, counters: Counter[str]) -> None:
        if encounter is None:
            self.creature.setText("Waiting for combat")
            for key in ("duration", "player", "pet", "combined", "hps", "incoming", "accuracy"):
                self.metrics[key].set_value("—")
            replace_rows(self.player_table, [])
            replace_rows(self.pet_table, [])
        else:
            self.creature.setText(encounter.creature)
            self.zone.setText(encounter.zone)
            self.metrics["duration"].set_value(f"{encounter.duration_seconds:,.1f}s")
            self.metrics["player"].set_value(f"{encounter.player_dps:,.0f}")
            self.metrics["pet"].set_value(f"{encounter.pet_dps:,.0f}")
            self.metrics["combined"].set_value(f"{encounter.combined_dps:,.0f}")
            self.metrics["hps"].set_value(f"{encounter.total_healing:,} / {encounter.hps:,.0f}")
            self.metrics["incoming"].set_value(f"{encounter.incoming.total_damage:,} / {encounter.dtps:,.0f}")
            self.metrics["accuracy"].set_value(
                f"{encounter.player.accuracy:.1%} / {encounter.player.critical_rate:.1%}"
            )
            replace_rows(self.player_table, self._ability_rows(encounter, "player"))
            replace_rows(self.pet_table, self._ability_rows(encounter, "pet"))
        self.metrics["casting"].set_value(f'{counters["resists"]:,} / {counters["fizzle"]:,}')

