"""Names and mapping for the two supported lasso selection scopes."""

LEGACY_LASSO_TOOL = 'Laccio poligonale'
LASSO_SHARED_TOOL = 'Laccio 1'
LASSO_INDEPENDENT_TOOL = 'Laccio ∞'
LASSO_TOOLS = (LEGACY_LASSO_TOOL, LASSO_SHARED_TOOL, LASSO_INDEPENDENT_TOOL)


def is_lasso_tool(tool):
    return tool in LASSO_TOOLS


def lasso_tool_for_scope(independent):
    return LASSO_INDEPENDENT_TOOL if independent else LASSO_SHARED_TOOL
