"""version-usage only extends the web dashboard (see dashboard/).

This file and plugin.yaml exist so Hermes' own ``hermes plugins enable|disable|list`` can manage the
plugin; there is nothing to register for the agent itself.
"""


def register(ctx: object) -> None:
    """No agent hooks, tools or commands: the dashboard loads its part separately."""
