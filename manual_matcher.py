import time
import pandas as pd

from config import (
    UNMATCHED_SONGS_FILE,
    REQUEST_DELAY
)

from youtube_import import authenticate_youtube

from fallback_matcher import remove_featured_artists


def search_remaining_songs():

    print("Connecting to YouTube Music...")

    yt = authenticate_youtube()

    df = pd.read_csv(UNMATCHED_SONGS_FILE)

    total = len(df)

    print(f"Remaining unmatched songs: {total}")

    for index, song in df.iterrows():

        title = song["spotify_title"]
        artist = song["spotify_artist"]

        duration = song["spotify_duration_ms"] / 1000

        clean_title = remove_featured_artists(title)

        primary_artist = artist.split(",")[0].strip()

        query = f"{clean_title} {primary_artist}"

        print("\n" + "=" * 70)
        print(f"SONG {index + 1}/{total}")
        print("=" * 70)

        print(f"Spotify Title: {title}")
        print(f"Spotify Artist: {artist}")
        print(f"Spotify Duration: {duration:.2f}s")

        print(f"\nSearch Query: {query}")

        for search_filter in ["songs", "videos"]:

            print(f"\n--- {search_filter.upper()} ---")

            try:

                results = yt.search(
                    query,
                    filter=search_filter,
                    limit=10
                )

            except Exception as error:

                print(f"Search failed: {type(error).__name__}")
                time.sleep(15)
                continue

            for number, result in enumerate(results, 1):

                video_id = result.get("videoId")

                if not video_id:
                    continue

                yt_title = result.get("title", "")

                yt_artist = ", ".join(
                    item.get("name", "")
                    for item in result.get("artists") or []
                )

                yt_duration = result.get("duration_seconds")

                print(f"\nCandidate {number}")
                print(f"Title: {yt_title}")
                print(f"Artist: {yt_artist}")
                print(f"Duration: {yt_duration}s")
                print(f"Video ID: {video_id}")

                print(
                    f"URL: https://music.youtube.com/watch?v={video_id}"
                )

            time.sleep(REQUEST_DELAY)

    print("\nManual search completed!")
    print("Songs added: 0")
    print("Songs removed: 0")


if __name__ == "__main__":
    search_remaining_songs()