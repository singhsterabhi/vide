# Asset library

Analysis that every run reuses. Written by `tools/library.py`; see its docstring for the commands.

- `footage/<fingerprint>.json`: one photo or video: size, length, segments (content, shot type, movement, direction, faces, text space, colours, quality, hook criteria). Fingerprint = hash of the file's size and first and last MiB, so renamed or copied files match. Schema `library-footage`.
- `sheets/<fingerprint>.jpg`: the contact sheet made when the file was analysed.
- `songs/<audioAssetId>.json`: an Edits library song: beat grid, sections (sung, instrumental), lines and word times, in song seconds. Schema `library-song`.

Facts only. Per-reel judgments (hook score for this brief, a shot's purpose) live in each run's files.

Each lyric word, line and shot segment has a `basis`: estimated, measured or confirmed (only the user confirms). Open doubts are `flags`. Every change keeps the previous version in `history/<kind>/<key>.jsonl` (`tools.library undo` restores it).
