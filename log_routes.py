import asyncio

from flask_sock import Sock
from log_stream import LogStreamManager

sock = Sock()
stream_manager = LogStreamManager()

def init_log_routes(app):
    print("-----------------------------------------------------------------")
    print("*****************************************************************")
    print("?===============================================================?")
    sock.init_app(app)

    @sock.route('/ws/logs/<stream_id>')
    async def logs_stream(ws, stream_id):
        print("*****************************************************************")
        print("*****************************************************************")
        print("*****************************************************************")
        await stream_manager.register(stream_id, ws)
        try:
            while True:
                await asyncio.sleep(10)
        finally:
            await stream_manager.unregister(stream_id, ws)
