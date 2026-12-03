import sys
sys.stdout.reconfigure(encoding="utf-8")
import re
import requests

import unicodedata
import time
import pandas as pd

from rapidfuzz import fuzz
from config import (
    MATCH_THRESHOLD,
    SPOTIFY_SONGS_FILE,
    MATCHED_SONGS_FILE,
    UNMATCHED_SONGS_FILE,
    REQUEST_DELAY
)
from youtube_import import authenticate_youtube


def normalize_text(text):
    """Normalize text while preserving international characters."""

    if pd.isna(text):
        return ""

    text = unicodedata.normalize("NFKC", str(text))
    text = text.casefold()

    text = "".join(
        char if char.isalnum() else " "
        for char in text
    )

    return " ".join(text.split())


def extract_title_variants(title):
    """Extract original and alternative song titles."""

    title = unicodedata.normalize("NFKC", str(title))

    variants = [title]

    # Split bilingual and alternative titles
    parts = re.split(
        r"\s+[-–—|/]\s+",
        title
    )

    variants.extend(parts)

    # Normalize and remove duplicates
    variants = [
        normalize_text(part)
        for part in variants
        if part.strip()
    ]

    return list(dict.fromkeys(variants))


def calculate_title_score(title1, title2):
    """Compare full titles and alternative title variants."""

    variants1 = extract_title_variants(title1)
    variants2 = extract_title_variants(title2)

    best_score = 0

    for text1 in variants1:

        for text2 in variants2:

            score = max(
                fuzz.ratio(text1, text2),
                fuzz.token_sort_ratio(text1, text2)
            )

            best_score = max(best_score, score)

    return best_score


def calculate_artist_score(spotify_artist, youtube_artists):
    """Compare artists individually instead of full strings."""

    spotify_artists = [
        normalize_text(artist)
        for artist in spotify_artist.split(",")
        if artist.strip()
    ]

    youtube_artists = [
        normalize_text(artist.get("name", ""))
        for artist in youtube_artists
        if artist.get("name")
    ]

    if not spotify_artists or not youtube_artists:
        return 0

    scores = []

    for spotify_name in spotify_artists:

        best = max(
            fuzz.ratio(spotify_name, youtube_name)
            for youtube_name in youtube_artists
        )

        scores.append(best)

    # Prioritize the primary artist
    primary_score = scores[0]

    # Average similarity across all Spotify artists
    average_score = sum(scores) / len(scores)

    return (
        0.80 * primary_score
        + 0.20 * average_score
    )


def calculate_duration_score(spotify_ms, youtube_seconds):
    """Compare song durations."""

    if pd.isna(spotify_ms) or not youtube_seconds:
        return 0

    spotify_seconds = float(spotify_ms) / 1000

    difference = abs(
        spotify_seconds - float(youtube_seconds)
    )

    if difference <= 2:
        return 100

    if difference <= 5:
        return 95

    if difference <= 10:
        return 80

    if difference <= 15:
        return 60

    return 0


def check_version(spotify_title, youtube_title):
    """Reject unwanted covers, remixes and alternate versions."""

    spotify_title = normalize_text(spotify_title)
    youtube_title = normalize_text(youtube_title)

    version_keywords = [
        "remix",
        "cover",
        "instrumental",
        "karaoke",
        "sped up",
        "slowed",
        "nightcore",
        "live",
        "acoustic",
        "extended"
    ]

    spotify_words = f" {spotify_title} "
    youtube_words = f" {youtube_title} "

    for keyword in version_keywords:

        marker = f" {keyword} "

        if marker in youtube_words and marker not in spotify_words:
            return False

    return True

def safe_search(yt, query, max_retries=3):
    """Search YouTube Music with automatic retry."""

    for attempt in range(1, max_retries + 1):

        try:
            results = yt.search(
                query,
                filter="songs",
                limit=20
            )

            return results

        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout
        ):

            print(
                f"Connection error. "
                f"Attempt {attempt}/{max_retries}"
            )

            if attempt == max_retries:
                raise

            wait_time = 5 * (2 ** (attempt - 1))

            print(f"Retrying in {wait_time} seconds...")

            time.sleep(wait_time)

def find_best_match(yt, spotify_song):
    """Find the most reliable YouTube Music match."""

    title = str(spotify_song["title"])
    artist = str(spotify_song["artist"])
    duration = spotify_song["duration_ms"]

    primary_artist = artist.split(",")[0].strip()

    # Multiple search strategies
    queries = [
        f"{title} {artist}",
        f"{title} {primary_artist}",
        title
    ]

    # Remove duplicate queries
    queries = list(dict.fromkeys(queries))

    best_match = None
    best_score = 0

    checked_videos = set()

    for query in queries:

        print("\n" + "=" * 60)
        print(f"Searching: {query}")

        results = safe_search(yt, query)

        print(f"Search results found: {len(results)}")

        if not results:
            print("No search results returned.")
            continue

        for result in results:

            video_id = result.get("videoId")

            if not video_id:
                continue

            if video_id in checked_videos:
                continue

            checked_videos.add(video_id)

            yt_title = result.get("title", "")
            yt_artists = result.get("artists", [])
            yt_duration = result.get("duration_seconds")

            # Reject unwanted song versions
            if not check_version(title, yt_title):
                continue

            title_score = calculate_title_score(
                title,
                yt_title
            )

            artist_score = calculate_artist_score(
                artist,
                yt_artists
            )

            duration_score = calculate_duration_score(
                duration,
                yt_duration
            )

            # Calculate weighted similarity
            final_score = (
                0.55 * title_score
                + 0.35 * artist_score
                + 0.10 * duration_score
            )
            print("\nCandidate:", yt_title)
            print("Artists:", ", ".join(
                item.get("name", "")
                for item in yt_artists
            ))
            

            # Minimum safety requirements
            if title_score < 85:
                print("REJECTED: Title mismatch")
                continue

            if artist_score < 80:
                print("REJECTED: Artist mismatch")
                continue

            if duration_score < 80:
                print("REJECTED: Duration mismatch")
                continue

            if final_score < MATCH_THRESHOLD:
                print("REJECTED: Low overall score")
                continue

            print("ACCEPTED: Valid candidate")

            if final_score > best_score:

                best_score = final_score

                best_match = {
                    "video_id": video_id,
                    "title": yt_title,
                    "artist": ", ".join(
                        item.get("name", "")
                        for item in yt_artists
                    ),
                    "duration_seconds": yt_duration,
                    "title_score": round(title_score, 2),
                    "artist_score": round(artist_score, 2),
                    "duration_score": duration_score,
                    "score": round(final_score, 2)
                }

        # Stop early if a very strong match is found
        if best_score >= 98:
            break

        time.sleep(2)

    if best_score >= MATCH_THRESHOLD:
        return best_match

    return None

