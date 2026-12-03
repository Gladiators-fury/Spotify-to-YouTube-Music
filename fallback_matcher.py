import re
import time
import unicodedata
import pandas as pd
import requests

from rapidfuzz import fuzz

from config import (
    MATCHED_SONGS_FILE,
    UNMATCHED_SONGS_FILE,
    FALLBACK_MATCH_THRESHOLD,
    FALLBACK_SEARCH_LIMIT,
    REQUEST_DELAY
)

from youtube_import import authenticate_youtube

from song_matcher import (
    normalize_text,
    calculate_title_score,
    calculate_duration_score,
    check_version,
    load_checkpoint,
    save_checkpoint
)


# Known alternative artist names
ARTIST_ALIASES = {
    "電音部": ["Denonbu", "DEN-ON-BU"],
    "苺りなはむ": ["ICHIGORINAHAMU", "rinahamu"],
    "初音ミク": ["Hatsune Miku"],
    "中村さんそ": ["Nakamura Sanso", "Sanso Nakamura"],
    "八王子P": ["Hachioji P"],
    "雄之助": ["Yunosuke"],
    "フロクロ": ["Frog96"],
    "りむる": ["Reml"]
}


def remove_featured_artists(title):
    """Remove featured artist credits from song titles."""

    title = unicodedata.normalize("NFKC", str(title))

    title = re.sub(
        r"\(\s*(?:feat\.?|ft\.?|featuring)\s+.*$",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$",
        "",
        title,
        flags=re.IGNORECASE
    )

    return title.strip()


def expand_artist_aliases(artist):
    """Return original and alternative artist names."""

    names = {normalize_text(artist)}

    for original, aliases in ARTIST_ALIASES.items():

        group = [original] + aliases

        normalized_group = {
            normalize_text(name)
            for name in group
        }

        if normalize_text(artist) in normalized_group:
            names.update(normalized_group)

    return names


def calculate_fallback_title_score(title1, title2):
    """Compare titles with and without featured artists."""

    original_score = calculate_title_score(
        title1,
        title2
    )

    cleaned_score = calculate_title_score(
        remove_featured_artists(title1),
        remove_featured_artists(title2)
    )

    return max(original_score, cleaned_score)

def calculate_fallback_artist_score(
    spotify_artist,
    youtube_artists
):
    """Compare individual artists and their alternative names."""

    spotify_names = [
        name.strip()
        for name in str(spotify_artist).split(",")
        if name.strip()
    ]

    youtube_names = [
        artist.get("name", "")
        for artist in youtube_artists
        if artist.get("name")
    ]

    if not spotify_names or not youtube_names:
        return 0

    spotify_aliases = set()
    youtube_aliases = set()

    # Expand Spotify artist names
    for artist in spotify_names:
        spotify_aliases.update(
            expand_artist_aliases(artist)
        )

    # Expand YouTube Music artist names
    for artist in youtube_names:
        youtube_aliases.update(
            expand_artist_aliases(artist)
        )

    spotify_aliases.discard("")
    youtube_aliases.discard("")

    if not spotify_aliases or not youtube_aliases:
        return 0

    # Check for an exact artist or alias match
    if spotify_aliases.intersection(youtube_aliases):
        return 100

    # Compare alternative artist names
    best_score = 0

    for spotify_name in spotify_aliases:

        for youtube_name in youtube_aliases:

            score = fuzz.ratio(
                spotify_name,
                youtube_name
            )

            best_score = max(best_score, score)

    return best_score

def find_fallback_match(yt, spotify_song):
    """Search for songs rejected by the primary matcher."""

    title = str(spotify_song["spotify_title"])
    artist = str(spotify_song["spotify_artist"])
    duration = spotify_song["spotify_duration_ms"]

    clean_title = remove_featured_artists(title)

    artist_names = [
        name.strip()
        for name in artist.split(",")
        if name.strip()
    ]

    # Build alternative search queries
    queries = [f"{title} {artist}"]

    for name in artist_names[:3]:

        queries.append(f"{clean_title} {name}")

        for alias in sorted(expand_artist_aliases(name)):

            if alias:
                queries.append(f"{clean_title} {alias}")

    queries.append(clean_title)

    # Remove duplicate queries
    queries = list(dict.fromkeys(queries))

    best_match = None
    best_score = 0

    checked_videos = set()

    # Search official songs first, then music videos
    for search_filter in ["songs", "videos"]:

        for query in queries:

            print(f"Searching [{search_filter}]: {query}")

            results = None

            # Automatic network retry
            for attempt in range(3):

                try:
                    results = yt.search(
                        query,
                        filter=search_filter,
                        limit=FALLBACK_SEARCH_LIMIT
                    )

                    break

                except (
                    requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout
                ):

                    if attempt == 2:
                        raise

                    wait_time = 5 * (2 ** attempt)

                    print(
                        f"Connection failed. "
                        f"Retrying in {wait_time}s..."
                    )

                    time.sleep(wait_time)

            for result in results or []:

                video_id = result.get("videoId")

                if not video_id:
                    continue

                if video_id in checked_videos:
                    continue

                checked_videos.add(video_id)

                yt_title = result.get("title", "")
                yt_artists = result.get("artists") or []
                yt_duration = result.get("duration_seconds")

                # Reject unwanted alternate versions
                if not check_version(title, yt_title):
                    continue

                if not check_version(yt_title, title):
                    continue

                title_score = calculate_fallback_title_score(
                    title,
                    yt_title
                )

                artist_score = calculate_fallback_artist_score(
                    artist,
                    yt_artists
                )

                duration_score = calculate_duration_score(
                    duration,
                    yt_duration
                )

                final_score = (
                    0.55 * title_score
                    + 0.35 * artist_score
                    + 0.10 * duration_score
                )

                # Strict fallback matching requirements
                if title_score < 90:
                    continue

                if artist_score < 90:
                    continue

                if duration_score < 80:
                    continue

                if final_score < FALLBACK_MATCH_THRESHOLD:
                    continue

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

            time.sleep(REQUEST_DELAY)

            # Stop searching if a strong match is found
            if best_score >= 98:
                return best_match

        # Prefer official songs over music videos
        if best_match is not None:
            return best_match

    return best_match

