"""Loopback-only Git smart HTTPS. The CONNECT listener has no upstream socket."""
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import subprocess
import threading
from urllib.parse import urlsplit


class GitLoopback:
    def __init__(self, remote, tls):
        expected = 'basic ' + base64.b64encode(b'x-access-token:original-isolated-token').decode()
        paths = ('/IDontFeelNone/MTG-Lab-Operations', '/IDontFeelNone/MTG-Lab-Operations.git')
        self.transactions = []
        transactions = self.transactions

        class Backend(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def serve(self):
                url = urlsplit(self.path)
                prefixes = [p for p in paths if url.path.startswith(p + '/')]
                if (self.headers.get('Host') != 'github.com' or len(prefixes) != 1
                        or self.headers.get('Authorization') != expected):
                    self.send_error(403)
                    return
                path = url.path[len(prefixes[0]):]
                if path not in ('/info/refs', '/git-upload-pack', '/git-receive-pack'):
                    self.send_error(404)
                    return
                transactions.append((prefixes[0], path))
                length = int(self.headers.get('Content-Length', '0'))
                env = dict(PATH=os.defpath, GIT_PROJECT_ROOT=str(remote.parent),
                           GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                           GIT_HTTP_EXPORT_ALL='1', PATH_INFO='/' + remote.name + path,
                           REQUEST_METHOD=self.command, QUERY_STRING=url.query,
                           CONTENT_TYPE=self.headers.get('Content-Type', ''), CONTENT_LENGTH=str(length),
                           REMOTE_USER='offline-fixture', REMOTE_ADDR='127.0.0.1')
                response = subprocess.run(['git', 'http-backend'], input=self.rfile.read(length),
                                          capture_output=True, env=env, check=True, timeout=30)
                headers, body = response.stdout.split(b'\r\n\r\n', 1)
                fields = dict(line.decode('ascii').split(': ', 1) for line in headers.split(b'\r\n'))
                self.send_response(int(fields.pop('Status', '200 OK').split()[0]))
                for k, v in fields.items():
                    self.send_header(k, v)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = serve

        class Tunnel(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_CONNECT(self):
                if self.path != 'github.com:443':
                    self.send_error(403)
                    return
                self.send_response_only(200)
                self.end_headers()
                with tls.wrap_socket(self.connection, server_side=True) as connection:
                    Backend(connection, self.client_address, self.server)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Tunnel)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
