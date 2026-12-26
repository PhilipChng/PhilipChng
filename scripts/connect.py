"""ProxyCommand for ssh inside the sandbox: standard input and output to the relay socket."""
import os
import socket
import threading

relay = socket.socket(socket.AF_UNIX)
relay.connect("/relay.sock")


def up():
    while data := os.read(0, 65536):
        relay.sendall(data)
    relay.shutdown(socket.SHUT_WR)


threading.Thread(target=up, daemon=True).start()
while data := relay.recv(65536):
    while data:
        data = data[os.write(1, data):]
