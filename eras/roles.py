"""Everyone on the field who is not a man in the ranks or a gunner at his gun.

Musicians, surgeons and stretcher-bearers, the colour party, pioneers, artillery drivers and their teams, the
ammunition carriers, signal parties, trumpeters and horse-holders. One table per era, split by nation where armies
differed. Every value says where it comes from (URLs in research/roles_sources.md):
  SOURCED  - from the source named
  DERIVED  - worked out from sourced numbers (the working is given)
  ASSUMED  - a design assumption waiting for a source; change freely
"""
import copy
YD = 0.9144
PACE_ART = 0.762             # m: a pace of 30 in for the artillery drill distances below                       ASSUMED

COMMON = dict(
    horse_len=3 * YD,        # m: 'the length of a horse being three yards' (US cavalry drill, Patten)           SOURCED
    # ---- the wounded -----------------------------------------------------------------------------------------------
    # Dressing stations stood close behind the line, 'a few hundred yards' back, in a hollow or behind cover; the
    # wounded walked there or were helped by comrades (Rochester Medical Museum 'Regimental dressing stations';
    # civilwartalk 'surgeons'). The post of the regimental medical officers was in the rear of their regiment
    # (Medical Dept regulations, 1861).                                                                       SOURCED
    aid_band=(150.0, 350.0),     # m behind the regiment's starting line where its dressing station is put        SOURCED ('a few hundred yards')
    aid_lateral=120.0,           # m either side searched for the most sheltered spot                            ASSUMED
    aid_dwell=(300.0, 900.0),    # s a walking wounded man waits at the station before going on to the hospital  ASSUMED
    dressing_bleed_mult=0.5,     # bleeding after a rough dressing                                               ASSUMED
    # Stretcher-bearers: two men to a stretcher (Letterman's ambulance: a driver and two bearers with two stretchers,
    # US Ambulance Corps, GO 147 of 2 Aug 1862). Wounded men 'often lay on the battlefield for hours as the combat
    # swirled around them. If they were lucky, litter-bearers picked them up' (NPS 'The reason medical practices
    # changed') - bearers worked behind the line and in lulls, not in front of the enemy.                       SOURCED practice
    bearer_walk=1.3,             # m/s going out                                                                  ASSUMED
    bearer_carry=0.8,            # m/s two men carrying a loaded stretcher                                        ASSUMED
    bearer_load=(20.0, 45.0),    # s to get a man onto the stretcher                                              ASSUMED
    bearer_reach=450.0,          # m from the station a pair will go                                              ASSUMED
    bearer_behind=-1.0,          # m: a man down in the ranks or behind them (front rank minus this) is fetched ASSUMED
    bearer_near=80.0,            #    unless fit enemy infantry is closer to him than this                        ASSUMED
    bearer_far=250.0,            # m: anywhere else (in front of the line too) only with no enemy this close      ASSUMED
    bearer_cav=400.0,            # m: no stretcher work with enemy horsemen this close                            ASSUMED
    # ---- musicians -------------------------------------------------------------------------------------------------
    music_behind=4.0,            # m behind the rear rank where drummers who stay with the battalion stand       ASSUMED
    # ---- the colour party -------------------------------------------------------------------------------------------
    colour_lost_dwell=3.0,       # s with enemy on the fallen colour and no friend within 4 m before it is taken ASSUMED (as before)
    # ---- ammunition ---------------------------------------------------------------------------------------------------
    # 'a few men would go back and grab some boxes of ammo to bring up to the regiment while the battle was still
    # going on'; men also refilled from the cartridge boxes of the dead and wounded (civilwartalk 'Ammo replacement'
    # threads); whole regiments were relieved when out (Irish Brigade at the Sunken Road: NPS monument text).    SOURCED practice
    ammo_call=12,                # median rounds left when the colonel sends men back for ammunition            ASSUMED
    ammo_detail=2,               # men per company sent                                                          ASSUMED
    ammo_box=1000,               # rounds a pair of men brings back                                              ASSUMED
    ammo_carry=1.1,              # m/s loaded                                                                    ASSUMED
    ammo_point_behind=450.0,     # m behind the brigade where its ammunition wagons stand                       ASSUMED
)

