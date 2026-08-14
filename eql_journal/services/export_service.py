"""CSV exports for the permanent journal database."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from eql_journal.database.repositories import JournalRepository


def _write_csv(path: str | Path, headers: list[str], rows: Iterable[Iterable[Any]]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8-sig") as output:
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)


class ExportService:
    def __init__(self, repository: JournalRepository) -> None:
        self.repository = repository

    def fight_history(self, path: str | Path) -> None:
        rows = self.repository.fight_history(limit=1_000_000)
        headers = ["Time", "Creature", "Zone", "Duration", "Player Damage", "Pet Damage", "Combined Damage", "DPS", "Healing", "HPS", "Damage Taken", "Result"]
        _write_csv(path, headers, (
            (row["started_at"], row["creature_raw"], row["zone"], row["duration_seconds"],
             row["player_damage"], row["pet_damage"], row["player_damage"] + row["pet_damage"],
             row["dps"], row["healing_done"], row["hps"], row["incoming_damage"], row["result"])
            for row in rows
        ))

    def creature_kills(self, path: str | Path) -> None:
        rows = self.repository.creature_statistics()
        headers = ["Creature", "Zone", "Kills", "Player Kills", "Pet Kills", "Other/Group Kills", "First Kill", "Last Kill", "Average Duration", "Fastest Kill", "Slowest Kill"]
        _write_csv(path, headers, (
            (row["creature"], row["zone"], row["kills"], row["player_kills"], row["pet_kills"],
             row["other_group_kills"], row["first_kill"], row["last_kill"], row["average_duration"],
             row["fastest_kill"], row["slowest_kill"])
            for row in rows
        ))

    def observed_drops(self, path: str | Path) -> None:
        rows: Iterable[Mapping[str, Any]] = self.repository.drop_statistics()
        headers = [
            "Creature", "Zone", "Item", "Kills", "Kills With Item", "Total Quantity",
            "Observed Rate", "Average Kills Per Observed Drop", "Link Quality", "First Seen", "Last Seen",
        ]
        _write_csv(path, headers, (
            (row["creature"], row["zone"], row["item_name"], row["kills"], row["kills_with_item"],
             row["total_quantity"], f'{row["observed_rate"]:.2%}', row["kills_per_observed_drop"],
             row["link_quality"], row["first_seen"], row["last_seen"])
            for row in rows
        ))

    def loot_history(self, path: str | Path) -> None:
        rows = self.repository.loot_history(limit=1_000_000)
        headers = [
            "Time", "Item", "Quantity", "Source Creature", "Zone", "Handling", "Related Kill ID",
            "Loot Batch ID", "Link Confidence", "Sale Coin", "Storage Destination", "Resulting Item", "Raw Line",
        ]
        _write_csv(path, headers, (
            (row["looted_at"], row["item_name"], row["quantity"], row["source_raw"], row["zone"],
             row["handling"], row["kill_id"], row["batch_id"], row["link_confidence"], row["sale_coin"],
             row["storage_destination"], row["resulting_item_name"], row["raw_line"])
            for row in rows
        ))
