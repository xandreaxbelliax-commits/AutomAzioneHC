import unittest

from PIL import Image

from editor import Layer, color_intensity_layer_selection, color_intensity_mask


class ColorIntensitySelectionTests(unittest.TestCase):
    def _old_result(self,layer,canvas_size,point):
        image=Image.new('RGBA',canvas_size)
        image.alpha_composite(layer.pixels,(layer.x,layer.y))
        sample=image.getpixel(point)
        return sample,color_intensity_mask(image,sample[:3]) if sample[3] else None

    def test_visible_clipped_layer_matches_the_previous_full_canvas_mask(self):
        pixels=Image.new('RGBA',(14,9))
        for y in range(pixels.height):
            for x in range(pixels.width):
                pixels.putpixel((x,y),(20+x*9,15+y*17,220-x*7,(x*31+y*19)%256))
        layer=Layer('Partially outside',pixels,x=-3,y=2,identity='sample')
        canvas_size=(10,8);point=(4,6)

        expected_sample,expected=self._old_result(layer,canvas_size,point)
        actual_sample,actual=color_intensity_layer_selection(layer,canvas_size,point)

        self.assertEqual(actual_sample,expected_sample)
        self.assertEqual(actual.tobytes(),expected.tobytes())

    def test_transparent_or_outside_points_do_not_create_a_mask(self):
        pixels=Image.new('RGBA',(3,2),(120,80,40,255))
        pixels.putpixel((1,0),(120,80,40,0))
        layer=Layer('Small',pixels,x=2,y=2,identity='small')

        transparent_sample,transparent_mask=color_intensity_layer_selection(layer,(8,8),(3,2))
        outside_sample,outside_mask=color_intensity_layer_selection(layer,(8,8),(1,1))

        self.assertEqual(transparent_sample,(120,80,40,0))
        self.assertIsNone(transparent_mask)
        self.assertIsNone(outside_sample)
        self.assertIsNone(outside_mask)

    def test_fully_visible_layer_matches_full_canvas_reference(self):
        pixels=Image.new('RGBA',(12,10))
        for y in range(10):
            for x in range(12):pixels.putpixel((x,y),(x*15,y*21,255-x*9,255 if (x+y)%3 else 90))
        layer=Layer('Full',pixels,identity='full')
        point=(5,4)

        expected_sample,expected=self._old_result(layer,pixels.size,point)
        actual_sample,actual=color_intensity_layer_selection(layer,pixels.size,point)

        self.assertEqual(actual_sample,expected_sample)
        self.assertEqual(actual.tobytes(),expected.tobytes())


if __name__=='__main__':
    unittest.main()
