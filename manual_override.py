import re
import pandas as pd

from urllib.parse import urlparse, parse_qs

from config import (
    MATCHED_SONGS_FILE,
    UNMATCHED_SONGS_FILE
)

from song_matcher import (
    load_checkpoint,
    save_checkpoint
)

from youtube_import import authenticate_youtube


def extract_video_id(user_input):

    user_input = user_input.strip()

    # Accept direct YouTube video IDs
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", user_input):
        return user_input

    parsed = urlparse(user_input)

    hostname = parsed.hostname or ""

    if hostname == "youtu.be":

        video_id = parsed.path.strip("/")

    elif hostname in (
        "youtube.com",
        "www.youtube.com",
        "music.youtube.com",
        "m.youtube.com"
    ):

        video_id = parse_qs(
            parsed.query
        ).get("v", [""])[0]

    else:

        return None

    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return video_id

    return None


def fetch_song_details(yt, video_id):

    try:

        response = yt.get_song(video_id)

        details = response.get("videoDetails", {})

        if not details:
            return None

        if details.get("videoId") != video_id:
            return None

        title = details.get("title")
        artist = details.get("author")

        duration = int(
            details.get("lengthSeconds", 0)
        )

        if not title or not artist or duration <= 0:
            return None

        return {
            "video_id": video_id,
            "title": title,
            "artist": artist,
            "duration_seconds": duration
        }

    except Exception as error:

        print(f"Metadata retrieval failed: {type(error).__name__}")

        return None


def apply_manual_matches():

    unmatched_df = load_checkpoint(
        UNMATCHED_SONGS_FILE
    )

    if unmatched_df.empty:

        print("No unmatched songs found.")
        return

    matched_df = load_checkpoint(
        MATCHED_SONGS_FILE
    )

    matched_ids = set()

    if not matched_df.empty:

        matched_ids = set(
            matched_df["spotify_id"].astype(str)
        )

    yt = authenticate_youtube()

    remaining = []
    recovered = 0

    total = len(unmatched_df)

    print("\nINTERACTIVE MANUAL MATCHING")
    print(f"Unmatched songs: {total}")

    for index, song in unmatched_df.iterrows():

        spotify_id = str(song["spotify_id"])

        if spotify_id in matched_ids:
            continue

        print("\n" + "=" * 60)

        print(f"Song {index + 1}/{total}")
        print(f"Spotify title: {song['spotify_title']}")
        print(f"Artist: {song['spotify_artist']}")
        print(f"Album: {song['spotify_album']}")

        spotify_duration = (
            float(song["spotify_duration_ms"]) / 1000
        )

        print(f"Duration: {spotify_duration:.2f}s")

        print("\nEnter a YouTube Music URL or video ID.")
        print("Press Enter to skip this song.")

        user_input = input("YouTube URL / ID: ").strip()

        if not user_input:

            remaining.append(song.to_dict())
            continue

        video_id = extract_video_id(user_input)

        if not video_id:

            print("Invalid YouTube URL or video ID.")

            remaining.append(song.to_dict())
            continue

        match = fetch_song_details(yt, video_id)

        if match is None:

            print("Unable to retrieve song metadata.")

            remaining.append(song.to_dict())
            continue

        duration_difference = abs(
            spotify_duration - match["duration_seconds"]
        )

        print("\nYOUTUBE MUSIC CANDIDATE")

        print(f"Title: {match['title']}")
        print(f"Artist: {match['artist']}")
        print(f"Duration: {match['duration_seconds']}s")

        print(
            f"Duration difference: "
            f"{duration_difference:.2f}s"
        )

        print(
            "URL: https://music.youtube.com/watch?v="
            + video_id
        )

        if duration_difference > 15:

            print(
                "WARNING: Significant duration difference."
            )

        choice = input(
            "\nConfirm this match? (y/n): "
        ).strip().lower()

        if choice != "y":

            remaining.append(song.to_dict())
            continue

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

            # Manual matches have no algorithmic score
            "title_score": "",
            "artist_score": "",
            "duration_score": "",
            "final_score": ""
        }

        save_checkpoint(
            record,
            MATCHED_SONGS_FILE
        )

        matched_ids.add(spotify_id)

        recovered += 1

        print("Status: MANUAL MATCH SAVED")

    remaining_df = pd.DataFrame(
        remaining,
        columns=unmatched_df.columns
    )

    temp_file = UNMATCHED_SONGS_FILE.with_suffix(".tmp")

    remaining_df.to_csv(
        temp_file,
        index=False,
        encoding="utf-8"
    )

    temp_file.replace(UNMATCHED_SONGS_FILE)

    final_matched = load_checkpoint(
        MATCHED_SONGS_FILE
    )

    print("\n" + "=" * 60)
    print("MANUAL MATCHING SUMMARY")
    print("=" * 60)

    print(f"New manual matches: {recovered}")
    print(f"Total matched: {len(final_matched)}")
    print(f"Remaining unmatched: {len(remaining_df)}")

    print("Songs added to YouTube Music: 0")
    print("Songs removed from YouTube Music: 0")


if __name__ == "__main__":
    apply_manual_matches()