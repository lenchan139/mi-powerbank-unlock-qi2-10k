#!/usr/bin/env python3
"""
Xiaomi Powerbank HID Tool — Reverse-engineered protocol from powerbank.mieco.net

Connects to Xiaomi powerbank via HID and allows sending commands.

Usage:
    python3 powerbank_hid.py info       # Connect and show device info
    python3 powerbank_hid.py scan       # Scan for HID devices
    python3 powerbank_hid.py qi2-status # Query Qi2.2 status
    python3 powerbank_hid.py qi2-on     # Enable Qi2.2 wireless charging
    python3 powerbank_hid.py qi2-off    # Disable Qi2.2 wireless charging
    python3 powerbank_hid.py hex <HEX>  # Send raw hex command (e.g. "A5 01 00 6E")
"""

import binascii
import os
import struct
import sys
import time

# Try to import hidapi
try:
    import hid
except ImportError:
    print("Error: hidapi not installed. Run: pip3 install hidapi")
    sys.exit(1)


# ── Protocol Constants ──────────────────────────────────────────────────
HEAD = 0xA5
FRAME_SIZE = 32

# Command IDs (from CC class in the website JS + Qi2.2 extension)
CMD_HELLO = 0x10  # Hello/connect command (16)
CMD_GET_BATTERY_INFO = 0x01
CMD_GET_CELL_STATUS = 0x02
CMD_GET_HISTORY = 0x03
CMD_GET_BATTERY_ID = 0x04
CMD_DISCONNECT = 0x05
CMD_HEARTBEAT = 0x0A
CMD_GET_CELL_TEMP_MODEL = 0x08

# Qi2.2 extension commands (from Rednote ID 1526804696)
CMD_SET_QI2 = 0x06  # Set Qi2.2 on/off
CMD_GET_QI2_STATUS = 0x07  # Query Qi2.2 status

# Response IDs
CMD_BATTERY_RESPONSE = 0x11
CMD_CELL_STATUS_RESPONSE = 0x12
CMD_HISTORY_RESPONSE = 0x13
CMD_BATTERY_ID_RESPONSE = 0x14
CMD_CELL_TEMP_MODEL_RESPONSE = 0x18

# Qi2.2 response IDs
CMD_SET_QI2_RESPONSE = 0x16
CMD_QI2_STATUS_RESPONSE = 0x17

# Known Xiaomi powerbank VID/PID
XIAOMI_VID = 10007  # 0x2717
QINHENG_VID = 6790  # 0x1A86


def crc8(data):
    """CRC-8 with polynomial 0x07 (matching xC.calculateCRC8)"""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def build_hello_packet():
    """Build the Hello packet matching xC.encode('Hello')"""
    packet = bytearray(FRAME_SIZE)
    packet[0] = HEAD
    packet[1] = 0x00  # CMD_HELLO low-level = 0
    packet[2] = 13  # payload length

    # Timestamp (Unix + 28800, uint32 LE)
    ts = int(time.time()) + 28800
    packet[3] = ts & 0xFF
    packet[4] = (ts >> 8) & 0xFF
    packet[5] = (ts >> 16) & 0xFF
    packet[6] = (ts >> 24) & 0xFF

    # Magic string: "xiaomi-pb"
    magic = b"xiaomi-pb"
    packet[7 : 7 + len(magic)] = magic
    # Remaining bytes are already 0

    # CRC over first 16 bytes
    crc = crc8(packet[0:16])
    packet[16] = crc
    return bytes(packet)


def build_crc_command(cmd_id, payload=b""):
    """Build a command packet with CRC, matching CC.buildCrcCommand"""
    frame = bytearray()
    frame.append(HEAD)
    frame.append(cmd_id)
    frame.append(len(payload))
    frame.extend(payload)
    frame.append(crc8(frame))
    # Pad to FRAME_SIZE
    padded = bytearray(FRAME_SIZE)
    padded[: len(frame)] = frame
    return bytes(padded)


