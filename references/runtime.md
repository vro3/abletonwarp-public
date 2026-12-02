# Local runtime

The skill uses FFmpeg/ffprobe, Python 3.12, and the same Ableton Live 12.4 template and ASD record reader as the local batch tool in `/Users/vr/Performance Percussion/ableton-export/batch-warp/`. Check that checkout before attempting to recreate it.

When needed, create the cache and runtime using `uv venv --python 3.12`, then install `beat-this==1.1.0`, `torch==2.8.0` and `torchaudio==2.8.0` into that venv with `uv pip install --python <cache>/venv/bin/python`. The cache is `~/Library/Caches/abletonwarp`. The official checkpoint is [final0.ckpt](https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt). Download it to a temporary filename and rename to `final0.ckpt` after a successful download. Audio stays on the Mac. No model download is needed if the checkpoint is already present.
