"""Names for the shared and per-layer magic-wand tools."""

LEGACY_WAND_TOOL='Bacchetta magica'
WAND_SHARED_TOOL='Bacchetta 1'
WAND_INDEPENDENT_TOOL='Bacchetta ∞'
WAND_TOOLS=(WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL)


def is_wand_tool(tool):
    return tool in (*WAND_TOOLS,LEGACY_WAND_TOOL)


def wand_tool_for_scope(independent):
    return WAND_INDEPENDENT_TOOL if independent else WAND_SHARED_TOOL


def independent_scope_for_wand(tool):
    if tool==WAND_INDEPENDENT_TOOL:return True
    if tool==WAND_SHARED_TOOL:return False
    return None
