import spotipy
import pandas as pd

from spotipy.oauth2 import SpotifyOAuth
from spotipy.cache_handler import CacheFileHandler

from config import (
    SPOTIFY_CLIENT_ID,
    SPOTIFY_CLIENT_SECRET,
    SPOTIFY_REDIRECT_URI,
    SPOTIFY_SONGS_FILE,
    MATCHED_SONGS_FILE,
    UNMATCHED_SONGS_FILE,
    AUTH_DIR
)


def authenticate_spotify():

    if not all([
        SPOTIFY_CLIENT_ID,
        SPOTIFY_CLIENT_SECRET,
        SPOTIFY_REDIRECT_URI
    ]):
        raise ValueError("Missing Spotify credentials in .env")

    auth_manager = SpotifyOAuth(
        client_id=SPOTIFY_CLIENT_ID,
        client_secret=SPOTIFY_CLIENT_SECRET,
        redirect_uri=SPOTIFY_REDIRECT_URI,
        scope="user-library-read",
        cache_handler=CacheFileHandler(
            cache_path=str(AUTH_DIR / "spotify_token.json")
        )
    )

    sp = spotipy.Spotify(auth_manager=auth_manager)

    return sp

def synchronize_matching_cache(spotify_df):

    current_ids = set(
        spotify_df["spotify_id"].dropna().astype(str)
    )

    print("\nSynchronizing matching cache...")

    cache_files = {
        "Matched": MATCHED_SONGS_FILE,
        "Unmatched": UNMATCHED_SONGS_FILE
    }

    for cache_name, file_path in cache_files.items():

        if not file_path.exists():
            continue

        try:

            cache_df = pd.read_csv(
                file_path,
                keep_default_na=False,
                dtype={"spotify_id": str}
            )

        except pd.errors.EmptyDataError:

            continue

        original_count = len(cache_df)

        updated_df = cache_df[
            cache_df["spotify_id"].isin(current_ids)
        ].copy()

        updated_df = updated_df.drop_duplicates(
            subset=["spotify_id"],
            keep="first"
        )

        retained_count = len(updated_df)
        removed_count = original_count - retained_count

        # Write safely using a temporary file
        temp_file = file_path.with_suffix(".tmp")

        updated_df.to_csv(
            temp_file,
            index=False,
            encoding="utf-8"
        )

        temp_file.replace(file_path)

        print(f"\n{cache_name} cache:")
        print(f"Previous records: {original_count}")
        print(f"Retained records: {retained_count}")
        print(f"Stale/duplicate records removed: {removed_count}")

    print("\nCache synchronization completed.")
    print("Spotify songs removed: 0")
    print("YouTube Music songs removed: 0")

def export_liked_songs():

    sp = authenticate_spotify()

    songs = []
    offset = 0
    limit = 50

    print("Fetching Spotify liked songs...\n")

    while True:

        results = sp.current_user_saved_tracks(
            limit=limit,
            offset=offset
        )

        for item in results["items"]:

            track = item.get("track")

            if not track:
                continue

            song = {
                "spotify_id": track.get("id"),
                "title": track.get("name"),
                "artist": ", ".join(
                    artist["name"]
                    for artist in track.get("artists", [])
                ),
                "album": track.get("album", {}).get("name"),
                "duration_ms": track.get("duration_ms"),
                "added_at": item.get("added_at")
            }

            songs.append(song)

        print(f"Fetched {len(songs)} songs")

        if not results.get("next"):
            break

        offset += limit

    df = pd.DataFrame(
        songs,
        columns=[
            "spotify_id",
            "title",
            "artist",
            "album",
            "duration_ms",
            "added_at"
        ]
    )

    df.to_csv(
        SPOTIFY_SONGS_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nSpotify export completed!")
    print(f"Total songs exported: {len(songs)}")
    print(f"Saved to: {SPOTIFY_SONGS_FILE}")

    synchronize_matching_cache(df)

    return df


if __name__ == "__main__":
    export_liked_songs()