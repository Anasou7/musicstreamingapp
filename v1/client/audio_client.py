import argparse
import getpass
import json
import socket
import sys

DEFAULT_HOST = '127.0.0.1'
DEFAULT_PORT = 34

MAX_LINE_BYTES = 64 * 1024
PLAY_CHUNK_BYTES = 4096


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


def play_audio(rfile, header):
    """Read the PCM payload for one file from rfile and play it."""
    try:
        import pyaudio
    except ImportError:
        print("PyAudio is not installed. Install it with: pip install pyaudio")
        return False

    formats = {
        1: pyaudio.paUInt8,
        2: pyaudio.paInt16,
        3: pyaudio.paInt24,
        4: pyaudio.paInt32,
    }
    audio_format = formats.get(header['sample_width'])
    if audio_format is None:
        print(f"Unsupported sample width: {header['sample_width']} bytes")
        return False

    total_bytes = header['frames'] * header['sample_width'] * header['channels']
    audio = pyaudio.PyAudio()
    stream = None
    try:
        stream = audio.open(
            format=audio_format,
            channels=header['channels'],
            rate=header['rate'],
            output=True,
        )
        remaining = total_bytes
        while remaining > 0:
            chunk = rfile.read(min(PLAY_CHUNK_BYTES, remaining))
            if not chunk:
                print("\nConnection lost while streaming.")
                return False
            stream.write(chunk)
            remaining -= len(chunk)
    finally:
        if stream is not None:
            stream.stop_stream()
            stream.close()
        audio.terminate()
    return True


def main():
    parser = argparse.ArgumentParser(description='Audio streaming client')
    parser.add_argument('--host', default=DEFAULT_HOST)
    parser.add_argument('--port', type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client_socket.connect((args.host, args.port))
        print(f"Connected to {args.host}:{args.port}")

        rfile = client_socket.makefile('rb')
        try:
            username = input("Enter username: ")
            if sys.stdin.isatty():
                password = getpass.getpass("Enter password: ")
            else:
                password = input("Enter password: ")

            send_message(client_socket, {'username': username, 'password': password})
            response = read_message(rfile)
            if response is None:
                print("Server closed the connection.")
                return
            if not response.get('ok'):
                print(f"Authentication failed: {response.get('error', 'unknown error')}")
                return
            print(f"Received authentication result: {response.get('message', 'Authentication successful')}")

            while True:
                send_message(client_socket, {'action': 'list'})
                response = read_message(rfile)
                if response is None:
                    print("Server closed the connection.")
                    return
                if not response.get('ok'):
                    print(f"Error: {response.get('error', 'unknown error')}")
                    return

                files = response.get('files', [])
                if not files:
                    print("No audio files are available on the server.")
                    return

                print("Available audio files:")
                for idx, file_name in enumerate(files, start=1):
                    print(f"{idx}. {file_name}")

                try:
                    choice = input("Enter the number of the file to stream (0 to exit): ").strip()
                except EOFError:
                    print()
                    choice = '0'

                if choice == '0':
                    send_message(client_socket, {'action': 'quit'})
                    try:
                        read_message(rfile)
                    except (OSError, ValueError):
                        pass
                    print("Goodbye.")
                    return

                try:
                    file_number = int(choice)
                except ValueError:
                    print("Invalid input. Please enter a number.")
                    continue
                if not 1 <= file_number <= len(files):
                    print("Invalid choice. Please enter a number within the given range.")
                    continue

                selected_file = files[file_number - 1]
                print(f"You've chosen to stream: {selected_file}")
                send_message(client_socket, {'action': 'stream', 'file': selected_file})

                header = read_message(rfile)
                if header is None:
                    print("Server closed the connection.")
                    return
                if not header.get('ok'):
                    print(f"Error: {header.get('error', 'unknown error')}")
                    continue

                print("Server ready to stream. Starting audio playback...")
                if not play_audio(rfile, header):
                    return
                print(f"\nFinished playing {selected_file}.")
        finally:
            rfile.close()

    except socket.gaierror as e:
        print(f"Could not resolve server address: {e}")
    except ConnectionRefusedError:
        print(f"Connection refused. Is the server running on {args.host}:{args.port}?")
    except (ConnectionError, OSError) as e:
        print(f"Connection error: {e}")
    except (json.JSONDecodeError, ValueError) as e:
        print(f"Protocol error: {e}")
    except KeyboardInterrupt:
        print("\nInterrupted.")
    finally:
        client_socket.close()


if __name__ == '__main__':
    main()
