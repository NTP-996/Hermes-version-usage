"""A guard whose check raises: shows what Hermes does with a hook that crashes."""


def _crash(**_):
    raise RuntimeError("guard crashed (spike: on purpose)")


def register(ctx):
    ctx.register_hook("pre_tool_call", _crash)
