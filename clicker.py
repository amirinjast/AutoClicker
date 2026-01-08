#!/usr/bin/env python
"""
Modern CLI high-speed clicker (Finglish UI, [EVENT] logs, colored, randomization, burst mode, emergency stop)
Developed by: Amirhossein Akhoundi
GitHub: https://github.com/amirinjast/
Telegram: t.me/akaCinnamon
Website: devnu.ir
"""

import ctypes
import time
import threading
import sys
import subprocess
import argparse
import random
from datetime import datetime, timedelta

# ---------------------------
# Auto-install helper
# ---------------------------
def ensure_package(pkg_name: str):
    try:
        __import__(pkg_name)
        return True
    except ImportError:
        print(f"[EVENT] Installing {pkg_name} ...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg_name])
            print(f"[EVENT] Installed {pkg_name}")
            return True
        except subprocess.CalledProcessError:
            print(f"[EVENT] Failed to install {pkg_name}. Please install manually.")
            return False

for pkg in ["keyboard", "rich", "mouse"]:
    if not ensure_package(pkg):
        sys.exit(1)

import keyboard
import mouse  # emergency stop by screen corner
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.align import Align
from rich.text import Text
from rich.progress import Progress, BarColumn, TimeElapsedColumn, TextColumn
from rich.box import ROUNDED

console = Console()

# ---------------------------
# Signature / Credits
# ---------------------------
def show_signature(title="[EVENT] Credits"):
    text = Text()
    text.append("[EVENT] Developed by: ", style="bold cyan")
    text.append("Amirhossein Akhoundi\n", style="bold white")
    text.append("[EVENT] GitHub: ", style="bold green")
    text.append("https://github.com/amirinjast/\n", style="white underline")
    text.append("[EVENT] Telegram: ", style="bold magenta")
    text.append("t.me/akaCinnamon\n", style="white underline")
    text.append("[EVENT] Website: ", style="bold yellow")
    text.append("devnu.ir\n", style="white underline")
    panel = Panel(
        Align.left(text),
        title=title,
        border_style="bright_blue",
        box=ROUNDED,
        padding=(1, 2)
    )
    console.print(panel)

# ---------------------------
# WinAPI structures & constants
# ---------------------------
INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP   = 0x0004

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.c_void_p)
    ]

class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("mi", MOUSEINPUT)
    ]

SendInput = ctypes.windll.user32.SendInput
SendInput.argtypes = (ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int)
SendInput.restype = ctypes.c_uint

# timeBeginPeriod/timeEndPeriod for better timer granularity
try:
    winmm = ctypes.WinDLL('winmm')
    timeBeginPeriod = winmm.timeBeginPeriod
    timeEndPeriod = winmm.timeEndPeriod
except Exception:
    winmm = None
    timeBeginPeriod = None
    timeEndPeriod = None

# ---------------------------
# Helpers
# ---------------------------
def make_mouse_input(down: bool) -> INPUT:
    flags = MOUSEEVENTF_LEFTDOWN if down else MOUSEEVENTF_LEFTUP
    mi = MOUSEINPUT(0, 0, 0, flags, 0, None)
    return INPUT(INPUT_MOUSE, mi)

def send_input_array(arr, n):
    ptr = ctypes.cast(arr, ctypes.POINTER(INPUT))
    sent = SendInput(n, ptr, ctypes.sizeof(INPUT))
    return sent

def parse_time_hhmm(s: str):
    try:
        hh, mm = s.split(":")
        hh = int(hh) % 24
        mm = int(mm) % 60
        now = datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        return target
    except Exception:
        return None

def schedule_seconds(start_time_str=None, delay=None):
    if start_time_str:
        t = parse_time_hhmm(start_time_str)
        if t:
            return max(0, (t - datetime.now()).total_seconds())
    if delay is not None:
        try:
            return max(0, float(delay))
        except Exception:
            return 0
    return 0

# ---------------------------
# Clicker core
# ---------------------------
stop_event = threading.Event()
clicker_thread = None
thread_lock = threading.Lock()

def corner_emergency_triggered(threshold_px=5):
    try:
        x, y = mouse.get_position()
        return x <= threshold_px and y <= threshold_px
    except Exception:
        return False

