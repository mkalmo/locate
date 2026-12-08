import json
import os
import sys
from urllib.parse import parse_qs


class InvalidJson(Exception):
    pass


class WebHelper:
    """Handles GET parameter and JSON body retrieval for CGI scripts."""

    def __init__(self):
        self._query_params = parse_qs(os.environ.get('QUERY_STRING', ''))
        self._json_body = None
        self._json_parsed = False

    @property
    def method(self):
        return os.environ.get('REQUEST_METHOD', 'GET')

    def get_param(self, name, default=None):
        """Return a single GET parameter value, or default if missing."""
        values = self._query_params.get(name)
        if values:
            return values[0]
        return default

    def get_param_list(self, name):
        """Return all values of a repeated GET parameter (may be empty)."""
        return self._query_params.get(name, [])

    def get_params(self):
        """Return all GET parameters as {name: value} (first value per key)."""
        return {k: v[0] for k, v in self._query_params.items()}

    def get_json_body(self):
        """Return the parsed JSON request body, or None if there is no body.

        Raises InvalidJson if the body is not valid JSON.
        """
        if not self._json_parsed:
            self._json_parsed = True
            # Read exactly CONTENT_LENGTH bytes: reading to EOF hangs when
            # the server keeps the connection open (e.g. serve-dev.sh).
            length = int(os.environ.get('CONTENT_LENGTH') or 0)
            raw = sys.stdin.buffer.read(length) if length > 0 else b''
            if raw:
                try:
                    self._json_body = json.loads(raw)
                except ValueError:
                    raise InvalidJson('Invalid JSON')
        return self._json_body

    def render_json_and_exit(self, status_code, data):
        """Send a JSON response and exit, like PHP's renderJsonAndExit."""
        body = json.dumps(data).encode()
        out = sys.stdout.buffer
        out.write(f'Status: {status_code}\n'.encode())
        out.write(b'Content-Type: application/json\n\n')
        out.write(body)
        out.flush()
        sys.exit()

    def render_text_and_exit(self, status_code, text, content_type):
        """Send a text response and exit."""
        out = sys.stdout.buffer
        out.write(f'Status: {status_code}\n'.encode())
        out.write(f'Content-Type: {content_type}\n\n'.encode())
        out.write(text.encode('utf-8'))
        out.flush()
        sys.exit()

    def render_file_and_exit(self, file_path, content_type, filename):
        """Send a file inline and exit."""
        out = sys.stdout.buffer
        safe_name = filename.replace('"', '')
        out.write(b'Status: 200\n')
        out.write(f'Content-Type: {content_type}\n'.encode())
        out.write(f'Content-Disposition: inline; filename="{safe_name}"\n\n'
                  .encode('latin-1', 'replace'))
        with open(file_path, 'rb') as f:
            while chunk := f.read(1 << 20):
                out.write(chunk)
        out.flush()
        sys.exit()
