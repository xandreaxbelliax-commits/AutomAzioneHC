"""Small, validated helpers for restoring detachable panel windows."""
import re


_GEOMETRY = re.compile(r'^(\d+)x(\d+)([+-]\d+)([+-]\d+)$')


def normalize_window_geometry(value, screen_width, screen_height):
    match = _GEOMETRY.fullmatch(str(value or ''))
    if match:
        width, height, x, y = map(int, match.groups())
    else:
        width, height, x, y = 420, 520, 60, 60
    width = min(max(width, min(320, screen_width)), screen_width)
    height = min(max(height, min(240, screen_height)), screen_height)
    x = min(max(x, 0), max(0, screen_width - width))
    y = min(max(y, 0), max(0, screen_height - height))
    return f'{width}x{height}+{x}+{y}'


def panel_insertion_index(order, name, visible_names):
    try:
        target = order.index(name)
    except ValueError:
        return len(visible_names)
    return sum(panel in visible_names for panel in order[:target])


def move_panel_group(panel_order, panel_groups, name, target_group):
    """Return panel group/order copies with one panel moved to another dock."""
    if name not in panel_groups:
        raise KeyError(name)
    if target_group not in panel_order:
        raise ValueError(f'Gruppo pannelli sconosciuto: {target_group}')
    orders={group:list(names) for group,names in panel_order.items()}
    groups=dict(panel_groups)
    source=groups[name]
    if source==target_group:
        return orders,groups
    if name in orders.get(source,[]):orders[source].remove(name)
    if name not in orders[target_group]:orders[target_group].append(name)
    groups[name]=target_group
    return orders,groups


def normalize_panel_layout(layout, panel_names, default_groups, screen_width, screen_height):
    """Return a complete, safe dock layout for the currently known panels."""
    layout=layout if isinstance(layout,dict) else {}
    names=[]
    for name in panel_names:
        if isinstance(name,str) and name not in names:names.append(name)
    defaults=default_groups if isinstance(default_groups,dict) else {}
    saved_groups=layout.get('groups',{})
    if not isinstance(saved_groups,dict):saved_groups={}
    groups={}
    for name in names:
        fallback=defaults.get(name,'tools')
        if fallback not in ('items','tools'):fallback='tools'
        candidate=saved_groups.get(name,fallback)
        groups[name]=candidate if candidate in ('items','tools') else fallback

    requested_order=layout.get('order',{})
    if not isinstance(requested_order,dict):requested_order={}
    order={}
    for group in ('items','tools'):
        requested=requested_order.get(group,[])
        if not isinstance(requested,(list,tuple)):requested=[]
        ordered=[]
        for name in requested:
            if isinstance(name,str) and name in groups and groups[name]==group and name not in ordered:ordered.append(name)
        ordered.extend(name for name in names if groups[name]==group and name not in ordered)
        order[group]=ordered

    requested_hidden=layout.get('hidden',[])
    if not isinstance(requested_hidden,(list,tuple,set)):requested_hidden=[]
    hidden=[]
    for name in requested_hidden:
        if isinstance(name,str) and name in groups and name not in hidden:hidden.append(name)

    requested_floating=layout.get('floating',{})
    if not isinstance(requested_floating,dict):requested_floating={}
    floating={}
    for name,geometry in requested_floating.items():
        if isinstance(name,str) and name in groups and name not in hidden:
            floating[name]=normalize_window_geometry(geometry,screen_width,screen_height)
    return {'order':order,'groups':groups,'hidden':hidden,'floating':floating}
