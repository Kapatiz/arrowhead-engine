# Bloody Lane - pinned for a future video (17 Dec 2026)

## Where it stands
- Battle package loads and runs in the engine (9:30 AM - 1:00 PM). Last run reached 10:44 (runs/bloody_lane, may be cleared).
- Command structure works without scripting below division: Morris relieved Weber (~10:09), Kimball relieved Morris,
  R.H. Anderson's brigades fed into the thinnest stretches of the lane (~10:10), Richardson attacked 10:25, Caldwell sent
  to relieve the Irish Brigade 10:39.
- Player artifact created ("Arrowhead Protocol: battle player") with audio hooks for the audio chat.

## Open problems (fix before the video)
1. Fight far too one-sided (by 10:44 ~1,900 Union down vs ~190 Confederate). Cause: kneeling shooters' eye height
   (1.1 m) cannot see into the sunken road. Planned fix: men load kneeling/prone but stand to fire (shooter eye 1.6 m,
   target profile stays kneeling). Then re-check fire_intensity (4.4 / 6.3) against NPS totals.
2. "Engaged 45 min" clock fixed to start at first shot (was counting time in support) - not yet verified in a run.
3. Artillery not yet in the battle file. Sourced batteries:
   - Union: Graham's Battery K, 1st U.S., six Napoleons, ~40 yd north of the lane near the Observation Tower,
     12:30 PM to dark (War Dept marker; hmdb); Richardson mortally wounded directing its fire.
     Tompkins's Battery A, 1st Rhode Island, six rifled guns, near the Mumma farm, ~3 hours (NPS trail stop 7).
   - Confederate: Miller's 3rd Co. Washington Artillery, 4 Napoleons, near the lane on the Piper farm from ~10:30
     (southfromthenorthwoods fact sheet; john-banks blog). Pierson's guns on Reel Ridge (Parrotts + a Whitworth)
     enfilading the attackers (Emerging Civil War, Nov 2025).
   - Positions to trace from the Carman-Cope 10:30 / 12:00 sheets (currently PLACEHOLDER).
4. Phases: heavy firing is labelled 'tension' with intensity; ask the audio chat whether it wants a separate phase.
5. GIF renderer and player need rectangles for guns (engine artillery module: sim/artillery.py).
