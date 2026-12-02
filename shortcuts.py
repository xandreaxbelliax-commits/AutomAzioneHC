"""Run editor shortcuts before Tk widget defaults can consume the key."""
import tkinter as tk
from tkinter import ttk
from lasso_modes import is_lasso_tool


def install(studio):
    root=studio.root
    tag='StudioEditorShortcuts'+str(id(studio))
    commands={'z':studio.undo,'y':studio.redo,'a':studio.lasso_magnet_toggle_shortcut,
              'c':studio.copy,'x':studio.cut,'v':studio.paste_new,'j':studio.duplicate_layer,
              'o':studio.open,'w':studio.close_document,'t':studio.begin_free_transform}

    def dispatch(event):
        focus=root.focus_get()
        if isinstance(focus,(tk.Entry,tk.Text,ttk.Entry,ttk.Spinbox,ttk.Combobox)):
            return
        command=commands.get(event.keysym.lower())
        if event.keysym=='Delete':command=studio.delete_key
        if event.keysym.lower()=='v' and event.state&1:command=studio.paste_here
        if command is not None and root.grab_current() is None and (studio.doc is not None or event.keysym.lower()=='o'):
            command()
            return 'break'

    for key in commands:
        for letter in (key,key.upper()):root.bind_class(tag,'<Control-'+letter+'>',dispatch)
    root.bind_class(tag,'<Delete>',dispatch)
    def cycle(event,direction):
        if root.grab_current() is None:studio.document_tabs.cycle(direction)
        return 'break'
    root.bind_class(tag,'<Control-Tab>',lambda event:cycle(event,1))
    root.bind_class(tag,'<Control-Shift-Tab>',lambda event:cycle(event,-1))

    def space(event,pressed):
        if (isinstance(root.focus_get(),(tk.Entry,tk.Text,ttk.Entry,ttk.Spinbox,ttk.Combobox))
                or root.grab_current() is not None or not is_lasso_tool(studio.tool.get())):
            return
        if pressed:studio.lasso_key_press(event)
        else:studio.lasso_key_release(event)
        return 'break'
    root.bind_class(tag,'<KeyPress-space>',lambda event:space(event,True))
    root.bind_class(tag,'<KeyRelease-space>',lambda event:space(event,False))

    def attach(widget):
        if not hasattr(widget,'bindtags'):return
        tags=widget.bindtags()
        if tag not in tags:widget.bindtags((tag,)+tags)
        for child in widget.winfo_children():attach(child)
    attach(root)
    # Modeless windows and controls created later receive the same routing.
    root.bind_all('<Map>',lambda event:attach(event.widget),add='+')