def clicker_loop(cps_min=480, cps_max=520, batch_clicks=50, duration=None, burst=False, live=None, progress_task=None, progress=None):
    # request 1ms timer resolution if possible
    if timeBeginPeriod:
        try:
            timeBeginPeriod(1)
        except Exception:
            pass

    events_per_click = 2
    events_per_batch = batch_clicks * events_per_click

    # prebuild array once
    ArrayType = INPUT * events_per_batch
    arr = ArrayType()
    for i in range(batch_clicks):
        arr[2*i] = make_mouse_input(True)
        arr[2*i + 1] = make_mouse_input(False)

    start_time = time.perf_counter()
    next_time = start_time
    total_clicks = 0
    total_events = 0

    def make_panel(current_cps):
        t = time.perf_counter() - start_time
        cps = (total_clicks / t) if t > 0 else 0
        table = Table.grid(expand=True)
        table.add_column(justify="left")
        table.add_column(justify="right")
        table.add_row("[bold cyan]CPS range[/]", f"[bold white]{cps_min}–{cps_max}")
        table.add_row("[bold cyan]Batch[/]", f"[bold white]{batch_clicks}")
        table.add_row("[bold cyan]Burst[/]", f"[bold white]{'ON' if burst else 'OFF'}")
        table.add_row("[bold cyan]Elapsed[/]", f"[bold white]{t:.2f}s")
        table.add_row("[bold cyan]Clicks[/]", f"[bold white]{total_clicks}")
        table.add_row("[bold cyan]Actual CPS[/]", f"[bold white]{cps:.2f}")
        table.add_row("[bold cyan]Current CPS[/]", f"[bold green]{current_cps}")
        return Panel(table, title="[EVENT] Clicker", border_style="green", box=ROUNDED)

    console.print(Panel("[EVENT] Ready to start — press '+'", title="[EVENT] Status", border_style="green", box=ROUNDED))
    if live:
        live.update(make_panel("—"))

    while not stop_event.is_set():
        # emergency stop by screen corner
        if corner_emergency_triggered():
            console.print(Panel("[EVENT] Emergency stop triggered (corner top-left)", title="[EVENT] Stop", border_style="red", box=ROUNDED))
            break

        # randomized CPS for this batch
        current_cps = random.randint(cps_min, cps_max)
        batch_interval = batch_clicks / float(current_cps)

        # send batch
        sent = send_input_array(arr, events_per_batch)
        total_events += sent
        total_clicks += batch_clicks

        # visual feedback
        if live:
            live.update(make_panel(current_cps))
        if progress and progress_task is not None:
            progress.advance(progress_task, batch_clicks)

        # duration check
        if duration is not None and (time.perf_counter() - start_time) >= duration:
            break

        # pacing vs burst
        if not burst:
            next_time += batch_interval
            sleep_time = next_time - time.perf_counter()
            if sleep_time > 0:
                time.sleep(sleep_time)
            else:
                next_time = time.perf_counter()
        # else: no sleep, full speed

    elapsed = time.perf_counter() - start_time
    actual_cps = (total_clicks / elapsed) if elapsed > 0 else 0
    style = "green" if actual_cps >= cps_min else "yellow"
    console.print(Panel(f"[EVENT] Clicker stopped.\nElapsed: {elapsed:.3f}s\nClicks: {total_clicks}\nEvents: {total_events}\nActual CPS: {actual_cps:.2f}", title="[EVENT] Result", border_style=style, box=ROUNDED))

    if timeEndPeriod:
        try:
            timeEndPeriod(1)
        except Exception:
            pass

def start_clicker(cps_min=480, cps_max=520, batch_clicks=50, duration=None, burst=False):
    global clicker_thread
    with thread_lock:
        if clicker_thread and clicker_thread.is_alive():
            console.print(Panel("[EVENT] Clicker already running", title="[EVENT] Info", border_style="cyan", box=ROUNDED))
            return
        stop_event.clear()

        # live and progress UI
        live = Live(refresh_per_second=12, console=console)
        progress = Progress(
            TextColumn("[EVENT] [bold]Clicks[/]:"),
            BarColumn(),
            TextColumn("{task.completed}"),
            TimeElapsedColumn(),
            console=console,
            transient=True
        )
        progress_task = progress.add_task("[EVENT] Progress", total=None)

        clicker_thread = threading.Thread(
            target=_thread_wrapper,
            args=(cps_min, cps_max, batch_clicks, duration, burst, live, progress_task, progress),
            daemon=True
        )
        clicker_thread.start()
        console.print(Panel("[EVENT] Clicker started (press '-' to stop, ESC to exit)", title="[EVENT] Start", border_style="green", box=ROUNDED))

def _thread_wrapper(cps_min, cps_max, batch_clicks, duration, burst, live, progress_task, progress):
    with live, progress:
        clicker_loop(cps_min, cps_max, batch_clicks, duration, burst, live, progress_task, progress)

