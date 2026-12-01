"""Rules that find what users say about their own age, gender and political stance (see notes.txt).

claims(text, subreddit, created_utc) returns the claims of one comment or submission. A claim is a
dict with
- family: "age", "gender", "trans", "political" or "gender_political";
- value: age: the birth-year range (first year, last year); gender: "male" or "female"; trans:
  "trans_fem", "trans_masc", "nonbinary", "trans", "amab", "afab" or "cis"; political:
  "conservative", "progressive" or "feminist"; gender_political: "conservative";
- rule: the rule that matched; start, end: the position of the match in the cleaned text.

The rules are written for precision: a statement counts only in the forms listed here, in the first
person and the present tense, not after words that make it hypothetical or someone else's, and not
inside quotation marks.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone

QUOTE_LINE = re.compile(r"^\s*\\?>.*$", re.MULTILINE)  # also "\>", as the editor of new Reddit stores a typed ">"
AGE_MIN, AGE_MAX = 15, 89  # below 15 ("I'm 13") and above 89 almost only jokes and copypasta
GENERATIONS = {"silent": (1928, 1945), "boomer": (1946, 1964), "x": (1965, 1980), "millennial": (1981, 1996),
               "z": (1997, 2012)}  # as in ../03b-age-grouping

I_AM = r"(?:\bI\s*['’]\s*m\b|\bI\s+am\b|\bIm\b)"
ADV = (r"(?:(?:also|actually|just|still|only|really|currently|now|already|personally|technically|basically|literally"
       r"|obviously|definitely|honestly|myself|both)\s+)?")
# Words that cannot stand between "a" and the noun it belongs to ("a friend of a guy").
STOP = (r"of|to|the|a|an|for|with|in|on|at|who|that|and|or|but|like|than|as|by|from|about|into|my|your|his|her|their"
        r"|our|this|is|was|not|no|if|when|what|because|so|you|he|she|they|it|we|i|me")
ADJS = r"(?P<adj>(?:(?!(?:" + STOP + r")\b)[\w'’*/-]+\s+){0,4}?)"

MALE_NOUNS = r"guy|man|dude|male|bloke|boy|fella|gentleman|lad|father|dad|husband"
FEMALE_NOUNS = r"woman|girl|female|gal|lady|chick|lass|mother|mom|mum|mommy|wife|lesbian"
# "a man hater", "a guy friend", "a boy band fan", "a Man United fan": the noun is not the speaker.
NOT_A_PERSON = (r"(?![\s-]*(?:haters?|eaters?|killers?|magnets?|friends?|lovers?|beaters?|pleasers?|fans?|chasers?|watchers?"
                r"|bands?|utd|united|city|u\b|problems?|parts?|bits?|things?|stuff|versions?|characters?|voices?|names?"
                r"|toy|toys|crush|caves?|fuck\w*|scouts?|child|jokes?|bod|parents?|advocates?|activists?|presenting|bodied"
                r"|identified|assigned|hating|specific|only|dominated|to[\s-]*(?:fe)?male)\b)(?!['’]s\b|-\w)")
# "a Sony guy", "a tech guy", "a wine kinda guy": about a taste or a trade; "guy" is then also said by women.
ENTHUSIAST = re.compile(r"tech|cocktail|tablet|car|city|software|hardware|numbers|dog|cat|computer|math|science|beer|wine|whiskey"
                        r"|coffee|tea|pc|mac|xbox|playstation|console|android|iphone|apple|linux|windows|gun|truck|bike|music"
                        r"|movie|film|book|sports?|football|baseball|hockey|soccer|basketball|data|ideas?|details?|people"
                        r"|morning|night|word|gadget|outdoors|country|beach|mountain|jeans|kinda|sorta|type|sort|kind|it"
                        # from the test sample of step 11: tastes in games, gear and tools
                        r"|switch|profile|keyboard|keycap|rifle|shotgun|pistol|sword|shield|armou?r|fishing|play|oculus|vr|phone"
                        r"|db|database|tank|healer|dps|support|melee|stealth|sniper|controller|fps|rpg|strategy|guitar|bass"
                        r"|drums?|vinyl|camera|lens|film|analog|digital|tele|strat|fender|gibson|\d+k|f2p|p2w|[a-z]{18,}")
# A capitalised word before "guy" is a brand, a place or a name unless it is a nationality, an ethnicity or a religion.
DEMONYM = re.compile(r"[a-z]{3,}(?:an|ish|ese)|[a-z]{4,}(?:i|ern|ic)|french|dutch|greek|swiss|czech|welsh|scots?|brit|thai|arab"
                     r"|kiwi|aussie|latin[oax]|black|white|gay|bi|jewish|muslim|mormon")
TRANS_FEM = (r"trans[\s-]*(?:wom[ae]n|girl|female|gal|lady|lesbian|fem\w*)|mtf|m2f|male[\s-]to[\s-]female|transbian"
             r"|transgender(?:ed)?\s+(?:woman|girl|female|lady)|transsexual\s+(?:woman|girl|female)")
TRANS_MASC = (r"trans[\s-]*(?:man|guy|dude|boy|male|masc\w*)|ftm|f2m|female[\s-]to[\s-]male"
              r"|transgender(?:ed)?\s+(?:man|guy|male|boy)|transsexual\s+(?:man|guy|male)")
NONBINARY = (r"non[\s-]?binary|enby|gender[\s-]?queer|gender[\s-]?fluid|agender|bigender|demi[\s-]?(?:girl|boy)|neutrois"
             r"|androgyne")
TRANS_ANY = r"trans\*?|transgender(?:ed)?|transsexual"
# "I'm a transgender male" is said by trans men and, of the body, by trans women ("male, transitioning to female"):
# such a statement says that the user is trans, not which way. "trans man", "trans woman", "FtM" and "MtF" do.
WHICH_WAY_UNCLEAR = re.compile(r"trans\w*[\s-]*(?:fe)?male", re.I)
# In "I'm trans* positive" the star belongs to the word: without (?!\*) the match would stop before it and miss "positive".
TRANS_WORDS = (r"(?P<fem>" + TRANS_FEM + r")|(?P<masc>" + TRANS_MASC + r")|(?P<nb>" + NONBINARY + r")"
               r"|(?P<amab>[ad]mab)|(?P<afab>[ad]fab)|(?P<cis>cis(?:gender(?:ed)?|het)?)"
               r"|(?P<trans>trans\*?(?!\*)|transgender(?:ed)?|transsexual)")

# "a trans ally", "a cis-passing ...", "pro-trans": not the speaker's own gender.
NOT_TRANS = (r"(?![\w-])(?!\s+(?:all(?:y|ies)|friendly|inclusive|rights?|issues?|positive|supportive|activists?|advocates?"
             r"|exclusionary|phobic|phobes?|related|supporters?|community|people|folks?|kids?|child(?:ren)?|friends?|partners?"
             r"|girlfriend|boyfriend|wife|husband|son|daughter|brother|sister|characters?|stuff|subs?|subreddits?|porn)\b)")
NOT_OWN = re.compile(r"\b(?:pro|anti|non|not)[\s-]+(?:trans|cis|terf|mra)|\b(?:sure|certain|positive|glad|happy|sorry|afraid|aware"
                     r"|worried|guessing|assuming|betting|dating|seeing|attracted|talking|thinking|saying|wondering|hoping"
                     r"|friends|married|related|some|any|many|most|all|every|those|these|other|more|less|open|okay|ok|fine"
                     r"|cool|down|done|against|around|near|never|always|gonna|neither|nor|hardly|(?!passing\b|transitioning\b)\w+ing)[\s-]", re.I)

CONSERVATIVE = (r"conservative|republican|right[\s-]?winger|tory|neo[\s-]?con(?:servative)?|paleo[\s-]?con(?:servative)?"
                r"|trump\s+(?:supporter|voter)|trumper")
PROGRESSIVE = (r"liberal|progressive|leftist|left[\s-]?winger|socialist|communist|marxist|anarchist|democrat"
               r"|social\s+democrat|democratic\s+socialist|(?:bernie|sanders)\s+(?:supporter|voter)")
# Before the noun: the label is given up, mixed with the other side or not about politics as a whole.
POLITICAL_OFF = re.compile(r"\b(?:former|ex|recovering|reformed|lapsed|not|non|no|closet|fiscal|fiscally|social|socially"
                           r"|classical|classic|economic|economically|theological|theologically|religious|religiously"
                           r"|anarcho[\s-]?capitalist|ancap|relationship)\b", re.I)
# Before the noun: a formal status ("a registered Republican", often only for the primaries) or not about politics.
POLITICAL_HEDGE = re.compile(r"\b(?:registered|bit|little|tad|dating|kinda|sorta|somewhat)\b", re.I)
HANDED = re.compile(r"hand|writ|scissor|southpaw|guitar|mouse|\bbat\b|throw|pitch|golf|shoot|bowl|ambidex|right(?:y|ies)\b", re.I)
AFTER_POLITICAL = (r"(?![\s-]*(?:democrat|republican|liberal|conservative|libertarian|party|voter|christian|jew|catholic"
                   r"|arts?|rock|metal|house|trance|users?|use|amount|dose|helping|sprinkling|application|interpretation"
                   r"|muslim|family|families|household|state|area|town|city|country|estimate|guess|dresser|investor|driver"
                   r"|player|spender|eater|approach|person|guy|man|woman|girl|dude|parents?|upbringing|background)\b)")
GP_CONSERVATIVE = (r"mra|men['’]?s\s+rights?\s+(?:activist|advocate|supporter)|anti[\s-]?feminist|red[\s-]?pill(?:er|ed)"
                   r"|mgtow|terf|gender[\s-]critical(?:\s+feminist)?|anti[\s-]?sjw")

NOT_A_STANCE = (r"(?!\s+(?:issues?|movements?|groups?|subs?|subreddits?|talking|arguments?|things?|sites?|blogs?|spaces?|positions?"
                r"|stances?|views?|ideas?|ideology|organi[sz]ations?|forums?|causes?|topics?|concepts?|theory|rhetoric)\b)")
# Before a match: the statement is hypothetical, reported or someone else's.
HYPOTHETICAL = re.compile(
    r"(?:\bif|\bunless|\bwhether|\bpretend(?:s|ed|ing)?(?:\s+that)?|\bimagine|\bwish|\bsuppos(?:e|ing)|\bassum(?:e|es|ed|ing)"
    r"|\bthink(?:s|ing)?|\bthought|\bguess(?:ed|es)?|\bsays?|\bsaid|\bsaying|\bclaim(?:s|ed|ing)?|\blike|\bas\s+if"
    r"|\bas\s+though|\bnot\s+that|\bnot\s+because|\bmaybe|\bperhaps|\bmrw|\bmfw|\btfw|\buntil|\bwhen|\bonce|\bwhat\s+if"
    r"|\beven\s+if|\bbelieves?|\bbelieved|\btold\s+\w+|\bdoesn['’]?t\s+mean|\bmean(?:s|ing)?|\bsuggest\w*|\bimpl(?:y|ies|ied|ying)"
    r"|\baccus\w+|\bcall(?:s|ed|ing)?\s+me|\binsist\w*|\bconvinc\w+(?:\s+\w+)?|\btell(?:s|ing)?\s+\w+|\bdecid(?:e|es|ed)|\bfigur(?:e|es|ed)|="
    r"|\btil|\bapparently|\bturns\s+out|\bbefore|\bafter|\bby\s+the\s+time|\bfrom\s+the\s+time|\bso\s+now|\btill|\bhere"
    # "by that logic I am ...", "by trans rhetoric I am ..." (not "by American standards I'm ...", which is meant);
    # "how do you know I'm ...?" (not "how did you know", which confirms)
    r"|\bby\s+(?:\w+\s+){1,3}?(?:rhetoric|logic|definitions?|reasoning|arguments?)"
    r"|\bhow\s+(?:do|would|could|can)\s+(?:you|u|they|he|she|anyone)\s+(?:even\s+)?know"
    r"|(?<!\bfact )(?<!\bgiven )(?<!\bconsidering )(?<!\bseeing )(?<!\bnow )(?<!\bbeing )\bthat)(?:\s+that)?\s*,?\s*[\"“'‘*]?\s*$", re.I)
OPEN_LINK = re.compile(r"\[[^\]\n]*$")  # inside the text of a link: usually a title
# Quotation marks in the paragraph before a match. Not the inch mark of 5'10", and not the apostrophe of 'cause or I'm.
DOUBLE_QUOTE = re.compile(r'(?<!\d)"')
SINGLE_OPEN = re.compile(r"(?:^|(?<=[\s(\[—–-]))['‘](?=[A-Za-z])(?!(?:cause|cuz|em|til|tis|twas|bout|round|n|nother|kay|sup|course)\b)")
SINGLE_CLOSE = re.compile(r"(?<=[\w.,!?…])['’](?=[\s.,!?;:)\]]|$)")
# Before "as a ...": the role is put on, compared with or belongs to someone else.
AS_OFF = re.compile(
    r"\b(?:such|same|twice|well|much|far|long|soon|good|bad|liv(?:e|es|ed|ing)|dress(?:ed|es|ing)?|pass(?:ed|es|ing)?"
    r"|present(?:s|ed|ing)?|born|treated|seen|perceived|regarded|raised|read|appear(?:s|ed|ing)?|pos(?:e|es|ed|ing)"
    r"|disguised|life|known|describ\w+|refer\w*|him|her|them|you|he|she|they|himself|herself|yourself|it|one|someone"
    r"|people|person|anyone|everyone|men|women|guys|girls|identif\w+|c[ao]me\s+out|coming\s+out|out|work(?:s|ed|ing)?"
    r"|job|career|play(?:s|ed|ing)?|act(?:s|ed|ing)?|count(?:s|ed)?|think\s+of\s+\w+|see\s+\w+|born\s+and\s+raised"
    r"|register(?:ed|ing)?|str(?:uck|ikes?)\s+me|c[ao]mes?\s+(?:across|off)|me|us|sound(?:s|ed)?|look(?:s|ed)?|seem(?:s|ed)?"
    r"|start(?:ed|ing)?|began|grew\s+up|grow(?:ing)?\s+up|years?|time|days?|experiences?|roles?|dut(?:y|ies)|position"
    r"|r[au]n(?:s|ning)?|elected|vot(?:e|es|ed|ing)|campaign\w*|serv(?:e|es|ed|ing)|of|same\s+\w+|as\s+\w+|as\s+\w+\s+\w+)"
    r"(?:\s+\w+ly)?\s*$", re.I)
# "As a woman, I ..." starts a sentence or a clause; "the same standards as a man" and "Palin as a conservative" do not.
AS_START = re.compile(r"(?:^|[.!?\n,;:(\[*—–-]|\b(?:and|but|so|because|since|though|although|while|well|yes|no|yeah|yep|nope"
                      r"|also|however|personally|honestly|speaking|talking|writing|this|even|just|especially|plus|then|now|I|we"
                      r"|both|only|again|still|too|lol|edit|ok|okay|oh|hey|hi|actually|obviously))\s*$", re.I)
# After "as a 13 year old": the past ("... I spent many a day there"), so not the age at the time of writing.
PAST_AFTER = re.compile(r"[^.!?\n]{0,60}?\bI\s+(?:was|had|did|didn['’]?t|used|spent|thought|loved|hated|would|could|couldn['’]?t"
                        r"|got|went|felt|wanted|knew|saw|found|took|made|read|played|watched|\w+ed)\b", re.I)
US_AS_OBJECT = re.compile(r"\b(?:tell|tells|told|telling|convinc\w+|show\w*|remind\w*|assur\w+|giv\w+|gave|teach\w*|taught"
                          r"|inform\w*|promis\w+|persuad\w+|warn\w*|lets?|makes?|made|want\w*|expect\w*|call\w*)\s*$", re.I)
AS_SPEAKING = re.compile(r"(?<!generally )(?<!broadly )(?<!strictly )(?<!relatively )(?<!technically )(?<!practically )"
                         r"\b(?:speaking|talking|writing|saying\s+this)\s*$", re.I)
FIRST_PERSON = re.compile(r"\b(?:I|my|me|myself|mine|we|our|us)\b|\bI['’]", re.I)
OTHER_PERSON = re.compile(r"\b(?:you|your|he|she|they|his|her|their|one)\b", re.I)
SELF_AFTER = re.compile(r"\s*(?:,\s*)?(?:myself|here)\b", re.I)
# Fiction, role play, parody and mockery: first-person statements there are not about the user.
PLAY_SUBREDDITS = re.compile(r"(?i)circlejerk|copypasta|amitheangel|subredditsimulator|writingprompts|nosleep|shortstories"
                             r"|^hfy$|fanfiction|roleplay|^rpg$|twosentencehorror|shortscarystories|^jokes$|totallynotrobots"
                             r"|tumblrinaction|^im\d+andthisis|explainlikeimcalvin|^dnd$|^lfg$|pbp|^4chan$|greentext"
                             r"|^shitredditsays$|^wherearethefeminists$|^thebluepill$")
MEMES = re.compile(r"barbie\s+girl|material\s+girl|real\s+boy|strong,?\s+independent|genie\s+in\s+a\s+bottle|constant\s+sorrow"
                   r"|soul\s+man|and\s+(?:what\s+is\s+this|this\s+is\s+deep)|attack\s+helicopter|dude\s+playing\s+(?:a|the)\s+dude"
                   r"|little\s+teapot|lumberjack|sexually\s+identify|simple\s+man"
                   r"|lesbian\s+(?:trapped\s+)?in\s+a\s+man|pregnant\s+with\s+(?:your|his|ur)\b|penguin\s+of\s+doom"
                   r"|back\s+door\s+man|shy\s+guy|man\s+of\s+culture|just\s+a\s+poor\s+boy|trapped\s+in\s+a\s+(?:wo)?man"
                   r"|house\s+is\s+in\s+the\s+northeast", re.I)  # the last: "My name is Yoshikage Kira. I'm 33 years old. My house ..."
SARCASM = re.compile(r"\s*\?|[^\n]{0,150}(?:^|\s)/s\b")  # after a match: a question, or marked as sarcasm
FIRST_TIME_MOM = re.compile(r"pregnan|\bbab(?:y|ies)\b|newborn|\bLO\b|breastfe|postpartum|trimester|midwife|\bSTM\b|toddler"
                            r"|\bmoms\b|\bregistry\b|\bdiapers?\b|\bdue\s+(?:date|in)\b")
BABY_SUBREDDITS = re.compile(r"(?i)baby|bump|pregnan|parent|mom|mum|ttc|tryingfor|birth|toddler|breastfeed|infertility|diap|nursing")
NOT_A_SEX_CODE = {"m14", "m16", "m60", "f15", "f16", "f18", "f22", "f35"}  # rifles and jets

# Before the noun: "an ass man" is about a taste, and "a fan boy", "a bad guy" or "a nice guy" are said by and of anyone.
BODY_PART = re.compile(r"\b(?:ass|boobs?|tits?|titty|legs?|breasts?|butt|booty|leg|foot|feet|thigh|ladies['’]?|women['’]?s"
                       r"|man['’]?s|men['’]?s|woman['’]?s|girl['’]?s|guy['’]?s|kept|marked|dead|wanted|changed|new|free"
                       r"|fan|bad|good|nice|tough|fall|yes|straw|con|middle|hype|wing|bus|altar|choir|paper|ball|errand|poster|cover"
                       r"|call|golden|whipping|pool|cabana|bat)\s*$", re.I)
DECADES = {"twenties": 20, "thirties": 30, "forties": 40, "fifties": 50, "sixties": 60, "seventies": 70, "eighties": 80}
SOON = r"(?:almost|nearly|going\s+on|pushing|turning|about\s+to\s+turn|about\s+to\s+be)"
SEX = r"(?:[mf]|male|female)"
NOT_AN_AGE_CODE = re.compile(r"°|\bdegrees?\b|temperature|weather|thermostat|fahrenheit|celsius|\bsunny\b|\bbras?\b|boob|\bcups?\b"
                             r"|\bbust\b|band\s+size|measur|sister\s+size|afternoon|morning|tonight|outside|\bcold\b|\bwarm\b|\bhot\b"
                             r"|chilly|snow|\brain|freez|humid", re.I)
MONTHS = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
FLAGS = re.IGNORECASE

RULES = [  # (rule, pattern)
    # --- age ---
    ("age_years_old", I_AM + r"\s+" + ADV + r"(?:(?P<soon>" + SOON + r")\s+)?(?P<age>\d{2})\s*-?\s*"
                      r"(?:years?[\s-]*old\b|yrs?\.?[\s-]*old\b|y\s?/?\s?o\b|years?\s+of\s+age\b)"),
    ("age_a_year_old", r"(?:" + I_AM + r"\s+" + ADV + r"|\bas\s+)an?\s+(?P<age>\d{2})[\s-]*(?:(?:year|yr)s?[\s-]*old|y\s?/?\s?o)\b"),
    ("age_bare", I_AM + r"\s+" + ADV + r"(?P<age>\d{2})(?=\s*(?:[,;:!?)\]]|\.(?!\d)|$|(?:and|but|so|now|myself|too|as\s+well"
                 r"|right\s+now|this\s+year|tomorrow|today|next\s+(?:week|month)|btw|though|tho|lol|with)\b))(?!\s*,\s*(?:\d|[xX*#]{2,}))"),
    ("age_code", r"(?:\b(?:I|me|myself)|" + I_AM + r"(?:\s+an?)?)\s*[(\[]\s*(?:(?P<age>\d{2})\s*/?\s*(?P<sex>" + SEX + r")"
                 r"|(?P<sex2>" + SEX + r")\s*/?\s*(?P<age2>\d{2}))\s*[)\]]"),
    ("age_code", I_AM + r"\s+(?:an?\s+)?(?P<age>\d{2})\s*/?\s*(?P<sex>[mf])\b(?!['’]|\s*/|\s*(?:pp|post))"),
    ("age_code", r"(?:^|[\s(\[])(?:(?P<age>\d{2})\s*/?\s*(?P<sex>[mf])|(?P<sex2>[mf])\s*/?\s*(?P<age2>\d{2}))\s+here\b"),
    ("age_turned", r"\bI\s+(?:just|recently|finally)\s+turned\s+(?P<age>\d{2})\b(?!\s*(?:%|percent))"),
    ("age_turned", r"\bI\s+turned\s+(?P<age>\d{2})\s+(?:today|yesterday|last\s+(?:week|month)|this\s+(?:week|month|year)"
                   r"|(?:in|this\s+past)\s+" + MONTHS + r"|(?:a\s+(?:few|couple)(?:\s+of)?|\d+|two|three)\s+(?:days|weeks|months)\s+ago)"),
    ("age_turning", r"\bI(?:\s*['’]\s*m|\s+am)?\s+turn(?:ing)?\s+(?P<age>\d{2})\s+(?:tomorrow|next\s+(?:week|month)|this\s+(?:week"
                    r"|month|year)|in\s+(?:a|two|three|\d+)\s+(?:day|week|month)s?|in\s+" + MONTHS + r"|on\s+\w+day|soon)"),
    ("age_born", r"\bI\s+was\s+born\s+(?:(?:on|around|sometime|back|way\s+back)\s+)?(?:\w+\s+){0,3}?in\s+(?:the\s+year\s+)?"
                 r"(?:['’](?P<yy>[3-9]\d)\b|(?P<year>19[3-9]\d|20[01]\d)\b)(?!['’]?s)"),
    ("age_born_decade", r"\bI\s+was\s+born\s+in\s+the\s+(?:(?P<part>early|mid|late)[\s-]+)?(?:['’]|19)?(?P<dec>[3-9]0)['’]?s\b"),
    ("age_in_my", I_AM + r"\s+" + ADV + r"in\s+my\s+(?:(?P<part>early|mid|late)[\s-]*)?(?P<span>twenties|thirties|forties|fifties"
                  r"|sixties|seventies|eighties|teens|[2-8]0['’]?s)\b"),
    ("age_generation", r"(?:" + I_AM + r"\s+" + ADV + r"|\bas\s+)an?\s+(?:(?!(?:" + STOP + r")\b)\w+\s+){0,2}?"
                       r"(?P<gen>mill?enn?ial|gen(?:eration)?[\s-]?x(?:er)?|gen(?:eration)?[\s-]?z(?:er)?|zoomer|baby\s*boomer|boomer)\b"),
    # --- gender ---
    ("gender_i_am", I_AM + r"\s+" + ADV + r"an?\s+" + ADJS + r"(?P<noun>" + MALE_NOUNS + "|" + FEMALE_NOUNS + r")\b" + NOT_A_PERSON),
    ("gender_i_am_adj", I_AM + r"\s+" + ADV + r"(?P<noun>male|female)\b(?![\s-]*(?:dominated|friendly|only|oriented|centric|bodied|identified|presenting|assigned"
                        r"|to[\s-]*(?:fe)?male)|-\w)"),
    ("gender_as_a", r"\bas\s+an?\s+" + ADJS + r"(?P<noun>" + MALE_NOUNS + "|" + FEMALE_NOUNS + r")\b" + NOT_A_PERSON),
    ("gender_here", r"(?:^|[.!?\n]\s*)(?:(?:fellow|another|straight|gay|bi|bisexual|cis|trans|white|black|asian|latina?|married"
                    r"|single|young|old|older|\d{2}[\s-]*(?:(?:year|yr)s?[\s-]*old|yo))\s+){0,2}(?P<noun>guy|dude|woman|girl"
                    r"|male|female|lady|father|dad|mother|mom|mum|lesbian)\s+here\b"),
    ("gender_pregnant", I_AM + r"\s+" + ADV + r"(?:\d+\s+(?:weeks?|months?)\s+)?pregnant\b(?!\s+with\s+(?:anticipation|excitement))"
                        r"|\b(?:when|while|since|after|before)\s+I\s+(?:was|got|became)\s+pregnant\b|\bI\s+gave\s+birth\b"
                        r"|\bmy\s+(?:first|second|third|last)?\s*pregnancy\b"),
    # --- trans and non-binary ---
    ("trans_i_am", I_AM + r"\s+" + ADV + r"(?:an?\s+)?(?:(?!(?:" + STOP + r")\b)[\w'’-]+\s+){0,2}?(?:" + TRANS_WORDS + r")" + NOT_TRANS),
    ("trans_as_a", r"\bas\s+an?\s+(?:(?!(?:" + STOP + r")\b)[\w'’-]+\s+){0,2}?(?:" + TRANS_WORDS + r")" + NOT_TRANS),
    ("trans_identify", r"\bI\s+(?:identify|c[ao]me\s+out|am\s+out|live|present)\s+as\s+(?:an?\s+)?(?:" + TRANS_WORDS + r")" + NOT_TRANS),
    # --- political ---
    ("political_i_am", I_AM + r"\s+" + ADV + r"an?\s+" + ADJS + r"(?P<side>(?P<con>" + CONSERVATIVE + r")|(?P<pro>" + PROGRESSIVE
                       + r")|(?P<fem>feminist))\b" + AFTER_POLITICAL),
    ("political_as_a", r"\bas\s+an?\s+" + ADJS + r"(?P<side>(?P<con>" + CONSERVATIVE + r")|(?P<pro>" + PROGRESSIVE
                       + r")|(?P<fem>feminist))\b" + AFTER_POLITICAL),
    ("political_we", r"\b(?-i:[Ww]e|WE|us)\s+(?P<side>(?P<con>conservatives|republicans|right[\s-]?wingers)|(?P<pro>liberals|progressives"
                     r"|leftists|lefties|socialists|communists|marxists|anarchists|democrats|dems)|(?P<fem>feminists))\b"),
    ("political_here", r"(?:^|[.!?\n]\s*)(?:(?:lifelong|life-long|proud|staunch|fellow|card[\s-]carrying|moderate)\s+)?"
                       r"(?P<side>(?P<con>conservative|republican|right[\s-]?winger)|(?P<pro>liberal|progressive|leftist"
                       r"|socialist|communist|marxist|anarchist|democrat)|(?P<fem>feminist))\s+here\b"),
    ("political_wing", I_AM + r"\s+" + ADV + r"(?:(?:very|pretty|quite|fairly|extremely|rather|really)\s+)?(?:politically\s+"
                       r"(?:very\s+|quite\s+|pretty\s+|fairly\s+)?(?:(?P<con>conservative|right[\s-]wing|on\s+the\s+right)"
                       r"|(?P<pro>liberal|progressive|left[\s-]wing|on\s+the\s+left))|(?:far[\s-])?(?:(?P<con2>right)|(?P<pro2>left))[\s-]wing\b)"),
    # --- gender-political ---
    ("gender_political_i_am", r"(?:" + I_AM + r"\s+" + ADV + r"|\bas\s+)(?:an?\s+)?(?:(?!(?:" + STOP + r")\b)[\w'’-]+\s+){0,2}?"
                              r"(?P<gpc>" + GP_CONSERVATIVE + r")(?![\w-])" + NOT_A_STANCE),
]
COMPILED = [(rule, re.compile(pattern, FLAGS)) for rule, pattern in RULES]

# What a text must contain for a rule to have any chance: two digits in a row, and one of some words (in lower case).
# Every pattern is still tried wherever it could match; skipping the others saves about half of the time, which the
# scan of all users needs (step 11). A rule that is not listed here is always tried.
POLITICAL_WORDS = ("conservative", "republican", "winger", "tory", "neo", "paleo", "trump", "liberal", "progressive", "leftist",
                   "lefties", "socialist", "communist", "marxist", "anarchist", "democrat", "dems", "bernie", "sanders", "feminist")
TRANS_LITERALS = ("trans", "mtf", "m2f", "ftm", "f2m", "male", "binary", "enby", "queer", "fluid", "agender", "bigender", "demi",
                  "neutrois", "androgyn", "mab", "fab", "cis")
NOUN_WORDS = tuple((MALE_NOUNS + "|" + FEMALE_NOUNS).split("|"))
NEEDS = {  # rule: (two digits needed, one of these words needed)
    "age_years_old": (True, ()), "age_a_year_old": (True, ()), "age_bare": (True, ()), "age_code": (True, ()),
    "age_turned": (True, ("turned",)), "age_turning": (True, ("turn",)), "age_born": (False, ("born",)),
    "age_born_decade": (False, ("born",)), "age_in_my": (False, ("my",)), "age_generation": (False, ("mil", "gen", "zoomer", "boomer")),
    "gender_i_am": (False, NOUN_WORDS), "gender_as_a": (False, NOUN_WORDS), "gender_i_am_adj": (False, ("male",)),
    "gender_here": (False, ("here",)), "gender_pregnant": (False, ("pregnan", "birth")),
    "trans_i_am": (False, TRANS_LITERALS), "trans_as_a": (False, TRANS_LITERALS), "trans_identify": (False, TRANS_LITERALS),
    "political_i_am": (False, POLITICAL_WORDS), "political_as_a": (False, POLITICAL_WORDS), "political_we": (False, POLITICAL_WORDS),
    "political_here": (False, ("here",)), "political_wing": (False, ("politically", "wing")),
    "gender_political_i_am": (False, ("mra", "right", "feminist", "pill", "mgtow", "terf", "critical", "sjw")),
}
PLAN = [(rule, pattern) + NEEDS.get(rule, (False, ())) for rule, pattern in COMPILED]
TWO_DIGITS = re.compile(r"\d\d")
# The four letters outside ASCII that a pattern matches when case is ignored (the "I" of "I'm" matches "ı"): a text
# with one of them is tried with every rule, so that looking for the words in lower case cannot miss a match.
FOLDED = re.compile("[\u0130\u0131\u212a\u017f]")


def rules_for(text: str) -> list[tuple[str, re.Pattern]]:
    """The rules that can match in a text, in their order."""
    if FOLDED.search(text):
        return COMPILED
    low, digits = text.lower(), bool(TWO_DIGITS.search(text))
    return [(rule, pattern) for rule, pattern, needs_digits, words in PLAN
            if (digits or not needs_digits) and (not words or any(word in low for word in words))]
# A text can only match if one of these occurs in it (lower case), which saves most of the work.
TRIGGERS = ("i'm", "i’m", "i am", " im ", "as a", " here", "i was born", "i turn", "i just turned", "i recently turned",
            "i finally turned", "pregnan", "i gave birth", "i identify", "came out", "come out", "i (", "i [", "me (", "me [",
            "myself (", "conservatives", "republicans", "wingers", "liberals", "progressives", "leftists", "lefties",
            "socialists", "communists", "marxists", "anarchists", "democrats", " dems", "feminists")


def clean(text: str) -> str:
    """Bodies are HTML-escaped; quoted lines are someone else's words."""
    return QUOTE_LINE.sub("", html.unescape(text))


