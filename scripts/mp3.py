"""MP3 decoder alignment shared with the performance-session builder."""
from pathlib import Path

def mp3_first_frame(audio_path: Path):
    """
    Read the first MPEG audio frame of an MP3: its size in samples, whether it is a Xing/Info
    header frame, and (if that frame carries a LAME extension) the encoder name, encoder delay
    and end padding. Returns None when no frame is found.
    """
    with audio_path.open("rb") as fh:
        head = fh.read(10)
        off = 0
        if head[:3] == b"ID3" and len(head) == 10:
            sz = ((head[6] & 0x7F) << 21) | ((head[7] & 0x7F) << 14) | ((head[8] & 0x7F) << 7) | (head[9] & 0x7F)
            off = 10 + sz + (10 if head[5] & 0x10 else 0)   # tag, plus its footer when flagged
        fh.seek(off)
        buf = fh.read(65536)
    i = 0
    while i < len(buf) - 4:
        if (buf[i] == 0xFF and (buf[i + 1] & 0xE0) == 0xE0            # frame sync
                and ((buf[i + 1] >> 3) & 3) != 1                        # a real MPEG version
                and ((buf[i + 1] >> 1) & 3) == 1                        # Layer III
                and ((buf[i + 2] >> 4) & 0xF) not in (0, 15)            # a real bitrate
                and ((buf[i + 2] >> 2) & 3) != 3):                      # a real sample rate
            break
        i += 1
    else:
        return None
    mpeg1 = ((buf[i + 1] >> 3) & 3) == 3
    mono = ((buf[i + 3] >> 6) & 3) == 3
    crc_size = 0 if buf[i + 1] & 1 else 2
    tag_at = i + 4 + crc_size + ((17 if mono else 32) if mpeg1 else (9 if mono else 17))
    info = {"frame": 1152 if mpeg1 else 576, "xing": buf[tag_at:tag_at + 4] in (b"Xing", b"Info"),
            "encoder": "", "delay": None, "padding": None}
    if info["xing"]:
        flags = int.from_bytes(buf[tag_at + 4:tag_at + 8], "big")
        ext = tag_at + 8 + (4 if flags & 1 else 0) + (4 if flags & 2 else 0) + (100 if flags & 4 else 0) + (4 if flags & 8 else 0)
        d = buf[ext + 0x15:ext + 0x18]
        if len(d) == 3:
            info["encoder"] = buf[ext:ext + 9].split(b"\x00")[0].decode("latin1", "replace")
            info["delay"] = (d[0] << 4) | (d[1] >> 4)
            info["padding"] = ((d[1] & 0x0F) << 8) | d[2]
    return info

def mp3_live_delay_samples(audio_path: Path) -> int:
    """
    How many samples LATER the music sits in Ableton Live's decode of this file than in ffmpeg's
    decode (which is what the warp grid, lyrics and chords are measured on). Adding
    mp3_live_delay_samples(path) / sample_rate to every WarpMarker/@SecTime puts Live's waveform
    back on the grid.

    Measured, not assumed: on 2026-12-01 Live 12.4's own Decoding Cache
    (~/Library/Caches/Ableton/Cache/Decoding) was cross-correlated against ffmpeg's decode for
    43 source MP3s and 56 builder-made MP3 stems. Every file fit this rule:

      first frame is NOT a Xing/Info frame ...................... 0     (7 files; both decoders agree)
      Xing/Info frame, LAME extension ffmpeg does not trust ..... 1152  (1 file, "Lame3.100")
      Xing/Info + LAME/Lavf/Lavc extension, end padding > 0 ..... 2257  (28 songs + 56 stems)
      Xing/Info + LAME/Lavf/Lavc extension, end padding = 0 ..... 2833  (7 files, older Lavf/Lavc)

    Why: ffmpeg drops the Xing/Info frame (one frame) and, only when the extension names LAME,
    Lavf or Lavc, also trims encoder delay + 529; Live keeps all of it. Files written by older
    ffmpeg (padding field 0) sit a further half frame later in Live. A flat "+2257 for any MP3
    with LAME in it, +529 otherwise" was wrong for 15 of the 43 source MP3s, by 12 to 51 ms.
    scripts/check_live_offsets.py repeats the measurement.
    .m4a / .wav / .flac / .aif: 0.
    """
    if audio_path.suffix.lower() != ".mp3":
        return 0
    try:
        f = mp3_first_frame(audio_path)
    except OSError:
        return 0
    if not f or not f["xing"]:
        return 0
    if f["delay"] is not None and f["encoder"][:4] in ("LAME", "Lavf", "Lavc"):
        return f["frame"] + f["delay"] + 529 + (f["frame"] // 2 if f["padding"] == 0 else 0)
    return f["frame"]