def load_checkpoint(file_path):
    """Load previously saved matching results."""

    if file_path.exists() and file_path.stat().st_size > 0:

        return pd.read_csv(
            file_path,
            keep_default_na=False,
            dtype={"spotify_id": str}
        )

    return pd.DataFrame()


def save_checkpoint(record, file_path):
    """Save a song result immediately."""

    df = pd.DataFrame([record])

    write_header = (
        not file_path.exists()
        or file_path.stat().st_size == 0
    )

    df.to_csv(
        file_path,
        mode="a",
        header=write_header,
        index=False,
        encoding="utf-8"
    )

def test_song_matching():
    """Match Spotify songs with checkpoint saving."""

    print("Connecting to YouTube Music...")

    yt = authenticate_youtube()

    df = pd.read_csv(
        SPOTIFY_SONGS_FILE,
        dtype={"spotify_id": str}
    )

    # Load previously saved results
    matched_df = load_checkpoint(MATCHED_SONGS_FILE)
    unmatched_df = load_checkpoint(UNMATCHED_SONGS_FILE)

    processed_ids = set()

    if not matched_df.empty:
        processed_ids.update(
            matched_df["spotify_id"].astype(str)
        )

    if not unmatched_df.empty:
        processed_ids.update(
            unmatched_df["spotify_id"].astype(str)
        )

    matched = len(matched_df)
    unmatched = len(unmatched_df)
    failed = 0
    skipped = 0

    total = len(df)

    print(f"\nTotal Spotify songs: {total}")
    print(f"Previously matched: {matched}")
    print(f"Previously unmatched: {unmatched}")
    print("\nStarting song matching...\n")

    for index, song in df.iterrows():

        spotify_id = str(song["spotify_id"])

        # Skip previously processed songs
        if spotify_id in processed_ids:

            skipped += 1

            print(
                f"[{index + 1}/{total}] "
                f"SKIPPED: {song['title']}"
            )

            continue

        print(f"\n[{index + 1}/{total}]")
        print(f"Spotify Title: {song['title']}")
        print(f"Spotify Artist: {song['artist']}")

        try:
            match = find_best_match(yt, song)

        except requests.exceptions.RequestException:

            print("Status: CONNECTION FAILED")

            failed += 1

            time.sleep(15)

            continue

        # Common Spotify song information
        record = {
            "spotify_id": spotify_id,
            "spotify_title": song["title"],
            "spotify_artist": song["artist"],
            "spotify_album": song["album"],
            "spotify_duration_ms": song["duration_ms"]
        }

        if match:

            record.update({
                "youtube_video_id": match["video_id"],
                "youtube_title": match["title"],
                "youtube_artist": match["artist"],
                "youtube_duration_seconds":
                    match["duration_seconds"],
                "title_score": match["title_score"],
                "artist_score": match["artist_score"],
                "duration_score": match["duration_score"],
                "final_score": match["score"]
            })

            save_checkpoint(
                record,
                MATCHED_SONGS_FILE
            )

            matched += 1

            print(f"YouTube: {match['title']}")
            print(f"Artist: {match['artist']}")
            print(f"Score: {match['score']}/100")
            print("Status: MATCHED AND SAVED")

        else:

            record["reason"] = "NO RELIABLE MATCH"

            save_checkpoint(
                record,
                UNMATCHED_SONGS_FILE
            )

            unmatched += 1

            print("Status: UNMATCHED AND SAVED")

        processed_ids.add(spotify_id)

        print("-" * 60)

        time.sleep(REQUEST_DELAY)

    print("\n" + "=" * 60)
    print("FINAL MATCHING SUMMARY")
    print("=" * 60)

    print(f"Total Spotify songs: {total}")
    print(f"Matched songs: {matched}")
    print(f"Unmatched songs: {unmatched}")
    print(f"Failed searches this run: {failed}")
    print(f"Previously processed: {skipped}")

    if total:
        print(
            f"Matching rate: "
            f"{matched / total * 100:.2f}%"
        )

    print("\nSongs added: 0")
    print("Songs removed: 0")

    print(f"\nMatched results: {MATCHED_SONGS_FILE}")
    print(f"Unmatched results: {UNMATCHED_SONGS_FILE}")

    print("\nMatching process completed!")


if __name__ == "__main__":
    test_song_matching()