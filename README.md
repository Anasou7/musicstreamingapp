# Music Streaming App

A client/server audio streaming app in Python, built in 2024 for a university Distributed Systems assignment. I'm turning the repo into a case study or a blog post if you will for how far llms have come.


Today i decided to test DeepSeek V4.1 Flash 1214 by giving it this app with a simple prompt. 


"Improve this old university assignment, make it look like Spotify", because after we all submitted the assignment our professor told us


"For whoever didn't catch it, in the assignment spec I implied that you need to create a Spotify clone. If your app worked you got a passing grade, if you created a front-end you get 65%, if that front-end was polished you get an 80%, to get 100% you had to match Spotify visually."


I was given this assignment in late 2023, it took me about 140 hours to complete, with over 20 hours spent on fixing a single bug.


I had the help of ChatGPT, it mostly answered my questions and helped me with debugging.


The model ChatGPT gave its free users then was GPT 3.5. It had no reasoning and speculations place the parameters around 20b.


DSV4.1 Flash 1214 on the other hand, scores 52 on Artifical Analysis Intelligence Index and has 763B parameters.


The most amazing part for me is that DeepSeek's work would have gotten me a 100% mark in 2024, for 0.08$.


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
