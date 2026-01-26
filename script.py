import base64
import os
import random
from collections import defaultdict

import requests
import json

# --- CONFIGURATION ---
STEAM_API_KEY = ""
STEAM_ID = ""
MAIN_KANDO_CONFIG = ""
# ---------------------
# --- NO NEED TO CHANGE THESE ---
DOWNLOAD_ICONS = True  # Set False if you only want URLs
ICON_FOLDER = "steam_game_icons"
OUTPUT_CONFIG = "list_of_games.json"
# ----------------------

def get_owned_games(api_key, steam_id):
    url = "http://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"
    params = {
        "key": api_key,
        "steamid": steam_id,
        "include_appinfo": True,
        "include_played_free_games": True
    }
    response = requests.get(url, params=params)
    response.raise_for_status()
    return response.json()["response"]["games"]

def get_recently_played_games(api_key, steam_id):
    url = "http://api.steampowered.com/IPlayerService/GetRecentlyPlayedGames/v0001/"
    params = {
        "key": api_key,
        "steamid": steam_id,
        "count": 30
    }
    response = requests.get(url, params=params)
    response.raise_for_status()
    return response.json()["response"]["games"]

def generate_icon_url(appid, icon_hash):
    return f"https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/{appid}/{icon_hash}.jpg"



def download_icon(appid, url, folder):
    os.makedirs(folder, exist_ok=True)
    filename = os.path.join(folder, f"{appid}.jpg")
    if not os.path.exists(filename):
        r = requests.get(url)
        if r.status_code == 200:
            with open(filename, "wb") as f:
                f.write(r.content)
    return filename



def encode_icon_to_base64(icon_path):
    """Convert image file to base64 data URI"""
    if not os.path.exists(icon_path):
        print(f"Warning: File not found: {icon_path}")
        return None

    ext = os.path.splitext(icon_path)[1].lower()
    mime_type = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.gif': 'image/gif',
    }.get(ext)

    if not mime_type:
        print(f"Warning: Unsupported image format: {ext}")
        return None

    with open(icon_path, "rb") as img_file:
        b64_data = base64.b64encode(img_file.read()).decode('utf-8')
        return f"data:{mime_type};base64,{b64_data}"



def create_list_of_games_json(games, download=False):
    config = {"games": []}
    for game in games:
        icon_url = generate_icon_url(game["appid"], game["img_icon_url"])
        icon_path = download_icon(game["appid"], icon_url, ICON_FOLDER) if download else icon_url
        config["games"].append({
            "type": "command",
            "name": game["name"],
            "icon": encode_icon_to_base64(icon_path),
            "iconTheme": "base64",
            "data": {
                "command": "start steam://rungameid/" + str(game["appid"]),
                "detached": "true",
                "isolated": "false",
                "delayed": "false"
            }

        })
    return config

###########################################################################################
def group_letter_old(name):
    """Returns group name (A-H, I-P, Q-Z) based on first letter of game name."""
    if not name:
        return "Other"
    first_char = name[0].upper()
    if 'A' <= first_char <= 'H':
        return 'A-H'
    elif 'I' <= first_char <= 'P':
        return 'I-P'
    elif 'Q' <= first_char <= 'Z':
        return 'Q-Z'
    else:
        return 'Other'



def group_by_letter(name):
    if not name:
        return "Other"
    first_char = name[0].upper()
    return first_char if 'A' <= first_char <= 'Z' else "Other"



def create_sorted_paginated_games_submenus(json_input, max_items_per_menu=30):
    """
    Converts a flat list of games into a nested Kando-compatible submenu structure:
    - Groups by individual letters (A-Z)
    - Splits oversized groups into paginated chunks (e.g., 'A (1)', 'A (2)')
    """
    data = json.loads(json_input)
    grouped_items = defaultdict(list)

    # Group games by first letter
    for game in data.get("games", []):
        group = group_by_letter(game.get("name", ""))
        grouped_items[group].append(game)

    # Sort groups alphabetically (A-Z, then Other)
    sorted_groups = sorted(grouped_items.items(), key=lambda x: (x[0] != "Other", x[0]))

    # Build the top-level "Games" submenu
    kando_config = {
        "type": "submenu",
        "name": "Games",
        "children": []
    }

    letters = grouped_items.keys()
    letter_emojis = assign_random_emojis_for_letters(letters)

    for letter, games in sorted_groups:
        if len(games) <= max_items_per_menu:
            # No pagination needed
            submenu = {
                "type": "submenu",
                "name": letter,
                "children": games,
                "icon": letter_emojis.get(letter),
                "iconTheme": "emoji"
            }
        else:
            # Paginate the group
            chunks = [
                games[i:i + max_items_per_menu]
                for i in range(0, len(games), max_items_per_menu)
            ]

            submenu = {
                "type": "submenu",
                "name": letter,
                "children": []
            }

            for idx, chunk in enumerate(chunks, start=1):
                paginated = {
                    "type": "submenu",
                    "name": f"{letter} ({idx})",
                    "children": chunk,
                    "icon": letter_emojis.get(letter),
                    "iconTheme": "emoji"
                }
                submenu["children"].append(paginated)

        kando_config["children"].append(submenu)

    return json.dumps(kando_config, indent=2)



