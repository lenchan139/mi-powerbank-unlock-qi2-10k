#!/usr/bin/env python3
"""
USB Device Monitor
Monitors for new USB devices and detects how they appear on the system.
Useful for identifying powerbanks, serial adapters, network interfaces, etc.
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime

# ANSI colors
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
MAGENTA = "\033[95m"
RESET = "\033[0m"
BOLD = "\033[1m"


def timestamp():
    return datetime.now().strftime("%H:%M:%S")


def run(cmd):
    """Run a shell command and return output."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        return result.stdout.strip()
    except Exception as e:
        return f"<error: {e}>"


def get_usb_devices():
    """Get current USB device tree."""
    return run(["system_profiler", "SPUSBDataType", "-json"])


def get_dev_entries():
    """List interesting /dev entries."""
    dev = os.listdir("/dev")
    interesting = [
        d
        for d in dev
        if any(
            d.startswith(p)
            for p in [
                "tty.",
                "cu.",
                "disk",
                "rdisk",
            ]
        )
    ]
    return sorted(interesting)


def get_network_interfaces():
    """List network interfaces."""
    return run(["ifconfig", "-l"])


def get_network_details():
    """Get detailed network interface info."""
    return run(["ifconfig"])


def get_ioreg_serial():
    """Get IOKit registry for serial devices."""
    return run(
        ["ioreg", "-p", "IOService", "-l", "-w", "0", "-r", "-c", "IOSerialBSDClient"]
    )


def get_diskutil_list():
    """Get diskutil list."""
    return run(["diskutil", "list"])


def print_section(title, content):
    if content and content != "" and "<error" not in content:
        print(f"\n  {CYAN}{BOLD}{title}:{RESET}")
        for line in content.split("\n"):
            print(f"    {line}")
    elif content and "<error" in content:
        print(f"\n  {YELLOW}{title}: {content}{RESET}")
    else:
        print(f"\n  {YELLOW}{title}: (none){RESET}")


def main():
    print(f"\n{BOLD}{MAGENTA}═" * 60)
    print(f"  USB Device Monitor — Watching for new devices...")
    print(f"  Press Ctrl+C to stop{RESET}")
    print(f"{MAGENTA}═" * 60)

    # Snapshot current state
    prev_dev = set(get_dev_entries())
    prev_usb_json = get_usb_devices()

    print(f"\n{GREEN}[{timestamp()}] Monitoring started. Recording baseline...{RESET}")

    # Print initial baseline
    print(f"\n{BOLD}── Current State ──{RESET}")

    try:
        usb_data = json.loads(prev_usb_json)
        print_section("USB Devices (system_profiler)", json.dumps(usb_data, indent=2))
    except json.JSONDecodeError:
        print_section("USB Devices (system_profiler)", prev_usb_json)

    print_section("/dev entries", "\n".join(prev_dev))
    print_section("Network interfaces", get_network_interfaces())

    print(f"\n{GREEN}[{timestamp()}] Now plug in your powerbank...{RESET}")
    print(f"{YELLOW}  Watching for changes (polling every 2s)...{RESET}")

    first_change = True

    while True:
        time.sleep(2)

        current_dev = set(get_dev_entries())
        current_usb_json = get_usb_devices()

        new_dev = current_dev - prev_dev
        removed_dev = prev_dev - current_dev

        changes = []

        if new_dev:
            changes.append(("NEW /dev entries", new_dev))
        if removed_dev:
            changes.append(("REMOVED /dev entries", removed_dev))

        # Check for network interface changes
        current_net = set(get_network_interfaces().split())
        if "prev_net" not in dir():
            prev_net = current_net
        new_net = current_net - prev_net
        if new_net:
            changes.append(("NEW network interfaces", new_net))

        # Check USB JSON changes (simplified: compare raw string length)
        if current_usb_json != prev_usb_json and (new_dev or new_net):
            changes.append(("USB tree CHANGED", True))

        if changes:
            print(f"\n{BOLD}{GREEN}[{timestamp()}] ⚡ CHANGE DETECTED!{RESET}")

            for label, data in changes:
                if label == "USB tree CHANGED":
                    print(f"\n  {CYAN}{BOLD}Full USB Tree:{RESET}")
                    try:
                        usb_data = json.loads(current_usb_json)
                        print(f"    {json.dumps(usb_data, indent=2)}")
                    except json.JSONDecodeError:
                        for line in current_usb_json.split("\n"):
                            print(f"    {line}")
                elif isinstance(data, set):
                    print(f"\n  {CYAN}{BOLD}{label}:{RESET}")
                    for item in sorted(data):
                        print(f"    {GREEN}+ {item}{RESET}")
                        # If it's a /dev entry, get more info
                        if item.startswith("tty.") or item.startswith("cu."):
                            dev_path = f"/dev/{item}"
                            info = run(["ls", "-la", dev_path])
                            for line in info.split("\n"):
                                print(f"      {line}")
                else:
                    print(f"\n  {CYAN}{BOLD}{label}:{RESET}")
                    for line in str(data).split("\n"):
                        print(f"    {line}")

            # If we detected new serial devices, try to communicate
            serial_devices = {d for d in new_dev if d.startswith("cu.")}
            if serial_devices:
                print(
                    f"\n  {GREEN}{BOLD}→ Serial device detected! Attempting probe...{RESET}"
                )
                for dev in sorted(serial_devices):
                    dev_path = f"/dev/{dev}"
                    print(f"\n  {YELLOW}  Probing {dev_path}...{RESET}")
                    # Try to read from serial port with a short timeout
                    probe = run(["ls", "-la", dev_path])
                    print(f"    {probe}")

                    # Get IOKit info about this serial device
                    ioreg = run(
                        [
                            "ioreg",
                            "-p",
                            "IOService",
                            "-l",
                            "-w",
                            "0",
                            "-r",
                            "-c",
                            "IOSerialBSDClient",
                        ]
                    )
                    if dev in ioreg:
                        # Find the relevant section
                        lines = ioreg.split("\n")
                        found = False
                        for i, line in enumerate(lines):
                            if dev in line:
                                found = True
                            if found:
                                print(f"    {line}")
                                if line.strip().startswith("}") and not any(
                                    d in line for d in ["+", "|"]
                                ):
                                    break

            # Also check for new network interfaces (might be USB network/RNDIS)
            if new_net:
                print(f"\n  {YELLOW}{BOLD}→ Network interface details:{RESET}")
                for iface in sorted(new_net):
                    details = run(["ifconfig", iface])
                    for line in details.split("\n"):
                        print(f"    {line}")

            # Probe the USB device with ioreg for detailed info
            print(f"\n  {MAGENTA}{BOLD}→ Probing USB device details (ioreg):{RESET}")
            ioreg_usb = run(["ioreg", "-p", "IOUSB", "-l", "-w", "0"])
            # Just show last ~40 lines to see new device
            lines = ioreg_usb.split("\n")
            # Filter for interesting properties
            keywords = [
                "product",
                "vendor",
                "serial",
                "manufacturer",
                "qi2",
                "qi",
                "wireless",
                "powerbank",
            ]
            for i, line in enumerate(lines):
                if any(k in line.lower() for k in keywords):
                    # Show context (a few lines around the match)
                    start = max(0, i - 1)
                    end = min(len(lines), i + 4)
                    for j in range(start, end):
                        print(f"    {lines[j]}")
                    print()

            prev_usb_json = current_usb_json
            first_change = False

        prev_dev = current_dev
        prev_net = current_net


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{YELLOW}Monitoring stopped.{RESET}")
        sys.exit(0)