def scan_devices():
    """Scan for compatible HID devices"""
    print("\n🔍 Scanning for HID devices...")
    devices = hid.enumerate()
    found = []

    for dev in devices:
        vid = dev["vendor_id"]
        pid = dev["product_id"]

        if vid in (XIAOMI_VID, QINHENG_VID) or vid == 0:
            continue

        # Check if it's our device by trying to match known patterns
        info = f"  VID:0x{vid:04x} PID:0x{pid:04x}"
        if dev.get("product_string"):
            info += f" Product: {dev['product_string']}"
        if dev.get("manufacturer_string"):
            info += f" Mfr: {dev['manufacturer_string']}"

        # Xiaomi powerbanks typically appear with specific VID/PID
        if vid == XIAOMI_VID:
            print(f"  ⚡ XIAOMI DEVICE:  {info}")
            found.append(dev)
        elif (
            "xiaomi" in str(dev.get("product_string", "")).lower()
            or "powerbank" in str(dev.get("product_string", "")).lower()
            or "mi" in str(dev.get("manufacturer_string", "")).lower()
            or "xiaomi" in str(dev.get("manufacturer_string", "")).lower()
        ):
            print(f"  ⚡ MATCH:  {info}")
            found.append(dev)
        else:
            print(f"     {info}")

    if not found:
        print("\n  No Xiaomi powerbank found.")
        print("  Make sure the device is connected and in data transfer mode")
        print("  (press power button 8 times quickly)")

    return found


def find_powerbank():
    """Find and return a connected Xiaomi powerbank HID device"""
    devices = hid.enumerate()

    for dev in devices:
        vid = dev["vendor_id"]
        path = dev["path"]

        # Try connecting to every HID device to check if it responds
        # as a Xiaomi powerbank
        if vid in (XIAOMI_VID, QINHENG_VID):
            try:
                device = hid.device()
                device.open_path(path)
                # Try Hello command
                hello_pkt = build_hello_packet()
                device.write(hello_pkt)
                time.sleep(0.1)
                resp = device.read(FRAME_SIZE, timeout_ms=200)
                if resp and resp[0] == HEAD:
                    device.close()
                    return path
                device.close()
            except Exception:
                pass

        # Also check product string
        prod = str(dev.get("product_string", ""))
        if (
            "xiaomi" in prod.lower()
            or "powerbank" in prod.lower()
            or "mi" in prod.lower()
        ):
            return path

    return None


