import argparse
import json
import mimetypes
import secrets
import socket
import struct
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = (WEB_DIR / 'static').resolve()

DEFAULT_HOST = '127.0.0.1'
DEFAULT_PORT = 5000
DEFAULT_AUDIO_HOST = '127.0.0.1'
DEFAULT_AUDIO_PORT = 34

SESSION_COOKIE = 'ms_session'
MAX_LINE_BYTES = 64 * 1024
MAX_BODY_BYTES = 4096
STREAM_CHUNK_BYTES = 64 * 1024


class AudioAuthError(Exception):
    pass


class AudioServerError(Exception):
    pass


def send_audio_message(sock, message):
    sock.sendall((json.dumps(message) + '\n').encode('utf-8'))


def read_audio_message(rfile):
    line = rfile.readline(MAX_LINE_BYTES + 1)
    if not line:
        return None
    if len(line) > MAX_LINE_BYTES or not line.endswith(b'\n'):
        raise AudioServerError("Invalid response from audio server")
    return json.loads(line.decode('utf-8'))


def open_audio_session(audio_host, audio_port, username, password, timeout=10):
    """Connect to the TCP audio server and authenticate."""
    sock = socket.create_connection((audio_host, audio_port), timeout=timeout)
    rfile = sock.makefile('rb')
    try:
        send_audio_message(sock, {'username': username, 'password': password})
        response = read_audio_message(rfile)
    except Exception:
        rfile.close()
        sock.close()
        raise
    if not isinstance(response, dict) or not response.get('ok'):
        message = 'Authentication failed'
        if isinstance(response, dict) and response.get('error'):
            message = str(response['error'])
        rfile.close()
        sock.close()
        raise AudioAuthError(message)
    return sock, rfile


def close_audio_session(sock, rfile, graceful=True):
    """Optionally ask the audio server to close cleanly, then close our side."""
    if graceful:
        try:
            sock.settimeout(2)
            send_audio_message(sock, {'action': 'quit'})
            read_audio_message(rfile)
        except (OSError, ValueError, AudioServerError):
            pass
    try:
        rfile.close()
        sock.close()
    except OSError:
        pass


def display_title(filename):
    stem = Path(filename).stem
    words = stem.replace('_', ' ').replace('-', ' ').split()
    if not words:
        return filename
    if len(words) == 1 and words[0].isdigit():
        return f"Track {words[0]}"
    return ' '.join(word if word.isupper() else word.capitalize() for word in words)


def build_wav_header(channels, sample_width, rate, frames):
    """Build a 44-byte PCM WAV header for raw audio frames from the server."""
    data_size = frames * channels * sample_width
    return struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF', 36 + data_size, b'WAVE',
        b'fmt ', 16, 1, channels, rate,
        rate * channels * sample_width,
        channels * sample_width,
        sample_width * 8,
        b'data', data_size,
    )


class WebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, handler, audio_host, audio_port):
        super().__init__(server_address, handler)
        self.audio_host = audio_host
        self.audio_port = audio_port
        self.sessions = {}
        self.sessions_lock = threading.Lock()


