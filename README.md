# Steam API: Data

This repository contains Steam store data downloaded with the tool provided in [my Steam-API repository](https://github.com/woctezuma/steam-api).

## Contents

| Path | Description |
| --- | --- |
| `appdetails/` | One JSON file per app (`appID_<id>.json`), holding the full `appdetails` response for that app |
| `steamspy.json` | Aggregated database keyed by appID, combining store and SteamSpy fields |
| `categories.json` | Mapping of Steam category IDs to labels (e.g. `2` → `Single-player`) |
| `genres.json` | Mapping of Steam genre IDs to labels (e.g. `1` → `Action`) |
| `successful_appIDs.txt` | AppIDs for which the data download succeeded |
| `faulty_appIDs.txt` | AppIDs that failed to download |
| `format_json.bat` | Helper script to format the JSON files with PyCharm |

## App details schema

Each file in `appdetails/` is the raw `appdetails` response for a single app, with fields such as:

`type`, `name`, `steam_appid`, `required_age`, `is_free`, `detailed_description`, `about_the_game`, `short_description`, `supported_languages`, `header_image`, `website`, `pc_requirements`, `mac_requirements`, `linux_requirements`, `developers`, `publishers`, `price_overview`, `packages`, `package_groups`, `platforms`, `metacritic`, `categories`, `genres`, `screenshots`, `recommendations`, `achievements`, `release_date`, `support_info`, `background`, `content_descriptors`.

`categories` and `genres` are lists of IDs that can be resolved with `categories.json` and `genres.json`.

## Updates

The data is refreshed periodically; see the commit history for the latest update.
