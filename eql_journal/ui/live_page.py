"""Readable current encounter dashboard with separate player and pet detail."""

from __future__ import annotations

from collections import Counter
from typing import Any

from PySide6.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QTableWidget, QVBoxLayout, QWidget

from eql_journal.encounters.encounter_manager import EncounterSnapshot
from eql_journal.parser.events import LootEvent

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
        self.loot_notice = QLabel("")
        self.loot_notice.setObjectName("lootNotice")
        self.loot_notice.setWordWrap(True)
        self.loot_notice.hide()
        root.addWidget(self.loot_notice)

        cards = QGridLayout()
        self.metrics = {
            "duration": MetricCard("Fight Duration"),
            "player": MetricCard("Player DPS"),
            "pet": MetricCard("Pet DPS"),
            "combined": MetricCard("Combined DPS"),
            "total": MetricCard("Total Damage"),
            "hps": MetricCard("Healing / HPS"),
            "overheal": MetricCard("Overheal"),
            "incoming": MetricCard("Damage Taken / DTPS"),
            "accuracy": MetricCard("Accuracy"),
            "critical": MetricCard("Critical Rate"),
            "maximum": MetricCard("Maximum Hit"),
            "targets": MetricCard("Current Target(s)"),
            "kills": MetricCard("Kills This Fight"),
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

    def refresh(
        self,
        encounter: EncounterSnapshot | None,
        counters: Counter[str],
        current_targets: list[str] | None = None,
        kills_this_fight: int = 0,
    ) -> None:
        if encounter is None:
            self.creature.setText("Waiting for combat")
            for key in (
                "duration", "player", "pet", "combined", "total", "hps", "overheal",
                "incoming", "accuracy", "critical", "maximum", "targets", "kills",
            ):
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
            self.metrics["total"].set_value(f"{encounter.combined_damage:,}")
            self.metrics["hps"].set_value(f"{encounter.total_healing:,} / {encounter.hps:,.0f}")
            self.metrics["overheal"].set_value(f"{encounter.total_overheal:,}")
            self.metrics["incoming"].set_value(f"{encounter.incoming.total_damage:,} / {encounter.dtps:,.0f}")
            self.metrics["accuracy"].set_value(f"{encounter.player.accuracy:.1%}")
            self.metrics["critical"].set_value(f"{encounter.player.critical_rate:.1%}")
            self.metrics["maximum"].set_value(f"{encounter.player.maximum_hit:,}")
            targets = current_targets or [encounter.creature]
            self.metrics["targets"].set_value(", ".join(targets[:3]) + ("…" if len(targets) > 3 else ""))
            self.metrics["kills"].set_value(f"{kills_this_fight:,}")
            replace_rows(self.player_table, self._ability_rows(encounter, "player"))
            replace_rows(self.pet_table, self._ability_rows(encounter, "pet"))
        self.metrics["casting"].set_value(f'{counters["resists"]:,} / {counters["fizzle"]:,}')

    def show_loot(self, event: LootEvent, observation: dict[str, Any] | None) -> None:
        lines = [
            f"LOOT: {event.item} x{event.quantity}",
            f"From: {event.source_creature or 'unknown source'}",
        ]
        if observation:
            lines.append(f"Zone: {observation.get('zone') or 'Unknown Zone'}")
            rate = observation.get("observed_rate")
            if rate is not None:
                lines.append(
                    f"Observed: {observation.get('seen', 0)} / {observation.get('kills', 0)} kills = {rate:.2%}"
                )
            elif observation.get("link_confidence") == "unlinked":
                lines.append("Observed rate: unlinked corpse observation")
        self.loot_notice.setText("  •  ".join(lines))
        self.loot_notice.show()
