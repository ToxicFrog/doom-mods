from typing import NamedTuple, Optional, Set, List, FrozenSet, Collection

from rule_builder.rules import Or, False_, True_

from . import prereqs

class DoomReachable:
    """
    A class for things that we can reach in-game, with rules about when it is
    and is not reachable based on the game state.

    This is the superclass for both Locations (representing individual points in
    a map where items can be found) and Regions (representing map areas that may
    or may not contain locations within them). Ideally it would also be the
    superclass for Maps but Maps are complicated inside and were originally
    written without this commonality of functionality in mind.
    """
    # Or-of-ands of prerequisites needed to access this place, in the format
    # described in regions.md.
    prereqs: FrozenSet[FrozenSet[str]] | None = None
    # Unprocessed tuning data read from the tuning file and not yet turned into
    # prereqs.
    tuning: List[FrozenSet[str]]
    # Unreachability flag.
    unreachable: bool = False
    # For debugging
    debug_name: str = '<unknown reachable>'

    def __init__(self):
        self.tuning = []

    def name(self):
        return self.debug_name

    def has_flag(self, flag):
        """
        True if this reachable has this flag in *every* set of prereqs, e.g. a
        region is only considered "secret" in its entirety if all paths to it
        have flag/secret.
        """
        if not self.tuning:
            return False
        for tuning in self.tuning:
            if 'flag/'+flag not in tuning:
                return False
        return True

    def record_tuning(self, keys: List[str] | None, unreachable: bool = None):
        """
        Record a single tuning record for this location. This won't be turned into
        actual reachability logic until all logic and tuning has been loaded.

        The tuning data is stored as a list of sets of requirement strings.
        Once all tuning data is loaded, it gets minimized (redundant sets pruned)
        and turned into actual evaluatable requirements.
        """
        if unreachable is not None:
            self.unreachable = unreachable
        if keys is not None:
            assert type(keys) is list, "Malformed tuning record: keys field needs to be a list"
            self.tuning.append(frozenset(k if '/' in k else 'key/'+k for k in keys))

    def finalize_tuning(self, default):
        """
        Compute the minimal version of the tuning data and store it in self.prereqs.

        If there is no tuning data, use default.
        """
        keysets = set()
        for tuning in self.tuning or default:
            # Remove all keysets we've seen so far that the tuning is a proper
            # subset of
            keysets = set(ks for ks in keysets if not (tuning < ks))
            # Add the new keyset iff there is no existing keyset that it is a
            # proper superset of.
            if not frozenset(ks for ks in keysets if ks < tuning):
                keysets.add(frozenset(tuning))

        # print(f'Tuning {self}: optimizing {self.tuning} -> {keysets}')
        self.prereqs = frozenset(keysets)

    def add_universal_prereqs(self, prereqs):
        if not self.prereqs:
            self.prereqs = frozenset([frozenset(prereqs)])
        else:
            self.prereqs = frozenset(
                frozenset(keyset | frozenset(prereqs))
                for keyset in self.prereqs
            )

    def has_combat_logic_hints(self) -> bool:
        for prereq in self.prereqs:
            if any(prereqs.is_combat_logic_hint(term) for term in prereq):
                return True
        return False

    def requires_weapon(self, weapon, weapon_logic_mode) -> bool:
        terms = { f'weapon/{weapon}', f'weapon/{weapon}/need' }
        if weapon_logic_mode.is_enabled():
            terms |= { f'weapon/{weapon}/want' }
        if weapon_logic_mode.is_auto():
            terms |= { f'weapon/{weapon}/auto' }
        if weapon_logic_mode.allows_carryover():
            terms |= { f'weapon/{weapon}/auto_carryover' }

        for prereq in self.prereqs:
            if terms & prereq:
                return True
        return False

    def access_rule(self, world, wad, map):
        """
        Convert the string-based requirements in self.keys into a callable rule
        evaluator for use by the logic engine.
        """
        prereq_rules = [
            prereqs.strings_to_rule(world, wad, map, ps)
            for ps in self.prereqs
        ]

        if hasattr(world.multiworld, "generation_is_fake"):
            # If Universal Tracker is generating, pretend that locations
            # with the unreachable flag are unreachable always, so they
            # don't show up in the tracker.
            if self.unreachable:
                return False_()
            # Also consider everything unreachable in pretuning mode, because
            # in pretuning the idea of "logic" kind of goes out the window
            # entirely.
            if world.options.pretuning_mode:
                return False_()

        # Skip all checks in pretuning mode -- we know that the logic is
        # beatable because it's the vanilla game.
        if world.options.pretuning_mode:
            return True_()

        # If keys are forced to be in vanilla locations, assume that all
        # items are reachable since key-based progression will work as normal.
        # TODO: replace with a more sophisticated check that confirms that
        # *all* items we have as prereqs have vanilla location placement, and
        # that those locations are reachable.
        if world.options.included_item_categories.all_keys_are_vanilla:
            return True_()

        # Prereqs are or-of-ands, and strings_to_rule above handles the "and" part.
        if prereq_rules:
            return Or(*prereq_rules) if len(prereq_rules) > 1 else prereq_rules[0]
        else:
            return True_()
