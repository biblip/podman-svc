from collections import defaultdict
import asyncio

class LogStreamManager:
    def __init__(self, socketio):
        self.socketio = socketio

    def broadcast(self, stream_id, message):
        self.socketio.emit("log_line", {"streamId": stream_id, "line": message}, room=stream_id)

    def status(self, stream_id, status):
        self.socketio.emit("done", {"streamId": stream_id, "status": status}, room=stream_id)

class StreamLogger:
    def __init__(self, stream_id, manager):
        self.stream_id = stream_id
        self.manager = manager

    def stdout(self, line):
        self.manager.socketio.start_background_task(
            self.manager.broadcast, self.stream_id, line
        )

    def stderr(self, line):
        self.manager.socketio.start_background_task(
            self.manager.broadcast, self.stream_id, f"[stderr] {line}"
        )

    def status(self, status):
        self.manager.socketio.start_background_task(
            self.manager.status, self.stream_id, status
        )