def decode_hello_response(data):
    """Decode the Hello response"""
    if len(data) < 4 or data[0] != HEAD:
        return None

    cmd = data[1]
    length = data[2]
    payload = data[3 : 3 + length]
    crc_rcv = data[3 + length]

    # Verify CRC
    calc_crc = crc8(data[0 : 3 + length])
    if crc_rcv != calc_crc:
        return {"error": f"CRC mismatch: recv={crc_rcv:02x} calc={calc_crc:02x}"}

    if cmd == CMD_HELLO:  # Response to Hello
        if len(payload) < 23:
            return {"error": f"Payload too short: {len(payload)}"}

        # Device model (first 2 bytes, little-endian hex)
        model_bytes = payload[0:2]
        model_hex = "".join(f"{b:02X}" for b in model_bytes)
        model_le = struct.unpack("<H", model_bytes)[0]

        # Serial number (bytes 2-21, null-terminated string)
        sn_bytes = payload[2:22]
        sn = sn_bytes.split(b"\x00")[0].decode("ascii", errors="replace")

        # Charging status (byte 22)
        status_code = payload[22] if len(payload) > 22 else 0xFF
        status_map = {0: "空闲(Idle)", 1: "充电(Charging)", 2: "放电(Discharging)"}
        status = status_map.get(status_code, f"未知({status_code})")

        return {
            "cmd": "Hello Response",
            "device_model_hex": model_hex,
            "device_model_id": model_le,
            "serial_number": sn,
            "charging_status": status,
        }

    elif cmd == CMD_BATTERY_RESPONSE:  # Battery info response
        if len(payload) < 16:
            return {"error": "Battery response too short"}

        status = payload[0]
        activate = payload[1]
        cycle_count = payload[3] << 8 | payload[2]
        battery_health = payload[5] << 8 | payload[4]
        charge_error = payload[6]
        battery_level = payload[11]
        battery_temp = payload[12] if payload[12] < 128 else payload[12] - 256

        error_map = {0: "正常", 1: "温度异常", 2: "电压异常", 3: "电流异常"}
        return {
            "cmd": "Battery Info Response",
            "status": "成功" if status == 0 else "失败",
            "activate": "已激活" if activate == 1 else "未激活",
            "cycle_count": cycle_count,
            "battery_health": battery_health,
            "battery_level": battery_level,
            "battery_temp_c": battery_temp,
            "charge_error": error_map.get(charge_error, "未知"),
        }

    elif cmd == CMD_CELL_STATUS_RESPONSE:
        return {"cmd": "Cell Status Response", "raw": payload.hex()}

    elif cmd == CMD_CELL_TEMP_MODEL_RESPONSE:
        if len(payload) < 5:
            return {"error": "Cell temp model response too short"}
        hi_temp = payload[1] | (payload[2] << 8)
        lo_temp = payload[3] | (payload[4] << 8)
        if hi_temp > 32767:
            hi_temp -= 65536
        if lo_temp > 32767:
            lo_temp -= 65536
        model_str = payload[5:].split(b"\x00")[0].decode("ascii", errors="replace")
        return {
            "cmd": "Cell Temp Model Response",
            "high_temp": hi_temp,
            "low_temp": lo_temp,
            "model": model_str,
        }

    elif cmd == CMD_HISTORY_RESPONSE:
        return {"cmd": "History Response", "raw": payload.hex()}

    elif cmd == CMD_BATTERY_ID_RESPONSE:
        return {"cmd": "Battery ID Response", "raw": payload.hex()}

    elif cmd == CMD_SET_QI2_RESPONSE:
        return {
            "cmd": "Set Qi2.2 Response",
            "status": "设置成功" if payload and payload[0] == 0 else "设置失败",
            "raw": payload.hex(),
        }

    elif cmd == CMD_QI2_STATUS_RESPONSE:
        if len(payload) >= 2:
            status = payload[1] if len(payload) > 1 else payload[0]
            return {
                "cmd": "Qi2.2 Status Response",
                "qi2_status": "ON" if status == 1 else "OFF",
                "qi2_raw": status,
                "raw": payload.hex(),
            }
        return {"cmd": "Qi2.2 Status Response", "raw": payload.hex()}

    else:
        return {"cmd": f"Unknown (0x{cmd:02x})", "raw": payload.hex()}


def read_response(device, timeout_ms=1000):
    """Read a response from the device"""
    return device.read(FRAME_SIZE, timeout_ms=timeout_ms)


