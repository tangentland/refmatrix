# Batch-4 probe servers (re-probe rows 21): unix sockets for $.http.fetch's rejection shapes.
import os, socket, struct, sys, threading, time, http.server, socketserver
D = sys.argv[1]; LOG = sys.argv[2]
def log(m):
    with open(LOG, 'a') as f: f.write(time.strftime('%H:%M:%S') + ' ' + m + '\n')
def L(n): return D + '/' + 'L' * (n - len(D) - 1 - len('.sock')) + '.sock'
for n in ('dead.sock', 'hang.sock', 'ok.sock', 'reset.sock', 'regular.sock', 'nonexist.sock'):
    try: os.unlink(os.path.join(D, n))
    except FileNotFoundError: pass
for n in (101, 103):
    try: os.unlink(L(n))
    except FileNotFoundError: pass
open(D + '/regular.sock', 'w').write('not a socket\n')
s = socket.socket(socket.AF_UNIX); s.bind(D + '/dead.sock'); s.close()
hs = socket.socket(socket.AF_UNIX); hs.bind(D + '/hang.sock'); hs.listen(16); held = []
def hang():
    while True:
        c, _ = hs.accept(); held.append(c); i = len(held); log('hang: accepted #%d' % i)
        def watch(c=c, i=i):
            try:
                while True:
                    d = c.recv(4096)
                    if not d: log('hang: #%d closed by client' % i); return
            except Exception as e: log('hang: #%d err %r' % (i, e))
        threading.Thread(target=watch, daemon=True).start()
threading.Thread(target=hang, daemon=True).start()
rs = socket.socket(socket.AF_UNIX); rs.bind(D + '/reset.sock'); rs.listen(16)
def reset():
    while True:
        c, _ = rs.accept(); c.recv(4096)
        c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0)); c.close()
        log('reset: closed with linger 0')
threading.Thread(target=reset, daemon=True).start()
class H(http.server.BaseHTTPRequestHandler):
    def address_string(self): return 'unix'
    def log_message(self, *a): pass
    def do_GET(self):
        b = ('hello path=%s' % self.path).encode()
        self.send_response(200); self.send_header('Content-Type', 'text/plain')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        log('ok: served %s on %s' % (self.path, self.server.server_address))
class U(socketserver.ThreadingMixIn, socketserver.UnixStreamServer): daemon_threads = True
for path in (L(101), L(103)):
    srv = U(path, H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    log('ok server on %d B' % len(path.encode()))
srv = U(D + '/ok.sock', H); log('servers up pid=%d' % os.getpid()); srv.serve_forever()