def stop_clicker():
    if not stop_event.is_set():
        stop_event.set()
        console.print(Panel("[EVENT] Stopping clicker...", title="[EVENT] Stop", border_style="red", box=ROUNDED))

def on_exit():
    stop_clicker()
    time.sleep(0.1)
    show_signature(title="[EVENT] Credits — exiting")
    console.print(Panel("[EVENT] Exiting program", title="[EVENT] Exit", border_style="magenta", box=ROUNDED))
    sys.exit(0)

# ---------------------------
# CLI / Finglish UI
# ---------------------------
def build_header(cps_min, cps_max, batch_clicks, burst, start_spec, duration):
    header = Text()
    header.append("=== High-speed Clicker ===\n", style="bold white on blue")
    header.append(f"[EVENT] CPS range = {cps_min}–{cps_max}\n", style="bold cyan")
    header.append(f"[EVENT] Batch = {batch_clicks}\n", style="bold cyan")
    header.append(f"[EVENT] Burst = {'ON' if burst else 'OFF'}\n", style="bold cyan")
    if start_spec:
        header.append(f"[EVENT] Start spec: {start_spec}\n", style="cyan")
    if duration:
        header.append(f"[EVENT] Duration: {duration}s\n", style="cyan")
    header.append("[EVENT] Hotkeys: '+' start, '-' stop, ESC exit\n", style="yellow")
    header.append("[EVENT] Barname be Finglish neveshte shode\n\n", style="white")
    header.append("Developed by: Amirhossein Akhoundi\n", style="bold white")
    header.append("GitHub: https://github.com/amirinjast/\n", style="white")
    header.append("Telegram: t.me/akaCinnamon\n", style="white")
    header.append("Website: devnu.ir\n", style="white")
    return Panel(Align.left(header), border_style="bright_blue", box=ROUNDED, padding=(1, 2))

def main():
    parser = argparse.ArgumentParser(prog="clicker", add_help=False)
    parser.add_argument("--cps-min", type=int, default=480, help="min CPS")
    parser.add_argument("--cps-max", type=int, default=520, help="max CPS")
    parser.add_argument("--batch", type=int, default=50, help="batch clicks")
    parser.add_argument("--burst", action="store_true", help="burst mode (no pacing)")
    parser.add_argument("--start", default=None, help="HH:MM or delay=sec")
    parser.add_argument("--duration", type=float, default=None, help="duration seconds")
    parser.add_argument("-h","--help", action="store_true", help="show help")
    args = parser.parse_args()

    if args.help:
        console.print("Usage: python clicker_modern.py --cps-min 480 --cps-max 520 --batch 50 --burst --start 12:30 --duration 10", style="bold")
        sys.exit(0)

    cps_min = args.cps_min
    cps_max = args.cps_max
    batch_clicks = args.batch
    burst = args.burst
    duration = args.duration

    start_spec = None
    delay = None
    if args.start:
        if args.start.startswith("delay="):
            delay = float(args.start.split("=",1)[1])
            start_spec = f"delay={delay}s"
        else:
            start_spec = args.start

    console.print(build_header(cps_min, cps_max, batch_clicks, burst, start_spec, duration))
    show_signature(title="[EVENT] Credits")

    wait_seconds = schedule_seconds(start_spec, delay)
    if wait_seconds > 0:
        target_time = datetime.now() + timedelta(seconds=wait_seconds)
        console.print(Panel(f"[EVENT] Barname dar {target_time.strftime('%Y-%m-%d %H:%M:%S')} shoru mikone (wait {wait_seconds:.1f}s).", title="[EVENT] Schedule", border_style="yellow", box=ROUNDED))
        end_wait = time.perf_counter() + wait_seconds
        while time.perf_counter() < end_wait:
            if keyboard.is_pressed('esc'):
                console.print(Panel("[EVENT] Start canceled by ESC", title="[EVENT] Cancel", border_style="red", box=ROUNDED))
                on_exit()
            time.sleep(0.1)

    keyboard.add_hotkey('+', lambda: start_clicker(cps_min, cps_max, batch_clicks, duration, burst))
    keyboard.add_hotkey('-', stop_clicker)
    keyboard.add_hotkey('esc', on_exit)

    console.print(Panel("[EVENT] Ready. Press + to start, - to stop, ESC to exit.", title="[EVENT] Controls", border_style="green", box=ROUNDED))
    try:
        keyboard.wait()  # wait until ESC triggers exit
    except KeyboardInterrupt:
        on_exit()

if __name__ == "__main__":
    main()