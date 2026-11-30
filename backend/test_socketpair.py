import socket
print("Testing socket.socketpair...", flush=True)
try:
    a, b = socket.socketpair()
    print("socketpair succeeded!", flush=True)
    a.send(b"ping")
    print(f"received: {b.recv(1024)}", flush=True)
    a.close()
    b.close()
except Exception as e:
    print(f"socketpair failed: {e}", flush=True)
