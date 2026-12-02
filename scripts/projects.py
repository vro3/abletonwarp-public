import copy
import gzip
import hashlib
import math
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET

from batch_warp import TEMPLATE, set_value, write_staging_set


def mp3_live_delay_samples(audio_path: Path) -> int:
    """
    Sample offset between ffmpeg (which strips LAME Info/Xing frames + encoder delay so 0.0s is the
    first musical sample) and Ableton Live 12's internal MP3 decoder (which keeps them):
      - .mp3 with Xing/Info/LAME frame: +2257 samples (+51.179 ms @ 44.1 kHz)
      - headerless .mp3: +529 samples (MPEG synthesis filter delay)
      - .m4a / .wav / .flac / .aif: 0 samples
    """
    if audio_path.suffix.lower() != ".mp3":
        return 0
    head = audio_path.open("rb").read(8192)
    off = 0
    if head[:3] == b"ID3" and len(head) >= 10:
        sz = ((head[6] & 0x7F) << 21) | ((head[7] & 0x7F) << 14) | ((head[8] & 0x7F) << 7) | (head[9] & 0x7F)
        off = 10 + sz
        if off + 2048 > len(head):
            with audio_path.open("rb") as fh:
                fh.seek(off)
                window = fh.read(4096)
        else:
            window = head[off:off + 4096]
    else:
        window = head[:4096]
    if b"Xing" in window or b"Info" in window or b"LAME" in window:
        return 2257
    return 529

def read(path):
    with gzip.open(path, "rb") as handle:
        return ET.parse(handle)

def write(path, tree):
    with gzip.open(path, "wb") as handle:
        tree.write(handle, encoding="utf-8", xml_declaration=True)

def place(clip, position, length):
    clip.set("Time", str(position))
    set_value(clip, "CurrentStart", position)
    set_value(clip, "CurrentEnd", position + length)

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def build(output, plans):
    output.mkdir()
    (output / "Ableton Project Info").mkdir()
    assembly = read(TEMPLATE)
    assembly_song = assembly.getroot().find("LiveSet")
    assembly_track = assembly_song.find("Tracks/AudioTrack")
    event_list = next(parent for parent in assembly_track.iter() if parent.find("AudioClip") is not None)
    event_list.remove(event_list.find("AudioClip"))
    set_value(assembly_track, "Name/EffectiveName", "Warped copies")
    set_value(assembly_track, "Name/UserName", "Warped copies")
    set_value(assembly_song, "Transport/CurrentTime", 0)
    set_value(assembly_song, "SequencerNavigator/BeatTimeHelper/CurrentZoom", .4)
    cursor = 4.
    for number, plan in enumerate(plans):
        source = Path(plan["audio"])
        project = output / source.stem
        (project / "Ableton Project Info").mkdir(parents=True)
        audio = project / source.name
        shutil.copyfile(source, audio)
        if sha(source) != sha(audio):
            raise ValueError(f"Copied audio differs from the source: {audio}")
        stage = write_staging_set(audio, plan["duration"], 0, plan["bpm"])
        tree = read(stage)
        song = tree.getroot().find("LiveSet")
        clip = next(song.iter("AudioClip"))
        markers = clip.find("WarpMarkers")
        markers.clear()
        start_b = plan["start_beat"]
        end_b = plan["anchors"][-1][1]
        length = end_b - start_b
        sr = int(clip.find("SampleRef/DefaultSampleRate").get("Value"))
        delay_s = mp3_live_delay_samples(audio) / float(sr)
        for index, (seconds, beat) in enumerate(plan["anchors"]):
            ET.SubElement(markers, "WarpMarker", Id=str(index + 1),
                          SecTime=str(round(seconds + delay_s, 6)), BeatTime=str(beat))
        for key, value in {
            "LoopStart": start_b, "LoopEnd": end_b, "StartRelative": 0, "OutMarker": end_b,
            "HiddenLoopStart": start_b, "HiddenLoopEnd": end_b,
        }.items():
            set_value(clip, "Loop/" + key, value)
        set_value(clip, "ScrollerTimePreserver/RightTime", min(end_b, start_b + 32))
        set_value(clip, "ScrollerTimePreserver/LeftTime", 0)
        place(clip, 4 + start_b, length)
        set_value(song, "Transport/CurrentTime", 0)
        set_value(song, "SequencerNavigator/BeatTimeHelper/CurrentZoom", .02634)
        for ts in song.iter("TimeSelection"):
            set_value(ts, "AnchorTime", 0)
            set_value(ts, "OtherTime", 0)
        write(stage, tree)
        batch_clip = copy.deepcopy(clip)
        batch_clip.set("Id", str(number))
        set_value(batch_clip, "SampleRef/FileRef/RelativePath", str(audio.relative_to(output)))
        place(batch_clip, cursor + start_b, length)
        event_list.append(batch_clip)
        cursor = math.ceil((cursor + end_b) / 4) * 4 + 4
    write(output / "Warped Tracks - Batch ASD.als", assembly)

