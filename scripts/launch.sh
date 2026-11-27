#!/usr/bin/env bash
# Opens the launch pages, prefilled. Posting stays a human click: nothing is submitted from here.
set -euo pipefail
cd "$(dirname "$0")/.."
R="https://github.com/morlanalejo12-dev/blender-cinema-forge"
T="Show%20HN%3A%20A%20Claude%20Code%20skill%20that%20renders%20cinematic%20Blender%20video"

openurl() {
  case "$(uname -s)" in
    Darwin) open "$1" ;;
    MINGW* | MSYS* | CYGWIN*) cmd.exe //c start "" "$1" ;;
    *) xdg-open "$1" >/dev/null 2>&1 & ;;
  esac
}

echo "$(date -Is) launch" >>launch.log
openurl "$R"
openurl "https://news.ycombinator.com/submitlink?u=$R&t=$T"
openurl "https://www.reddit.com/r/blender/submit?url=$R&title=Blender%20Cinema%20Forge%3A%20a%20Claude%20Code%20skill%20from%20shotlist%20to%20graded%20MP4"
openurl "https://x.com/intent/post?text=Blender%20Cinema%20Forge%20%E2%80%94%20shotlist%20to%20graded%20MP4%20from%20Claude%20Code%20$R"

# One-shot: remove the scheduled trigger after it fires.
case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*)
    powershell.exe -NoProfile -Command "Unregister-ScheduledTask -TaskName bcf-launch -Confirm:\$false" || true ;;
  *) (crontab -l 2>/dev/null | grep -v 'scripts/launch.sh') | crontab - || true ;;
esac
