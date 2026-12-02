import unittest

from edit_history import EditHistory


class FakeRoot:
    def __init__(self):
        self.callbacks = {}
        self.delays = []
        self.next_id = 0

    def _add(self, delay, callback):
        self.next_id += 1
        callback_id = str(self.next_id)
        self.callbacks[callback_id] = callback
        self.delays.append(delay)
        return callback_id

    def after_idle(self, callback):
        return self._add('idle', callback)

    def after(self, delay, callback):
        return self._add(delay, callback)

    def after_cancel(self, callback_id):
        self.callbacks.pop(callback_id, None)

    def run(self, callback_id):
        self.callbacks.pop(callback_id)()


class FakeApp:
    def __init__(self):
        self.root = FakeRoot()
        self.lasso_points = []


class EditHistoryScheduleTests(unittest.TestCase):
    def make_history(self):
        app = FakeApp()
        history = EditHistory(app)
        history.records = 0
        history.record = lambda navigation=None: setattr(history, 'records', history.records + 1)
        return app, history

    def test_continuous_lasso_updates_coalesce_to_one_delayed_snapshot(self):
        app, history = self.make_history()

        for point in range(1000):
            app.lasso_points.append((point, point))
            history.schedule()

        self.assertEqual(len(app.root.callbacks), 1)
        self.assertEqual(app.root.delays[-1], 250)
        app.root.run(history.pending)
        self.assertEqual(history.records, 1)
        self.assertIsNone(history.pending)

    def test_closing_lasso_flushes_pending_snapshot_at_idle(self):
        app, history = self.make_history()
        app.lasso_points.append((1, 1))
        history.schedule()
        app.lasso_points.clear()
        history.schedule()

        self.assertEqual(len(app.root.callbacks), 1)
        self.assertEqual(app.root.delays[-1], 'idle')
        app.root.run(history.pending)
        self.assertEqual(history.records, 1)

    def test_non_lasso_updates_keep_existing_idle_coalescing(self):
        app, history = self.make_history()
        history.schedule()
        first_pending = history.pending
        history.schedule()

        self.assertEqual(history.pending, first_pending)
        self.assertEqual(app.root.delays, ['idle'])


if __name__ == '__main__':
    unittest.main()