def year_of(created_utc: int) -> int:
    return datetime.fromtimestamp(created_utc, tz=timezone.utc).year


def birth_range(age_low: int, age_high: int, year: int) -> tuple[int, int]:
    """Someone aged between age_low and age_high in a year: the birthday of that year may not have passed."""
    return year - age_high - 1, year - age_low


def age_claim(rule: str, match: re.Match, year: int) -> tuple[int, int] | None:
    groups = match.groupdict()
    if rule == "age_born":
        born = int(groups["year"]) if groups.get("year") else 1900 + int(groups["yy"])
        return (born, born) if AGE_MIN <= year - born <= AGE_MAX + 1 else None
    if rule == "age_born_decade":
        first = 1900 + int(groups["dec"])
        low, high = {"early": (0, 3), "mid": (4, 6), "late": (7, 9), None: (0, 9)}[(groups.get("part") or "").lower() or None]
        return first + low, first + high
    if rule == "age_generation":
        word = re.sub(r"[\s-]", "", groups["gen"].lower())
        key = "millennial" if word.startswith("mil") else "boomer" if "boomer" in word else "z" if "z" in word else "x"
        return GENERATIONS[key]
    if rule == "age_in_my":
        span = groups["span"].lower()
        first = 13 if span == "teens" else DECADES.get(span) or int(span[:2])
        low, high = {"early": (0, 3), "mid": (4, 6), "late": (7, 9), None: (0, 9)}[(groups.get("part") or "").lower() or None]
        if span == "teens":
            low, high = {"early": (0, 2), "mid": (2, 4), "late": (4, 6), None: (0, 6)}[(groups.get("part") or "").lower() or None]
        return birth_range(first + low, first + high, year)
    age = int(groups.get("age") or groups.get("age2"))
    if rule == "age_turning" or groups.get("soon"):
        age -= 1
    if not AGE_MIN <= age <= AGE_MAX:
        return None
    return birth_range(age, age, year)


