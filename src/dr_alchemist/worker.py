import time
import logging

logger = logging.getLogger("worker")


class Worker:
    def __init__(self):
        self.tasks = []

    def enqueue_sticky_message_update(self):
        if "update_sticky_message" in self.tasks:
            return
        self.tasks.append("update_sticky_message")

    def run(self):
        while True:
            self.tasks = []
            time.sleep(2)


worker = Worker()
