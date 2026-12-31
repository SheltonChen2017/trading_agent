"""Fixed native observer for the valuation-only carry research variant."""

from . import comparison_20261107_sid_cash_single_base_native_results as native

MODULE = native.CARRY_MODULE
SOURCE_EPOCH = native.CARRY_SOURCE_EPOCH
ActionRefusal = native.ActionRefusal


def required_sources():
    return native._source_scope(True)[0]


def build_native_candidate(**kwargs):
    return native._build_native_candidate(carry=True, **kwargs)


def _prepare(phase, kwargs):
    try:
        return native._prepare(phase, carry=True, **kwargs)
    except ActionRefusal:
        raise
    except Exception:
        native._fail()


def prepare_upload(**kwargs):
    return _prepare('upload', kwargs)


def prepare_compile(**kwargs):
    return _prepare('compile', kwargs)


def prepare_build(**kwargs):
    return _prepare('build', kwargs)


def prepare_launch(**kwargs):
    return _prepare('launch', kwargs)


def prepare_observe(**kwargs):
    return _prepare('observe', kwargs)


def execute_action(action):
    return native._execute_action(action, carry=True)
