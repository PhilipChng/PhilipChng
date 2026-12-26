"""Pass bytes between a Unix socket and one fixed GitHub port. Nothing is parsed here.

    relay.py SOCKET PORT

The sandbox has no network of its own, so this socket is its only way out.
"""
import ipaddress
import socket
import sys
import threading

HOST, PORTS = "github.com", (22, 443)


def pump(src, dst):
    try:
        while data := src.recv(65536):
            dst.sendall(data)
    except OSError:
        pass
    try:
        dst.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def serve(client, port):
    with client:
        address = socket.getaddrinfo(HOST, port, socket.AF_INET, socket.SOCK_STREAM)[0][4]
        if not ipaddress.ip_address(address[0]).is_global:
            return
        with socket.create_connection(address, 20) as server:
            server.settimeout(None)
            up = threading.Thread(target=pump, args=(client, server), daemon=True)
            up.start()
            pump(server, client)
            up.join(5)


def main(path, port):
    port = int(port)
    if port not in PORTS:
        raise SystemExit("port not allowed")
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(path)
        listener.listen(4)
        for _ in range(4):  # a run needs one or two connections
            threading.Thread(target=serve, args=(listener.accept()[0], port), daemon=True).start()
        threading.Event().wait()


main(*sys.argv[1:])
