#!/usr/bin/env bash
# Schedules scripts/launch.sh once, 24 h from now. Re-running replaces the previous schedule.
# Undo: Windows `Unregister-ScheduledTask -TaskName bcf-launch`; macOS/Linux `crontab -e`.
set -euo pipefail
cd "$(dirname "$0")/.."
D="$(date -v+1d '+%Y-%m-%d %H:%M' 2>/dev/null || date -d '+1 day' '+%Y-%m-%d %H:%M')"
case "$(uname -s)" in
  Darwin | Linux)
    LINE="$(date -v+1d '+%M %H %d %m' 2>/dev/null || date -d '+1 day' '+%M %H %d %m') * cd $(pwd) && ./scripts/launch.sh"
    (crontab -l 2>/dev/null | grep -v 'scripts/launch.sh'; echo "$LINE") | crontab -
    crontab -l | grep -q 'scripts/launch.sh' && echo "crontab: ok"
    ;;
  MINGW* | MSYS* | CYGWIN*)
    # schtasks /sd depends on the locale date format; Register-ScheduledTask takes a real DateTime.
    BASH_EXE="$(cygpath -w "$(command -v bash)")"
    SCRIPT="$(cygpath -w "$(pwd)/scripts/launch.sh")"
    powershell.exe -NoProfile -Command "
      \$a = New-ScheduledTaskAction -Execute '$BASH_EXE' -Argument '-l \"$SCRIPT\"'
      \$t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddDays(1)
      Register-ScheduledTask -TaskName bcf-launch -Action \$a -Trigger \$t -Force | Out-Null
      (Get-ScheduledTask -TaskName bcf-launch | Get-ScheduledTaskInfo).NextRunTime"
    ;;
esac
echo "lanzamiento programado para $D"