ERAS = {
    'musket_1860s': dict(
        # GO 15 (4 May 1861): each company 2 musicians and a wagoner; regiment: surgeon, assistant surgeon,
        # hospital steward, 2 principal musicians, band.                                                         SOURCED
        # a full company (83-101 men) had 2: about 2.4% of its men. Antietam regiments were far below strength;
        # musicians are taken as thinned like everyone else (share_cap)                                         DERIVED
        musicians=dict(per_company=2, kinds=('drummer', 'fifer'), principal=0, share_cap=2 / 83,
                       # volunteer regimental bands were mustered out in summer 1862 (explorethearchive 'Civil War
                       # musicians'; battleorder 'regimental band before Sep. 1862')                              SOURCED
                       band=0,
                       # 'noncombatant musicians were supposed to go to the rear to act as stretcher bearers and
                       # surgeons' assistants' (HistoryNet 'Pint-sized heroes'; Wikipedia 'Musician (rank)'; NMHM:
                       # 'outdated military regulations relied on regimental musicians to remove the wounded')    SOURCED
                       battle='bearers'),
        medical=dict(surgeon=1, assistant=1, steward=1),                                                        # SOURCED GO 15
        # Letterman's corps (GO 147, Aug 1862): per regiment three ambulances, each with a driver and two trained
        # bearers. At Antietam it was only partly in place and evacuated the field overnight (Wikipedia 'U.S.
        # Ambulance Corps'): in_place is set per battle; 0 = none working while the fighting lasts.              SOURCED
        ambulance=dict(bearers=6, in_place=0.0),
        # Casey/Hardee: colour guard of eight corporals; colour-bearer sergeant in the front rank between the two
        # ranking corporals, three corporals in the rear rank, three in the file closers (Casey, Infantry Tactics
        # art. 43-44; 47th PA 'Duties of the Color-Guard').                                                     SOURCED
        colours=dict(default={'union': 2, 'confederate': 1}, guard=8, layout='casey'),   # flags per regiment ASSUMED
        # brigade pioneer party: 1 lieutenant, 3 NCOs and privates 2% of effective strength (Official Records order,
        # 1864; ASSUMED to fit 1862); 'usually posted safely toward the rear, the pioneers were called to the very
        # front when approaching the enemy, to level fences' (civilwartalk 'Support services - pioneers')          SOURCED
        pioneers=dict(brigade_share=0.02, min_n=4, level_rate=0.5),   # level_rate: m of fence a man clears per s ASSUMED
        artillery=dict(
            limber_gap=6 * YD,               # limber 'six yards behind the piece' (Wikipedia 'Limbers and caissons') SOURCED
            caisson_gap=45 * PACE_ART,       # caisson leaders 45 paces from the piece's leaders (Cooper's manual)   SOURCED
            pole_to_gun=True,                # limber wheeled about, 'the pole towards the gun' (Cooper's manual)    SOURCED
            horses=dict(limber=6, caisson=6), min_team=4,   # six-horse teams, four the minimum (Wikipedia)        SOURCED
            drivers_per_pair=1,              # 3 drivers to a six-horse carriage (battery TO&E, civilwartalk)        SOURCED
            chests=dict(limber=1, caisson=2, caisson_limber=1),   # (Wikipedia 'M1857 12-pounder Napoleon')       SOURCED
            # rounds per chest: Napoleon 12 shot, 12 case, 4 shell, 4 canister (CS Ordnance Manual 1863 via
            # Wikipedia; another source gives 28); 3-inch and Parrott 50 (battle of Nashville trust; studylib)   SOURCED
            chest={'napoleon': dict(solid=12, case=12, shell=4, canister=4),
                   'ordnance3': dict(shell=20, case=20, canister=10),          # mix of the 50 ASSUMED
                   'parrott10': dict(shell=20, case=20, canister=10)},         # mix of the 50 ASSUMED
            swap_limbers=True,               # empty limber changes places with the caisson's limber (Wikipedia)    SOURCED
            caisson_refill=True,             # heavily engaged batteries sent caissons back to the train (McGlothlin) SOURCED
            refill_s=1800.0,                 # s for a caisson to go back, refill and return                      ASSUMED
            into_action=45.0,                # s: 'could come into action and fire its first shot in well under one
                                             # minute' (NPS Fort Scott)                                             SOURCED
            musicians=2, mus_kind='bugler',  # battery: 2 musicians (OR battery organisation)                    SOURCED
        ),
        cavalry=dict(trumpeters=2, per='company', company_men=80,   # 2 per company ASSUMED (GO 15 lists chief buglers)
                     horse_holder_every=4),  # dismounted: 'every fourth man was a horse holder' (civilwartalk;
                                             # Dur Ecu 'horse holders': 1 in 4 in the Civil War)                    SOURCED
        signals=dict(party=3),               # 'as small as an officer and two privates' (NPS Antietam 'The Signal Corps') SOURCED
        drums_in_battle=False,
    ),
    'napoleonic_1815': dict(
        musicians=dict(
            # 304 drummers with the British at Waterloo (Waterloo Association 'Drum of the 1st Foot Guards') across
            # 26 British battalions (Wikipedia order of battle) = 11.7 a battalion, about one a company.          DERIVED
            british=dict(per_company=1, kinds=('drummer',), light_bugler=1,
                         # bands of about ten, paid by the officers (King's Regt, 1792 inspection return); bands
                         # 'did not normally strike up in the heat of battle'; drummers and bandsmen served as
                         # stretcher-bearers (O'Keeffe, 'British military music in battle', 2024)              SOURCED
                         band=10, band_battle='bearers',
                         # every Highland regiment carried at least one set of pipes into battle (Waterloo Assoc.
                         # 'Bagpipes of the 79th'); pipers were celebrated for playing in combat (O'Keeffe)        SOURCED
                         pipers_highland=1,
                         battle='colours'),   # drummers stand back with the colours and the commanding officer   ASSUMED
            # 1808 establishment: two drummers in each company, two cornets instead in the voltigeur company
            # (uniformingthepast, citing the order of 18 Feb 1808); 'the drums beat the charge' as columns went in
            # (Wikipedia 'Drummer (military)', Arcole; warhistory.org 'The Napoleonic skirmish line')               SOURCED
            french=dict(per_company=2, kinds=('drummer',), voltigeur_kind='cornet', band=0, battle='column',
                        beat_charge=True),
            other=dict(per_company=1, kinds=('drummer',), band=0, battle='colours'),        # ASSUMED (allies)
        ),
        medical=dict(
            british=dict(surgeon=1, assistant=2, steward=0),   # battalion surgeon and two assistants (JRSM 1991)  SOURCED
            french=dict(surgeon=1, assistant=1, steward=0),    # chirurgien-major or aide-major per battalion and a
                                                               # sous-aide (napoleon.org 'Le service de sante')     SOURCED
            other=dict(surgeon=1, assistant=1, steward=0)),                                                    # ASSUMED
        # bearers: British bandsmen (above); French line battalions had none in 1815 - 'the wounded either depended on
        # comrades to help them get to the rear or had to make their way' (Encyclopedia.com 'Larrey')            SOURCED
        ambulance=dict(bearers=0, in_place=0.0),
        colours=dict(
            # carried by ensigns front and centre, helped and guarded by experienced sergeants (colour sergeants from
            # 1813); if the colour party fell, officers, sergeants and then other ranks took their place
            # (Wikipedia 'List of British colours lost in battle'; NAM 'Save the colours'); 'guarded by two colour
            # sergeants' (britishempire.co.uk)                                                                    SOURCED
            british=dict(guard=2, sub='colour sergeant'),
            # eagle-bearer with the 2nd and 3rd eagle-bearers, veterans armed with espontons and pistols, to save the
            # eagle in all situations (decree of 18 Feb 1808, FOTW)                                                SOURCED
            french=dict(guard=2, sub='eagle guard'),
            other=dict(guard=2, sub='colour sergeant'),                                                        # ASSUMED
            layout='flank'),
        pioneers=dict(
            british=dict(n=11),               # a pioneer corporal and ten pioneers a battalion (establishment summary;
                                              # Coldstream Guards 1832: 11)                                        SOURCED (weak)
            french=dict(per_grenadier_coy=4), # four sapeurs in each grenadier company, at the head of the regiment
                                              # (Haythornthwaite via weaponsandwarfare 'tete de colonne')         SOURCED
            other=dict(n=0), level_rate=0.5),
        artillery=dict(
            limber_gap=6 * YD, caisson_gap=45 * PACE_ART, pole_to_gun=True,   # the 1860s drill distances      ASSUMED for 1815
            # 6-pdr foot guns six horses; 9-pdr horse batteries eight; horse-artillery ammunition wagons six instead
            # of four (Nofi, The Waterloo Campaign, via Wikipedia 'Horses in the Napoleonic Wars')               SOURCED
            horses=dict(limber=6, caisson=4, limber_heavy=8, caisson_horse=6), min_team=4,
            # one driver to a pair (RHA 1836: 'all the gun teams have four horses and two drivers'); more than half of
            # the 5,300 British artillerymen at Waterloo were drivers (Wikipedia 'Corps of Royal Artillery Drivers')  SOURCED
            drivers_per_pair=1,
            chests=dict(limber=1, caisson=2, caisson_limber=0),
            chest={'br6': dict(solid=25, case=8, canister=7), 'br9': dict(solid=20, case=8, canister=6),
                   'fr6': dict(solid=30, canister=10), 'fr8': dict(solid=30, canister=10), 'fr12': dict(solid=24, canister=8),
                   'how55': dict(shell=20, canister=4), 'how6in': dict(shell=20, canister=4)},      # ASSUMED (no source yet)
            # caissons a gun: 4-pdr 2, 8-pdr 3, 12-pdr and howitzers 5 (Osprey 'French Napoleonic Artillery')       SOURCED
            caissons_per_gun={'fr6': 2, 'fr8': 3, 'fr12': 5, 'how6in': 5, 'br6': 1, 'br9': 1, 'how55': 1},   # British ASSUMED
            swap_limbers=False, caisson_refill=True, refill_s=1800.0, into_action=60.0,                         # ASSUMED
            musicians=2, mus_kind='trumpeter'),   # RA company: 2 drummers and trumpeters (Aide-Memoire)        SOURCED
        cavalry=dict(trumpeters=1, per='squadron', squadron_men=120,   # each squadron had a trumpeter (Waterloo Assoc.
                                                                       # 'Trumpet that sounded the charge'); squadron size ASSUMED
                     horse_holder_every=0),                            # Napoleonic cavalry fought mounted   SOURCED practice
        signals=dict(party=0),
        drums_in_battle=True,
    ),
}


def table(era):
    t = copy.deepcopy(COMMON)
    t.update(copy.deepcopy(ERAS.get(era, ERAS['musket_1860s'])))
    t['era'] = era
    return t


def by_nation(entry, nation):
    """pick the nation's row of a table entry that is split by nation"""
    if isinstance(entry, dict) and ('british' in entry or 'french' in entry or 'other' in entry):
        return entry.get(nation, entry.get('other', {}))
    return entry


SUBROLES = ['', 'drummer', 'fifer', 'bugler', 'cornet', 'trumpeter', 'piper', 'bandsman', 'surgeon',
            'assistant surgeon', 'hospital steward', 'stretcher-bearer', 'driver', 'pioneer', 'sapper', 'signalman',
            'colour guard', 'colour sergeant', 'eagle guard', 'gunner', 'ammunition carrier', 'horse holder']
SUB = {n: i for i, n in enumerate(SUBROLES)}
