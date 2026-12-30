"""Shared classification of systemd unit-file states."""

ENABLED_UNIT_STATES = ("enabled", "enabled-runtime", "linked", "linked-runtime", "alias")
RUNTIME_ENABLED_STATES = ("enabled-runtime", "linked-runtime")
MASKED_UNIT_STATES = ("masked", "masked-runtime")
IMMUTABLE_UNIT_STATES = ("static", "indirect", "generated", "transient", "bad")


def is_enabled(state):
    return state in ENABLED_UNIT_STATES


def is_masked(state):
    return state in MASKED_UNIT_STATES


def is_immutable(state):
    return state in IMMUTABLE_UNIT_STATES


def is_enableable(state):
    return not (is_enabled(state) or is_masked(state) or is_immutable(state))


def is_disableable(state):
    return is_enabled(state)


def enable_args(state):
    if state in RUNTIME_ENABLED_STATES:
        return ["enable", "--runtime"]
    return ["enable"]


def mask_args(state):
    if state == "masked-runtime":
        return ["mask", "--runtime"]
    return ["mask"]
