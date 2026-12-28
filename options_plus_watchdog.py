"""Restarts the Logi Options+ agent on Windows when it has died, hung, or fallen far behind.

Checks once a minute that the agent runs, and every few minutes that it still reacts: it starts a harmless marker
process and waits for the agent's verbose log to show the agent noticing it. That log is the only window into the
agent (its pipe refuses clients that aren't Logitech's), and it grows by ~50 MB an hour under load, so logging is
on only during a probe, unless something else turned it on. Turning it off makes Options+ zip the log onto the
desktop, so the watchdog removes that export.

Runs elevated (restarting needs the updater service, which runs as SYSTEM), started at logon by the scheduled task
that install-watchdog.ps1 registers. Its own log: %LOCALAPPDATA%\\LogiOptionsPlusWatchdog\\watchdog.log.
"""
import csv
import io
import os
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

SERVICE = "OptionsPlusUpdaterService"
AGENT_EXE = Path(r"C:\Program Files\LogiOptionsPlus\logioptionsplus_agent.exe")
AGENT_IMAGE = "logioptionsplus_agent.exe"
INSTALLER_IMAGES = ("logioptionsplus_installer.exe",)
STOPPED_WITH_OPTIONS_PLUS = ("logioptionsplus", "logipluginservice")  # image name prefixes, as bind-easy-switch.ps1

CHECK_EVERY = timedelta(minutes=1)
PROBE_EVERY = timedelta(minutes=5)
PROBE_TIMEOUT = timedelta(minutes=2)
LOG_EXPORTS = "LogiOptionsPlus-*-logs.zip.log"  # what --disable_logging leaves on the desktop

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LINE_TIME = re.compile(r"^\[(\d{4}-\d\d-\d\d)\] \[(\d\d:\d\d:\d\d\.\d{3})\]", re.MULTILINE)


@dataclass(frozen=True)
class Observation:
    service_running: bool
    updating: bool
    agent_running: bool
    probe_ok: Optional[bool] = None  # None: no probe this time


class Decider:
    """Turns what each check saw into a reason to restart, or None. A single miss is never enough."""

    def __init__(self, checks_before_restart: int = 2, min_restart_gap: timedelta = timedelta(minutes=10)):
        self.checks_before_restart = checks_before_restart
        self.min_restart_gap = min_restart_gap
        self.agent_missing = 0
        self.probes_failed = 0
        self.last_restart: Optional[datetime] = None

    def decide(self, seen: Observation, now: datetime) -> Optional[str]:
        if not seen.service_running or seen.updating:
            # Options+ was stopped on purpose (an update, the bind script): not ours to start.
            self.agent_missing = self.probes_failed = 0
            return None
        if seen.agent_running:
            self.agent_missing = 0
            if seen.probe_ok is not None:
                self.probes_failed = 0 if seen.probe_ok else self.probes_failed + 1
        else:
            self.agent_missing += 1
            self.probes_failed = 0

        if self.agent_missing >= self.checks_before_restart:
            reason = f"agent not running for {self.agent_missing} checks"
        elif self.probes_failed >= self.checks_before_restart:
            reason = f"agent missed the probe {self.probes_failed} times in a row"
        else:
            return None
        if self.last_restart and now - self.last_restart < self.min_restart_gap:
            return None
        self.last_restart = now
        self.agent_missing = self.probes_failed = 0
        return reason


def marker_seen(log_text: str, pid: int) -> bool:
    """Whether the agent logged an application event for the process with this id."""
    return re.search(rf"^\s*process_id: {pid}\s*$", log_text, re.MULTILINE) is not None


def last_log_time(log_text: str) -> Optional[datetime]:
    """Local time of the last timestamped line."""
    times = LINE_TIME.findall(log_text)
    if not times:
        return None
    day, clock = times[-1]
    return datetime.strptime(f"{day} {clock}", "%Y-%m-%d %H:%M:%S.%f")


# --- Windows ----------------------------------------------------------------------------------------------------


def running_images() -> dict:
    """Image name (lower case) -> list of process ids."""
    listing = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                             creationflags=NO_WINDOW).stdout
    images = {}
    for row in csv.reader(io.StringIO(listing)):
        if len(row) >= 2 and row[1].isdigit():
            images.setdefault(row[0].lower(), []).append(int(row[1]))
    return images


def service_running() -> bool:
    query = subprocess.run(["sc", "query", SERVICE], capture_output=True, text=True, creationflags=NO_WINDOW).stdout
    return "RUNNING" in query


def observe(images: dict, probe_ok: Optional[bool] = None) -> Observation:
    return Observation(service_running=service_running(),
                       updating=any(image in images for image in INSTALLER_IMAGES),
                       agent_running=AGENT_IMAGE in images,
                       probe_ok=probe_ok)


def agent_log(agent_pid: int) -> Optional[Path]:
    folder = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "com.logi.optionsplus.agent.logs"
    logs = sorted(folder.glob(f"*-agent-{agent_pid}.log"), key=lambda path: path.stat().st_mtime)
    return logs[-1] if logs else None


def end_of(path: Optional[Path]) -> int:
    """A directory listing lags behind the growing log: open it to measure."""
    if path is None:
        return 0
    with open(path, "rb") as log:
        return log.seek(0, io.SEEK_END)


