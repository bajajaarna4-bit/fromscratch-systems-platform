import socket
print("Testing socket creation...", flush=True)
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
print("Socket created successfully!", flush=True)
s.bind(("127.0.0.1", 0))
print(f"Socket bound to {s.getsockname()}", flush=True)
s.close()
print("Socket closed!", flush=True)
