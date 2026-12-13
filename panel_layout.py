"""Small, validated helpers for restoring detachable panel windows."""
import re


_GEOMETRY = re.compile(r'^(\d+)x(\d+)([+-]\d+)([+-]\d+)$')
PANEL_LAYOUT_VERSION = 5
STARTUP_ICON_PANELS = ('Strumento', 'Storia')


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
        if fallback not in ('items','tools','context'):fallback='tools'
        candidate=saved_groups.get(name,fallback)
        groups[name]=candidate if candidate in ('items','tools','context') else fallback

    # Migrate legacy tool options and History to their icon palettes once;
    # later layouts preserve any position the user chooses.
    try:layout_version=int(layout.get('version',0))
    except (TypeError,ValueError):layout_version=0
    if layout_version < 3:
        if 'Strumento' in groups:groups['Strumento']='context'
        if 'Selezione' in groups:groups['Selezione']='tools'
    legacy_history_group=(saved_groups.get('Storia') if isinstance(saved_groups,dict) else None)
    if layout_version < 4 and 'Storia' in groups:
        groups['Storia']='context'

    requested_order=layout.get('order',{})
    if not isinstance(requested_order,dict):requested_order={}
    order={}
    group_names=('items','tools','context') if (
        'context' in groups.values() or 'context' in requested_order) else ('items','tools')
    for group in group_names:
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

    requested_context_visible=layout.get('context_visible_panels',[])
    if not isinstance(requested_context_visible,(list,tuple,set)):requested_context_visible=[]
    context_visible_panels=[name for name in requested_context_visible
                            if isinstance(name,str) and groups.get(name)=='context' and name not in hidden]
    history_was_visible=((layout_version < 4 and legacy_history_group in ('items','tools')) or
        (layout_version==4 and legacy_history_group=='context' and 'context_visible_panels' not in layout))
    if ('Storia' in groups and history_was_visible
            and 'Storia' not in hidden):
        context_visible_panels.append('Storia')
    if bool(layout.get('context_visible',False)) and groups.get('Strumento')=='context' and 'Strumento' not in hidden:
        context_visible_panels.append('Strumento')
    context_visible_panels=list(dict.fromkeys(context_visible_panels))

    requested_floating=layout.get('floating',{})
    if not isinstance(requested_floating,dict):requested_floating={}
    floating={}
    for name,geometry in requested_floating.items():
        if isinstance(name,str) and name in groups:
            floating[name]=normalize_window_geometry(geometry,screen_width,screen_height)
    requested_geometry=layout.get('geometry',{})
    if not isinstance(requested_geometry,dict):requested_geometry={}
    geometries={}
    for name,geometry in requested_geometry.items():
        if isinstance(name,str) and name in groups:
            geometries[name]=normalize_window_geometry(geometry,screen_width,screen_height)
    if layout_version < 3:
        floating.pop('Strumento',None)
        geometries.pop('Strumento',None)
    geometries.update(floating)
    return {'order':order,'groups':groups,'hidden':hidden,'floating':floating,
            'geometry':geometries,'context_visible':bool(layout.get('context_visible',False)),
            'context_visible_panels':context_visible_panels}


def prepare_startup_panel_layout(layout, panel_names, default_groups, screen_width, screen_height,
                                icon_panels=STARTUP_ICON_PANELS):
    """Restore context palettes as their small launcher icons, never open panels."""
    normalized=normalize_panel_layout(layout,panel_names,default_groups,screen_width,screen_height)
    # "collapsed" creates detached windows and removes the rail buttons.
    # Closed context panels instead keep their launchers on the rail.
    groups=normalized['groups']
    order=normalized['order']
    for name in icon_panels:
        if name not in groups:continue
        if groups[name]!='context':
            order[groups[name]].remove(name)
            groups[name]='context'
            order.setdefault('context',[]).append(name)
        normalized['floating'].pop(name,None)
    normalized.update(version=PANEL_LAYOUT_VERSION,
                      hidden=[name for name in normalized['hidden'] if name not in icon_panels],
                      context_visible_panels=[],collapsed=[],
                      context_visible=False)
    return normalized
