"""Leaders: who leads, where they stand, how the word gets through, what their presence and their loss do.

One table per era. Every value says where it comes from:
  SOURCED  - from the source named (URLs in research/leaders_sources.md)
  ASSUMED  - a design assumption, set to match the documented cases listed in bench/TARGETS.md (change freely)
Levels used by the engine: field officers (colonel, lt-col, major: World.officers), company officers, sergeants
(file closers), and the colours. Informal leaders are not modelled yet.
"""
PACE_US = 0.711          # m; Hardee/Casey pace = 28 in (School of the Soldier)  SOURCED

COMMON = dict(
    # ---- the word of command -------------------------------------------------------------------------------------
    voice_quiet=60.0,        # m a shouted command carries with no firing close by                     ASSUMED (was VOICE_RANGE)
    voice_min=8.0,           # m it still carries next to heavy firing                                  ASSUMED
    noise_half=1.0,          # shots per second within ~30 m that halve the voice range                 ASSUMED
    noise_tau=1.5,           # s the din of a volley lasts                                              ASSUMED
    cannon_loud=8.0,         # a cannon shot counts as this many musket shots                           ASSUMED
    drum_range=250.0,        # m a drum / bugle call is heard (halved by heavy firing)                  ASSUMED
    drum_calls=('ADV', 'HALT', 'RETIRE', 'SQUARE'),   # what the drums can say; anything else is by voice   ASSUMED
    relay_delay=(1.0, 3.0),  # s for a captain to repeat a command he has heard                         ASSUMED
    reissue=(20.0, 40.0),    # s before the colonel sees a company has not moved and sends the word again ASSUMED
    herd_share=0.4,          # a man who did not hear moves when this share of the men round him has    ASSUMED
    deaf_give_up=60.0,       # s after which a man who never heard works it out for himself             ASSUMED
    # ---- presence ------------------------------------------------------------------------------------------------
    # leadership a man feels: (radius m, weight) by kind of leader; the best one within reach counts, x example_mult
    # when the leader stays on his feet while the men are down under fire. Effects (sim/human.py): fear erodes
    # morale lead_erode_cut x less, calm recovery (1+lead) x faster, plus lead_boost x lead per second.  ASSUMED
    influence={'field': (30.0, 0.8), 'company': (18.0, 1.0), 'sergeant': (10.0, 0.6), 'colours': (15.0, 0.5),
               'informal': (8.0, 0.4)},     # a private who steps up when no officer or sergeant is left    ASSUMED
    example_mult=1.5,        #                                                                           ASSUMED
    lead_erode_cut=0.4, lead_boost=0.001,   #                                                            ASSUMED
    watch_r=12.0,            # m: a leader this close keeps a man from slipping out of the ranks          ASSUMED (was in human.py)
    # ---- being aimed at ----------------------------------------------------------------------------------------------
    # sharpshooters and skirmishers picked off officers, colour bearers and gunners (NPS 'Sharpshooters'; Essential Civil
    # War Curriculum; McPherson, Battle Cry of Freedom: one reason officers' losses ran higher)              SOURCED practice
    aim_conspicuous_skirm=0.30,   # share of a skirmisher's shots aimed at the nearest conspicuous man       ASSUMED
    aim_conspicuous_line=0.015,   # share of a man in the line's shots                                       ASSUMED (fitted to Fox)
    aim_conspicuous_m=250.0,      # m, beyond this nobody picks a particular man (rifles)                    ASSUMED
    aim_conspicuous_smooth_m=80.0,  # m, a smoothbore musket cannot be aimed at one man further off          ASSUMED
    # ---- loss ----------------------------------------------------------------------------------------------------
    shock={'company': (25.0, 0.04), 'sergeant': (8.0, 0.02)},    # radius m, morale drop for men who see it  ASSUMED
    succession_seen=(5.0, 20.0),   # s for the next leader to take over when he saw it happen               ASSUMED
    succession_told=(15.0, 40.0),  # s plus the word's travel time when he did not                          ASSUMED
    # 42nd at Quatre Bras: command passed through three officers "within a few minutes" and the regiment held  SOURCED
    # ---- sleep ---------------------------------------------------------------------------------------------------
    # mental work declines ~25% for each 24 h awake; accuracy holds, speed falls (Belenky et al. 1994, IOM 'Food
    # Components to Enhance Performance' ch.7; Belenky 1997 JSCOPE). Leaders' decisions slow by 1/(1-0.25*h/24).
    # A battle file gives 'hours_awake' per side at its start (e.g. a night march).                      SOURCED
    awake_loss_per_day=0.25,
    awake_cap_h=60.0,        # beyond this the formula is not used                                        ASSUMED
    # ---- neighbours ----------------------------------------------------------------------------------------------
    neighbour_r=150.0,       # m: a battalion this close on either side counts as a neighbour               ASSUMED
    conform_check=5.0,       # s between looks at the neighbours                                            ASSUMED
    ask_p=0.85,              # chance a colonel who sees a neighbour marching off under orders asks why     ASSUMED
    scope_error_p=0.8,       # chance the answer is taken to mean the whole brigade (Rodes's report: Hobson asked
                             # Lightfoot whether the order was for the whole brigade, was told yes)          ASSUMED value, SOURCED case
    scope_error_clear_p=0.1, # the same when the neighbour's own order was clear (only for him)               ASSUMED
    conform_p=(0.0, 0.05, 0.15, 0.30, 1.0),   # per look, by own state steady..broken, to go back with a neighbour who
                             # is falling back / running and was not asked                                   ASSUMED
)

