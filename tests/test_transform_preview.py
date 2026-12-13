import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from app import Studio
from editor import Document, Layer
from free_transform import (_resize_preview_rgba, _rotated_size,
                            distorted_layer, prepare_transform, transformed_layer)


class Value:
    def __init__(self, value):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value


class TransformPreviewTests(unittest.TestCase):
    def _document(self):
        document=Document(Image.new('RGBA',(24,18)))
        lower=Layer('Lower',Image.new('RGBA',(14,12),(220,20,10,180)),x=1,y=2,identity='lower')
        active=Layer('Active',Image.new('RGBA',(10,10),(20,210,20,180)),x=5,y=3,identity='active')
        upper=Layer('Upper',Image.new('RGBA',(12,12),(10,20,220,180)),x=9,y=5,identity='upper')
        document.layers=[lower,active,upper];document.active=1
        return document,lower,active,upper

    def test_preview_matches_layer_order_and_caches_unchanged_composites(self):
        document,lower,active,upper=self._document()
        candidate=Layer('Active',Image.new('RGBA',(8,8),(240,220,20,160)),x=7,y=4,identity='active')
        expected=Image.new('RGBA',document.size)
        for layer in (lower,candidate,upper):
            expected.alpha_composite(document.display_pixels(layer),(layer.x,layer.y))

        studio=Studio.__new__(Studio)
        studio.doc=document;studio.only_selected=Value(False);studio.selected_layer_ids=set()
        studio.selected_layer_revision=0
        studio.free_transform_state={'identity':'active'}
        studio.free_transform_result=lambda:(candidate,None,(7,4,15,12))

        first,first_origin=Studio.free_transform_preview(studio)
        underlay=studio.free_transform_state['preview_underlay']
        overlay=studio.free_transform_state['preview_overlay']
        second,second_origin=Studio.free_transform_preview(studio)

        self.assertEqual(first.tobytes(),expected.tobytes())
        self.assertEqual(second.tobytes(),expected.tobytes())
        self.assertEqual(first_origin,(0,0))
        self.assertEqual(second_origin,(0,0))
        self.assertIs(studio.free_transform_state['preview_underlay'],underlay)
        self.assertIs(studio.free_transform_state['preview_overlay'],overlay)

    def test_preview_composites_only_the_requested_viewport(self):
        document,lower,active,upper=self._document()
        candidate=Layer('Active',Image.new('RGBA',(8,8),(240,220,20,160)),x=7,y=4,identity='active')
        box=(8,5,20,16)
        expected=Image.new('RGBA',document.size)
        for layer in (lower,candidate,upper):expected.alpha_composite(document.display_pixels(layer),(layer.x,layer.y))
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.free_transform_state={'identity':'active'}
        studio.free_transform_result=lambda:(candidate,None,(7,4,15,12))

        preview,origin=Studio.free_transform_preview(studio,box)

        self.assertEqual(origin,box[:2])
        self.assertEqual(preview.size,(box[2]-box[0],box[3]-box[1]))
        self.assertEqual(preview.tobytes(),expected.crop(box).tobytes())

    def test_preview_uses_the_same_advanced_blending_as_the_document(self):
        document=Document(Image.new('RGBA',(2,1),(100,100,100,255)))
        active=Layer('Active',Image.new('RGBA',(2,1),(128,128,128,255)),identity='active',
                     blend_mode='multiply')
        document.layers.append(active);document.active=1
        candidate=Layer('Active',Image.new('RGBA',(2,1),(200,180,160,255)),identity='active',
                        blend_mode='multiply')
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.free_transform_state={'identity':'active'}
        studio.free_transform_result=lambda:(candidate,None,(0,0,2,1))

        preview,_=Studio.free_transform_preview(studio)

        expected_document=document.snapshot_for_composition()
        expected_document.layers[1]=candidate
        self.assertEqual(preview.tobytes(),expected_document.composite().tobytes())

    def test_drag_preview_composes_at_screen_resolution_and_clips_to_viewport(self):
        document=Document(Image.new('RGBA',(24,18)))
        lower=Layer('Lower',Image.new('RGBA',(14,12)),x=1,y=2,identity='lower')
        active=Layer('Active',Image.new('RGBA',(10,10)),x=5,y=3,identity='active')
        upper=Layer('Upper',Image.new('RGBA',(12,12)),x=9,y=5,identity='upper')
        document.layers=[lower,active,upper];document.active=1
        candidate=Layer('Active',Image.new('RGBA',(4,4),(240,220,20,255)),x=7,y=4,identity='active')
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.preview_selection=Value(False)
        studio.free_transform_state={'identity':'active','drag':object(),
            'vars':[Value(8),Value(8),Value(100),Value(100),Value(0)],
            'source':{'patch':active.pixels,'base':None,'layer':active}}
        scales=[]
        studio.free_transform_result=lambda preview_scale=None:(
            scales.append(preview_scale) or (candidate,None,(7,4,15,12)))

        preview,origin,pre_scaled=Studio.free_transform_preview(studio,(4,3,20,15),(64,48))

        self.assertEqual(origin,(4,3))
        self.assertTrue(pre_scaled)
        self.assertEqual(preview.size,(64,48))
        self.assertIsNotNone(scales[0])
        self.assertEqual(preview.getpixel((18,14)),(240,220,20,255))

    def test_drag_preview_matches_layer_order_at_document_scale(self):
        document,lower,active,upper=self._document()
        candidate=Layer('Active',Image.new('RGBA',(8,8),(240,220,20,160)),x=7,y=4,identity='active')
        expected=Image.new('RGBA',document.size)
        for layer in (lower,candidate,upper):
            expected.alpha_composite(document.display_pixels(layer),(layer.x,layer.y))
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.preview_selection=Value(False)
        studio.free_transform_state={'identity':'active','drag':object(),
            'vars':[Value(12),Value(8),Value(100),Value(100),Value(0)],
            'source':{'patch':active.pixels,'base':None,'layer':active}}
        studio.free_transform_result=lambda preview_scale=None:(candidate,None,(7,4,15,12))

        preview,_,pre_scaled=Studio.free_transform_preview(studio,(0,0,*document.size),document.size)

        self.assertTrue(pre_scaled)
        self.assertEqual(preview.tobytes(),expected.tobytes())

    def test_drag_selection_transform_keeps_the_residual_layer_visible(self):
        document=Document(Image.new('RGBA',(24,18)))
        lower=Layer('Lower',Image.new('RGBA',(24,18)),identity='lower')
        active=Layer('Active',Image.new('RGBA',(10,10),(20,210,20,255)),x=5,y=3,identity='active')
        upper=Layer('Upper',Image.new('RGBA',(24,18)),identity='upper')
        document.layers=[lower,active,upper];document.active=1
        base=Image.new('RGBA',(10,10),(20,210,20,255))
        base.putalpha(Image.new('L',(10,10),255))
        for y in range(2,6):
            for x in range(3,7):base.putpixel((x,y),(20,210,20,0))
        candidate=Layer('Active',Image.new('RGBA',(2,2),(30,80,240,255)),x=8,y=5,identity='active')
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.preview_selection=Value(False)
        studio.free_transform_state={'identity':'active','drag':object(),
            'vars':[Value(10),Value(8),Value(100),Value(100),Value(0)],
            'source':{'patch':Image.new('RGBA',(4,4)),'base':base,'layer':active}}
        studio.free_transform_result=lambda preview_scale=None:(candidate,None,(8,5,12,9))

        preview,_,pre_scaled=Studio.free_transform_preview(studio,(0,0,24,18),(48,36))
        active_base=studio.free_transform_state['preview_active_base']
        second_preview,_,_=Studio.free_transform_preview(studio,(0,0,24,18),(48,36))

        self.assertTrue(pre_scaled)
        self.assertEqual(preview.getpixel((12,8)),(20,210,20,255))
        self.assertEqual(preview.getpixel((20,12)),(30,80,240,255))
        self.assertIs(studio.free_transform_state['preview_active_base'],active_base)
        self.assertEqual(second_preview.tobytes(),preview.tobytes())

    def test_large_preview_falls_back_without_retaining_extra_canvases(self):
        document,lower,active,upper=self._document()
        candidate=Layer('Active',Image.new('RGBA',(8,8),(240,220,20,160)),x=7,y=4,identity='active')
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.free_transform_state={'identity':'active'}
        studio.free_transform_result=lambda:(candidate,None,(7,4,15,12))
        expected=Image.new('RGBA',document.size)
        for layer in (lower,candidate,upper):expected.alpha_composite(document.display_pixels(layer),(layer.x,layer.y))

        with patch('selection_transform_ui.FREE_TRANSFORM_PREVIEW_CACHE_MAX_PIXELS',1):
            preview,origin=Studio.free_transform_preview(studio)

        self.assertEqual(origin,(0,0))
        self.assertEqual(preview.tobytes(),expected.tobytes())
        self.assertNotIn('preview_composite_key',studio.free_transform_state)

    def test_drag_preview_uses_fast_resampling_then_restores_final_quality(self):
        document=Document(Image.new('RGBA',(16,16)))
        studio=Studio.__new__(Studio);studio.doc=document
        state={'doc':document,'revision':document.revision,'identity':document.layer.identity,
               'vars':[Value(8),Value(8),Value(150),Value(150),Value(17)],
               'quad':None,'source':{'patch':Image.new('RGBA',(8,8))},
               'drag':object(),'key':None,'result':None}
        studio.free_transform_state=state
        calls=[]
        with patch('selection_transform_ui.transformed_layer',
                   side_effect=lambda *args,**kwargs:(calls.append((kwargs['resample'],kwargs['preview_max_side'])) or
                       (document.layer,None,(0,0,1,1)))):
            Studio.free_transform_result(studio)
            Studio.free_transform_result(studio)
            state['drag']=None
            Studio.free_transform_result(studio)

        self.assertEqual(calls,[(Image.Resampling.BILINEAR,256),(Image.Resampling.BICUBIC,None)])

    def test_drag_preview_uses_proxy_resolution_with_exact_final_bounds(self):
        layer=Layer('Active',Image.new('RGBA',(220,150),(45,130,210,255)),x=20,y=30)
        source=prepare_transform(layer)
        full,_,full_bounds=transformed_layer(source,(130,110),(1.12,0.93),17,(300,260))
        seen=[]
        original_rotate=Image.Image.rotate
        def record_rotate(image,*args,**kwargs):
            seen.append(image.size)
            return original_rotate(image,*args,**kwargs)

        with patch.object(Image.Image,'rotate',record_rotate):
            draft,draft_selection,draft_bounds=transformed_layer(
                source,(130,110),(1.12,0.93),17,(300,260),
                resample=Image.Resampling.BILINEAR,preview_max_side=48)

        self.assertEqual(draft_bounds,full_bounds)
        self.assertEqual((draft.x,draft.y,draft.pixels.size),(full.x,full.y,full.pixels.size))
        self.assertIsNone(draft_selection)
        self.assertTrue(seen)
        self.assertLessEqual(max(seen[0]),48)

    def test_drag_preview_can_be_rendered_at_viewport_scale(self):
        layer=Layer('Active',Image.new('RGBA',(2200,1500),(45,130,210,255)),x=20,y=30)
        source=prepare_transform(layer)
        full,_,full_bounds=transformed_layer(source,(1120,780),(1.12,0.93),17,(3000,2400))

        draft,selection,bounds=transformed_layer(source,(1120,780),(1.12,0.93),17,(3000,2400),
            resample=Image.Resampling.BILINEAR,preview_max_side=384,preview_scale=(.16,.16))

        self.assertEqual(bounds,full_bounds)
        self.assertIsNone(selection)
        self.assertLess(draft.pixels.width,full.pixels.width//3)
        self.assertLess(draft.pixels.height,full.pixels.height//3)

    def test_proxy_upscale_uses_opencv_while_final_transform_keeps_pillow(self):
        import cv2
        layer=Layer('Active',Image.new('RGBA',(220,150),(45,130,210,255)),x=20,y=30)
        source=prepare_transform(layer)
        expected_size=transformed_layer(source,(130,110),(1.12,0.93),17,(300,260))[0].pixels.size

        with patch('cv2.resize',wraps=cv2.resize) as resize:
            draft,_,_=transformed_layer(source,(130,110),(1.12,0.93),17,(300,260),
                resample=Image.Resampling.BILINEAR,preview_max_side=48)

        self.assertEqual(draft.pixels.size,expected_size)
        self.assertEqual(resize.call_count,1)
        self.assertEqual(resize.call_args.kwargs['interpolation'],cv2.INTER_LINEAR)
        with patch('cv2.resize',side_effect=AssertionError('Il risultato finale deve usare Pillow')):
            final,_,_=transformed_layer(source,(130,110),(1.12,0.93),17,(300,260))
        self.assertEqual(final.pixels.size,expected_size)

    def test_fast_proxy_resize_keeps_transparent_edge_colors_clean(self):
        source=Image.new('RGBA',(3,1))
        source.putpixel((0,0),(255,0,0,255))
        source.putpixel((1,0),(255,255,255,0))
        source.putpixel((2,0),(255,0,0,255))

        resized=_resize_preview_rgba(source,(90,1))

        visible=[resized.getpixel((x,0))[:3] for x in range(resized.width)
                 if resized.getpixel((x,0))[3]>0]
        self.assertTrue(visible)
        self.assertTrue(all(color==(255,0,0) for color in visible))

    def test_proxy_resize_uses_pillow_for_widespread_partial_alpha(self):
        source=Image.new('RGBA',(16,8),(80,140,220,128))

        with patch('cv2.resize',side_effect=AssertionError('Alfa diffusa: usare il percorso Pillow')):
            resized=_resize_preview_rgba(source,(80,40))

        self.assertEqual(resized.tobytes(),source.resize((80,40),Image.Resampling.BILINEAR).tobytes())

    def test_exact_transform_keeps_full_resolution_selection_mask(self):
        layer=Layer('Active',Image.new('RGBA',(32,24),(10,200,30,255)))
        selection=Image.new('L',(64,48))
        from PIL import ImageDraw
        ImageDraw.Draw(selection).rectangle((5,6,25,20),fill=255)
        source=prepare_transform(layer,selection)

        _,selected,_=transformed_layer(source,(16,12),(1.1,1.1),0,(64,48))

        self.assertIsNotNone(selected)
        self.assertEqual(selected.size,(64,48))

    def test_idle_transform_preview_uses_view_scale_instead_of_full_raster(self):
        document=Document(Image.new('RGBA',(300,260)))
        layer=Layer('Active',Image.new('RGBA',(220,150),(45,130,210,255)),x=20,y=30,identity='active')
        document.layers=[layer];document.active=0
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.preview_selection=Value(False)
        studio.free_transform_state={
            'doc':document,'revision':document.revision,'identity':'active',
            'source':prepare_transform(layer),
            'vars':[Value(130),Value(105),Value(112),Value(93),Value(17)],
            'drag':None,'quad':None,'key':None,'result':None,
        }

        with patch('selection_transform_ui.transformed_layer',
                   wraps=transformed_layer) as transform:
            preview,origin,pre_scaled=Studio.free_transform_preview(
                studio,(0,0,*document.size),(60,52))

        self.assertEqual(origin,(0,0))
        self.assertTrue(pre_scaled)
        self.assertEqual(preview.size,(60,52))
        self.assertIsNotNone(transform.call_args.kwargs['preview_scale'])

    def test_drag_transform_preview_uses_smaller_proxy_than_idle_view(self):
        document=Document(Image.new('RGBA',(2400,1800)))
        layer=Layer('Active',Image.new('RGBA',(2200,1500),(45,130,210,255)),
                    x=100,y=130,identity='active')
        document.layers=[layer];document.active=0
        source=prepare_transform(layer);scales=[]
        def render(drag):
            studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
            studio.selected_layer_ids=set();studio.selected_layer_revision=0
            studio.preview_selection=Value(False)
            studio.free_transform_state={
                'doc':document,'revision':document.revision,'identity':'active','source':source,
                'vars':[Value(1200),Value(900),Value(107),Value(94),Value(17)],
                'drag':object() if drag else None,'quad':None,'key':None,'result':None,
            }
            return Studio.free_transform_preview(studio,(0,0,*document.size),(878,700))

        def capture(*args,**kwargs):
            scales.append(kwargs['preview_scale'])
            return transformed_layer(*args,**kwargs)
        with patch('selection_transform_ui.transformed_layer',side_effect=capture):
            dragging=render(True);idle=render(False)

        self.assertEqual(dragging[0].size,(878,700))
        self.assertEqual(idle[0].size,(878,700))
        self.assertLess(scales[0],scales[1])

    def test_distortion_proxy_keeps_exact_bounds_and_full_result_path(self):
        layer=Layer('Active',Image.new('RGBA',(220,150),(45,130,210,255)),x=20,y=30)
        source=prepare_transform(layer)
        quad=[(15,25),(250,35),(245,205),(25,190)]

        full,full_selection,full_bounds=distorted_layer(source,quad,(300,260))
        preview,preview_selection,preview_bounds=distorted_layer(
            source,quad,(300,260),preview_scale=.2)

        self.assertEqual(preview_bounds,full_bounds)
        self.assertEqual(preview_bounds,(15,25,250,205))
        self.assertIsNone(preview_selection)
        self.assertIsNone(full_selection)
        self.assertLess(preview.pixels.width,full.pixels.width)
        self.assertLess(preview.pixels.height,full.pixels.height)
        self.assertEqual(full.pixels.size,(235,180))

    def test_distortion_preview_does_not_resize_the_full_source_each_update(self):
        layer=Layer('Active',Image.new('RGBA',(2200,1500),(45,130,210,255)))
        source=prepare_transform(layer)
        quad=[(0,0),(2200,0),(2200,1500),(0,1500)]

        with patch('free_transform._resize_preview_rgba',side_effect=AssertionError('full-source resize')):
            preview,selection,_bounds=distorted_layer(source,quad,(2400,1800),preview_scale=.12)

        self.assertIsNone(selection)
        self.assertLess(preview.pixels.width,400)
        self.assertLess(preview.pixels.height,300)
        self.assertIn('_distortion_preview_cache',source)

    def test_distortion_preview_cache_reuses_premultiplied_source_and_avoids_halos(self):
        pixels=Image.new('RGBA',(32,32),(255,0,0,0))
        pixels.paste((0,40,255,255),(8,8,24,24))
        source=prepare_transform(Layer('Edge',pixels))
        first_quad=[(0,0),(64,0),(64,64),(0,64)]
        second_quad=[(1,0),(64,1),(63,64),(0,63)]

        preview,_,_=distorted_layer(source,first_quad,(80,80),preview_scale=.25)
        cached=source['_distortion_preview_cache']['rgba']
        distorted_layer(source,second_quad,(80,80),preview_scale=.25)

        self.assertIs(source['_distortion_preview_cache']['rgba'],cached)
        for red,green,blue,alpha in np.asarray(preview.pixels).reshape(-1,4):
            if alpha:
                self.assertLessEqual(red,1)
                self.assertGreater(blue,green)

    def test_distortion_preview_uses_screen_proxy_while_dragging(self):
        document=Document(Image.new('RGBA',(2400,1800)))
        layer=Layer('Active',Image.new('RGBA',(2200,1500),(45,130,210,255)),
                    x=100,y=130,identity='active')
        document.layers=[layer];document.active=0
        source=prepare_transform(layer);values=(1200,900,100,100,0)
        state={'doc':document,'revision':document.revision,'identity':'active','source':source,
               'vars':[Value(value) for value in values],
               'drag':object(),'quad':[(100,130),(2300,170),(2250,1600),(150,1570)],
               'quad_values':values,'key':None,'result':None}
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(False)
        studio.selected_layer_ids=set();studio.selected_layer_revision=0
        studio.preview_selection=Value(False);studio.free_transform_state=state

        with patch('selection_transform_ui.distorted_layer',wraps=distorted_layer) as distort:
            preview,origin,pre_scaled=Studio.free_transform_preview(
                studio,(0,0,*document.size),(878,700))

        self.assertEqual(origin,(0,0))
        self.assertTrue(pre_scaled)
        self.assertEqual(preview.size,(878,700))
        self.assertIsNotNone(distort.call_args.kwargs['preview_scale'])
        self.assertLess(distort.call_args.kwargs['preview_scale'],1)

    def test_distortion_quad_tracks_parameter_changes_before_commit(self):
        old=(50,50,100,100,0);new=(60,70,200,50,0)
        state={'quad':[(0,0),(100,0),(100,100),(0,100)],'quad_values':old}

        quad=Studio.sync_free_transform_quad(Studio.__new__(Studio),state,new)

        self.assertEqual(state['quad_values'],new)
        self.assertEqual(quad, [(-40.0,45.0),(160.0,45.0),(160.0,95.0),(-40.0,95.0)])

    def test_apply_transform_queues_full_quality_render_without_blocking(self):
        document=Document(Image.new('RGBA',(80,60)))
        layer=Layer('Active',Image.new('RGBA',(48,32),(45,130,210,255)),x=8,y=9,identity='active')
        document.layers=[layer];document.active=0
        class Window:
            def __init__(self):self.disabled=[]
            def attributes(self,*args):self.disabled.append(args)
        state={
            'doc':document,'revision':document.revision,'identity':'active',
            'source':prepare_transform(layer),
            'vars':[Value(32),Value(25),Value(112),Value(93),Value(17)],
            'drag':None,'quad':None,'key':None,'result':None,'window':Window(),
        }
        studio=Studio.__new__(Studio);studio.doc=document;studio.busy=False
        studio.free_transform_state=state
        jobs=[]
        studio.run_job=lambda fn,message:jobs.append((fn,message)) or True

        with patch('selection_transform_ui.transformed_layer',
                   wraps=transformed_layer) as transform:
            Studio.apply_free_transform(studio)
            transform.assert_not_called()

        self.assertEqual(len(jobs),1)
        self.assertIn('trasformazione',jobs[0][1].lower())
        self.assertTrue(state['applying'])
        self.assertEqual(state['window'].disabled,[('-disabled',True)])
        result=jobs[0][0]()
        self.assertEqual(result[0],'transform_apply')
        self.assertEqual(result[-3].pixels.size,transformed_layer(
            state['source'],(32,25),(1.12,.93),17,document.size)[0].pixels.size)
        self.assertIsNone(result[-2])

    def test_background_transform_result_commits_only_to_its_unchanged_document(self):
        document=Document(Image.new('RGBA',(80,60)))
        layer=Layer('Active',Image.new('RGBA',(48,32),(45,130,210,255)),x=8,y=9,identity='active')
        document.layers=[layer];document.active=0
        source=prepare_transform(layer);values=(32.,25.,112.,93.,17.);snapshot=(values,())
        candidate,selected,_=transformed_layer(source,values[:2],(1.12,.93),17,document.size)
        class Window:
            def __init__(self):self.disabled=[]
            def attributes(self,*args):self.disabled.append(args)
        state={'doc':document,'revision':document.revision,'identity':'active','source':source,
               'selection':None,'vars':[Value(value) for value in values],'quad':None,
               'window':Window(),'applying':True}
        studio=Studio.__new__(Studio);studio.doc=document;studio.free_transform_state=state
        studio.selection_maps={};studio.selection_owner=None;studio.layer_transform_undo_stack=[]
        studio.ai_mask=studio.ai_layer=None;studio.preview_ai=Value(False)
        studio.cancel_free_transform=lambda redraw=True:setattr(studio,'free_transform_state',None)
        studio.action=lambda callback,message:callback()

        completed=Studio.finish_free_transform_apply(
            studio,id(state),id(document),document.revision,'active',snapshot,candidate,selected)

        self.assertTrue(completed)
        self.assertIs(studio.doc.layer.pixels,candidate.pixels)
        self.assertEqual(studio.doc.layer.pixels.size,candidate.pixels.size)
        self.assertIsNone(studio.free_transform_state)

    def test_stale_background_transform_is_discarded_and_dialog_reenabled(self):
        document=Document(Image.new('RGBA',(80,60)))
        layer=Layer('Active',Image.new('RGBA',(48,32),(45,130,210,255)),x=8,y=9,identity='active')
        document.layers=[layer];document.active=0
        source=prepare_transform(layer);values=(32.,25.,112.,93.,17.);snapshot=(values,())
        candidate,selected,_=transformed_layer(source,values[:2],(1.12,.93),17,document.size)
        class Window:
            def __init__(self):self.disabled=[]
            def attributes(self,*args):self.disabled.append(args)
        window=Window()
        state={'doc':document,'revision':document.revision,'identity':'active','source':source,
               'selection':None,'vars':[Value(value) for value in values],'quad':None,
               'window':window,'applying':True}
        studio=Studio.__new__(Studio);studio.doc=document;studio.free_transform_state=state
        studio.status=Value('')
        studio.action=lambda *_args:(_ for _ in ()).throw(AssertionError('Documento obsoleto applicato'))
        original_pixels=layer.pixels
        document.changed()

        completed=Studio.finish_free_transform_apply(
            studio,id(state),id(document),state['revision'],'active',snapshot,candidate,selected)

        self.assertFalse(completed)
        self.assertIs(document.layer.pixels,original_pixels)
        self.assertFalse(state['applying'])
        self.assertEqual(window.disabled,[('-disabled',False)])

    def test_proxy_rotation_size_matches_pillow_for_varied_angles(self):
        for size in ((1,1),(8,8),(23,18),(220,150)):
            for angle in (1,17,45,90,123,180,271,359):
                with self.subTest(size=size,angle=angle):
                    expected=Image.new('RGBA',size).rotate(-angle,expand=True).size
                    self.assertEqual(_rotated_size(*size,angle),expected)


if __name__=='__main__':
    unittest.main()
