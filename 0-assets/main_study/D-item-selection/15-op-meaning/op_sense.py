"""Step 15, part 3: what an "OP" token means, decided by rules from the comment alone.

"OP" (step 1's pattern: the word in capitals) mostly stands for the original poster, but also for
"overpowered" (games), for the original post as a text, for the opening of an anime, and for parts
of names ("CO-OP", "OP-1"). The rules here look only at the words next to the token, so they cost
nothing and can be applied to every comment. They cannot tell whose "OP" a person is (the author of
this post, of a linked post or of a comment thread): that needs the discussion (guide.txt,
"other_person"), and such tokens come out as "poster" here.

sense(text, start, end) returns one of:
- "poster": a person (the default);
- "post": the original post as a text ("in the OP", "my OP", "reread the OP");
- "overpowered": the adjective;
- "other": names and compounds with a hyphen, anime openings, "OP 5t" and the like.

The rules were written from the words around 9,747 tokens of a random sample of target comments
that shares no comment with the pilot items of step 17 or with the benchmark sample of this step
(see notes.txt). They were scored once against the pilot's reference annotation
(../../E-annotation/17-anaphora-annotation/score.py senses).
"""

from __future__ import annotations

import re

OP = re.compile(r"\bOP\b")
WORD = r"[A-Za-z0-9’']+"
# Words that grade an adjective or link it to its subject: "too OP", "is OP", "seems pretty OP".
DEGREE = (r"too|so|very|really|pretty|super|way|fucking|fuckin|freaking|friggin|kinda|kind\s+of|sorta|extremely|stupidly|insanely|"
          r"totally|quite|bit|little|less|more|most|ridiculously|crazy|damn|hella|incredibly|absurdly|fairly|slightly|completely|"
          r"straight|literally|absolutely|mad|bloody|stupid|broken\s+and|and\s+broken|borderline|somewhat|rather|downright|just\s+plain")
LINK = (r"is|are|was|were|isn't|isnt|aren't|arent|wasn't|weren't|it's|its|that's|thats|he's|she's|they're|theyre|be|been|being|"
        r"seems?|seemed|looks?|sounds?|feels?|felt|gets?|got|becomes?|became|become|considered|makes?\s+(?:it|him|her|them)|"
        r"calling\s+(?:it|him|her|them)")
# Words of games, by which "is OP" at the end of a clause is read as "overpowered" and not as "is the poster".
GAME_CONTEXT = re.compile(r"\b(?:nerf\w*|buff\w*|meta|imba|pvp|pve|dps|op\s+as|overpowered|underpowered|balanc\w+|unbalanced|broken|"
                          r"damage|dmg|cooldown|mana|hp|patch|dlc|tier|ult|ults|ultimate|spam\w*|loadout|perks?|classes|weapons?|"
                          r"characters?|champs?|champions?|hero(?:es)?|decks?|cards?|builds?|gameplay|ranked|matchmaking|op\s+af)\b", re.I)
GAME_NOUNS = (r"character|characters|weapon|weapons|card|cards|class|classes|build|builds|hero|heroes|champ|champs|champion|champions|"
              r"deck|decks|item|items|skill|skills|ability|abilities|gun|guns|unit|units|strat|strats|strategy|combo|combos|spell|"
              r"spells|perk|perks|team|teams|move|moves|power|powers|shit|stuff|thing|things|gear|loadout|loadouts|faction|race|boss|"
              r"enemy|enemies|pokemon|mon|legend|legends|killstreak|killstreaks|tank|tanks|sniper|shotgun|smg|civ|ult|ultimate|passive|"
              r"damage|dps|healing|heals|setup|comp|tactic|tactics|meta|level|levels|stats|buff|buffs|mage|rogue|warrior|paladin")
AFTER_ADJECTIVE = re.compile(rf"\s+(?:as\s+(?:fuck|hell|shit|balls|fk|f\*+k|heck|all\s+hell)|af\b|asf\b|(?:{GAME_NOUNS})\b|in\s+(?:pvp|pve|the\s+"
                             rf"(?:game|meta|early|late|right|hands))|right\s+now|imo\b|imho\b|(?:and|or|but|,)\s+(?:broken|"
                             rf"unbalanced|needs?\s+(?:a\s+)?nerf|imba|overpowered|unfair|cheap|busted)|nerf|(?:plz|pls|please)\s+nerf)", re.I)
# A grading word counts if a linking word stands before it ("is so OP", "seems really OP"), or if it is one that
# does not occur before a person ("way too OP", "pretty OP", "kinda OP"). "too", "so", "really", "not" and "as" alone
# also stand before OP the person ("me too OP", "So OP, ...", "Really OP?", "not OP").
STRONG = (r"way\s+too|far\s+too|pretty|super|kinda|kind\s+of|sorta|extremely|stupidly|insanely|totally|quite|"
          r"(?:a\s+)?(?:bit|little|tad)(?:\s+too)?|(?<!so\s)much\s+too|ridiculously|hella|incredibly|absurdly|fairly|slightly|completely|"
          r"borderline|somewhat|downright|just\s+plain|very|most|less|more|formerly")
WEAK = r"too|so|really|fucking|fuckin|freaking|damn|crazy|mad|stupid|literally|absolutely|straight|still|not|that|this|as|how|rather|just"
GRADED = re.compile(rf"\b(?:{STRONG})\s+(?:(?:{WEAK})\s+)*$|\b(?:{LINK}|something|anything|nothing)\s+(?:(?:not|that|just|still)\s+)*"
                    rf"(?:so|too|really|fucking|fuckin|freaking)\s+$", re.I)
