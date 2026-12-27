"""The work behind the routes of the version-usage dashboard plugin.

``summary_service`` and ``lab_service`` answer the routes. ``hermes_state`` reads Hermes,
``gitinfo`` asks git, and ``store`` keeps the plugin's own files. ``timeline``, ``aggregate``,
``lab`` and ``run_env`` only compute. Hermes is imported in ``hermes_state`` alone, inside its
functions, so every module can be tested without it.

``plugin_api.py`` loads these modules by file path because Hermes imports the plugin's API file
standalone, without a package context.
"""
