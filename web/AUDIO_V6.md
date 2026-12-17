# How the player drives the audio engine (hand-off v6)

The page `player.html` (written by `python3 -m battlesim.export.web <battle> <run> <out>`) loads
`battle-audio.js` as its first script. If `battlesim/web/battle-audio.js` exists when exporting, it is pasted in
unchanged; otherwise the page loads it from its own folder. Without it the page plays silently.

Coordinates: everything given to the engine is in metres with the map's top-left corner at (0, 0), x east,
y south (the simulation's window origin is subtracted). Angles in radians, 0 east, pi/2 south.

| Moment | Call |
|---|---|
| Start button (inside the click) | `await audio.start(); audio.loadScene(SCENE)`; `startDrums({style:'advance'})` only if the battle sets `drums` |
| Every frame | `setListener(x, y, -Math.PI/2)`; `opts.listenerHeight = viewWidth < 80 ? 1.7 : min(150, viewWidth*0.13)` |
| Single shot | `play('musket', x, y, {facing, sourceHeight})` - muzzle by posture (1.5 / 1.0 / 0.35), or a bank / wall top + 0.3 |
| Volley | `volley(list, 'musket', rag)` once - shots of one regiment within 0.8 s, 8 or more |
| Gun fires | `play('cannon', x, y, {facing})`, flash drawn the same frame |
| Shell or case bursts | `shell(x, y)` |
| Roundshot lands | `play('debris', x, y)` |
| Ball strikes a man / near miss | `play('impact', x, y)` |
| Sabre, lance, bayonet | `play('clash', x, y)` |
| Charge / break / colour taken / word of command | `crowd(men, 'charge' / 'panic' / 'cheer' / 'orders')` - the regiment's fit men |
| Bugle or trumpet call | `bugle(name, x, y, {facing})` from the musician's position, if `bugleCalls()` has the name |
| Formation (8+ fit men of a regiment) | `troops(units, {drill, pace})` at Start; `setPace` on every change: halt, ordinary, quick, double, route |
| Cavalry regiment | `troops(units, {kind:'cavalry', gait:'walk'})`; `setGait` from speed: walk, trot, canter, gallop (in a charge) |
| Up to 20 single men moving near the camera | `walker({kind:'human'})` or `{kind:'horse'}` (riders, drivers); `move(x, y)` every frame, `stop()` |
| Weather change in the battle file | `setWeather({temperature, humidity, wind:{speed, from}, rain})` |
| Phase change (drums on) | `setDrumStyle('advance' / 'march' / 'tension' / 'charge')` |
| Record button | `startRecording(canvas)` ... `await stopRecording('<battle>.webm')` |

Call names the simulation can send to `bugle()`: `<army>_<call>` with army british, french, union, confederate or
other, and call cavalry_charge, cavalry_advance, cavalry_rally, cavalry_retire, skirmish_advance, skirmish_retire,
commence_firing. The French drummers' `french_pas_de_charge` is recorded as a `drum` event but not played: the
engine has no positional drum call.

The SCENE (built from the map): terrain as a heightmap `{x0, y0, cell: 4, cols, rows, data}` (metres, row-major);
surfaces from the ground map (corn, plowed, grass, road, forest, orchard, mud, water, rubble, snow); walls for every
hedge (foliage, 1.8 m, absorb 0.4), rail fence (fence, 1.2 m, absorb 0.15) and stone wall (stone, 1.1 m);
buildings from the map with ASSUMED heights and materials; zones for the sunken road and woods; weather; ambience
countryside by day.
