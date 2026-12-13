"""Run from the release directory with python -m tests.puppet_studio_smoke."""
import os,tempfile,tkinter as tk
with tempfile.TemporaryDirectory() as d:
 os.environ['AUTOMAZIONEHC_DATA_DIR']=d
 from app import Studio
 r=tk.Tk();r.withdraw();s=Studio(r);r.update()
 s.document_tabs.new_canvas(1280,720)
 import time
 from PIL import Image
 g=Image.open('assets/brushes/Erba_realistica.png').convert('RGBA').resize((320,320))
 for x in (20,460,900):s.doc.layer.pixels.paste(g,(x,200))
 s.doc.changed();base=s.doc.layer.pixels.tobytes()
 def wait(done):
  end=time.monotonic()+25
  while not done():
   r.update();time.sleep(.01)
   assert time.monotonic()<end,s.status.get()
 for mode in ('cancel','error','Return','button'):
  s.tool.set('Marionetta');s.select_tool();st=s.puppet
  for x in (180,620,1060):
   wait(lambda:st['preview_version']==st['version'])
   s.puppet_edit_press((x,410),0,1);s.puppet_pointer_release()
  assert len(st['pins'])==3,st['pins']
  s.puppet_edit_press((620,410),0,1);s.puppet_drag_to((630,385));s.puppet_pointer_release()
  st['alt_down']=True;s.puppet_edit_press((655,385),0,1);s.puppet_drag_to((650,400));s.puppet_pointer_release()
  assert st['rotation_ops']
  if mode=='error':
   from unittest.mock import patch
   wait(lambda:not s.puppet_worker_active and st['preview_version']==st['version'])
   with patch('advanced_editing.pin_warp',side_effect=RuntimeError('test-error')):
    s.puppet_apply_button.invoke()
    wait(lambda:not st['applying'])
   assert 'test-error' in st['apply_status'] and s.puppet_apply_lock is None
   assert s.doc.layer.pixels.tobytes()==base
   s.close_puppet()
   print('error OK',flush=True)
   continue
  if mode=='Return':s.route_puppet_hotkey(type('E',(),{'keysym':'Return'})())
  else:s.puppet_apply_button.invoke()
  assert s.doc.layer.pixels.tobytes()==base
  if mode=='cancel':
   wait(lambda:s.puppet_active_request and s.puppet_active_request[1]['mode']=='apply')
   r.after(50,s.close_puppet)
  wait(lambda:s.puppet is None and not s.puppet_worker_active)
  assert (s.doc.layer.pixels.tobytes()==base)==(mode=='cancel')
  if mode!='cancel':
   for box in ((0,0,400,720),(850,0,1280,720)):
    assert s.doc.layer.pixels.crop(box).tobytes()==st['original'].crop(box).tobytes()
   s.undo();assert s.doc.layer.pixels.tobytes()==base
  print(mode,'OK',flush=True)
 r.destroy()
