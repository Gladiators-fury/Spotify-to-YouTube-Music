import subprocess
import sys
import config

from youtube_import import (
    authenticate_youtube,
    get_existing_liked_ids
)

from manual_matcher import search_remaining_songs
from manual_override import apply_manual_matches

import transfer_songs


def display_menu():

    print("\n" + "=" * 60)
    print("     SPOTIFY TO YOUTUBE MUSIC TRANSFER")
    print("=" * 60)

    print("1. Export Spotify liked songs")
    print("2. Perform automatic song matching")
    print("3. Perform fallback matching")
    print("4. Search unmatched songs manually")
    print("5. Apply manual matches")
    print("6. Check existing YouTube Music likes")
    print("7. Preview song transfer (Dry Run)")
    print("8. Execute actual song transfer")
    print("9. View project statistics")
    print("0. Exit")

    print("=" * 60)


def run_script(filename):

    subprocess.run(
        [sys.executable, "-X", "utf8", filename],
        cwd=config.BASE_DIR,
        check=True
    )


def check_existing_likes():

    yt = authenticate_youtube()

    existing_ids = get_existing_liked_ids(yt)

    print(f"\nTotal liked songs: {len(existing_ids)}")


def preview_transfer():

    previous_mode = transfer_songs.DRY_RUN

    try:

        transfer_songs.DRY_RUN = True

        transfer_songs.transfer_songs()

    finally:

        transfer_songs.DRY_RUN = previous_mode


def execute_transfer():

    print("\nWARNING: Live transfer selected.")
    print("New songs will be liked on YouTube Music.")
    print("Existing likes will not be removed.")

    confirmation = input(
        "Type CONFIRM to continue: "
    ).strip()

    if confirmation != "CONFIRM":

        print("Transfer cancelled.")
        return

    previous_mode = transfer_songs.DRY_RUN

    try:

        transfer_songs.DRY_RUN = False

        transfer_songs.transfer_songs()

    finally:

        transfer_songs.DRY_RUN = previous_mode


def show_statistics():

    import pandas as pd

    def count_songs(file_path):

        if not file_path.exists():
            return 0

        try:

            return len(pd.read_csv(file_path))

        except pd.errors.EmptyDataError:

            return 0

    spotify_count = count_songs(
        config.SPOTIFY_SONGS_FILE
    )

    matched_count = count_songs(
        config.MATCHED_SONGS_FILE
    )

    unmatched_count = count_songs(
        config.UNMATCHED_SONGS_FILE
    )

    matching_rate = (
        matched_count / spotify_count * 100
        if spotify_count > 0 else 0
    )

    print("\n" + "=" * 60)
    print("PROJECT STATISTICS")
    print("=" * 60)

    print(f"Spotify songs: {spotify_count}")
    print(f"Matched songs: {matched_count}")
    print(f"Unmatched songs: {unmatched_count}")
    print(f"Matching rate: {matching_rate:.2f}%")
    print(f"Default dry run: {config.DRY_RUN}")


def main():

    while True:

        display_menu()

        choice = input(
            "\nEnter your choice: "
        ).strip()

        try:

            if choice == "1":

                run_script("spotify_export.py")

            elif choice == "2":

                run_script("song_matcher.py")

            elif choice == "3":

                run_script("fallback_matcher.py")

            elif choice == "4":

                search_remaining_songs()

            elif choice == "5":

                apply_manual_matches()

            elif choice == "6":

                check_existing_likes()

            elif choice == "7":

                preview_transfer()

            elif choice == "8":

                execute_transfer()

            elif choice == "9":

                show_statistics()

            elif choice == "0":

                print("\nExiting application.")
                break

            else:

                print("Invalid choice. Try again.")

        except KeyboardInterrupt:

            print("\nOperation cancelled.")

        except Exception as error:

            print(f"\nError: {error}")

        input("\nPress Enter to return to the menu...")


if __name__ == "__main__":
    main()