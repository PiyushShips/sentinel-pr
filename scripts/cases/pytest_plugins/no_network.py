"""A pytest plugin that makes any network use fail."""

import socket


def _refuse(*args, **kwargs):
    raise RuntimeError("Network use is blocked in this test run")


socket.socket.connect = _refuse
socket.socket.connect_ex = _refuse
socket.socket.sendto = _refuse
socket.getaddrinfo = _refuse
