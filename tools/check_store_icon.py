"""Fail a store build before upload if the required Mac icon is absent."""
from pathlib import Path
import struct
import sys


def check_icon(path):
    data = Path(path).read_bytes()
    if data[:4] != b"icns" or len(data) < 8 or struct.unpack(">I", data[4:8])[0] != len(data):
        raise ValueError("Invalid AppIcon.icns container")
    offset = 8
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError("Truncated ICNS entry")
        tag = data[offset:offset + 4]
        size = struct.unpack(">I", data[offset + 4:offset + 8])[0]
        if size < 8 or offset + size > len(data):
            raise ValueError("Invalid ICNS entry length")
        if tag == b"ic10":
            payload = data[offset + 8:offset + size]
            if payload[:8] == b"\x89PNG\r\n\x1a\n":
                if len(payload) < 24 or struct.unpack(">II", payload[16:24]) != (1024, 1024):
                    raise ValueError("Mac app icon must include a 1024x1024 image")
            return
        offset += size
    raise ValueError("AppIcon.icns is missing the 512pt @2x (ic10) image")


if __name__ == "__main__":
    check_icon(sys.argv[1])
    print("PASS: Mac app icon includes its required 512pt @2x image")