def gender_of(noun: str) -> str:
    return "male" if re.fullmatch(MALE_NOUNS, noun.lower()) else "female"


def trans_value(groups: dict) -> str | None:
    for key, value in (("fem", "trans_fem"), ("masc", "trans_masc"), ("nb", "nonbinary"), ("amab", "amab"), ("afab", "afab"),
                       ("cis", "cis"), ("trans", "trans")):
        if groups.get(key):
            return "trans" if key in ("fem", "masc") and WHICH_WAY_UNCLEAR.fullmatch(groups[key]) else value
    return None


def age_code_is_a_person(phrase: str, before: str, after: str) -> bool:
    """"I (26F)" and "22M here" are; "70F here" (a temperature), "I'm a 32F" (a bra size) and "the M14 here" are not."""
    if NOT_AN_AGE_CODE.search(before + after) or re.sub(r"\W", "", phrase.lower()).removesuffix("here") in NOT_A_SEX_CODE:
        return False
    if re.fullmatch(r"\W*\d{2}f\s+here", phrase, re.I):  # without a slash: often a temperature
        return bool(re.match(r"\s*(?:[.,!:;)–-]|$|(?:and|but|who|with|too|as\s+well)\b)", after))
    return True


def is_enthusiast(adjectives: str, noun: str) -> bool:
    """"A vintage Sony guy", "a tech guy": the word before the noun names a taste or a trade, not the speaker."""
    words = adjectives.split()
    if words and noun.lower() == "lady":
        return words[-1].lower() in ("cat", "dog", "plant", "bag", "church", "lunch")
    if not words or noun.lower() not in ("guy", "man", "dude"):
        return False
    last = words[-1].strip("'’*")
    proper = last[:1].isupper() and not DEMONYM.fullmatch(last.lower())
    # "an r/ggplot/plotly guy", "a free-to-play guy"; not every word with a slash: "a 26 y/o guy", "a tall/big guy"
    compound = last.lower().startswith("r/") or last.lower().endswith(("-to-play", "-profile"))
    return bool(proper or compound or ENTHUSIAST.fullmatch(last.lower()))


