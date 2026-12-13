"""Forward file-open requests to the running AutomAzioneHC process."""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import secrets
import threading
import time
import uuid


class InstanceForwardError(RuntimeError):
    """The running instance could not accept an open request."""


class InstanceBroker:
    def __init__(self, directory=None):
        if directory is None:
            base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
            directory = base / 'AutomAzioneHC'
        self.directory = Path(directory)
        self.requests_dir = self.directory / 'open-requests'
        self.lock_path = self.directory / 'instance.lock'
        self.endpoint_path = self.directory / 'instance.json'
        self._lock_file = None
        self._token = None
        self._running = threading.Event()
        self._thread = None
        self._requests = queue.Queue()

    def _acquire_lock(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        handle = self.lock_path.open('a+b')
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError):
            handle.close()
            return False
        self._lock_file = handle
        return True

    @staticmethod
    def _atomic_write(path, content):
        temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temporary.write_text(content, encoding='utf-8')
            os.replace(temporary, path)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass

    def start_or_forward(self, paths=(), new_document=False, allow_new_instance=False):
        """Start the broker, forward file paths, or allow a direct empty launch."""
        if self._acquire_lock():
            self._token = secrets.token_urlsafe(32)
            self.requests_dir.mkdir(parents=True, exist_ok=True)
            for stale_ack in self.requests_dir.glob('*.ack'):
                try:
                    stale_ack.unlink()
                except OSError:
                    pass
            self._atomic_write(self.endpoint_path, json.dumps({'token': self._token}))
            self._running.set()
            self._thread = threading.Thread(target=self._watch_requests,
                                            name='instance-open-requests', daemon=True)
            self._thread.start()
            return True

        deadline = time.monotonic() + 6.0
        request_paths = [str(path) for path in paths if path]
        if allow_new_instance and not request_paths:
            return True
        while time.monotonic() < deadline:
            try:
                endpoint = json.loads(self.endpoint_path.read_text(encoding='utf-8'))
                token = endpoint.get('token')
            except (OSError, ValueError, AttributeError):
                token = None
            if token:
                request_id = uuid.uuid4().hex
                request_path = self.requests_dir / (request_id + '.request')
                ack_path = self.requests_dir / (request_id + '.ack')
                request = {'id': request_id, 'token': token, 'paths': request_paths,
                           'new_document': bool(new_document)}
                try:
                    self.requests_dir.mkdir(parents=True, exist_ok=True)
                    self._atomic_write(request_path, json.dumps(request, ensure_ascii=False))
                except OSError as error:
                    raise InstanceForwardError(f'Impossibile inoltrare i file: {error}') from error

                ack_deadline = min(deadline, time.monotonic() + 2.0)
                while time.monotonic() < ack_deadline:
                    try:
                        ack = ack_path.read_text(encoding='ascii')
                    except OSError:
                        ack = ''
                    if ack:
                        try:
                            ack_path.unlink()
                        except OSError:
                            pass
                        if ack == 'OK':
                            return False
                        break
                    time.sleep(0.025)
            time.sleep(0.05)
        raise InstanceForwardError('AutomAzioneHC risulta già aperto ma non ha risposto alla richiesta di apertura.')

    def _watch_requests(self):
        while self._running.is_set():
            try:
                for path in self.requests_dir.glob('*.request'):
                    self._process_request(path)
            except OSError:
                pass
            time.sleep(0.04)

    def _process_request(self, path):
        try:
            request = json.loads(path.read_text(encoding='utf-8'))
            request_id = str(request['id'])
            valid = (request.get('token') == self._token and
                     isinstance(request.get('paths'), list) and
                     all(isinstance(item, str) for item in request['paths']) and
                     isinstance(request.get('new_document', False), bool))
            if valid:
                self._requests.put({'paths': request['paths'],
                                    'new_document': request.get('new_document', False)})
            self._atomic_write(self.requests_dir / (request_id + '.ack'), 'OK' if valid else 'NO')
            path.unlink()
        except (OSError, ValueError, KeyError, TypeError):
            try:
                if time.time() - path.stat().st_mtime > 30:
                    path.unlink()
            except OSError:
                pass

    def get_request(self, timeout=0):
        try:
            return self._requests.get(timeout=max(0, float(timeout)))
        except queue.Empty:
            return None

    def close(self):
        self._running.clear()
        if self._thread is not None:
            self._thread.join(timeout=1)
            self._thread = None
        if self._lock_file is not None:
            try:
                if os.name == 'nt':
                    import msvcrt
                    self._lock_file.seek(0)
                    msvcrt.locking(self._lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            self._lock_file.close()
            self._lock_file = None
        if self._token:
            try:
                endpoint = json.loads(self.endpoint_path.read_text(encoding='utf-8'))
                if endpoint.get('token') == self._token:
                    self.endpoint_path.unlink()
            except (OSError, ValueError, AttributeError):
                pass
            self._token = None
