"""Reasoning settings read from configuration strings on record.

Shared by build_story (the lab-vs-Epoch table) and backfill (choosing
which Epoch run to record)."""
import re

# The reasoning setting each side ran at, read from the configuration strings
# on record. Epoch's run ids end in the effort level ("_low", "_max"); the
# lab's configuration is prose, so only an explicit effort or thinking level
# is read from it. Anything else is shown as not stated, never guessed.
# site/js/app.js applies the same two rules in the browser.
_LVL = r"(xhigh|x-high|high|medium|low|max)"


def lab_setting(cfg):
    c = (cfg or "").lower()
    m = (re.search(r"think " + _LVL, c) or re.search(_LVL + r" thinking", c)
         or re.search(r"effort (?:set to |of )?" + _LVL, c))
    if not m:
        return None, "not stated"
    lvl = m.group(1).replace("-", "")
    return lvl, f"{lvl} {'thinking' if 'think' in m.group(0) else 'effort'}"


def ind_setting(cfg):
    m = re.search(r"_" + _LVL + r"$", (cfg or "").lower())
    if not m:
        return None, "not stated"
    lvl = m.group(1).replace("-", "")
    return lvl, f"{lvl} effort"

