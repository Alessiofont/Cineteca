import socket
import threading

from cineteca.instance import SingleInstance, notify_running


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_seconda_istanza_chiede_di_mostrare():
    port = free_port()
    first = SingleInstance(port)
    assert first.acquire()
    shown = threading.Event()
    first.listen(shown.set)

    second = SingleInstance(port)
    assert not second.acquire()
    assert notify_running(port)
    assert shown.wait(3)
    first.release()


def test_nessuna_istanza_aperta():
    assert not notify_running(free_port())
