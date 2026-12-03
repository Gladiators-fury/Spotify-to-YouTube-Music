
# Spotify to YouTube Music Transfer

A Python-based command-line application that transfers Spotify
liked songs to YouTube Music while preserving the user's
existing music library.

The application uses fuzzy string matching, artist alias
recognition, duration comparison and manual verification
to identify corresponding songs across both platforms.

## Features

- Spotify OAuth authentication
- YouTube Music browser authentication
- Automatic extraction of Spotify liked songs
- Fuzzy title and artist matching
- Song duration comparison
- Multilingual and Japanese artist alias matching
- Fallback matching for difficult tracks
- Manual song verification
- Duplicate like detection
- Dry-run preview
- Add-only song transfer
- Checkpoint-based recovery
- Matching cache synchronization
- CSV transfer reports
- Interactive command-line menu

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Core programming language |
| Spotipy | Spotify API integration |
| ytmusicapi | YouTube Music integration |
| RapidFuzz | Fuzzy string matching |
| Pandas | Data processing and CSV management |
| python-dotenv | Environment configuration |
| Requests | Network exception handling |
| tqdm | Progress visualization |

## System Workflow

```mermaid
flowchart TD
    A[Spotify Liked Songs] --> B[Export Songs]
    B --> C[Primary Matching]
    C --> D{Reliable Match?}
    D -->|Yes| E[Matched Songs]
    D -->|No| F[Fallback Matching]
    F --> G{Reliable Match?}
    G -->|Yes| E
    G -->|No| H[Manual Verification]
    H --> E
    E --> I[Existing Like Detection]
    I --> J[Dry Run Preview]
    J --> K[User Confirmation]
    K --> L[Add New Likes]
    L --> M[Transfer Report]
```

## Matching Algorithm

The application calculates a weighted similarity score
using three major parameters:

- Title similarity: 55%
- Artist similarity: 35%
- Duration similarity: 10%

Final Score:

```
Score = 0.55 * Title Score
      + 0.35 * Artist Score
      + 0.10 * Duration Score
```

The default matching threshold is 90 out of 100.

Additional validation includes:

- Unicode text normalization
- Featured artist handling
- Artist alias recognition
- Multilingual title comparison
- Version and remix filtering
- Duration tolerance checks

Songs that cannot be matched reliably are retained
for fallback matching or manual verification.

## Project Structure

```
TransferPlaylist/
├── main.py
├── config.py
├── spotify_export.py
├── youtube_import.py
├── song_matcher.py
├── fallback_matcher.py
├── manual_matcher.py
├── manual_override.py
├── transfer_songs.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
├── auth/
└── data/
```

The authentication and data directories are created
automatically and excluded from version control.

## Installation

### Prerequisites

- Python 3.11
- Spotify account
- Spotify Developer application
- YouTube Music account
- Internet connection

### Create a virtual environment

```powershell
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### Install dependencies

```powershell
pip install -r requirements.txt
```

## Spotify Configuration

Create an application through the Spotify Developer Dashboard:

https://developer.spotify.com/dashboard

Copy `.env.example` to `.env`.

```powershell
Copy-Item .env.example .env
```

Configure the following environment variables:

```env
SPOTIFY_CLIENT_ID=your_client_id
SPOTIFY_CLIENT_SECRET=your_client_secret
SPOTIFY_REDIRECT_URI=http://127.0.0.1:8888/callback
```

Register the same redirect URI in the Spotify application
settings.

The application requests read-only access to the Spotify
saved music library.

## YouTube Music Configuration

Configure browser authentication using the ytmusicapi
browser authentication instructions:

https://ytmusicapi.readthedocs.io/

Save the generated authentication configuration as:

```
auth/browser.json
```

Never share or commit browser authentication headers,
cookies or access tokens.

## Running the Application

```powershell
python -X utf8 main.py
```

The application provides the following menu:

```
1. Export Spotify liked songs
2. Perform automatic song matching
3. Perform fallback matching
4. Search unmatched songs manually
5. Apply manual matches
6. Check existing YouTube Music likes
7. Preview song transfer (Dry Run)
8. Execute actual song transfer
9. View project statistics
0. Exit
```

Always export the latest Spotify library before beginning
a new transfer.

Interactive manual matching allows users to enter
YouTube Music URLs or video IDs, retrieve song metadata,
compare durations and confirm matches without
modifying the source code.

## Experimental Results

The application was tested using a personal Spotify
library containing 84 liked songs.

| Metric | Result |
|---|---:|
| Spotify liked songs | 84 |
| Primary automatic matches | 57 |
| Fallback matches | 20 |
| Manually approved matches | 4 |
| Total matched songs | 81 |
| Unmatched songs | 3 |
| Matching rate | 96.43% |
| Previously liked tracks skipped | 26 |
| New songs transferred | 55 |
| Matched tracks verified as liked | 81 |
| Songs removed by the application | 0 |

The final dry-run test detected all 81 matched songs
as already liked, with zero additional transfers required.

These results represent a single test dataset and are
not a guarantee of matching accuracy for other libraries.

## Safety Mechanisms

- Dry-run mode enabled by default
- Explicit confirmation before live transfers
- Existing liked video ID detection
- Secondary individual song rating verification
- Duplicate video ID prevention
- Request delays
- Error handling
- Local CSV reporting
- Stale matching record filtering

The application sends explicit LIKE requests only.
It does not issue unlike or playlist deletion requests
and does not modify the Spotify library.

## Known Limitations

- Some songs may not be available on YouTube Music.
- Translated titles and artist credits may require manual review.
- Different uploads of the same recording may have different IDs.
- YouTube Music API responses may omit existing liked tracks.
- Individual rating information may be inaccurate.
- Previously disliked tracks may become liked during transfer.
- - Manual matching requires user verification of song metadata.
- Matching accuracy depends on available metadata.
- ytmusicapi is an unofficial API and may be affected by
  platform changes.

## Future Improvements

- Graphical user interface
- Album-based matching
- Improved multilingual title normalization
- Audio fingerprint-based matching
- Automated testing
- Support for additional music streaming platforms

## Security

The following files must never be committed:

- `.env`
- `auth/browser.json`
- `auth/spotify_token.json`
- Personal music CSV files
- Authentication cookies and tokens

## Disclaimer

This is an independent educational and personal
automation project. It is not affiliated with Spotify,
YouTube Music or Google.

Users are responsible for complying with the applicable
platform terms of service.
