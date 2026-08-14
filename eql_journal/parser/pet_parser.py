"""Conservative summoned and charmed pet recognition."""

from __future__ import annotations

import re
from datetime import datetime

from .common import clean_name
from .events import ParsedEvent, PetConfidence, PetIdentifiedEvent

PET_CHATTER = re.compile(
    r"^(?P<pet>.+?) tells you, ['\"](?:At your service, Master|I am ready to serve|As you command).*?['\"]$",
    re.IGNORECASE,
)
CHARMED = re.compile(r"^(?:You have charmed|You charm) (?P<pet>.+?)[.!]$", re.IGNORECASE)
UNCHARMED = re.compile(
    r"^(?P<pet>.+?) (?:is no longer charmed|has broken free of your charm)[.!]$", re.IGNORECASE
)
SUMMONED = re.compile(r"^You have summoned (?P<pet>.+?) to your side[.!]$", re.IGNORECASE)


class PetParser:
    def parse(self, timestamp: datetime, message: str, raw_line: str, _player_name: str) -> ParsedEvent | None:
        if match := PET_CHATTER.match(message):
            return PetIdentifiedEvent(timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED)
        if match := CHARMED.match(message):
            return PetIdentifiedEvent(timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED, True)
        if match := UNCHARMED.match(message):
            return PetIdentifiedEvent(timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED, True, False)
        if match := SUMMONED.match(message):
            return PetIdentifiedEvent(timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.PROVISIONAL)
        return None

