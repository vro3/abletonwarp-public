import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from desktop_engine import collect, unique_output
from mp3 import mp3_first_frame, mp3_live_delay_samples
from warp import inspect_output, sidecar_matches


def mp3_fixture(path, encoder=b"LAME3.100", delay=576, padding=100, xing=True, crc=False, id3=False):
    # A controlled first-frame header exercises decoder-offset metadata, not audio decoding.
    data = bytearray(512)
    data[:4] = bytes([0xff, 0xfa if crc else 0xfb, 0x90, 0])
    if xing:
        pos = 4 + 32 + (2 if crc else 0)
        data[pos:pos + 8] = b"Xing\x00\x00\x00\x00"
        ext = pos + 8
        data[ext:ext + 9] = encoder.ljust(9, b"\x00")[:9]
        data[ext + 21:ext + 24] = bytes([delay >> 4, ((delay & 15) << 4) | (padding >> 8), padding & 255])
    if id3:
        data = bytearray(b"ID3\x04\x00\x10\x00\x00\x00\x00" + b"3DI" + b"\x00" * 7) + data
    path.write_bytes(data)


class DecoderOffsets(unittest.TestCase):
    def test_encoder_metadata_changes_alignment(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "track.mp3"
            mp3_fixture(p)
            self.assertEqual(mp3_live_delay_samples(p), 2257)
            mp3_fixture(p, padding=0)
            self.assertEqual(mp3_live_delay_samples(p), 2833)
            mp3_fixture(p, encoder=b"Lame3.100")
            self.assertEqual(mp3_live_delay_samples(p), 1152)
            mp3_fixture(p, xing=False)
            self.assertEqual(mp3_live_delay_samples(p), 0)

    def test_crc_and_id3_footer_do_not_hide_xing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "track.mp3"
            mp3_fixture(p, crc=True, id3=True)
            self.assertTrue(mp3_first_frame(p)["xing"])
            self.assertEqual(mp3_live_delay_samples(p), 2257)

    def test_arbitrary_lame_string_is_not_a_header(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "track.mp3"
            p.write_bytes(b"Not an MPEG frame. LAME should not add delay.")
            self.assertEqual(mp3_live_delay_samples(p), 0)


class TimingSafety(unittest.TestCase):
    def test_bimodal_beats_never_produce_nan_bpm(self):
        import numpy as np
        import timing
        from unittest import mock
        times = [0.5]
        for index in range(40):
            times.append(times[-1] + (0.24 if index % 2 == 0 else 1.00))
        beats = np.array(times)
        attacks = np.zeros(int(beats[-1] * 100) + 200)
        with mock.patch.object(timing, "audio_features", return_value=(float(beats[-1]) + 2.0, attacks)), \
             mock.patch.object(timing, "estimate_tempo", return_value=[{"bpm":96.0}]):
            plan = timing.plan({"source":"synthetic.wav", "beats":beats.tolist(), "downbeats":beats[::4].tolist()})
        self.assertGreater(plan["bpm"], 0)
        self.assertTrue(json.dumps(plan, allow_nan=False))


class OutputSafety(unittest.TestCase):
    def test_live_saved_tempo_rounding_keeps_integrity_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audio = root / "Groove.wav"
            audio.write_bytes(b"original audio fixture")
            entry = {"audio":"Groove.wav", "audio_relative":"Groove.wav", "bpm":104.99,
                     "source_sha256":hashlib.sha256(audio.read_bytes()).hexdigest(),
                     "anchors":[[0,0],[2.285932,4]], "flags":[], "beat_p90_ms":1,
                     "attack_median_ms":1, "stretch_pct":0}
            (root / "Warp manifest.json").write_text(json.dumps({"plans":[entry],"failures":[]}))
            tree = ET.fromstring('''<Ableton><LiveSet><MainTrack><DeviceChain><Mixer><Tempo>
              <Manual Value="104.989998"/></Tempo></Mixer></DeviceChain></MainTrack>
              <AudioClip Time="4"><SampleRef><DefaultSampleRate Value="44100"/></SampleRef>
              <WarpMarkers><WarpMarker SecTime="0" BeatTime="0"/>
              <WarpMarker SecTime="2.285932" BeatTime="4"/></WarpMarkers></AudioClip>
              </LiveSet></Ableton>''')
            def save():
                with gzip.open(root / "Groove.als", "wb") as stream:
                    stream.write(ET.tostring(tree))
            save()
            self.assertEqual(inspect_output(root)["total"], 1)
            tempo = tree.find("LiveSet/MainTrack/DeviceChain/Mixer/Tempo/Manual")
            tempo.set("Value", "104.98"); save()
            with self.assertRaises(ValueError):
                inspect_output(root)
            tempo.set("Value", "104.989998"); save()
            audio.write_bytes(b"changed audio")
            with self.assertRaises(ValueError):
                inspect_output(root)

    def test_existing_output_is_never_selected(self):
        with tempfile.TemporaryDirectory() as d:
            parent = Path(d)
            existing = parent / "Song - Warped"
            existing.mkdir()
            (existing / "keep.txt").write_text("user work")
            self.assertEqual(unique_output(parent, "Song").name, "Song - Warped (2)")
            self.assertEqual((existing / "keep.txt").read_text(), "user work")

    def test_collect_deduplicates_and_does_not_recurse(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "one.wav").write_bytes(b"fixture")
            (p / "nested").mkdir()
            (p / "nested/two.wav").write_bytes(b"fixture")
            self.assertEqual(collect([p, p / "one.wav"]), [(p / "one.wav").resolve()])

    def test_analysis_only_asd_is_not_verified(self):
        markers = [(0, 0), (2, 4)]
        self.assertFalse(sidecar_matches(b"\x06Iwaveform-only", markers))
        record = lambda s, b: b"\x0aWarpMarker" + b"\x00" * 4 + struct.pack("<dd", s, b) + b"\x00"
        self.assertTrue(sidecar_matches(b"\x06I" + b"".join(record(s, b) for s, b in markers), markers))
        self.assertFalse(sidecar_matches(b"\x06I" + record(0, 0) + record(2.2, 4), markers))


if __name__ == "__main__":
    unittest.main()
