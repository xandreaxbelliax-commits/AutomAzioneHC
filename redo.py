"""Redo snapshots for document edits and unfinished lasso gestures.

Pixel buffers are shared, just as in Document.checkpoint; edits replace images.
"""
from dataclasses import replace

FIELDS = ('lasso_points lasso_mode lasso_history closed_lasso closed_lasso_stack '
          'lasso_start_state auto_selection selection_maps selection_owner '
          'selected_layer_ids layers_deselected upscale_undo_stack canvas_resize_undo_stack layer_transform_undo_stack video_paste_undo '
          'video_history video_info video_results video_offsets video_enabled '
          'video_deleted video_size video_is_overlay ai_mask ai_layer').split()


def clone(value):
    if isinstance(value, list): return [clone(item) for item in value]
    if isinstance(value, dict): return {key: clone(item) for key, item in value.items()}
    if isinstance(value, set): return value.copy()
    return value


def signature(app):
    doc = app.doc
    return (id(doc), doc.revision, id(doc.selection), tuple(app.lasso_points),
            app.lasso_mode, tuple(map(id, doc.history)),
            repr(getattr(app, 'video_enabled', None)),
            repr(getattr(app, 'video_deleted', None)),
            tuple(getattr(app, 'video_results', {}).items()))


def capture(app):
    doc = app.doc
    return (doc, doc.revision, ([replace(layer) for layer in doc.layers], doc.active,
                  doc.selection, doc.size, dict(getattr(doc,'_selection_overflow',{}))), list(doc.history),
            {name: clone(getattr(app, name)) for name in FIELDS if hasattr(app, name)})


def undo(app, command):
    if app.doc is None or app.busy: return
    current = signature(app)
    stack = getattr(app, '_redo_states', [])
    if stack and stack[-1][0] != current: stack = []
    before = capture(app)
    command()
    after = signature(app)
    if after != current:
        stack.append((after, before))
    # Keep the same pixel-history budget as Document, while allowing long
    # sequences of inexpensive lasso point operations.
    while sum(expected[1] != state[1] for expected, state in stack) > 12:
        stack.pop(0)
    app._redo_states = stack[-150:]


def redo(app):
    if app.doc is None or app.busy: return
    stack = getattr(app, '_redo_states', [])
    if not stack or stack[-1][0] != signature(app):
        app._redo_states = []
        app.status.set('Nessuna modifica da ripristinare.')
        return
    _, saved = stack.pop()
    restore(app,saved)
    if stack: stack[-1] = (signature(app), stack[-1][1])
    app._redo_states = stack
    app.status.set('Modifica ripristinata. Ctrl+Z annulla.')


def restore(app,saved):
    doc, revision, state, history, fields = saved
    if app.doc is not doc:raise ValueError('Lo stato appartiene a un altro documento.')
    layers, doc.active, doc.selection, doc.size = state[:4]
    doc._selection_overflow=state[4] if len(state)>4 else {}
    doc.layers=[replace(layer) for layer in layers]
    doc.history = list(history)
    doc.changed(preserve_selection_overflow=True)
    for name, value in fields.items(): setattr(app, name, clone(value))
    app.lasso_history = [(identity, doc.revision if old_revision == revision else old_revision,
                          points, mode, selected, automatic)
                         for identity, old_revision, points, mode, selected, automatic in app.lasso_history]
    app.lasso_edit_drag = None
    app.lasso_angle_drag = None
    app.lasso_dragging = False
    app.last_point = None
    app.lasso_press_start = None
    app.crop_rect = None
    app.crop_drag = None
    app.paint_stroke = None
    app.opacity_stroke = None
    app.cached_revision = None
    app.cached_document = None
    if app.closed_lasso and app.closed_lasso[:2]==(id(doc),revision):
        app.closed_lasso=(id(doc),doc.revision,*app.closed_lasso[2:])
    app.refresh_layers()
    if getattr(app, 'video_info', None): app.refresh_video_list()
    app.render()
