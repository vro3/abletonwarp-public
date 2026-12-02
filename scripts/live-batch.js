// Run in Codex's cua_repl after connecting to Ableton Live with cua.getApp.
async function runLiveWarpBatch(live, jobs, { clipTitlePoint = [55, 124] } = {}) {
  const state = () => live.getAXState({ emit: false, disableDiffing: true });
  const lines = (snapshot) => snapshot.split("\n");
  const heading = (snapshot) => lines(snapshot)[0];
  const markerLines = (snapshot) => lines(snapshot).filter(
    (line) => /^\s*\d+ container .* Warp, ID: .*\.WarpMarker/.test(line),
  );
  const clipStart = (snapshot) => lines(snapshot).find((line) => /container .* Clip Start,/.test(line))?.trim();
  const clipEnd = (snapshot) => lines(snapshot).find((line) => /container .* Clip End,/.test(line))?.trim();
  const selected = (snapshot, name) => snapshot.includes(`Value: ${name}, ID: ClipDetailView.Header`);
  const clipRange = (line) => line?.trim().replace(/^\d+ /, "");

  function index(snapshot, predicate, description) {
    const line = lines(snapshot).find(predicate);
    const match = line?.match(/^\s*(\d+) /);
    if (!match) throw new Error(`Live control missing: ${description}`);
    return Number(match[1]);
  }

  async function click(snapshot, pattern, options) {
    await live.click(index(snapshot, (line) => pattern.test(line), pattern.source), options);
    return state();
  }

  async function openFile(path) {
    let snapshot = await state();
    if (!snapshot.includes("open-panel")) throw new Error(`Expected Live’s Open dialog. ${heading(snapshot)}`);
    const separator = path.lastIndexOf("/");
    if (separator < 1) throw new Error("Use an absolute file path.");
    const filename = path.slice(separator + 1);
    await live.pressKey("super+shift+g");
    snapshot = await state();
    await live.setValue(index(snapshot, (line) => line.includes("ID: PathTextField"), "Go to Folder"),
      path.slice(0, separator + 1));
    await state();
    await live.pressKey("Return");
    snapshot = await state();
    const row = index(snapshot, (line) => line.includes("text field") && line.includes(`Value: ${filename},`), filename);
    await live.click(row, { clickCount: 2 });
    return state();
  }

  async function firstMarkerCommand(snapshot, command) {
    snapshot = await click(snapshot, /container 1, Warp, ID:/, { mouseButton: "right" });
    return click(snapshot, command);
  }

  async function warp(job) {
    await state();
    await live.pressKey("super+o");
    let snapshot = await openFile(job.stage);
    if (!heading(snapshot).startsWith(`Window: "${job.name}"`)) {
      throw new Error(`Expected the staged Set for ${job.name}. ${heading(snapshot)}`);
    }
    await live.click(clipTitlePoint);
    snapshot = await state();
    if (!selected(snapshot, job.name) || snapshot.includes("File is Offline")) {
      throw new Error(`Select the online Arrangement clip for ${job.name} before warping.`);
    }
    snapshot = await firstMarkerCommand(snapshot, / Set 1\.1\.1 Here,/);
    for (let attempt = 0; attempt < 2; attempt++) {
      snapshot = await firstMarkerCommand(snapshot, / Warp From Here, Value:/);
      for (let read = 0; read < 14 && markerLines(snapshot).length < 4; read++) {
        snapshot = await state();
      }
      if (markerLines(snapshot).length >= 4) break;
    }
    const markers = markerLines(snapshot).map(clipRange);
    const start = clipRange(clipStart(snapshot));
    const end = clipRange(clipEnd(snapshot));
    if (markers.length < 4 || !start?.startsWith("container 1,") || !end) {
      throw new Error(`Live did not produce a usable warp for ${job.name}.`);
    }
    snapshot = await click(snapshot, /button Description: Save Default Clip, ID:/);
    await live.pressKey("super+s");
    snapshot = await state();
    if (!heading(snapshot).startsWith(`Window: "${job.name}"`)) {
      throw new Error(`Live did not save the staged Set for ${job.name}.`);
    }
    return { job, markers, start, end };
  }

  async function reimport({ job, markers, start, end }, previous) {
    let snapshot = await state();
    if (previous && (!heading(snapshot).startsWith('Window: "Untitled"') || !selected(snapshot, previous))) {
      throw new Error("The prior verification Set is no longer active.");
    }
    await live.pressKey("super+n");
    snapshot = await state();
    if (previous && snapshot.includes('Save changes to "Untitled"')) {
      snapshot = await click(snapshot, /Don’t Save, ID/);
    }
    if (!heading(snapshot).startsWith('Window: "Untitled"')) throw new Error("Expected a new blank Set.");
    snapshot = await click(snapshot, /text field.*Track Title Bar, Value: Audio,/);
    snapshot = await click(snapshot, / Create, ID:/);
    await click(snapshot, / Import Audio File/);
    snapshot = await openFile(job.audio);
    if (!selected(snapshot, job.name)) {
      await live.pressKey("shift+Tab");
      snapshot = await state();
    }
    const restored = markerLines(snapshot).map(clipRange);
    if (!selected(snapshot, job.name) || !snapshot.includes("Warping, Value: 1")
        || clipRange(clipStart(snapshot)) !== start || clipRange(clipEnd(snapshot)) !== end
        || JSON.stringify(restored) !== JSON.stringify(markers)) {
      throw new Error(`The fresh import differs from the saved warp for ${job.name}.`);
    }
    return { track: job.name, reimported: true, markers: markers.length, start, end };
  }

  const finished = [];
  for (const job of jobs) {
    const result = await warp(job);
    finished.push(result);
    nodeRepl.write({ track: job.name, saved: true, markers: result.markers.length });
  }
  const verified = [];
  let previous = null;
  for (const result of finished) {
    verified.push(await reimport(result, previous));
    previous = result.job.name;
    nodeRepl.write(verified.at(-1));
  }
  return verified;
}
