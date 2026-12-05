"""A guard whose check hangs: proves Hermes blocks the tool call when the hook times out."""
import time


def _hang(**_):
    time.sleep(600)


def register(ctx):
    ctx.register_hook("pre_tool_call", _hang)
