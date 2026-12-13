"""Splits a MedEvidence question into outcome, the two compared arms and population, with rules instead of an LLM."""

import re
from dataclasses import dataclass

_STEM = re.compile(
    r"^\s*(?:is|are|was|were|does|do)\s+(?P<outcome>.+?)\s+"
    r"(?:higher|lower)[^?]*?or the same\s+(?:when\s+)?comparing\s+(?P<arms>.+?)\s*\??\s*$",
    re.IGNORECASE,
)
# Ordered by how reliably each separates the two arms; "with" and "and" also occur inside arm names.
_SEPARATORS = (" to ", " versus ", " vs. ", " vs ", " with ", " and ")
_POPULATION = re.compile(
    r"\s+(?:in|among|for)\s+(?P<pop>(?:patients|people|adults|children|women|men|participants|infants|"
    r"neonates|subjects|individuals|persons|those|pregnant|older|elderly)\b.*)$",
    re.IGNORECASE,
)
_LEADING_ARTICLE = re.compile(r"^(?:the|a|an)\s+", re.IGNORECASE)


@dataclass(frozen=True)
class ParsedQuestion:
    outcome: str
    intervention: str
    comparator: str
    population: str

    @property
    def parsed(self) -> bool:
        return bool(self.outcome and self.intervention and self.comparator)


def _clean(text: str) -> str:
    return _LEADING_ARTICLE.sub("", " ".join(text.split())).strip(" ,.;")


def parse_question(question: str) -> ParsedQuestion:
    match = _STEM.match(question)
    if match is None:
        return ParsedQuestion(
            outcome=_clean(question), intervention="", comparator="", population=""
        )
    arms = " ".join(match.group("arms").split())
    population = ""
    pop_match = _POPULATION.search(arms)
    if pop_match is not None:
        population = pop_match.group("pop")
        arms = arms[: pop_match.start()]
    outcome = match.group("outcome")
    outcome_pop = _POPULATION.search(outcome)
    if outcome_pop is not None and not population:
        population = outcome_pop.group("pop")
    for separator in _SEPARATORS:
        index = arms.lower().find(separator)
        if index > 0:
            return ParsedQuestion(
                outcome=_clean(outcome),
                intervention=_clean(arms[:index]),
                comparator=_clean(arms[index + len(separator) :]),
                population=_clean(population),
            )
    return ParsedQuestion(
        outcome=_clean(outcome),
        intervention=_clean(arms),
        comparator="",
        population=_clean(population),
    )
