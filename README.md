# Music Streaming App

A client/server audio streaming app in Python, built in 2024 for a university Distributed Systems assignment and later reworked with DeepSeek, which added a web player.

**[Read the before and after case study](docs/CASE_STUDY.md)**

| 2024 | With DeepSeek |
| --- | --- |
| ![The original terminal client](docs/before/library.png) | ![The web player](docs/after/library.png) |

## Run it

You need Python 3.9 or newer. The server and web player use only the standard library.

Start the audio server:

```
python v1/server/audio_server.py
```

Then, in a second terminal, start the web player:

```
python v1/web/web_app.py
```

Open `http://127.0.0.1:5000` and log in as `user1` / `1234`.

### Terminal client

The terminal client needs PyAudio to play sound:

```
pip install -r requirements.txt
```

```
python v1/client/audio_client.py
```

### Options

All three programs accept `--host` and `--port`. The web player also accepts `--audio-host` and `--audio-port`.

### Demo accounts

| Username | Password |
| -------- | -------- |
| user1    | 1234     |
| user2    | abcd     |
| user3    | test     |

`python v1/database/database_script.py` recreates any that are missing.

## Known limitations

- The audio server handles one client at a time. Exit the terminal client before using the web player.
- The seek bar restarts the track instead of seeking.
- Demo-grade security: unsalted password hashes and no encryption. Keep it on your own machine.

## Layout

```
v1/server/     TCP server: logs users in and streams WAV files
v1/client/     Terminal client
v1/web/        Web player, which talks to the TCP server
v1/database/   SQLite user database and seed script
v1/media/      WAV files to stream
docs/          Case study and screenshots
```

## Protocol

Control messages are newline-delimited JSON over TCP. After an accepted `stream` request the server sends raw PCM frames; the length is `frames × channels × sample_width`.

The [original assignment write-up](Instructions%20and%20Information.pdf) describes the 2024 version and no longer matches the code.