def cmd_info():
    """Connect and display device info"""
    path = find_powerbank()
    if not path:
        print("\n❌ No Xiaomi powerbank found.")
        print("   1. Connect powerbank via USB-C data cable")
        print("   2. Press power button 8x for data transfer mode")
        print("   3. Run this script again")
        return

    print(f"\n✅ Device found! Connecting...")
    device = hid.device()
    device.open_path(path)
    print(f"   Manufacturer: {device.get_manufacturer_string()}")
    print(f"   Product: {device.get_product_string()}")
    print(f"   Serial: {device.get_serial_number_string()}")

    try:
        # ── Step 1: Send Hello ──
        print("\n📤 Sending Hello command...")
        hello_pkt = build_hello_packet()
        device.write(hello_pkt)
        print(f"   Sent: {hello_pkt[:17].hex().upper()}")

        time.sleep(0.2)
        resp = read_response(device)
        if not resp:
            print("   ⏱ No response (timeout)")
            return

        resp_bytes = bytes(resp)
        print(f"   Raw: {resp_bytes[: min(len(resp_bytes), 32)].hex().upper()}")
        decoded = decode_hello_response(resp_bytes)
        if decoded:
            for k, v in decoded.items():
                print(f"   {k}: {v}")

            # Get model ID for looking up
            model_id = decoded.get("device_model_id")
            model_names = {
                9: "小米金沙江充电宝 超薄磁吸 10000 45W (WPB1025S)",
                11: "小米充电宝 磁吸支架 10000 7.5W 2026版 (WPB1007ZX)",
                13: "小米自带线充电宝 10000 口袋版 2026 (P13)",
                14: "小米自带线充电宝 20000 22.5W 2026 (PB2020)",
            }
            if model_id in model_names:
                print(f"   📱 Model: {model_names[model_id]}")

        # ── Step 2: Get Battery Info ──
        print(f"\n📤 Requesting battery info (CMD=0x{CMD_GET_BATTERY_INFO:02x})...")
        cmd_pkt = build_crc_command(CMD_GET_BATTERY_INFO)
        device.write(cmd_pkt)
        print(f"   Sent: {cmd_pkt[:5].hex().upper()}")

        time.sleep(0.2)
        resp = read_response(device)
        if resp:
            resp_bytes = bytes(resp)
            print(f"   Raw: {resp_bytes.hex().upper()}")
            decoded = decode_hello_response(resp_bytes)
            if decoded:
                for k, v in decoded.items():
                    print(f"   {k}: {v}")

        # ── Step 3: Get Cell Temp Model ──
        if model_id and model_id > 14:
            print(
                f"\n📤 Requesting cell temp model (CMD=0x{CMD_GET_CELL_TEMP_MODEL:02x})..."
            )
            cmd_pkt = build_crc_command(CMD_GET_CELL_TEMP_MODEL)
            device.write(cmd_pkt)
            time.sleep(0.2)
            resp = read_response(device)
            if resp:
                cell_resp_bytes = bytes(resp)
                decoded = decode_hello_response(cell_resp_bytes)
                if decoded:
                    for k, v in decoded.items():
                        print(f"   {k}: {v}")

        # ── Step 4: Start heartbeat ──
        print(f"\n📤 Sending heartbeat (CMD=0x{CMD_HEARTBEAT:02x})...")
        hb_pkt = build_crc_command(CMD_HEARTBEAT, b"\x01")
        device.write(hb_pkt)
        time.sleep(0.1)
        print("   ✅ Communication established!")

    finally:
        device.close()


def cmd_qi2_status():
    """Query Qi2.2 status"""
    path = find_powerbank()
    if not path:
        print("\n❌ No Xiaomi powerbank found.")
        return

    print(f"\n✅ Device found! Querying Qi2.2 status...")
    device = hid.device()
    device.open_path(path)
    try:
        # Build query command: A5 07 00 <crc>
        cmd_pkt = build_crc_command(CMD_GET_QI2_STATUS)
        print(f"   Sent: {cmd_pkt[:4].hex().upper()}")
        device.write(cmd_pkt)

        time.sleep(0.3)
        resp = device.read(FRAME_SIZE, timeout_ms=2000)
        if resp:
            resp_bytes = bytes(resp)
            print(f"   Raw: {resp_bytes.hex().upper()}")
            decoded = decode_hello_response(resp_bytes)
            if decoded:
                for k, v in decoded.items():
                    print(f"   {k}: {v}")
        else:
            print("   ⏱ No response")
    finally:
        device.close()


def cmd_qi2_enable():
    """Enable Qi2.2"""
    path = find_powerbank()
    if not path:
        print("\n❌ No Xiaomi powerbank found.")
        return

    print(f"\n✅ Device found! Enabling Qi2.2...")
    device = hid.device()
    device.open_path(path)
    try:
        # Build enable command: A5 06 01 01 <crc>
        cmd_pkt = build_crc_command(CMD_SET_QI2, b"\x01")
        print(f"   Sent: {cmd_pkt[:5].hex().upper()}")
        device.write(cmd_pkt)

        time.sleep(0.3)
        resp = device.read(FRAME_SIZE, timeout_ms=2000)
        if resp:
            resp_bytes = bytes(resp)
            print(f"   Raw: {resp_bytes.hex().upper()}")
            decoded = decode_hello_response(resp_bytes)
            if decoded:
                for k, v in decoded.items():
                    print(f"   {k}: {v}")
        else:
            print("   ⏱ No response")
    finally:
        device.close()


