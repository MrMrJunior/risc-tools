try:
    from pipeline_tools.nuke_menu import register_menu

    register_menu()
except Exception as exc:
    import nuke

    nuke.tprint("[pipeline_tools] Failed to build menu: {0}".format(exc))