#!/bin/sh

# Development server: serves the current directory on http://localhost:8081/
# and runs .py files as CGI scripts, like nginx with fcgiwrap does when the
# app is deployed. Only reachable from this machine.

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required but not installed." >&2
    exit 1
fi

exec python3 - << 'EOF'
import http.server
import os
import subprocess
import sys

HOST = '127.0.0.1'
PORT = 8081


class Handler(http.server.SimpleHTTPRequestHandler):

    def do_GET(self):
        if self.cgi_script():
            self.run_cgi()
        else:
            super().do_GET()

    def do_other(self):
        if self.cgi_script():
            self.run_cgi()
        else:
            self.send_error(405, 'Only CGI scripts accept this method')

    do_POST = do_PUT = do_PATCH = do_DELETE = do_other

    def cgi_script(self):
        """Return the file path of the requested .py script, or None."""
        path = self.translate_path(self.path)
        if path.endswith('.py') and os.path.isfile(path):
            return path
        return None

    def run_cgi(self):
        script = self.cgi_script()
        if not os.access(script, os.X_OK):
            self.send_error(403, 'CGI script is not executable')
            return

        url_path, _, query = self.path.partition('?')
        length = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(length) if length > 0 else b''

        env = dict(os.environ)
        env.update({
            'GATEWAY_INTERFACE': 'CGI/1.1',
            'SERVER_PROTOCOL': self.request_version,
            'SERVER_NAME': HOST,
            'SERVER_PORT': str(PORT),
            'REQUEST_METHOD': self.command,
            'SCRIPT_NAME': url_path,
            'SCRIPT_FILENAME': script,
            'QUERY_STRING': query,
            'REMOTE_ADDR': self.client_address[0],
            'CONTENT_TYPE': self.headers.get('Content-Type', ''),
            'CONTENT_LENGTH': str(length) if length > 0 else '',
        })
        for name, value in self.headers.items():
            env['HTTP_' + name.upper().replace('-', '_')] = value

        result = subprocess.run([script], input=body, capture_output=True,
                                env=env, cwd=os.path.dirname(script))

        if result.stderr:
            sys.stderr.write(result.stderr.decode(errors='replace'))

        head, separator, content = result.stdout.partition(b'\n\n')
        if result.returncode != 0 or not separator:
            self.send_error(500, 'CGI script failed, see the server output')
            return

        status = 200
        headers = []
        for line in head.decode().splitlines():
            name, _, value = line.partition(':')
            if name.lower() == 'status':
                status = int(value.split()[0])
            else:
                headers.append((name.strip(), value.strip()))

        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)


print(f'Serving on http://localhost:{PORT}/ (.py files run as CGI scripts). '
      'Press Ctrl+C to stop.')

with http.server.ThreadingHTTPServer((HOST, PORT), Handler) as server:
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
EOF