LINKED = re.compile(rf"\b(?:{LINK})\s+(?:(?:{WEAK})\s+)*$", re.I)
SPEAKER = re.compile(rf"\b(?:i|you|u|i'm|im|i’m|you're|youre|you’re|we|who)\s+(?:am\s+|are\s+|was\s+|were\s+)?(?:(?:{WEAK})\s+)*$", re.I)
ATTRIBUTIVE = re.compile(r"\b(?:an|the\s+most|the\s+only|such\s+an)\s+$", re.I)
# Speaking to a person: "hey OP", "thanks OP", "you fucking OP", "the OP".
ADDRESS = re.compile(r"\b(?:the|you|hey|hi|hello|dear|thanks?|thank\s+you|sorry|congrats|luck|job|work|agree(?:d)?(?:\s+with)?|support|"
                     r"am|i'm|im|i’m|with|to|for|from|by|of)\s+(?:(?:fucking|fuckin|freaking|damn|not|the)\s+)*$", re.I)
# The post as a text.
BEFORE_POST = re.compile(r"\b(?:in|within|from|read|reads|reading|reread|re-read|rereading|see|update|updated|updating|edit|edited|"
                         r"editing|check|per|into|quote|quoted|quoting|title\s+of|rest\s+of|text\s+of|end\s+of|bottom\s+of|top\s+of|"
                         r"linked\s+in|mentioned\s+in|stated\s+in|said\s+in|posted\s+in|described\s+in|listed\s+in)\s+"
                         r"(?:the|my|your|his|her|their|ur|this|that)\s+$", re.I)
BEFORE_OWN = re.compile(r"\b(?:my|your|ur)\s+$", re.I)
AFTER_PERSON = re.compile(r"(?:'s|’s)|\s+(?:is|was|has|had|said|says|did|does|doesn't|didn't|should|would|could|can|will|wants?|needs?|asked|"
                          r"posted|mentioned|stated|wrote|meant|thinks?|here)\b", re.I)
STICKY = re.compile(r"\b(?:stickied|sticky|pinned|edited|updated)\s+$", re.I)
# Openings (anime), numbered things and names.
BEFORE_OPENING = re.compile(r"\b(?:1st|2nd|3rd|\dth|second|third|fourth|opening|season\s+\d+)\s+$", re.I)
AFTER_OPENING = re.compile(r"\s*(?:#?\d{1,2}\b(?=\s*(?:[.,;:!?)(\]-]|$|\n|and\b|or\b|as\b|is\b|was\b))|(?:and|or|&|/)\s*(?:the\s+)?ED\b|/ED\b|"
                           r"\s+(?:song|songs|theme|themes|sequence|sequences|animation|visuals|music)\b)")
BEFORE_ED = re.compile(r"\bED\s*(?:and|or|&|/)\s*(?:the\s+)?$")


def sense(text: str, start: int, end: int) -> str:
    """What the "OP" at text[start:end] means, from the words next to it."""
    before, after = text[max(0, start - 60):start], text[end:end + 60]
    # Compounds: a letter or digit on the other side of a hyphen ("CO-OP", "OP-1"; "non-OP" is a person).
    if re.search(r"[A-Za-z0-9]-$", before) and not re.search(r"(?i)\bnon-$", before):
        return "other"
    if re.match(r"-[A-Za-z0-9]", after):
        return "other"
    person_follows = bool(AFTER_PERSON.match(after))
    if AFTER_OPENING.match(after) or BEFORE_ED.search(before):
        return "other"
    if BEFORE_OPENING.search(before) and re.match(r"\s+(?:is|was|of|for|from|to)\b|\s*[.,!?)]|\s*$", after) and not person_follows:
        return "other"
    if not person_follows and not ADDRESS.search(before):
        if AFTER_ADJECTIVE.match(after):
            return "overpowered"
        graded = GRADED.search(before) or (LINKED.search(before) and not SPEAKER.search(before) and GAME_CONTEXT.search(text))
        ends = bool(re.match(r"\s*(?:[.,!?;:)\]*\"]|$|\n|lol\b|lmao\b|tho\b|though\b|and\b|but\b|or\b|if\b|when\b|because\b|/s\b|"
                             r"with\b|for\b|at\b|to\s+(?:be|use|play)\b|now\b|anymore\b|either\b|anyway\b|then\b|again\b|someone\b|"
                             r"when\b|that\b|as\s+well\b|in\b|i\b|he\b|she\b|they\b|it\b|you\b)", after, re.I))
        if graded and ends:
            return "overpowered"
        if ATTRIBUTIVE.search(before) and re.match(rf"\s+(?!(?:who|that|which|and|or|of|in|on|to|for|but|if|so|is|was|has|with)\b)(?!\w+ing\b)[a-z]{WORD}", after):
            return "overpowered"
    if BEFORE_POST.search(before) and not person_follows:
        return "post"
    if STICKY.search(before) and not person_follows:
        return "post"
    if BEFORE_OWN.search(before):
        return "post"
    return "poster"


def senses(text: str) -> list[str]:
    """The sense of every "OP" token of a comment, in order."""
    return [sense(text, match.start(), match.end()) for match in OP.finditer(text)]