def read_from(path: Optional[Path], offset: int) -> tuple:
    """The text after offset, and the new end."""
    if path is None:
        return "", 0
    with open(path, "rb") as log:
        end = log.seek(0, io.SEEK_END)
        if end < offset:  # the agent started the log afresh
            offset = 0
        log.seek(offset)
        return log.read().decode("utf-8", "replace"), end


def tail(path: Optional[Path], size: int = 8192) -> str:
    if path is None:
        return ""
    with open(path, "rb") as log:
        end = log.seek(0, io.SEEK_END)
        log.seek(max(0, end - size))
        return log.read().decode("utf-8", "replace")


def tell_agent(flag: str) -> bool:
    """--enable_logging / --disable_logging reach the running agent; a hung agent may never answer."""
    try:
        subprocess.run([str(AGENT_EXE), flag], timeout=30, creationflags=NO_WINDOW,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except subprocess.TimeoutExpired:
        return False


def desktop() -> Path:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
        return Path(os.path.expandvars(winreg.QueryValueEx(key, "Desktop")[0]))


def disable_logging(desktop_folder: Path, tell=tell_agent):
    """--disable_logging also zips the logs onto the desktop: remove the export it causes."""
    before = set(desktop_folder.glob(LOG_EXPORTS))
    try:
        tell("--disable_logging")
    finally:
        for export in set(desktop_folder.glob(LOG_EXPORTS)) - before:
            export.unlink()


def probe(agent_pid: int, say) -> bool:
    """Whether the agent notices a new process within PROBE_TIMEOUT."""
    last = last_log_time(tail(agent_log(agent_pid)))
    logging_was_on = last is not None and datetime.now() - last < timedelta(minutes=1)
    if not logging_was_on and not tell_agent("--enable_logging"):
        say("probe: the agent did not answer --enable_logging within 30 s")
        return False
    try:
        time.sleep(2)  # let the agent open its log afresh
        log = agent_log(agent_pid)
        offset = end_of(log)
        marker = subprocess.Popen(["ping", "-n", "600", "127.0.0.1"], stdout=subprocess.DEVNULL,
                                  creationflags=NO_WINDOW)
        started = time.monotonic()
        try:
            seen = ""
            while time.monotonic() - started < PROBE_TIMEOUT.total_seconds():
                time.sleep(2)
                log = log or agent_log(agent_pid)
                text, offset = read_from(log, offset)
                seen += text
                if marker_seen(seen, marker.pid):
                    say(f"probe: agent noticed a new process after {time.monotonic() - started:.0f} s")
                    return True
                seen = seen[-4096:]  # a match needs only the line, which can be split across reads
            say(f"probe: agent did not notice a new process within {PROBE_TIMEOUT.total_seconds():.0f} s")
            return False
        finally:
            marker.kill()
    finally:
        if not logging_was_on:
            disable_logging(desktop())


def restart_options_plus(say):
    """The same stop and start as bind-easy-switch.ps1: the service starts the agent again in the user's session."""
    subprocess.run(["net", "stop", SERVICE], capture_output=True, creationflags=NO_WINDOW)
    deadline = time.monotonic() + 10
    while AGENT_IMAGE in running_images() and time.monotonic() < deadline:
        time.sleep(0.5)
    for image in running_images():
        if image.startswith(STOPPED_WITH_OPTIONS_PLUS):
            subprocess.run(["taskkill", "/F", "/IM", image], capture_output=True, creationflags=NO_WINDOW)
    time.sleep(1)
    started = subprocess.run(["net", "start", SERVICE], capture_output=True, text=True, creationflags=NO_WINDOW)
    say("restarted Options+" if started.returncode == 0 else f"could not start {SERVICE}: {started.stderr.strip()}")


def watchdog_log() -> Path:
    folder = Path(os.environ["LOCALAPPDATA"]) / "LogiOptionsPlusWatchdog"
    folder.mkdir(exist_ok=True)
    return folder / "watchdog.log"


def say(message: str):
    path = watchdog_log()
    if path.exists() and path.stat().st_size > 1_000_000:
        path.replace(path.with_suffix(".log.1"))
    with open(path, "a", encoding="utf-8") as log:
        log.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n")


def main():
    say("watchdog started")
    decider = Decider()
    next_probe = datetime.now() + PROBE_EVERY
    while True:
        images = running_images()
        probe_ok = None
        if AGENT_IMAGE in images and datetime.now() >= next_probe:
            probe_ok = probe(images[AGENT_IMAGE][0], say)
            # After a miss, look again at once instead of in five minutes.
            next_probe = datetime.now() + (PROBE_EVERY if probe_ok else timedelta(0))
        seen = observe(images, probe_ok)
        reason = decider.decide(seen, datetime.now())
        if reason:
            say(f"restarting Options+: {reason}")
            restart_options_plus(say)
            next_probe = datetime.now() + PROBE_EVERY
        time.sleep(CHECK_EVERY.total_seconds())


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--probe"]:  # one probe, printed: needs no elevation
        agents = running_images().get(AGENT_IMAGE)
        sys.exit(0 if agents and probe(agents[0], print) else 1)
    main()