ERAS = {
    'musket_1860s': dict(COMMON,
        companies=10,                       # Hardee: ten companies, the tenth on the left                      SOURCED
        men_per_officer=28,                 # Fox: 1 officer to 28 men in the common regimental organisation   SOURCED
        officers_per_company_max=3,         # captain, first and second lieutenant (Hardee)                    SOURCED
        sergeants_per_company=5,            # first to fifth sergeant (Hardee)                                  SOURCED
        men_per_sergeant=16,                # present-for-duty scaling of the 5 sergeants (~80 men a company)  ASSUMED
        captain=('front_right', 0.0),       # captain in the front rank on the right of his company (Hardee)   SOURCED
        closers_behind=2 * PACE_US,         # other officers and sergeants: file closers 2 paces behind the rear rank SOURCED
        colonel_behind=30 * PACE_US,        # colonel 30 paces behind the file closers (Hardee)                 SOURCED
        wing_officers_behind=12 * PACE_US,  # lt col and major 12 paces behind, opposite the wing centres       SOURCED
        lead_from_front_in_charge=True,     # officers go in front when the regiment charges (practice; Upton 1867 later
                                            # put the captain 2 paces in front)                                  ASSUMED
        drums_in_battle=False,              # regimental commands by voice; bugles for skirmishers only          ASSUMED
        second_officer_front=False,         # Hardee: the first lieutenant is a file closer                      SOURCED
        stand_when_men_down=True,           # officers stay on their feet when the men kneel or lie (exposure; Fox: officers'
                                            # losses exceeded the men's in the open, equal in the Wilderness woods) ASSUMED
    ),
    'napoleonic_1815': dict(COMMON,
        companies=10,                       # British battalion: ten companies (French 1808: six)              SOURCED (see notes)
        companies_by_nation={'french': 6},
        men_per_officer=28,                 # no Napoleonic figure found: the ACW ratio is used                 ASSUMED
        officers_per_company_max=3,         # captain, lieutenant, ensign/sous-lieutenant                       SOURCED (allthingsliberty: ~3 a company)
        sergeants_per_company=4,            #                                                                   ASSUMED
        men_per_sergeant=20,                #                                                                   ASSUMED
        captain=('front_right', 0.0),       # captain on the right of his platoon in the front rank (French 1791) SOURCED (summary)
        second_officer_front=True,          # lieutenant on the right of the second platoon, front rank, covered by a sergeant;
                                            # the rest 2-3 paces behind. Steuben 1779/1794; US regulations 1799 (Hamilton
                                            # papers) - the same European practice; British 1792 text not checked     SOURCED (analogy)
        closers_behind=1.3,                 # officers and NCOs behind the men add ~1.3 m depth (Griffith)       SOURCED
        colonel_behind=12.0,                # mounted, behind the centre                                         ASSUMED (HQ_BEHIND)
        wing_officers_behind=5.0,           #                                                                   ASSUMED
        lead_from_front_in_charge=True,     #                                                                   ASSUMED
        drums_in_battle=True,               # drums and trumpets for short-distance signals (Fondation Napoleon)  SOURCED
        stand_when_men_down=True,           # at Waterloo the officers stood while the men lay behind the ridge  ASSUMED
    ),
}


def table(era_name):
    return ERAS.get(era_name, ERAS['musket_1860s'])