def process_unmatched_songs():
    """Process songs rejected by the primary matcher."""

    print("Connecting to YouTube Music...")

    yt = authenticate_youtube()

    unmatched_df = load_checkpoint(UNMATCHED_SONGS_FILE)
    matched_df = load_checkpoint(MATCHED_SONGS_FILE)

    if unmatched_df.empty:
        print("No unmatched songs remaining!")
        return

    # Protect previously matched songs
    matched_ids = set()

    if not matched_df.empty:
        matched_ids = set(
            matched_df["spotify_id"].astype(str)
        )

    total = len(unmatched_df)

    recovered = 0
    failed = 0
    skipped = 0

    remaining_songs = []

    print(f"\nUnmatched songs to process: {total}")
    print("Starting fallback matching...\n")

    for index, song in unmatched_df.iterrows():

        spotify_id = str(song["spotify_id"])

        print("\n" + "=" * 60)
        print(f"[{index + 1}/{total}]")
        print(f"Spotify Title: {song['spotify_title']}")
        print(f"Spotify Artist: {song['spotify_artist']}")

        # Skip songs already saved as matched
        if spotify_id in matched_ids:

            print("Status: ALREADY MATCHED")
            skipped += 1

            continue

        try:

            match = find_fallback_match(yt, song)

        except requests.exceptions.RequestException:

            print("Status: CONNECTION FAILED")

            remaining_songs.append(song.to_dict())

            failed += 1

            time.sleep(15)

            continue

        if match:

            record = {
                "spotify_id": spotify_id,
                "spotify_title": song["spotify_title"],
                "spotify_artist": song["spotify_artist"],
                "spotify_album": song["spotify_album"],
                "spotify_duration_ms":
                    song["spotify_duration_ms"],
                "youtube_video_id": match["video_id"],
                "youtube_title": match["title"],
                "youtube_artist": match["artist"],
                "youtube_duration_seconds":
                    match["duration_seconds"],
                "title_score": match["title_score"],
                "artist_score": match["artist_score"],
                "duration_score": match["duration_score"],
                "final_score": match["score"]
            }

            # Save recovered match immediately
            save_checkpoint(
                record,
                MATCHED_SONGS_FILE
            )

            matched_ids.add(spotify_id)

            recovered += 1

            print(f"YouTube Title: {match['title']}")
            print(f"YouTube Artist: {match['artist']}")
            print(f"Final Score: {match['score']}/100")
            print("Status: RECOVERED AND SAVED")

        else:

            remaining_songs.append(song.to_dict())

            print("Status: MANUAL REVIEW REQUIRED")

        time.sleep(REQUEST_DELAY)

    # Update the local unmatched CSV safely
    remaining_df = pd.DataFrame(
        remaining_songs,
        columns=unmatched_df.columns
    )

    temp_file = UNMATCHED_SONGS_FILE.with_suffix(".tmp")

    remaining_df.to_csv(
        temp_file,
        index=False,
        encoding="utf-8"
    )

    temp_file.replace(UNMATCHED_SONGS_FILE)

    # Calculate updated matching statistics
    final_matched_df = load_checkpoint(MATCHED_SONGS_FILE)

    total_matched = len(final_matched_df)
    total_unmatched = len(remaining_df)
    total_songs = total_matched + total_unmatched

    print("\n" + "=" * 60)
    print("FALLBACK MATCHING SUMMARY")
    print("=" * 60)

    print(f"Songs examined: {total}")
    print(f"New matches recovered: {recovered}")
    print(f"Already matched: {skipped}")
    print(f"Failed searches: {failed}")

    print("\nOVERALL RESULTS")
    print(f"Total matched songs: {total_matched}")
    print(f"Remaining unmatched: {total_unmatched}")

    if total_songs:

        print(
            f"Overall matching rate: "
            f"{total_matched / total_songs * 100:.2f}%"
        )

    print("\nSongs added to YouTube Music: 0")
    print("Songs removed from YouTube Music: 0")

    print("\nFallback matching completed!")


if __name__ == "__main__":
    process_unmatched_songs()