def update_games_submenu(json_data, new_items):
    """
    Recursively search for a menu with name "Game" and replace its items with new_items.
    Returns True if the update was successful.
    """
    if isinstance(json_data, dict):
        if json_data.get("type") == "submenu" and json_data.get("name") == "Game":
            json_data["children"] = new_items
            return True
        for value in json_data.values():
            if isinstance(value, (list, dict)) and update_games_submenu(value, new_items):
                return True
    elif isinstance(json_data, list):
        for item in json_data:
            if update_games_submenu(item, new_items):
                return True
    return False


def insert_recent_games_submenu(kando_json_dict, api_key, steam_id):
    """
    Query the Steam API for the list of recent games the user has played
    in the order of most recent first.
    :param steam_id:
    :param api_key:
    :param kando_json_dict: a dictionary of the games
    :return: void. kando_json_dict is manipulated directly.
    """
    recently_played_games_steam_json = get_recently_played_games(api_key=api_key, steam_id=steam_id)
    recent_games_json_formatted_for_kando = create_list_of_games_json(recently_played_games_steam_json, DOWNLOAD_ICONS)

    submenu = {
        "type": "submenu",
        "name": "Recent",
        "children": recent_games_json_formatted_for_kando["games"],
        "icon": emoji_pool[0],
        "iconTheme": "emoji"
    }

    kando_json_dict["children"].insert(0, submenu)

    return kando_json_dict


def main():
    populate_emoji_pool()
    games = get_owned_games(STEAM_API_KEY, STEAM_ID)
    list_of_games_json = create_list_of_games_json(games, DOWNLOAD_ICONS)
    with open(OUTPUT_CONFIG, "w", encoding="utf-8") as f:
        json.dump(list_of_games_json, f, indent=2)
    print(f"List of games JSON written to {OUTPUT_CONFIG}")
    if DOWNLOAD_ICONS:
        print(f"Icons saved in '{ICON_FOLDER}' folder.")

    with open(OUTPUT_CONFIG, 'r') as f:
        input_json = f.read()

    kando_json = create_sorted_paginated_games_submenus(input_json)

    with open(MAIN_KANDO_CONFIG, 'r', encoding='utf-8') as f:
        kando_config_from_disk = json.load(f)

    kando_json_dict = json.loads(kando_json)

    kando_json_dict_with_recent_games = insert_recent_games_submenu(kando_json_dict, STEAM_API_KEY, STEAM_ID)

    # Replace the "Game" submenu with the new children
    if update_games_submenu(kando_config_from_disk, kando_json_dict_with_recent_games["children"]):
        with open(MAIN_KANDO_CONFIG, 'w', encoding='utf-8') as f:
            json.dump(kando_config_from_disk, f, indent=2)
        print("✅ Updated Games submenu")
    else:
        print("⚠️ Could not find submenu named 'Game'")

###############ICONS!
emoji_pool = [
    "🎮", "🕹️", "🔫", "🚀", "🐉", "🐱", "🐶", "🧊", "🍕", "🧠",
    "🎲", "🪄", "🛸", "💾", "🧪", "🧱", "🛡️", "🧨", "📦", "🔮",
    "🚁", "🌌", "🎧", "🎤", "📀", "🎯", "🧭", "🗺️", "🗡️", "🪓",
    '🌠', 
]

def assign_random_emojis_for_letters(letters):
    return {letter: random.choice(emoji_pool) for letter in letters}
################################

if __name__ == "__main__":
    main()
