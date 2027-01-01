"""Which country, and which state of the United States, a destination typed by hand names."""

import re
from collections.abc import Mapping
from typing import Final, NamedTuple

USA: Final = "United States"
STATES: Final[Mapping[str, str]] = {
    "AK": "Alaska", "AL": "Alabama", "AQ": "American Samoa", "AR": "Arkansas",
    "AS": "American Samoa", "AZ": "Arizona", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DC": "District of Columbia", "DE": "Delaware", "FL": "Florida",
    "GA": "Georgia", "GU": "Guam", "HI": "Hawaii", "IA": "Iowa", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MA": "Massachusetts",
    "MD": "Maryland", "ME": "Maine", "MI": "Michigan", "MN": "Minnesota", "MO": "Missouri",
    "MP": "Northern Mariana Islands", "MS": "Mississippi", "MT": "Montana",
    "NC": "North Carolina", "ND": "North Dakota", "NE": "Nebraska", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NV": "Nevada", "NY": "New York", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "PR": "Puerto Rico",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VA": "Virginia", "VI": "Virgin Islands", "VT": "Vermont",
    "WA": "Washington", "WI": "Wisconsin", "WV": "West Virginia", "WY": "Wyoming",
}  # fmt: skip
"""States, DC and territories; the Clerk has AQ, not the postal AS, for American Samoa."""
_COUNTRIES: Final = """
Afghanistan|Albania|Algeria|Andorra|Angola|Antigua and Barbuda|Argentina|Armenia|Aruba|Australia
Austria|Azerbaijan|Bahamas|Bahrain|Bangladesh|Barbados|Belarus|Belgium|Belize|Benin|Bermuda|Bhutan
Bolivia|Bosnia and Herzegovina|Botswana|Brazil|British Virgin Islands|Brunei|Bulgaria
Burkina Faso|Burundi|Cambodia|Cameroon|Canada|Cape Verde|Cayman Islands
Central African Republic|Chad|Chile|China|Colombia
Comoros|Congo|Costa Rica|Cote d'Ivoire|Croatia|Cuba|Curacao|Cyprus|Czech Republic
Democratic Republic of the Congo|Denmark|Djibouti|Dominica|Dominican Republic|Ecuador|Egypt
El Salvador|Equatorial Guinea|Eritrea|Estonia|Eswatini|Ethiopia|Fiji|Finland|France|Gabon|Gambia
Georgia|Germany|Ghana|Greece|Greenland|Grenada|Guatemala|Guinea|Guinea-Bissau|Guyana|Haiti|Honduras
Hong Kong|Hungary|Iceland|India|Indonesia|Iran|Iraq|Ireland|Israel|Italy|Jamaica|Japan|Jordan
Kazakhstan|Kenya|Kiribati|Kosovo|Kuwait|Kyrgyzstan|Laos|Latvia|Lebanon|Lesotho|Liberia|Libya
Liechtenstein|Lithuania|Luxembourg|Madagascar|Malawi|Malaysia|Maldives|Mali|Malta|Marshall Islands
Mauritania|Mauritius|Mexico|Micronesia|Moldova|Monaco|Mongolia|Montenegro|Morocco|Mozambique
Myanmar|Namibia|Nauru|Nepal|Netherlands|New Zealand|Nicaragua|Niger|Nigeria|North Korea
North Macedonia|Norway|Oman|Pakistan|Palau|Palestine|Panama|Papua New Guinea|Paraguay|Peru
Philippines|Poland|Portugal|Qatar|Romania|Russia|Rwanda|Saint Lucia|Samoa|San Marino|Saudi Arabia
Senegal|Serbia|Seychelles|Sierra Leone|Singapore|Slovakia|Slovenia|Solomon Islands|Somalia
South Africa|South Korea|South Sudan|Spain|Sri Lanka|Sudan|Suriname|Sweden|Switzerland|Syria|Taiwan
Tajikistan|Tanzania|Thailand|Timor-Leste|Togo|Tonga|Trinidad and Tobago|Tunisia|Turkey|Turkmenistan
Tuvalu|Uganda|Ukraine|United Arab Emirates|United Kingdom|Uruguay|Uzbekistan|Vanuatu|Vatican City
Venezuela|Vietnam|Yemen|Zambia|Zimbabwe
"""
_SPELLINGS: Final[Mapping[str, str]] = {
    "Bosnia": "Bosnia and Herzegovina",
    "Bosnia-Herzegovina": "Bosnia and Herzegovina",
    "Demmark": "Denmark",
    "Egpyt": "Egypt",
    "El Savador": "El Salvador",
    "England": "United Kingdom",
    "Herzegovina": "Bosnia and Herzegovina",
    "Hoonduras": "Honduras",
    "Isreal": "Israel",
    "Moambique": "Mozambique",
    "Northern Ireland": "United Kingdom",
    "People's Republic of China": "China",
    "Scotland": "United Kingdom",
    "The Gambia": "Gambia",
    "UAE": "United Arab Emirates",
    "UK": "United Kingdom",
    "United Kingdon": "United Kingdom",
    "United Kington": "United Kingdom",
    "Wales": "United Kingdom",
}
"""Other spellings the Clerk's lists have had, and the parts of the United Kingdom."""


class Place(NamedTuple):
    """What a destination names; ``None`` where it names none, or more than one country."""

    country: str | None
    us_state_code: str | None


_NAMES: Final[Mapping[str, Place]] = {
    **{name.casefold(): Place(USA, code) for code, name in STATES.items() if code != "AQ"},
    **{name.casefold(): Place(name, None) for name in re.split(r"[|\n]", _COUNTRIES.strip())},
    **{typed.casefold(): Place(name, None) for typed, name in _SPELLINGS.items()},
    "tbilisi, georgia": Place("Georgia", None),
    "washington, d.c": Place(USA, "DC"),
}
"""What a name in full stands for, in lower case: Georgia is the country's, see ``place``."""
_LONGEST_FIRST: Final = sorted(_NAMES, key=len, reverse=True)
"""So that South Sudan is not taken for Sudan."""


def _last(folded: str) -> str:
    """The name that ``folded`` ends with; empty where it is none."""
    return next(
        (n for n in _LONGEST_FIRST if re.search(rf"(?:^|[ ,.]){re.escape(n)}$", folded)), ""
    )


def place(destination: str) -> Place:
    """The country and the state that ``destination`` names at its end, or as a whole.

    ``Cambridge, MD``, ``Las Vegas NV`` and ``Austin, Texas`` name a state, ``Tokyo, Japan`` and
    ``Japan`` a country. A city alone (``Tel Aviv``) names neither: nothing is looked up. Nor does
    a text of two countries, nor the two names that can be either of two places: ``Georgia`` after
    a town, but for Tbilisi, and ``Washington`` alone.
    """
    nowhere = Place(None, None)
    text: str = destination.rstrip(" ,.;")
    code: re.Match[str] | None = re.search(r"(?:[,.] *([A-Za-z]{2})| ([A-Z]{2}))$", text)
    if code and (state := (code[1] or code[2]).upper()) in STATES:
        return Place(USA, state)
    folded: str = text.casefold()
    name: str = _last(folded)
    before: str = folded.removesuffix(name)
    if not name or (name == "georgia" and before) or (name == "washington" and not before):
        return nowhere
    others: list[str] = [_last(part.strip()) for part in re.split(r"[,;]|\band\b", before)]
    found: Place = _NAMES[name]
    return nowhere if any(_NAMES[o].country != found.country for o in others if o) else found
