"""Shared club names, read from config/club_aliases.json. Standard library only."""
import json, re
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"
SUFFIX = re.compile(r"\s+(AFC|FC)$")


class ConfigError(Exception):
    pass


class UnknownClub(Exception):
    pass


def read_json(path):
    """json.load that refuses duplicate keys (plain json keeps only the last one, silently)."""
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ConfigError(f"{path.name}: the key \"{k}\" appears twice in the same block. Merge the two into one.")
            out[k] = v
        return out
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path.name}: not valid JSON at line {e.lineno}, column {e.colno} ({e.msg}). Check for a missing or extra comma or quote.")
    except FileNotFoundError:
        raise ConfigError(f"{path.name}: file not found in {path.parent}")


def loose(s):
    """Form used to spot near-identical spellings: no case, spaces, apostrophes or FC/AFC ending."""
    return re.sub(r"[\s'\u2018\u2019`\u00b4]", "", SUFFIX.sub("", s.strip())).casefold()


def club_problems(data):
    clubs = data.get("clubs") if isinstance(data, dict) else None
    if not isinstance(clubs, dict) or not clubs:
        return ['club_aliases.json: needs a "clubs" block with one entry per club.']
    problems, exact, near = [], {}, {}
    names = {loose(c): c for c in clubs}
    for club, others in clubs.items():
        if not isinstance(others, list) or not all(isinstance(x, str) for x in others):
            problems.append(f'{club}: the value must be a list of spellings, such as ["A", "B"] or [].')
            continue
        for s in [club] + others:
            if not s.strip() or s != s.strip():
                problems.append(f'{club}: "{s}" is empty or has a space at the start or end. Remove it.')
            elif SUFFIX.search(s):
                problems.append(f'{club}: "{s}" ends in FC or AFC, which is dropped before matching. Write it without.')
            elif s != club and names.get(loose(s), club) != club:
                problems.append(f'{club}: the alias "{s}" is the name of another club, {names[loose(s)]}. Remove it.')
            elif s in exact:
                problems.append(f'"{s}" is listed twice ({exact[s]} and {club}). Keep one.')
            elif near.get(loose(s), club) != club:
                problems.append(f'"{s}" ({club}) differs only by case, spaces or apostrophes from a spelling of {near[loose(s)]}. Change one.')
            exact.setdefault(s, club)
            near.setdefault(loose(s), club)
    return problems


class Clubs:
    def __init__(self, data):
        self.lookup = {s: club for club, others in data["clubs"].items() for s in [club] + others}

    def name(self, raw, source):
        """Display name for a spelling from a source file or URL."""
        s = SUFFIX.sub("", raw.strip())
        if s not in self.lookup:
            raise UnknownClub(f'unknown club name "{s}" in {source}. Add it to that club in config/club_aliases.json '
                              "(or add a new club), then run analysis/validate_config.py.")
        return self.lookup[s]


def load_clubs(path=CONFIG / "club_aliases.json"):
    data = read_json(path)
    problems = club_problems(data)
    if problems:
        raise ConfigError("fix config/club_aliases.json:\n  " + "\n  ".join(problems))
    return Clubs(data)
