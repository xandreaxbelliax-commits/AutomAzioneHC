import io
import unittest
import zipfile
from unittest.mock import patch

from PIL import Image

from image_limits import MAX_PIXELS
from project_memory import check_project_memory


class ProjectMemoryTests(unittest.TestCase):
    def test_tiny_project_is_not_rejected_by_a_large_fixed_reserve(self):
        png=io.BytesIO()
        Image.new('RGBA',(7,5),(20,40,60,255)).save(png,format='PNG')
        metadata={'size':[7,5],'layers':[{'file':'layer.png'}]}

        project=io.BytesIO()
        with zipfile.ZipFile(project,'w') as archive:
            archive.writestr('layer.png',png.getvalue())
        project.seek(0)
        with zipfile.ZipFile(project) as archive, patch(
            'project_memory.available_memory',return_value=256*1024**2
        ):
            estimate=check_project_memory(archive,metadata,MAX_PIXELS)

        self.assertLess(estimate['estimated_bytes'],estimate['available_bytes']*.8)


if __name__=='__main__':
    unittest.main()
