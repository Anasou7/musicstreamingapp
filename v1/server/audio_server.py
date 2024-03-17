import pickle
import socket
import sqlite3
import os
from hashlib import sha256
import wave
import wave

# Define the server address and port
SERVER_ADDRESS = '127.0.0.1'
SERVER_PORT = 34

# Function to authenticate user credentials
def authenticate_user(username, password):
    conn = sqlite3.connect('C:/v1/database/users.db')
    cursor = conn.cursor()

    # Hash the password to match the hashed password in the database
    hashed_password = sha256(password.encode()).hexdigest()

    # Check if the username and hashed password match any records in the database
    cursor.execute('''
        SELECT * FROM users WHERE username=? AND password=?
    ''', (username, hashed_password))

    user = cursor.fetchone()
    conn.close()

    return user is not None

# Function to retrieve a list of available audio files
def get_audio_files():
    media_folder_path = 'C:/v1/media'
    try:
        audio_files = os.listdir(media_folder_path)
        print(f"Found {len(audio_files)} audio files.")  # Debugging print statement
        return audio_files
    except Exception as e:
        print(f"An error occurred while getting audio files: {e}")
        return []

# Function to handle list_files request
def handle_list_files(client_socket):
    audio_files = get_audio_files()
    files_str = '\n'.join(audio_files)  # Convert the list of filenames into a single string
    client_socket.send(files_str.encode())

# Function to handle WAV file streaming
def handle_wav_file_stream(client_socket, requested_file):
    chunk_size = 1024  # Define the chunk size
    file_path = os.path.join('C:/v1/media', requested_file)
    if os.path.exists(file_path):
        print(f"Now streaming selected file {requested_file} from the client.")  # Modified print statement
        with wave.open(file_path, 'rb') as wav_file:
            # Send audio parameters to the client
            audio_params = wav_file.getparams()
            client_socket.send(pickle.dumps(audio_params))

            # Send 'ready' response to the client
            client_socket.send('ready'.encode())

            # Stream the audio file in chunks
            chunk = wav_file.readframes(chunk_size)
            while chunk:
                client_socket.send(chunk)
                print("Sent a chunk of audio data.")  # Debugging print statement
                chunk = wav_file.readframes(chunk_size)
    else:
        client_socket.send("File not found".encode())

# Create a socket
server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# Bind the socket to the server address and port
server_socket.bind((SERVER_ADDRESS, SERVER_PORT))

# Listen for incoming connections
server_socket.listen(5)

print(f"Server listening on {SERVER_ADDRESS}:{SERVER_PORT}")

while True:
    # Accept incoming connections
    client_socket, client_address = server_socket.accept()
    print(f"Connection from {client_address} established.")

    # Receive username and password from the client
    username = client_socket.recv(1024).decode()
    password = client_socket.recv(1024).decode()

    # Authenticate user
    authenticated = authenticate_user(username, password)

    if authenticated:
        print(f"User '{username}' authenticated.")
        # Send authentication success message to the client
        client_socket.send("Authentication successful".encode())

        while True:
        # Receive a request from the client
            request = client_socket.recv(1024).decode()
            print(f"Received request: {request}")  # Debugging print statement

            if request == 'list_files':
                handle_list_files(client_socket)

            elif request == 'stream_file':
                print("Received 'stream_file' request")  # Debugging print statement

                # Get the requested file name from the client
                requested_file = client_socket.recv(1024).decode()
                print(f"Received file request for: {requested_file}")  # Debugging print statement

                # Check if the requested file exists
                file_path = os.path.join('C:/v1/media', requested_file)
                if os.path.isfile(file_path):
                    client_socket.send('ready'.encode())
                    print(f"Now streaming {requested_file} from the client")
                    handle_wav_file_stream(client_socket, requested_file)
                else:
                    print(f"File {requested_file} not found")