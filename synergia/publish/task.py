"""The Windows scheduled task that uploads queued videos (`main.py --upload-due`).

Registered for the current user with PowerShell's ScheduledTasks module. It runs every day at
[autopilot] upload_time, just after YouTube's API quota resets, and, when a profile has Instagram
connected, also [instagram] prepare_minutes before each posting slot, because Instagram Reels have
to be posted at their go-live time. A run missed while the PC was off happens at the next boot or
logon (StartWhenAvailable).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from synergia.config import CFG

TASK_NAME = "Synergia uploads"


def _ps(script: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout)


def _q(s: str) -> str:
    """PowerShell single-quoted string."""
    return "'" + str(s).replace("'", "''") + "'"


def _pythonw() -> Path:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return w if w.is_file() else exe


def upload_time() -> str:
    return str(getattr(getattr(CFG, "autopilot", None), "upload_time", "10:15"))


def _minus(hhmm: str, minutes: int) -> str:
    h, m = (int(x) for x in hhmm.strip().split(":"))
    t = (h * 60 + m - minutes) % (24 * 60)
    return f"{t // 60:02d}:{t % 60:02d}"


def wanted_triggers(upload_at: str, profiles: list[tuple[list[str], bool]], lead: int) -> list[str]:
    """Daily run times: the YouTube upload time, plus `lead` minutes before every posting slot of
    each profile that has Instagram connected. profiles: [(schedule_slots, instagram_connected)]."""
    times = {_minus(upload_at, 0)}
    for slots, ig in profiles:
        if ig:
            times |= {_minus(s, lead) for s in slots or []}
    return sorted(times)


def _profiles() -> list[tuple[list[str], bool]]:
    """(schedule_slots, Instagram connected) for every profile."""
    from synergia.config import list_profiles, profile_dir, raw_config, read_profile
    out = []
    names = list_profiles()
    for name in names:
        raw = raw_config(profile=read_profile(profile_dir(name) / "profile.toml"))
        slots = list((raw.get("youtube") or {}).get("schedule_slots") or [])
        out.append((slots, (profile_dir(name) / "secrets" / "instagram_token.json").is_file()))
    if not names:
        out.append((list(CFG.youtube.schedule_slots or []), False))
    return out


def _lead() -> int:
    return int(getattr(getattr(CFG, "instagram", None), "prepare_minutes", 10))


def triggers() -> list[str]:
    return wanted_triggers(upload_time(), _profiles(), _lead())


def install() -> str:
    """Create or replace the task. Returns a short description; raises RuntimeError on failure."""
    root = CFG.root
    args = f'"{root / "main.py"}" --upload-due'
    times = triggers()
    trig = ", ".join(f"(New-ScheduledTaskTrigger -Daily -At {_q(t)})" for t in times)
    script = f"""
$a = New-ScheduledTaskAction -Execute {_q(_pythonw())} -Argument {_q(args)} -WorkingDirectory {_q(root)}
$t = @({trig})
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3)
Register-ScheduledTask -TaskName {_q(TASK_NAME)} -Action $a -Trigger $t -Settings $s -Force `
  -Description 'Synergia: uploads the queued autopilot videos to YouTube and posts due Instagram Reels.' | Out-Null
"""
    r = _ps(script)
    if r.returncode != 0:
        raise RuntimeError(f"Couldn't create the scheduled task: {(r.stderr or r.stdout).strip()[:400]}")
    return f"Daily at {', '.join(times)} ('{TASK_NAME}' in Task Scheduler)"


def remove() -> None:
    _ps(f"Unregister-ScheduledTask -TaskName {_q(TASK_NAME)} -Confirm:$false")


def run_now() -> None:
    _ps(f"Start-ScheduledTask -TaskName {_q(TASK_NAME)}")


def status() -> dict:
    """{'installed': bool, 'next_run': str, 'last_run': str, 'last_result': int, 'times': [HH:MM],
    'outdated': bool (its run times differ from what the profiles need now)}."""
    script = f"""
$t = Get-ScheduledTask -TaskName {_q(TASK_NAME)} -ErrorAction SilentlyContinue
if (-not $t) {{ '{{"installed": false}}'; exit 0 }}
$i = $t | Get-ScheduledTaskInfo
@{{installed = $true; state = "$($t.State)";
   next_run = if ($i.NextRunTime) {{ $i.NextRunTime.ToString('yyyy-MM-dd HH:mm') }} else {{ '' }};
   last_run = if ($i.LastRunTime -and $i.LastRunTime.Year -gt 2000) {{ $i.LastRunTime.ToString('yyyy-MM-dd HH:mm') }} else {{ '' }};
   last_result = $i.LastTaskResult;
   times = @($t.Triggers | ForEach-Object {{ ([datetime]$_.StartBoundary).ToString('HH:mm') }})}} | ConvertTo-Json -Compress
"""
    try:
        r = _ps(script, timeout=30)
        st = json.loads(r.stdout.strip() or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {"installed": False, "error": "couldn't ask Task Scheduler"}
    if st.get("installed"):
        have = st.get("times") or []
        st["times"] = sorted(set([have] if isinstance(have, str) else have))
        try:
            st["outdated"] = st["times"] != triggers()
        except Exception:  # noqa: BLE001 — a broken profile file shouldn't hide the task status
            st["outdated"] = False
    return st
