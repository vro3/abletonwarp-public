# Local runtime

The folder-oriented agent skill uses FFmpeg/ffprobe and Python 3.12. Its Live 12.4 template and ASD reader are bundled in `scripts/`; no separate studio-tool checkout is needed. The packaged Mac app includes these dependencies and does not require this setup.

When needed, create the cache and runtime using `uv venv --python 3.12`, then install `beat-this==1.1.0`, `torch==2.8.0` and `torchaudio==2.8.0` into that venv with `uv pip install --python <cache>/venv/bin/python`. The cache is `~/Library/Caches/abletonwarp`. The official checkpoint is [final0.ckpt](https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt). Download it to a temporary filename and rename to `final0.ckpt` after a successful download. Audio stays on the Mac. No model download is needed if the checkpoint is already present.
