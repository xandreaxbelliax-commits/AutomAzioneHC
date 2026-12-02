"""Small, bounded read-ahead cache for full-resolution video frames."""
from collections import OrderedDict
from pathlib import Path
import threading


class VideoFramePrefetchCache:
    def __init__(self, loader, max_bytes=64_000_000, max_entries=8):
        self.loader = loader
        self.max_bytes = max(1, int(max_bytes))
        self.max_entries = max(1, int(max_entries))
        self._condition = threading.Condition()
        self._cache = OrderedDict()
        self._cached_bytes = 0
        self._generation = 0
        self._requested = None
        self._active = None
        self._closed = False
        self._worker = threading.Thread(
            target=self._run, name='video-frame-prefetch', daemon=True)
        self._worker.start()

    @staticmethod
    def _path_key(path):
        path = Path(path).resolve(strict=True)
        stat = path.stat()
        return str(path), stat.st_mtime_ns, stat.st_size

    def take(self, path):
        try:
            key = self._path_key(path)
        except OSError:
            return None
        with self._condition:
            image = self._cache.pop(key, None)
            if image is not None:
                self._cached_bytes -= image.width * image.height * 4
            return image

    def prefetch(self, path):
        try:
            path = Path(path).resolve(strict=True)
            key = self._path_key(path)
        except OSError:
            self.cancel()
            return False
        with self._condition:
            if self._closed:
                return False
            if key in self._cache:
                self._cache.move_to_end(key)
                return True
            if ((self._active is not None and self._active[1] == key) or
                    (self._requested is not None and self._requested[1] == key)):
                return True
            self._generation += 1
            self._requested = (self._generation, key, path)
            self._condition.notify()
        return True

    def cancel(self):
        with self._condition:
            self._generation += 1
            self._requested = None
            self._condition.notify_all()

    def close(self):
        with self._condition:
            self._closed = True
            self._generation += 1
            self._requested = None
            self._condition.notify_all()
        if self._worker is not threading.current_thread():
            self._worker.join(timeout=0.25)

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._closed or self._requested is not None)
                if self._closed:
                    return
                request = self._requested
                self._requested = None
                self._active = request
            generation, key, path = request
            try:
                image = self.loader(path)
                if image.mode != 'RGBA':
                    image = image.convert('RGBA')
                image.load()
            except Exception:
                image = None
            with self._condition:
                if self._active == request:
                    self._active = None
                if self._closed or generation != self._generation or image is None:
                    self._condition.notify_all()
                    continue
                try:
                    if self._path_key(path) != key:
                        self._condition.notify_all()
                        continue
                except OSError:
                    self._condition.notify_all()
                    continue
                size = image.width * image.height * 4
                if size > self.max_bytes:
                    self._condition.notify_all()
                    continue
                previous = self._cache.pop(key, None)
                if previous is not None:
                    self._cached_bytes -= previous.width * previous.height * 4
                self._cache[key] = image
                self._cached_bytes += size
                while (len(self._cache) > self.max_entries or
                       self._cached_bytes > self.max_bytes):
                    _, removed = self._cache.popitem(last=False)
                    self._cached_bytes -= removed.width * removed.height * 4
                self._condition.notify_all()