class WebHandler(BaseHTTPRequestHandler):
    server_version = 'MusicStreamWeb/1.0'

    # ---------- helpers ----------

    def send_json(self, status, payload, extra_headers=None):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'close')
        if extra_headers:
            for name, value in extra_headers:
                self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            return None
        if length <= 0 or length > MAX_BODY_BYTES:
            return None
        try:
            return json.loads(self.rfile.read(length).decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    def get_session_token(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', ''))
        except Exception:
            return None
        morsel = cookie.get(SESSION_COOKIE)
        return morsel.value if morsel else None

    def get_session(self):
        token = self.get_session_token()
        if not token:
            return None, None
        with self.server.sessions_lock:
            session = self.server.sessions.get(token)
        return token, session

    def require_session(self):
        _, session = self.get_session()
        if not session:
            self.send_json(401, {'ok': False, 'error': 'Not authenticated'})
            return None
        return session

    def serve_static(self, relative_path):
        relative_path = relative_path.lstrip('/') or 'index.html'
        try:
            file_path = (STATIC_DIR / relative_path).resolve()
        except OSError:
            self.send_json(404, {'ok': False, 'error': 'Not found'})
            return
        if not file_path.is_relative_to(STATIC_DIR) or not file_path.is_file():
            self.send_json(404, {'ok': False, 'error': 'Not found'})
            return
        content_type = mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream'
        if content_type.startswith('text/') or content_type in ('application/javascript', 'application/json'):
            content_type += '; charset=utf-8'
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)

    # ---------- routes ----------

    def do_GET(self):
        try:
            self.route_get()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_POST(self):
        try:
            self.route_post()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def route_get(self):
        path = urlsplit(self.path).path
        if path == '/' or path == '/index.html':
            self.serve_static('index.html')
        elif path.startswith('/static/'):
            self.serve_static(path[len('/static/'):])
        elif path == '/favicon.ico':
            self.send_response(204)
            self.send_header('Content-Length', '0')
            self.send_header('Connection', 'close')
            self.end_headers()
        elif path == '/api/me':
            _, session = self.get_session()
            if not session:
                self.send_json(200, {'ok': False, 'authenticated': False})
            else:
                self.send_json(200, {'ok': True, 'authenticated': True, 'username': session['username']})
        elif path == '/api/tracks':
            self.handle_tracks()
        elif path.startswith('/api/stream/'):
            self.handle_stream(unquote(path[len('/api/stream/'):]))
        else:
            self.send_json(404, {'ok': False, 'error': 'Not found'})

    def route_post(self):
        path = urlsplit(self.path).path
        if path == '/api/login':
            self.handle_login()
        elif path == '/api/logout':
            self.handle_logout()
        else:
            self.send_json(404, {'ok': False, 'error': 'Not found'})

    def handle_login(self):
        body = self.read_json_body()
        if not isinstance(body, dict):
            self.send_json(400, {'ok': False, 'error': 'Invalid request'})
            return
        username = body.get('username')
        password = body.get('password')
        if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
            self.send_json(400, {'ok': False, 'error': 'Username and password are required'})
            return
        try:
            sock, rfile = open_audio_session(
                self.server.audio_host, self.server.audio_port, username, password
            )
            close_audio_session(sock, rfile)
        except AudioAuthError as e:
            self.send_json(401, {'ok': False, 'error': str(e)})
            return
        except (OSError, ValueError, AudioServerError):
            self.send_json(502, {
                'ok': False,
                'error': 'Cannot reach the audio server. Is audio_server.py running?',
            })
            return

        token = secrets.token_urlsafe(32)
        with self.server.sessions_lock:
            self.server.sessions[token] = {'username': username, 'password': password}
        cookie = f'{SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400'
        self.send_json(200, {'ok': True, 'username': username}, [('Set-Cookie', cookie)])

    def handle_logout(self):
        token, _ = self.get_session()
        if token:
            with self.server.sessions_lock:
                self.server.sessions.pop(token, None)
        cookie = f'{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'
        self.send_json(200, {'ok': True}, [('Set-Cookie', cookie)])

    def handle_tracks(self):
        session = self.require_session()
        if not session:
            return
        sock = None
        rfile = None
        try:
            sock, rfile = open_audio_session(
                self.server.audio_host, self.server.audio_port,
                session['username'], session['password'],
            )
            send_audio_message(sock, {'action': 'list'})
            response = read_audio_message(rfile)
        except AudioAuthError as e:
            self.send_json(401, {'ok': False, 'error': str(e)})
            return
        except (OSError, ValueError, AudioServerError):
            self.send_json(502, {
                'ok': False,
                'error': 'Cannot reach the audio server. Is audio_server.py running?',
            })
            return
        finally:
            if sock is not None:
                close_audio_session(sock, rfile)

        if not isinstance(response, dict) or not response.get('ok'):
            error = 'Could not load tracks'
            if isinstance(response, dict) and response.get('error'):
                error = str(response['error'])
            self.send_json(502, {'ok': False, 'error': error})
            return
        files = response.get('files', [])
        tracks = [
            {'file': name, 'title': display_title(name), 'artist': 'MusicStream'}
            for name in files if isinstance(name, str)
        ]
        self.send_json(200, {'ok': True, 'tracks': tracks})

    def handle_stream(self, filename):
        session = self.require_session()
        if not session:
            return
        if not filename or '/' in filename or '\\' in filename or '\x00' in filename:
            self.send_json(400, {'ok': False, 'error': 'Invalid file name'})
            return

        sock = None
        rfile = None
        try:
            sock, rfile = open_audio_session(
                self.server.audio_host, self.server.audio_port,
                session['username'], session['password'],
            )
            send_audio_message(sock, {'action': 'stream', 'file': filename})
            header = read_audio_message(rfile)
            if not isinstance(header, dict) or not header.get('ok'):
                error = 'File not found'
                if isinstance(header, dict) and header.get('error'):
                    error = str(header['error'])
                close_audio_session(sock, rfile)
                sock = None
                self.send_json(404, {'ok': False, 'error': error})
                return
            channels = int(header['channels'])
            sample_width = int(header['sample_width'])
            rate = int(header['rate'])
            frames = int(header['frames'])
            if channels <= 0 or sample_width <= 0 or rate <= 0 or frames < 0:
                raise ValueError('Invalid audio header')
        except AudioAuthError as e:
            if sock is not None:
                close_audio_session(sock, rfile)
            self.send_json(401, {'ok': False, 'error': str(e)})
            return
        except (OSError, ValueError, KeyError, TypeError, AudioServerError):
            if sock is not None:
                close_audio_session(sock, rfile)
            self.send_json(502, {
                'ok': False,
                'error': 'Cannot reach the audio server. Is audio_server.py running?',
            })
            return

        data_size = frames * sample_width * channels
        wav_header = build_wav_header(channels, sample_width, rate, frames)
        sock.settimeout(None)
        remaining = data_size
        completed = False
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'audio/wav')
            self.send_header('Content-Length', str(len(wav_header) + data_size))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(wav_header)
            while remaining > 0:
                chunk = rfile.read(min(STREAM_CHUNK_BYTES, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)
            completed = remaining == 0
        except (OSError, ValueError):
            pass
        finally:
            self.close_connection = True
            close_audio_session(sock, rfile, graceful=completed)


def main():
    parser = argparse.ArgumentParser(description='Spotify-style web front-end for the audio server')
    parser.add_argument('--host', default=DEFAULT_HOST)
    parser.add_argument('--port', type=int, default=DEFAULT_PORT)
    parser.add_argument('--audio-host', default=DEFAULT_AUDIO_HOST)
    parser.add_argument('--audio-port', type=int, default=DEFAULT_AUDIO_PORT)
    args = parser.parse_args()

    server = WebServer((args.host, args.port), WebHandler, args.audio_host, args.audio_port)
    display_host = '127.0.0.1' if args.host in ('0.0.0.0', '::') else args.host
    print(f"MusicStream web UI running at http://{display_host}:{args.port}")
    print(f"Using audio server at {args.audio_host}:{args.audio_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nWeb server shutting down.")
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
