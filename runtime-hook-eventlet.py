import sys
import eventlet
import eventlet.green.threading
import eventlet.green.select
import eventlet.green.socket
import eventlet.green.ssl

sys.modules['eventlet.green.threading'] = eventlet.green.threading
sys.modules['eventlet.green.select'] = eventlet.green.select
sys.modules['eventlet.green.socket'] = eventlet.green.socket
sys.modules['eventlet.green.ssl'] = eventlet.green.ssl
