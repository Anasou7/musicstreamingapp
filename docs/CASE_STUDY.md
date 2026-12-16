# Case study: a 2024 university project, revisited with DeepSeek

In early 2024 I built a music streaming app for a Distributed Systems assignment (6CC505): a Python server and a terminal client talking over raw sockets. I later handed that code to DeepSeek to see what it would do with it. This is the comparison, including what it got wrong.

- **Before:** my code, as uploaded on 17 March 2024 (commit `7942443`), with screenshots from [the assignment write-up](../Instructions%20and%20Information.pdf).
- **After:** DeepSeek's changes, left exactly as it produced them.

Both versions were run and checked on 16 December 2026 on Windows 11 with Python 3.14, with help from Claude Code. Audio output was captured by a stand-in for PyAudio, so the bytes were compared but nothing was listened to.

## At a glance

| | Before | After |
| --- | --- | --- |
| Interface | Terminal | Terminal and a web player |
| Server | 121 lines | 194 lines |
| Client | 111 lines | 181 lines |
| Database script | 35 lines | 51 lines |
| Web front-end | none | 2,254 lines (Python, HTML, CSS, JavaScript) |
| Location | Had to live in `C:\v1` | Runs from any folder |
| Protocol | Unframed strings and `pickle` | Newline-delimited JSON |

## What it looked like

### Logging in

| Before | After |
| --- | --- |
| ![Terminal prompt for a username](before/login.png) | ![Web login screen](after/login.png) |

### Browsing

| Before | After |
| --- | --- |
| ![Numbered list of WAV files in the terminal](before/library.png) | ![Web library with a sidebar and two track cards](after/library.png) |

### Playing

| Before | After |
| --- | --- |
| ![Terminal reporting that playback is starting](before/playback.png) | ![Web player with Track 1 playing](after/playback.png) |

The server side, as it ran in 2024:

![Server log of a login, a file list and a stream request](before/server.png)

## What DeepSeek fixed

Some of these are bigger than the new interface.

| Problem in the original | Evidence | After |
| --- | --- | --- |
| Extra bytes were played as audio. The server sent pickled WAV settings before the sound, and the client fed them to the speaker. | Run: 629,418 bytes played for a 629,336-byte track. The extra 82 came first. | Playback matches the file byte for byte. |
| The client never finished a song. It waited for the connection to close, and the server kept it open. | Run: still waiting 8 seconds after a track under 4 seconds long. "File transfer complete." never printed. | Prints "Finished playing" and returns to the list. |
| The server span forever after a client left. | Run: 254,933 log lines in one second. | Ends the connection cleanly. |
| Only worked from `C:\v1`. | Code and write-up. | Paths are relative to the project. |
| Running the database script again added the users again. | Code. | Existing users are skipped. |
| A requested file name was not limited to the media folder. | Code. | Only files in the media listing are served. The web player rejected a path traversal attempt. |

## What it missed

**Seeking does not work.** The player has a seek bar, and DeepSeek's README and images advertise seeking. Dragging it sends the track back to the start: at 70% the position went from 1.15 s to 0.05 s. The browser reports nothing as seekable, and the web server ignores `Range` requests.

**The server still handles one client at a time.** This was true in 2024 and is still true. With a second client logged in and idle, a web login failed after 10 seconds with "Cannot reach the audio server. Is audio_server.py running?". The server was running. A terminal client sitting at its menu is enough to cause this.

**Password handling did not move on.** Passwords are still stored as unsalted SHA-256. The web server also keeps each logged-in user's plain password in memory, to log in to the audio server again for every request.

**No tests** were added.

## What DeepSeek said it did

DeepSeek also wrote [its own README](deepseek/README.md) and four before/after images. They are kept unedited apart from image paths. Two things to know when reading them:

- The "before" terminal panels are recreations, not screenshots. One shows "File transfer complete.", which the original never printed.
- The "after" shots cut off the bottom of the player bar.

<details>
<summary>DeepSeek's before/after images</summary>

![Overview](deepseek/00-overview.png)
![Login](deepseek/01-login.png)
![Library](deepseek/02-library.png)
![Playback](deepseek/03-playback.png)

</details>

## Verdict

DeepSeek turned a fragile two-script assignment into something that looks like a product, and fixed real bugs along the way, including ones visible only when the program runs. It also shipped a seek bar that does not seek and left the server's biggest limitation in place, then described the result without mentioning either. The leap is real. So is the need to check it.

## Not tested

Sound through real speakers, the volume, shuffle and repeat controls, mobile layouts, and browsers other than Chromium-based headless.
