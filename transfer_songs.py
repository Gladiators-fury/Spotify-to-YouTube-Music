import time
import pandas as pd

from ytmusicapi import LikeStatus

from config import (
    SPOTIFY_SONGS_FILE,
    MATCHED_SONGS_FILE,
    TRANSFER_REPORT_FILE,
    DRY_RUN,
    REQUEST_DELAY
)

from youtube_import import (
    authenticate_youtube,
    get_existing_liked_ids,
    verify_liked_song
)


def transfer_songs():

    print("=" * 60)
    print("SPOTIFY TO YOUTUBE MUSIC TRANSFER")
    print("=" * 60)

    print(f"Dry run mode: {DRY_RUN}")

    df = pd.read_csv(
        MATCHED_SONGS_FILE,
        keep_default_na=False
    )

    # Load the latest Spotify library snapshot
    spotify_df = pd.read_csv(
        SPOTIFY_SONGS_FILE,
        keep_default_na=False,
        dtype={"spotify_id": str}
    )

    current_spotify_ids = set(
        spotify_df["spotify_id"]
    )

    original_count = len(df)

    # Exclude stale matching records
    df = df[
        df["spotify_id"].astype(str).isin(
            current_spotify_ids
        )
    ].copy().reset_index(drop=True)

    stale_count = original_count - len(df)

    print(f"Stale matching records excluded: {stale_count}")

    yt = authenticate_youtube()

    existing_ids = get_existing_liked_ids(yt)

    initial_count = len(existing_ids)

    processed_ids = set()
    report = []

    added = 0
    skipped = 0
    failed = 0
    planned = 0

    total = len(df)

    print(f"\nTotal matched songs: {total}")

    if not DRY_RUN:

        confirmation = input(
            "Type TRANSFER to start adding songs: "
        ).strip()

        if confirmation != "TRANSFER":
            print("Transfer cancelled.")
            return

    for index, song in df.iterrows():

        title = song["spotify_title"]
        artist = song["spotify_artist"]
        video_id = str(song["youtube_video_id"]).strip()

        status = ""
        error_message = ""

        print("\n" + "-" * 60)
        print(f"Song {index + 1}/{total}")
        print(f"Title: {title}")
        print(f"Artist: {artist}")

        if not video_id:

            status = "INVALID_VIDEO_ID"
            failed += 1

        elif verify_liked_song(
            yt,
            video_id,
            existing_ids
        ) == "ALREADY_LIKED":

            status = "ALREADY_LIKED"
            skipped += 1

        elif video_id in processed_ids:

            status = "DUPLICATE_MATCH"
            skipped += 1

        elif DRY_RUN:

            status = "WOULD_ADD"
            planned += 1

            processed_ids.add(video_id)

        else:

            try:

                yt.rate_song(
                    video_id,
                    LikeStatus.LIKE
                )

                status = "LIKE_REQUEST_SENT"

                added += 1

                existing_ids.add(video_id)
                processed_ids.add(video_id)

            except Exception as error:

                status = "FAILED"
                error_message = type(error).__name__

                failed += 1

            time.sleep(REQUEST_DELAY)

        print(f"Status: {status}")

        report.append({
            "spotify_id": song["spotify_id"],
            "spotify_title": title,
            "spotify_artist": artist,
            "youtube_title": song["youtube_title"],
            "youtube_artist": song["youtube_artist"],
            "youtube_video_id": video_id,
            "status": status,
            "error": error_message
        })

        pd.DataFrame(report).to_csv(
            TRANSFER_REPORT_FILE,
            index=False,
            encoding="utf-8"
        )

    print("\n" + "=" * 60)
    print("TRANSFER SUMMARY")
    print("=" * 60)

    print(f"Dry run: {DRY_RUN}")
    print(f"Total matched songs: {total}")
    print(f"Initial liked songs: {initial_count}")
    print(f"Songs planned for addition: {planned}")
    print(f"Like requests sent: {added}")
    print(f"Songs skipped: {skipped}")
    print(f"Failed songs: {failed}")
    print("Songs removed: 0")

    if DRY_RUN:

        print(
            f"Projected liked songs: "
            f"{initial_count + planned}"
        )

    print(f"\nReport saved to: {TRANSFER_REPORT_FILE}")


if __name__ == "__main__":
    transfer_songs()