def cmd_qi2_disable():
    """Disable Qi2.2"""
    path = find_powerbank()
    if not path:
        print("\n❌ No Xiaomi powerbank found.")
        return

    print(f"\n✅ Device found! Disabling Qi2.2...")
    device = hid.device()
    device.open_path(path)
    try:
        # Build disable command: A5 06 01 00 <crc>
        cmd_pkt = build_crc_command(CMD_SET_QI2, b"\x00")
        print(f"   Sent: {cmd_pkt[:5].hex().upper()}")
        device.write(cmd_pkt)

        time.sleep(0.3)
        resp = device.read(FRAME_SIZE, timeout_ms=2000)
        if resp:
            resp_bytes = bytes(resp)
            print(f"   Raw: {resp_bytes.hex().upper()}")
            decoded = decode_hello_response(resp_bytes)
            if decoded:
                for k, v in decoded.items():
                    print(f"   {k}: {v}")
        else:
            print("   ⏱ No response")
    finally:
        device.close()


def cmd_hex(hex_str):
    """Send a raw hex command to the device"""
    # Clean up hex string
    hex_str = hex_str.replace(" ", "").replace("\n", "").replace("\t", "")
    if len(hex_str) % 2 != 0:
        print("❌ Hex string must have even number of characters")
        return

    data = binascii.unhexlify(hex_str)

    path = find_powerbank()
    if not path:
        print("\n❌ No Xiaomi powerbank found.")
        return

    print(f"\n✅ Device found! Sending hex command...")
    print(f"   Raw bytes: {data.hex().upper()}")

    device = hid.device()
    device.open_path(path)
    try:
        # Pad to 32 bytes if needed
        if len(data) < FRAME_SIZE:
            padded = bytearray(FRAME_SIZE)
            padded[: len(data)] = data
            data = bytes(padded)
            print(f"   Padded:   {data.hex().upper()}")

        device.write(data)
        print(f"   ✅ Sent!")

        time.sleep(0.3)
        resp = device.read(FRAME_SIZE, timeout_ms=2000)
        if resp:
            print(f"\n📩 Response:")
            resp_bytes = bytes(resp)
            print(f"   Raw: {resp_bytes.hex().upper()}")

            decoded = decode_hello_response(resp_bytes)
            if decoded:
                for k, v in decoded.items():
                    print(f"   {k}: {v}")
            else:
                # Show hex + ASCII
                ascii_repr = "".join(
                    chr(b) if 32 <= b <= 126 else "." for b in resp_bytes
                )
                print(f"   ASCII: {ascii_repr}")
        else:
            print("   ⏱ No response")
    finally:
        device.close()


def cmd_scan():
    """Scan for HID devices"""
    devices = hid.enumerate()
    if not devices:
        print("No HID devices found.")
        return

    print(f"\n📋 Found {len(devices)} HID devices:\n")
    for dev in devices:
        vid = dev["vendor_id"]
        pid = dev["product_id"]
        path = (
            str(dev["path"])[-20:]
            if isinstance(dev["path"], (bytes, bytearray))
            else str(dev["path"])[-20:]
            if dev["path"]
            else "?"
        )
        prod = dev.get("product_string", "") or ""
        mfr = dev.get("manufacturer_string", "") or ""
        usage = dev.get("usage", 0)
        usage_page = dev.get("usage_page", 0)

        is_xiaomi = vid == XIAOMI_VID or vid == QINHENG_VID
        is_match = (
            "xiaomi" in prod.lower()
            or "powerbank" in prod.lower()
            or "mi " in prod.lower()
            or "mi " in mfr.lower()
        )

        marker = " ⚡" if is_xiaomi or is_match else "  "
        print(
            f"{marker} VID:0x{vid:04x} PID:0x{pid:04x} "
            f"Usage:0x{usage_page:04x}:0x{usage:04x}"
        )
        if prod or mfr:
            print(f"     Product: {prod}")
            print(f"     Mfr:     {mfr}")


def print_usage():
    print(__doc__)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    command = sys.argv[1]

    if command == "scan":
        cmd_scan()
    elif command == "info":
        cmd_info()
    elif command == "qi2-status":
        cmd_qi2_status()
    elif command == "qi2-on":
        cmd_qi2_enable()
    elif command == "qi2-off":
        cmd_qi2_disable()
    elif command == "hex":
        if len(sys.argv) < 3:
            print("Usage: python3 powerbank_hid.py hex <HEX_STRING>")
            sys.exit(1)
        cmd_hex(sys.argv[2])
    else:
        print(f"Unknown command: {command}")
        print_usage()