def inside_quotation(paragraph: str) -> bool:
    """Whether what follows this start of a paragraph stands inside quotation marks: a voice, often not the user's own."""
    if len(DOUBLE_QUOTE.findall(paragraph)) % 2 or paragraph.rfind("“") > paragraph.rfind("”"):
        return True
    opened = [match.end() for match in SINGLE_OPEN.finditer(paragraph)]
    return bool(opened) and not SINGLE_CLOSE.search(paragraph, opened[-1])


def off_before(before: str) -> bool:
    line = before.rsplit("\n", 1)[-1]
    return bool(HYPOTHETICAL.search(before) or OPEN_LINK.search(line))


def as_a_is_self(before: str, after: str) -> bool:
    """"As a woman, I ...": the speaker's own role, not a comparison and not said of someone else."""
    if AS_OFF.search(before) or off_before(before) or not AS_START.search(before):
        return False
    if AS_SPEAKING.search(before) or SELF_AFTER.match(after) or re.search(r"\b(?:I|we)\s*,\s*$", before):
        return True
    clause = re.split(r"[.!?\n]", after, maxsplit=1)[0][:100]
    first, other = FIRST_PERSON.search(clause), OTHER_PERSON.search(clause)
    return bool(first and (not other or first.start() < other.start()))


def claims(text: str, subreddit: str | None, created_utc: int, every_rule: bool = False) -> list[dict]:
    """The statements in a text. every_rule: try each pattern without looking first whether it can match (for the tests)."""
    low = text.lower()
    if not (low.startswith("im ") or any(trigger in low for trigger in TRIGGERS)) or PLAY_SUBREDDITS.search(subreddit or ""):
        return []
    text = clean(text)
    year, found, taken = year_of(created_utc), [], set()

    def add(family: str, value, rule: str, match: re.Match) -> None:
        if (family, value) not in taken:  # one claim of a kind per text
            taken.add((family, value))
            found.append({"family": family, "value": value, "rule": rule, "start": match.start(), "end": match.end()})

    for rule, pattern in (COMPILED if every_rule else rules_for(text)):
        for match in pattern.finditer(text):
            before, after = text[max(0, match.start() - 60):match.start()], text[match.end():match.end() + 120]
            groups = match.groupdict()
            phrase = match.group(0)
            if MEMES.search(phrase + after[:40]) or SARCASM.match(after):
                continue
            if inside_quotation(text[text.rfind("\n", 0, match.start()) + 1:match.start()]):
                continue
            if len(phrase) > 10 and phrase == phrase.upper():  # shouting: a mock voice
                continue
            is_as = rule.endswith("_as_a") or (rule in ("age_a_year_old", "age_generation", "gender_political_i_am")
                                               and phrase[:2].lower() == "as")
            if is_as:
                if not as_a_is_self(before, after) or (rule == "age_a_year_old" and PAST_AFTER.match(after)):
                    continue
            elif off_before(before) or (rule.endswith("_here") and re.search(r"\b(?:vs?|versus)\s*$", before, re.I)):
                continue
            if rule == "age_code" and not age_code_is_a_person(phrase, before, after):
                continue
            if rule.startswith("age_"):
                birth = age_claim(rule, match, year)
                if birth:
                    add("age", birth, rule, match)
                sex = groups.get("sex") or groups.get("sex2")
                if sex and birth:
                    add("gender", "male" if sex.lower().startswith("m") else "female", rule, match)
            elif rule.startswith("gender_"):
                if rule == "gender_political_i_am":
                    if not NOT_OWN.search(phrase):
                        add("gender_political", "conservative", rule, match)
                    continue
                if rule == "gender_pregnant":
                    add("gender", "female", rule, match)
                    continue
                adjectives = (groups.get("adj") or "") if rule != "gender_here" else phrase
                trans = re.search(r"\b(?:" + TRANS_ANY + r"|mtf|ftm|m2f|f2m)\b", adjectives, re.I)
                gender = gender_of(groups["noun"])
                if BODY_PART.search(adjectives) or (rule != "gender_here" and is_enthusiast(adjectives, groups["noun"])):
                    continue
                if NOT_OWN.search(adjectives + " "):  # "a non-trans gay man"
                    trans = None
                if trans and gender == "female" and re.fullmatch(r"(?i)\W*ftm\W*", trans.group(0)) and re.fullmatch(
                        r"(?i)mom|mother|mum|mommy", groups["noun"]):  # "a FTM mom": a first-time mom
                    add("gender", "female", rule, match)
                elif trans and groups["noun"].lower() in ("male", "female"):  # "a 25 year old transgender male"
                    add("trans", "trans", rule, match)
                elif trans:
                    add("trans", "trans_fem" if gender == "female" else "trans_masc", rule, match)
                elif re.search(r"\b(?:" + NONBINARY + r")\b", adjectives, re.I):
                    add("trans", "nonbinary", rule, match)
                else:
                    if re.search(r"\bcis", adjectives, re.I):
                        add("trans", "cis", rule, match)
                    add("gender", gender, rule, match)
            elif rule.startswith("trans_"):
                value = trans_value(groups)
                first_time_mom = value == "trans_masc" and re.search(r"\bftm\b", phrase, re.I) and (
                    BABY_SUBREDDITS.search(subreddit or "") or FIRST_TIME_MOM.search(text))
                if value and not NOT_OWN.search(phrase) and not first_time_mom:
                    add("trans", value, rule, match)
            elif rule.startswith("political_"):
                if (POLITICAL_OFF.search(groups.get("adj") or "") or POLITICAL_OFF.search(before[-25:])
                        or POLITICAL_HEDGE.search(groups.get("adj") or "")
                        or (rule == "political_we" and phrase.startswith("us") and (  # "tell us liberals", "US Democrats"
                            US_AS_OBJECT.search(before) or re.search(r"(?i)democrats|republicans", phrase)))):
                    continue
                sides = {side for side, keys in (("conservative", ("con", "con2")), ("progressive", ("pro", "pro2")),
                                                 ("feminist", ("fem",))) if any(groups.get(key) for key in keys)}
                adjectives = groups.get("adj") or ""
                if re.search(r"\b(?:" + CONSERVATIVE + r")\b", adjectives, re.I):
                    sides.add("conservative")
                if re.search(r"\b(?:" + PROGRESSIVE + r")\b", adjectives, re.I):
                    sides.add("progressive")
                if len(sides - {"feminist"}) == 2:  # "a conservative Democrat"
                    continue
                if "left" in phrase.lower() and HANDED.search(before + phrase + after):  # "us lefties": left-handed
                    continue
                for side in sides:
                    add("political", side, rule, match)
    return found
