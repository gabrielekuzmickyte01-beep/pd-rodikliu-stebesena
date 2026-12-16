"""Common display helpers for dashboard menus; data keys remain unchanged."""

MONTHS = {
    1: "Sausis", 2: "Vasaris", 3: "Kovas", 4: "Balandis",
    5: "Gegužė", 6: "Birželis", 7: "Liepa", 8: "Rugpjūtis",
    9: "Rugsėjis", 10: "Spalis", 11: "Lapkritis", 12: "Gruodis",
}

# Deterministic Lithuanian alphabetical order without system locale dependencies.
# Include Q, W and X for abbreviations and foreign names.
_ALPHABET = "aąbcčdeęėfghiįyjklmnopqrsštuųūvwxzž"
_RANK = {letter: i for i, letter in enumerate(_ALPHABET)}


def _lt_key(value):
    return tuple(_RANK.get(char, len(_RANK) + ord(char)) for char in str(value).casefold())


def sorted_agencies(values, *, total=None, label=str):
    """Sort institutions by their visible names; keep the aggregate first, if present."""
    options = list(dict.fromkeys(values))
    return sorted(options, key=lambda value: (value != total, _lt_key(label(value))))


def month_label(month):
    return MONTHS[month]


def quarter_end_month_label(quarter):
    """Map quarter keys 1–4 to their ending month, for display only."""
    return month_label(quarter * 3)
