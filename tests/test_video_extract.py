import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from video_tools import extract_video


class VideoExtractTests(unittest.TestCase):
    def test_extracted_frame_uses_fast_lossless_png_and_keeps_thumbnail(self):
        pixels = bytes(index % 256 for index in range(16 * 12 * 3))

        class FakeReader:
            def __init__(self):
                self.frames = iter([{'size': (16, 12), 'fps': 24}, pixels])
                self.closed = False

            def __iter__(self): return self
            def __next__(self): return next(self.frames)
            def close(self): self.closed = True

        reader = FakeReader()
        save_options = []
        original_save = Image.Image.save

        def record_frame_save(image, path, *args, **kwargs):
            if Path(path).name == 'frame_00000001.png':
                save_options.append(dict(kwargs))
            return original_save(image, path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as temporary:
            with patch('video_tools.imageio_ffmpeg.read_frames', return_value=reader), \
                    patch.object(Image.Image, 'save', new=record_frame_save):
                info = extract_video('sample.mp4', temporary, threading.Event())

            frame_path = Path(info['folder']) / 'frame_00000001.png'
            thumb_path = Path(info['folder']) / 'thumb_00000001.jpg'
            with Image.open(frame_path) as extracted:
                self.assertEqual(extracted.mode, 'RGB')
                self.assertEqual(extracted.size, (16, 12))
                self.assertEqual(extracted.tobytes(), pixels)
            self.assertTrue(thumb_path.is_file())
            self.assertEqual(info['count'], 1)

        self.assertEqual(save_options[0].get('compress_level'), 3)
        self.assertTrue(reader.closed)

    def test_frame_encoding_runs_concurrently_and_preserves_every_pixel(self):
        frames=[bytes((index,255-index,index//2))*4 for index in range(20)]

        class FakeReader:
            def __init__(self):
                self.frames=iter([{'size':(2,2),'fps':24},*frames]);self.closed=False
            def __iter__(self):return self
            def __next__(self):return next(self.frames)
            def close(self):self.closed=True

        reader=FakeReader();barrier=threading.Barrier(2);original_save=Image.Image.save
        def wait_for_parallel_pngs(image,path,*args,**kwargs):
            if Path(path).name in ('frame_00000001.png','frame_00000002.png'):
                barrier.wait(timeout=2)
            return original_save(image,path,*args,**kwargs)

        with tempfile.TemporaryDirectory() as temporary:
            with patch('video_tools.imageio_ffmpeg.read_frames',return_value=reader), \
                    patch('os.cpu_count',return_value=8), \
                    patch.object(Image.Image,'save',new=wait_for_parallel_pngs):
                info=extract_video('sample.mp4',temporary,threading.Event())

            self.assertEqual(info['count'],len(frames))
            for index,expected in enumerate(frames,1):
                with Image.open(Path(info['folder'])/f'frame_{index:08d}.png') as extracted:
                    self.assertEqual(extracted.tobytes(),expected)
                self.assertTrue((Path(info['folder'])/f'thumb_{index:08d}.jpg').is_file())
        self.assertTrue(reader.closed)

    def test_stop_drains_already_submitted_frame_writes(self):
        frames=[bytes((index,10,20))*4 for index in range(12)]
        stop=threading.Event()

        class FakeReader:
            def __init__(self):
                self.frames=iter([{'size':(2,2),'fps':24},*frames]);self.read_frames=0;self.closed=False
            def __iter__(self):return self
            def __next__(self):
                item=next(self.frames)
                if isinstance(item,bytes):
                    self.read_frames+=1
                    if self.read_frames==7:stop.set()
                return item
            def close(self):self.closed=True

        reader=FakeReader()
        with tempfile.TemporaryDirectory() as temporary:
            with patch('video_tools.imageio_ffmpeg.read_frames',return_value=reader), \
                    patch('os.cpu_count',return_value=8):
                info=extract_video('sample.mp4',temporary,stop)
            folder=Path(info['folder'])
            saved=sorted(folder.glob('frame_*.png'))
            self.assertTrue(info['cancelled'])
            self.assertEqual(info['count'],6)
            self.assertEqual(len(saved),6)
            for index,path in enumerate(saved):
                with Image.open(path) as extracted:
                    self.assertEqual(extracted.tobytes(),frames[index])
        self.assertTrue(reader.closed)


if __name__ == '__main__':
    unittest.main()
