# Music Streaming App

A simple client/server audio streaming application written in Python with sockets. This project was created for a university assignment (Distributed Systems), and now includes a Spotify-style web front-end.

## Structure

```
v1/
  server/audio_server.py      # Authenticates clients and streams WAV files
  client/audio_client.py      # CLI client that logs in, lists files and plays audio
  web/web_app.py              # Web server that proxies the socket server to the browser
  web/static/                 # Spotify-style front-end (HTML/CSS/JS)
  database/database_script.py # Creates/updates users.db with sample accounts
  database/users.db           # SQLite user database (SHA-256 hashed passwords)
  media/                      # WAV files available for streaming
```

All paths are resolved relative to the `v1` folder, so the project can be placed anywhere.

## Before & After

![Before and after overview](00-overview.png)

| Login | Browsing the library | Playback |
| --- | --- | --- |
| ![Login before and after](01-login.png) | ![Library before and after](02-library.png) | ![Playback before and after](03-playback.png) |

The "before" panels recreate the original terminal client/server output; the "after" panels are screenshots of the new web UI.

## Requirements

- Python 3
- PyAudio (CLI client only, for audio playback): `pip install -r requirements.txt`

The server, web front-end and web backend use only the standard library.

## Usage

### Web front-end (Spotify-style UI)

1. (Optional) Initialise/seed the database:
   ```
   python v1/database/database_script.py
   ```
2. Start the audio server:
   ```
   python v1/server/audio_server.py
   ```
3. Start the web front-end in another terminal:
   ```
   python v1/web/web_app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser and log in (e.g. `user1` / `1234`).

The web backend talks to the TCP audio server for login, track listing and streaming, then plays the streamed WAV audio in the browser.

### CLI client

1. Start the server: `python v1/server/audio_server.py`
2. Start the client: `python v1/client/audio_client.py`

All scripts accept `--host` and `--port` options. The web app also accepts `--audio-host` and `--audio-port` to point at a different audio server.

### Accounts

| Username | Password |
| -------- | -------- |
| user1    | 1234     |
| user2    | abcd     |
| user3    | test     |

The CLI client lets you pick a WAV file, streams and plays it, and then returns to the file list so you can choose another (or `0` to exit). The web UI provides a login screen, home/search views, sidebar library, and a bottom player with play/pause, previous/next, seek, shuffle, repeat, volume and logout.

## Protocol

TCP connection with newline-delimited JSON control messages. After an approved `stream` request the server sends the raw PCM frames of the WAV file (length is derived from the `frames`, `channels` and `sample_width` fields in the stream response).
