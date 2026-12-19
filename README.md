# Dalamud plugins by CalandraH

One plugin repository for all of my Dalamud plugins. In the game, open Dalamud's settings, go to **Experimental**, add this URL under **Custom Plugin Repositories** and save:

```
https://raw.githubusercontent.com/CalandraH/DalamudPlugins/main/repo.json
```

The plugins then show up in the plugin installer.

| Plugin | What it does |
|---|---|
| [Headroom](https://github.com/CalandraH/Headroom) | Hides far, heavily modded players while your game struggles. |

Problems and ideas go to the plugin's own repository (Issues there).

## How this list is made

Each plugin repository builds its releases and keeps its own `repo.json`. Every hour, `.github/workflows/update.yml` collects those files for the repositories in `sources.txt` into this `repo.json` (`tools/update_repo.py`). An entry is taken only if its downloads point at that plugin's own GitHub releases. A new release shows up here within the hour. The download count shown in the installer is what GitHub counts for the plugin's release files, so every install and every update adds one.
