# Psychology of men in battle: sources and what the engine does with them

Each finding below names its source and where the engine uses it (sim/human.py unless stated). Multipliers and
rates are ASSUMED unless a number is given here; the direction of each effect is what the source supports.

## Fear and what controls it
- **Fear is normal, and greatest just before action.** About three-quarters of 300 Abraham Lincoln Brigade veterans were
  afraid in their first action and felt fear most just before battle; 64% were less afraid the more often they went into
  action. Symptoms: pounding heart 69%, muscular tension 45%, sinking stomach 44%, dry mouth 33%, clammy hands 22%;
  involuntary urination 6%, defecation 5%. What replaces fear: belief in war aims 77%, leadership 49%, training 45%,
  materiel 42%. Most feared: bomb fragments 36%, trench mortars 22%, artillery shells 18% — Dollard, *Fear in Battle*
  (1943), as reported by Time, https://content.time.com/time/subscriber/article/0,33009,851900,00.html .
  Fear and courage are both contagious (Dollard's pamphlet, summarised at
  https://lbp258.blogspot.com/2009/10/john-dollards-fear-research-cont.html).
  -> men's nerve grows with experience (EXPERIENCE); officers and NCOs steady men near them (sim/leaders.py); each man
  drifts toward the mood of the men round him (contagion); artillery near misses frighten more than musket balls
  (art_near).
- **What kept men going** (World War II survey): wanting to get the job over first; then not letting the other men
  down; thoughts of home 10%; duty and self-respect 9% — Stouffer et al., *The American Soldier* vol. II (1949), as
  reported by the Harvard Crimson, https://thecrimson.com/article/1949/5/18/stouffer-research-scientists-study-gi-fears
  -> cohesion with the men round him (contagion), the colours and the officers.

## The battle is a test of nerve, not of casualties
- Most combats were "primarily a test of will or nerve"; cohesion, not casualties, decided them; units sometimes routed
  after very few losses and others held after severe ones; cavalry was "a weapon of fear" that succeeded only when the
  infantry wavered (p.130) — Muir, *Tactics and the Experience of Battle in the Age of Napoleon* (1998), as reviewed at
  https://deepfriedhappymice.com/html/bookrev_muir_experience.html
- There is no shock of infantry on infantry: one side gives way before contact, "before the moral and not before the
  physical impulse"; the losing side's losses come in the flight — du Picq, *Battle Studies*, ch. I-II,
  https://www.gutenberg.org/files/7294/7294.txt
  -> a battalion breaks on its men's morale (state of mind), not at a casualty threshold; the bayonet decision at
  contact (sim/behavior_musket.py `_bayonet_decision`); pursuit after a break.
- Modern data agree: in 80 engagements 1941-82 a force usually quit with under 10% casualties; reasons for giving up
  (52 cases): envelopment, encirclement or penetration 33%, an adjacent unit withdrew 13%, surprise 8%, enemy on key
  terrain 6%, enemy reinforced 4%; casualties or equipment losses only 10%; heavy fire 2%; no reserves left 12% —
  McQuie, 'Battle Outcomes: Casualty Rates as a Measure of Defeat', *Army*, Nov 1987, via
  https://dupuyinstitute.org/2017/06/23/battle-outcomes-casualty-rates-as-a-measure-of-defeat/

## Flanks, rear and surprise
- A threat to the flank has a moral effect beyond its numbers: 50 horsemen on the Austrian flank at Arcola led to a
  position being given up; a regiment attacked in front and taken in the rear by cavalry — du Picq ch. I.
  -> balls from the flank frighten 1.5x, from behind 2x (flank_fear, rear_fear, sim/behavior_musket.py near misses);
  formed enemy seen beyond a battalion's flank or behind it wears its men down (`_turned`, turned_drain), and is logged
  ("enemy on its flank"). Squares are exempt.
- A surprised man needs an instant to collect himself and is killed unless he runs — du Picq ch. I.
  -> formed enemy seen for the first time within 80 m jolts the whole battalion (sim/perception.py, surprise_shock).
- A neighbouring unit falling back pulls others with it (McQuie 13%; du Picq: "the contagion of recoil is so strong").
  -> men are shaken by friends running within sight (flight_shock); support battalions follow a neighbour back.

## Under fire
- Men "forced to wait as spectators" in the rear ranks broke before their turn came — du Picq ch. II; cavalry spent most
  of a battle waiting, perhaps under fire, which was very wearing — Muir (review).
  -> men who stand under fire without firing wear down faster (passive_mult 1.3) than men who are firing (active_mult 0.85).
- "The soldier naturally fires too high because he does not aim" — du Picq ch. II.
  -> a frightened man's shots are less likely to hit (sim/behavior_musket.py, x(1 - 0.5 x suppression)).
- In close ranks a fallen man "throws ten men into complete confusion"; men firing prefer space around them — du Picq ch. II.
  -> comrades hit within a few metres shake a man (supp_comrade); denser formations put more men within reach of each hit.
- Artillery's effect was moral as well as material ("the material and moral effect of a battery of one hundred pieces"
  at Wagram) — du Picq ch. II.  -> art_near: a roundshot bounding past within ~3 m, a shell or case bursting close.

## Not used (yet), noted for later
- Combat exhaustion over weeks (US Army WWII: 60-240 days on the line; Wikipedia 'Combat stress reaction') — a
  campaign scale, not a battle.
- S.L.A. Marshall's 'ratio of fire' (15-25% of riflemen firing) is disputed (Spiller 1988) and not used.
