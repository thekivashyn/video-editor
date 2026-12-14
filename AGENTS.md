# Repository Guidelines

## Project Structure

The workspace has a top-level folder for each platform. Use `local/<channel>/` for independent projects and multi-aspect review copies. Follow the [multi-format workflow](engine/WORKFLOW.md) to select a profile, choose reviewed shots or SRT lines and check each delivery. `tiktok/` contains `tri-lowtech/`, `u40saphuu/`, and `vochongconhau/`. `youtube/` contains `vochongconhau/`. `engine/` holds shared editing tools and assets, and `skills/` holds production guides.

Use `<platform>/<channel>/edits/<episode>/` for working files and `<platform>/<channel>/exports/<shoot-folder>/<episode>/` for rendered videos. Follow the platform's guidelines for more specific layouts.

## Media Organization and Naming

Keep one copy of the camera originals in `raw/<shoot-date>/` under the channel that owns the footage. For `vochongconhau`, keep shared originals in `tiktok/vochongconhau/raw/` and YouTube-only originals in `youtube/vochongconhau/raw/`. YouTube can reference both. If the same finished video is used on both platforms, use the same export file for both uploads. See the [YouTube editing workflow](youtube/vochongconhau/AGENTS.md).

Use `YYYY-MM-DD` for new shoot folders and keep the original camera filenames, such as `IMG_3090.MOV`. Leave existing shoot folders in place so editing projects can keep their media links. Give exports descriptive, versioned names such as `tri-lowtech-cut-v02.mp4`.

## Local Commands and Review

Run `sh engine/edit.sh test` from the workspace root after changing the editing engine. See the [editing workflow](engine/README.md#chọn-cả-chuỗi-cảnh-từ-ghi-chú) for a complete preview and local review page. Use these macOS commands to locate footage and check its file type.

- `open tiktok/tri-lowtech/raw/8-12-2026` opens the shoot folder in Finder.
- `file tiktok/tri-lowtech/raw/8-12-2026/IMG_3090.MOV` identifies the clip as a QuickTime movie.

Open each finished export and play it through at least once. Check framing and orientation, audio sync and levels, and caption legibility. Confirm the final duration and resolution against the edit brief before delivery.

## Change Notes and Handoffs

For an edit handoff, include the project name, shoot date, export filename, and a short summary of changes or open feedback. Include a preview when asking for feedback on framing or captions. Keep macOS `.DS_Store` files out of shared deliverables and check how collaborators will receive large source clips.
