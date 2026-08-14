"""Conservative summoned and charmed pet ownership recognition."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from .common import clean_name
from .events import ParsedEvent, PetConfidence, PetIdentifiedEvent

LEGACY_CHATTER = re.compile(
    r"^(?P<pet>.+?) tells you, ['\"](?:At your service, Master|I am ready to serve|As you command).*?['\"]$",
    re.IGNORECASE,
)
ATTACK_TELL = re.compile(
    r"^(?P<pet>.+?) (?:told|tells) you, ['\"]Attacking .+? Master[.]?['\"]$",
    re.IGNORECASE,
)
LEADER_CLAIM = re.compile(
    r"^(?P<pet>.+?) says, ['\"]My leader is (?P<leader>.+?)[.]?['\"]$",
    re.IGNORECASE,
)
DIRECT_CHARM = re.compile(r"^(?:You have charmed|You charm) (?P<pet>.+?)[.!]$", re.IGNORECASE)
CHARM_SUCCESS = re.compile(r"^(?P<pet>.+?) has been charmed[.]$", re.IGNORECASE)
UNCHARMED = re.compile(
    r"^(?P<pet>.+?) (?:is no longer charmed|has broken free of your charm)[.!]$", re.IGNORECASE
)
SUMMONED = re.compile(r"^You have summoned (?P<pet>.+?) to your side[.!]$", re.IGNORECASE)
CAST = re.compile(r"^You begin casting (?P<spell>.+?)[.]$", re.IGNORECASE)
WEAK_CHARM_CUE = re.compile(r"^(?P<pet>.+?) (?:blinks|moans)[.]$", re.IGNORECASE)


class PetParser:
    """Recognize only ownership evidence addressed to the selected character.

    Blink/moan cues are accepted only shortly after the selected player begins a
    spell whose logged name explicitly contains ``charm``.
    """

    def __init__(self) -> None:
        self.last_known_charm_cast: datetime | None = None

    def parse(self, timestamp: datetime, message: str, raw_line: str, player_name: str) -> ParsedEvent | None:
        if match := CAST.match(message):
            if "charm" in match.group("spell").casefold():
                self.last_known_charm_cast = timestamp
            return None
        for pattern in (ATTACK_TELL, LEGACY_CHATTER):
            if match := pattern.match(message):
                return PetIdentifiedEvent(
                    timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED
                )
        if match := LEADER_CLAIM.match(message):
            if clean_name(match.group("leader")).casefold() == player_name.casefold():
                return PetIdentifiedEvent(
                    timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED
                )
            return None
        if match := DIRECT_CHARM.match(message):
            return PetIdentifiedEvent(
                timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED, True
            )
        if match := CHARM_SUCCESS.match(message):
            confidence = PetConfidence.PROVISIONAL
            if self.last_known_charm_cast and timestamp - self.last_known_charm_cast <= timedelta(seconds=10):
                confidence = PetConfidence.CONFIRMED
            self.last_known_charm_cast = None
            return PetIdentifiedEvent(timestamp, raw_line, clean_name(match.group("pet")), confidence, True)
        if match := WEAK_CHARM_CUE.match(message):
            if self.last_known_charm_cast and timestamp - self.last_known_charm_cast <= timedelta(seconds=10):
                self.last_known_charm_cast = None
                return PetIdentifiedEvent(
                    timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.PROVISIONAL, True
                )
            return None
        if match := UNCHARMED.match(message):
            return PetIdentifiedEvent(
                timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.CONFIRMED, True, False
            )
        if match := SUMMONED.match(message):
            return PetIdentifiedEvent(
                timestamp, raw_line, clean_name(match.group("pet")), PetConfidence.PROVISIONAL
            )
        return None
