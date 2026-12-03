from ytmusicapi import YTMusic
from config import YT_AUTH_FILE


def authenticate_youtube():

    # Check if authentication file exists
    if not YT_AUTH_FILE.exists():
        raise FileNotFoundError(
            "YouTube Music authentication file not found."
        )

    # Check if authentication file is empty
    if YT_AUTH_FILE.stat().st_size == 0:
        raise ValueError(
            "browser.json is empty. Complete authentication first."
        )

    # Connect to YouTube Music
    yt = YTMusic(str(YT_AUTH_FILE))

    return yt

def get_existing_liked_ids(yt):
    """Retrieve existing YouTube Music liked song IDs."""

    print("Fetching existing YouTube Music liked songs...")

    liked_songs = yt.get_liked_songs(limit=None)

    existing_ids = {
        song["videoId"]
        for song in liked_songs.get("tracks", [])
        if song.get("videoId")
    }

    print(f"Existing liked songs found: {len(existing_ids)}")

    return existing_ids

def get_song_rating(yt, video_id):

    try:

        response = yt.get_watch_playlist(
            videoId=video_id,
            limit=1
        )

        for track in response.get("tracks", []):

            if track.get("videoId") == video_id:

                rating = track.get("likeStatus")

                if rating in (
                    "LIKE",
                    "DISLIKE",
                    "INDIFFERENT"
                ):
                    return rating

        return "UNKNOWN"

    except Exception as error:

        print(f"Rating check error: {type(error).__name__}")

        return "UNKNOWN"

def verify_liked_song(yt, video_id, existing_ids):

    # Primary check: existing liked songs library
    if video_id in existing_ids:
        return "ALREADY_LIKED"

    # Secondary check: individual song rating
    rating = get_song_rating(yt, video_id)

    if rating == "LIKE":

        existing_ids.add(video_id)

        return "ALREADY_LIKED"

    elif rating == "DISLIKE":

        return "DISLIKED"

    else:

        return "UNVERIFIED"
      
def test_connection():

    print("Connecting to YouTube Music...")

    yt = authenticate_youtube()

    existing_ids = get_existing_liked_ids(yt)

    test_songs = {
        "PHD": "sDCf0mN9qCc",
        "was a good one": "srnK32hUsTg",
        "1-der": "upxNjoaHBjg",
        "you can (not) save me": "7x-l0b1yl6M",
        "All I Can See Is You": "xv7hJ32xK94",
        "DANCE W 9TAILS": "wlANwvZSxrI",
        "Hadaka de Dotsukiai": "znI3ld4OJco",
        "Coppelia": "qR0x02JK3Cc"
    }

    verified = 0
    unverified = 0

    print("\nTESTING IMPROVED VERIFICATION")
    print("=" * 60)

    for title, video_id in test_songs.items():

        status = verify_liked_song(
            yt,
            video_id,
            existing_ids
        )

        print(f"{title}: {status}")

        if status == "ALREADY_LIKED":
            verified += 1
        else:
            unverified += 1

    print("\n" + "=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)

    print(f"Songs tested: {len(test_songs)}")
    print(f"Automatically verified: {verified}")
    print(f"Not verified as liked: {unverified}")

    print("Songs added: 0")
    print("Songs removed: 0")
    
if __name__ == "__main__":
    test_connection()