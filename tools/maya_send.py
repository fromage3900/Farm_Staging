"""Send Python to the live Maya session over its commandPort (:7001). Usage: python maya_send.py "<expr or code>"|script.py [timeout_s]"""
import socket
import sys

code = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()
if code.endswith(".py"):
    code = "exec(compile(open(%r).read(), %r, 'exec'), {'__name__': '__f304__'})" % (code, code)
s = socket.create_connection(("127.0.0.1", 7001), timeout=20)
s.settimeout(float(sys.argv[2]) if len(sys.argv) > 2 else 120)
s.sendall(code.encode("utf-8"))
out = b""
while not out.endswith(b"\x00"):
    b = s.recv(65536)
    if not b:
        break
    out += b
print(out.rstrip(b"\x00").decode("utf-8", "replace").strip())
