"""Persistable ordering for the editor toolbox."""


def normalize_tool_order(saved, available):
    available=list(available)
    allowed=set(available)
    result=[]
    if isinstance(saved,(list,tuple)):
        for name in saved:
            if isinstance(name,str) and name in allowed and name not in result:
                result.append(name)
    result.extend(name for name in available if name not in result)
    return result


def reorder_tool(order,source,target):
    """Move one toolbox item to the target item's slot without mutating input."""
    result=list(order)
    if source not in result or target not in result or source==target:return result
    target_index=result.index(target)
    result.remove(source)
    result.insert(min(target_index,len(result)),source)
    return result


def drag_threshold_reached(start,end,threshold=5):
    """Treat a distant release as a drag even if motion events were skipped."""
    return max(abs(end[0]-start[0]),abs(end[1]-start[1]))>=threshold
