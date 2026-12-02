import subprocess
import sys
import tempfile
import unittest

from single_instance import InstanceBroker


class SingleInstanceTests(unittest.TestCase):
    def test_second_launch_forwards_multiple_unicode_paths_to_primary(self):
        with tempfile.TemporaryDirectory() as directory:
            primary = InstanceBroker(directory)
            self.assertTrue(primary.start_or_forward())
            try:
                paths = [r'C:\Immagini\personaggio punk.aahc', r'C:\Foto\città & mare.png']
                sender = (
                    'from single_instance import InstanceBroker; import sys; '
                    'broker=InstanceBroker(sys.argv[1]); '
                    'primary=broker.start_or_forward(sys.argv[2:]); '
                    'print("primary" if primary else "forwarded"); '
                    'broker.close() if primary else None'
                )
                result = subprocess.run(
                    [sys.executable, '-c', sender, directory, *paths],
                    check=True, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.stdout.strip(), 'forwarded')
                request = primary.get_request(timeout=2)
                self.assertEqual(request, {'paths': paths, 'new_document': False})
            finally:
                primary.close()

    def test_launch_without_file_forwards_an_empty_request(self):
        with tempfile.TemporaryDirectory() as directory:
            primary = InstanceBroker(directory)
            self.assertTrue(primary.start_or_forward())
            try:
                sender = (
                    'from single_instance import InstanceBroker; import sys; '
                    'broker=InstanceBroker(sys.argv[1]); '
                    'print("primary" if broker.start_or_forward() else "forwarded")'
                )
                result = subprocess.run(
                    [sys.executable, '-c', sender, directory],
                    check=True, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.stdout.strip(), 'forwarded')
                self.assertEqual(primary.get_request(timeout=2), {'paths': [], 'new_document': False})
            finally:
                primary.close()

    def test_closing_primary_releases_single_instance_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            first = InstanceBroker(directory)
            self.assertTrue(first.start_or_forward())
            first.close()

            second = InstanceBroker(directory)
            self.assertTrue(second.start_or_forward())
            second.close()


if __name__ == '__main__':
    unittest.main()
