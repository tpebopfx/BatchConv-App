"""Bounded FIFO with atomic removal of cancelled waiting jobs."""

import queue


class PendingQueue(queue.Queue):
    def discard(self, key):
        # Synchronize with Queue.get. A dequeued item is still owned by the worker.
        with self.mutex:
            try:
                self.queue.remove(key)
            except ValueError:
                return
            self.unfinished_tasks -= 1
            if not self.unfinished_tasks:
                self.all_tasks_done.notify_all()
            self.not_full.notify()
