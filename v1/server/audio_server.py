import argparse
import json
import os
import socket
import sqlite3
import wave
from hashlib import sha256
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_DIR = BASE_DIR / 'media'
DB_PATH = BASE_DIR / 'database' / 'users.db'

DEFAULT_HOST = '127.0.0.1'
DEFAULT_PORT = 34

MAX_LINE_BYTES = 64 * 1024
STREAM_CHUNK_FRAMES = 1024


def send_message(client_socket, message):
    """Send a single newline-delimited JSON control message."""
    data = (json.dumps(message) + '\n').encode('utf-8')
    client_socket.sendall(data)


def read_message(rfile):
    """Read a single newline-delimited JSON control message."""
    line = rfile.readline(MAX_LINE_BYTES + 1)
    if not line:
        return None
    if len(line) > MAX_LINE_BYTES or not line.endswith(b'\n'):
        raise ValueError("Invalid or oversized message")
    return json.loads(line.decode('utf-8'))


def authenticate_user(username, password):
    conn = sqlite3.connect(str(DB_PATH))
    try:
        cursor = conn.cursor()
        hashed_password = sha256(password.encode('utf-8')).hexdigest()
        cursor.execute(
            'SELECT 1 FROM users WHERE username=? AND password=?',
            (username, hashed_password),
        )
        return cursor.fetchone() is not None
    finally:
        conn.close()


def get_audio_files():
    try:
        return sorted(
            path.name
            for path in MEDIA_DIR.iterdir()
            if path.is_file() and path.suffix.lower() == '.wav'
        )
    except OSError as e:
        print(f"An error occurred while getting audio files: {e}")
        return []


def handle_list_files(client_socket):
    files = get_audio_files()
    print(f"Found {len(files)} audio files.")
    send_message(client_socket, {'ok': True, 'files': files})


def handle_stream_file(client_socket, requested_file):
    # Only allow files that are actually in the media folder listing
    if requested_file not in get_audio_files():
        print(f"File {requested_file} not found")
        send_message(client_socket, {'ok': False, 'error': 'File not found'})
        return

    file_path = MEDIA_DIR / requested_file
    try:
        wav_file = wave.open(str(file_path), 'rb')
    except (wave.Error, OSError) as e:
        print(f"Could not open {requested_file}: {e}")
        send_message(client_socket, {'ok': False, 'error': 'Could not open file'})
        return

    with wav_file:
        channels = wav_file.getnchannels()
        sample_width = wav_file.getsampwidth()
        rate = wav_file.getframerate()
        frames = wav_file.getnframes()

        send_message(client_socket, {
            'ok': True,
            'file': requested_file,
            'channels': channels,
            'sample_width': sample_width,
            'rate': rate,
            'frames': frames,
        })

        print(f"Now streaming {requested_file} to the client.")
        chunks_sent = 0
        while True:
            chunk = wav_file.readframes(STREAM_CHUNK_FRAMES)
            if not chunk:
                break
            client_socket.sendall(chunk)
            chunks_sent += 1

    print(f"Finished streaming {requested_file} ({chunks_sent} chunks).")


def handle_client(client_socket, client_address):
    print(f"Connection from {client_address} established.")
    rfile = client_socket.makefile('rb')
    try:
        login = read_message(rfile)
        if not isinstance(login, dict):
            return

        username = login.get('username')
        password = login.get('password')
        if not isinstance(username, str) or not isinstance(password, str):
            send_message(client_socket, {'ok': False, 'error': 'Invalid login request'})
            return

        if not authenticate_user(username, password):
            print(f"Authentication failed for user '{username}'.")
            send_message(client_socket, {'ok': False, 'error': 'Invalid username or password'})
            return

        print(f"User '{username}' authenticated.")
        send_message(client_socket, {
            'ok': True,
            'message': 'Authentication successful',
        })

        while True:
            request = read_message(rfile)
            if request is None:
                print(f"Client {client_address} disconnected.")
                break
            if not isinstance(request, dict):
                send_message(client_socket, {'ok': False, 'error': 'Invalid request'})
                continue

            action = request.get('action')
            if action == 'list':
                handle_list_files(client_socket)
            elif action == 'stream':
                requested_file = request.get('file')
                if not isinstance(requested_file, str):
                    send_message(client_socket, {'ok': False, 'error': 'Invalid file name'})
                    continue
                handle_stream_file(client_socket, requested_file)
            elif action == 'quit':
                send_message(client_socket, {'ok': True})
                print(f"User '{username}' disconnected.")
                break
            else:
                send_message(client_socket, {'ok': False, 'error': 'Unknown action'})
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
        print(f"Protocol error from {client_address}: {e}")
        try:
            send_message(client_socket, {'ok': False, 'error': 'Invalid message'})
        except OSError:
            pass
    except (ConnectionError, OSError) as e:
        print(f"Connection with {client_address} ended: {e}")
    finally:
        rfile.close()
        client_socket.close()


def main():
    parser = argparse.ArgumentParser(description='Audio streaming server')
    parser.add_argument('--host', default=DEFAULT_HOST)
    parser.add_argument('--port', type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        if os.name != 'nt':
            server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((args.host, args.port))
        server_socket.listen(5)
        print(f"Server listening on {args.host}:{args.port}")
        try:
            while True:
                client_socket, client_address = server_socket.accept()
                handle_client(client_socket, client_address)
        except KeyboardInterrupt:
            print("\nServer shutting down.")


if __name__ == '__main__':
    main()
