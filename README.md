# Steam API: Data

This repository contains Steam store data downloaded with the tool provided in [my Steam-API repository](https://github.com/woctezuma/steam-api).

## Contents

| Path | Description |
| --- | --- |
| `appdetails/` | One JSON file per downloaded app ID (`appID_<id>.json`), normally holding the inner `data` object from the `appdetails` response |
| `steamspy.json` | Aggregated database keyed by appID, combining store and SteamSpy fields |
| `categories.json` | Mapping of Steam category IDs to labels (e.g. `2` → `Single-player`) |
| `genres.json` | Mapping of Steam genre IDs to labels (e.g. `1` → `Action`) |
| `successful_appIDs.txt` | AppIDs for which the data download succeeded |
| `faulty_appIDs.txt` | AppIDs that failed to download |
| `manifest.json` | Snapshot sources, counts, validation baseline, and known limitations |
| `validate_data.py` | Dependency-free data and manifest validator |
| `format_json.bat` | Helper script to format the JSON files with PyCharm |

## App details schema

Appdetails files normally contain the inner `data` object for a single app, not Steam's outer `{ "<appid>": { "success": true, "data": ... } }` response envelope. Failed or inconsistent downloads can contain other JSON values. Fields vary by app; common fields include:

`type`, `name`, `steam_appid`, `required_age`, `is_free`, `detailed_description`, `about_the_game`, `short_description`, `supported_languages`, `header_image`, `website`, `pc_requirements`, `mac_requirements`, `linux_requirements`, `developers`, `publishers`, `price_overview`, `packages`, `package_groups`, `platforms`, `metacritic`, `categories`, `genres`, `screenshots`, `recommendations`, `achievements`, `release_date`, `support_info`, `background`, `content_descriptors`.

In `appdetails/`, `categories` and `genres` are lists of objects with `id` and `description` fields. Resolve each `id` as a string against `categories.json` and `genres.json`. The current snapshot uses numeric category IDs and string genre IDs, so consumers should not rely on a single JSON type.

In `steamspy.json`, `categories` and `genres` are instead lists of IDs. Source values and types are preserved as downloaded, including inconsistent records; see `manifest.json` for the current validation baseline and known limitations.

## Snapshot manifest

`manifest.json` records the source endpoints, manifest generation time, record counts, validation issue counts, and known limitations. The original download timestamps were not preserved, so `data_retrieved_at` is `null`; `generated_at` does not identify when the source data was retrieved.

After updating the data, regenerate the manifest from the repository root:

```bash
python validate_data.py --write-manifest
```

## Validation

```bash
python validate_data.py
python validate_data.py --strict
python -m unittest discover -s tests -v
```

The default command reports data warnings and fails on operational errors or a stale manifest. `--strict` also returns a failing status when any data warning is present. The current source data has known warnings, which are recorded in `manifest.json`; validation does not modify the source data.

## Updates

Data files are updated through commits. Regenerate `manifest.json` after each data update so its counts and validation baseline stay synchronized.
