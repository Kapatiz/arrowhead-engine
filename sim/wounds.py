"""Where a man is hit, what hit him, and what it does to him.

Every hit that the engine turns into a casualty (killed, down, stunned, walking wounded) gets a wound: the part of the
body, the side, what struck it, and flags (bone broken, ball through the chest or belly, limb carried away). A man who
bleeds to death later keeps the wound he got. The engine still decides who is killed and who is wounded (its own
calibrated split); the wound is drawn *given* that outcome, so the killed are mostly hit in the head and trunk and the
walking wounded mostly in the arms, as the records show. The wound also scales how fast a downed man bleeds (a ball
through the belly or thigh bleeds more than one through the hand), normalised so the overall bleeding is unchanged.

SOURCED (research/wounds_sources.md has the links):
- 1860s wounds treated: 73-75% extremities, 10-11% head and neck, 15-18% chest, abdomen and pelvis (Medical and
  Surgical History of the War of the Rebellion, via urologichistory.museum and encyclopedia.com 'Battlefield Wounds');
  31% arms and hands (Mutter Museum lesson, Civil War); chest 8% of wounds, all chest wounds 27.8% fatal, penetrating
  62.5% (Military Notes, 1918).
- 1860s killed in action: head and neck 42%, chest and abdomen 51% (encyclopedia.com 'Battlefield Wounds', after the MSHWR).
- 1815 wounds: French Peninsular officers (3,995 wounds) legs 44.1, arms 25.9, head 13.3, shoulders 8.6, chest 4.0,
  abdomen 2.5, back 1.1, buttocks 0.4%; rank and file of the 100e de ligne (491) legs 40, head 24, arms 22, shoulder 7,
  chest 6, abdomen 1% (British Journal for Military History, 'Wounds and weapons in the Napoleonic War'); edged-weapon
  wounds fall on the arms (36.6%) and head (30.9%) (ibid.).
- bullet wounds of the abdomen over 90% fatal in the Crimean and American wars (Progress in Surgery, 1899).
- primary amputations (Confederate, to Feb 1864): thigh 38%, leg 30%, arm 14%, forearm 12% died (Confederate States
  Medical & Surgical Journal, May 1864).
DERIVED: 1815 killed-in-action regions = the 1860s figures (same soft lead balls; no Napoleonic data found); share of
  chest wounds that went through the chest 0.44 (from 27.8% all-chest and 62.5% penetrating mortality).
ASSUMED (no source found): the split of each region into parts, left/right (even), which wounds put a man down rather
  than let him walk, broken bones, limbs carried away by roundshot, weapon-specific tables for lance, bayonet and
  trampling, bleeding factors, the projected fates other than those above. Kept as plain tables below.
"""
import numpy as np

PARTS=['skull','face','eye','jaw','neck','shoulder','chest','abdomen','back','hip','upper arm','elbow','forearm','hand',
       'thigh','knee','lower leg','foot']
P_IDX={p:i for i,p in enumerate(PARTS)}
REGION_OF={'skull':'head','face':'head','eye':'head','jaw':'head','neck':'neck','shoulder':'arm','chest':'trunk',
           'abdomen':'trunk','back':'trunk','hip':'trunk','upper arm':'arm','elbow':'arm','forearm':'arm','hand':'arm',
           'thigh':'leg','knee':'leg','lower leg':'leg','foot':'leg'}
SIDED={'eye','jaw','shoulder','chest','hip','upper arm','elbow','forearm','hand','thigh','knee','lower leg','foot'}
LIMB={'shoulder','upper arm','elbow','forearm','hand','thigh','knee','lower leg','foot'}
WEAPONS=['ball','canister','case','shell','roundshot','sabre','lance','bayonet','trampled','unknown','sword','assegai']   # sabre = cut, sword = thrust
SEVERITY=['killed','down','stunned','walking','died of wounds']
F_FRACT,F_PEN,F_LOST,F_CONTUSION=1,2,4,8

# --- within-region splits (ASSUMED, roughly by the area each part presents)
HEAD_WIA={'skull':0.45,'face':0.20,'eye':0.05,'jaw':0.15,'neck':0.15}
HEAD_KIA={'skull':0.70,'face':0.10,'eye':0.02,'jaw':0.03,'neck':0.15}
TRUNK_WIA={'chest':0.45,'abdomen':0.20,'back':0.15,'hip':0.20}
TRUNK_KIA={'chest':0.60,'abdomen':0.30,'back':0.05,'hip':0.05}
ARM={'shoulder':0.15,'upper arm':0.30,'elbow':0.08,'forearm':0.22,'hand':0.25}
LEG={'thigh':0.38,'knee':0.10,'lower leg':0.35,'foot':0.17}
KIA_OTHER={'thigh':0.5,'hip':0.1,'lower leg':0.15,'upper arm':0.1,'shoulder':0.15}   # the 7% of the killed hit elsewhere

def _mix(*parts):
    out={}
    for w,d in parts:
        for k,v in d.items(): out[k]=out.get(k,0.0)+w*v
    s=sum(out.values()); return {k:v/s for k,v in out.items()}

ERA_WIA={
 # head+neck 0.11, chest/abdomen/pelvis 0.16, arms 0.31, legs 0.42 (MSHWR via the sources above; legs by difference)
 'musket_1860s':_mix((0.11,HEAD_WIA),(0.16,TRUNK_WIA),(0.31,ARM),(0.42,LEG)),
 # half officers, half rank and file of the 100e (BJMH): head 0.19 (incl. face, neck), shoulder 0.08, chest 0.05,
 # abdomen 0.02, back 0.005, buttocks 0.002, arms 0.24, legs 0.42
 'napoleonic_1815':_mix((0.19,HEAD_WIA),(0.08,{'shoulder':1}),(0.05,{'chest':1}),(0.02,{'abdomen':1}),(0.005,{'back':1}),
                        (0.002,{'hip':1}),(0.24,{k:v/0.85 for k,v in ARM.items() if k!='shoulder'}),(0.42,LEG)),
}
KIA=_mix((0.42,HEAD_KIA),(0.51,TRUNK_KIA),(0.07,KIA_OTHER))
ERA_KIA={'musket_1860s':KIA,'napoleonic_1815':KIA}
# weapons that do not hit like a ball (ASSUMED but for the sabre's head/arm shares, BJMH)
BY_WEAPON={
 'sabre':{'skull':0.22,'face':0.07,'neck':0.02,'shoulder':0.15,'upper arm':0.12,'forearm':0.15,'hand':0.10,'back':0.08,'chest':0.05,'thigh':0.04},
 'lance':{'chest':0.25,'back':0.20,'abdomen':0.15,'shoulder':0.10,'thigh':0.12,'upper arm':0.08,'neck':0.04,'face':0.03,'hip':0.03},
 'bayonet':{'abdomen':0.22,'chest':0.22,'thigh':0.20,'hip':0.06,'upper arm':0.10,'forearm':0.06,'hand':0.04,'face':0.04,'neck':0.03,'back':0.03},
 # the point: French heavy cavalry and dragoons thrust (historyofwar 'Sabre (Napoleonic)'; PBS); a thrust goes for the
 # body and face rather than the head and arms a cut falls on (parts ASSUMED)
 'sword':{'chest':0.28,'abdomen':0.14,'back':0.14,'neck':0.06,'face':0.08,'shoulder':0.12,'upper arm':0.08,'thigh':0.06,'hip':0.04},
 # the iklwa: a stab under the shield at the body (the-past.com); parts ASSUMED, like the bayonet but higher
 'assegai':{'chest':0.26,'abdomen':0.26,'back':0.08,'neck':0.06,'face':0.04,'shoulder':0.08,'upper arm':0.08,'forearm':0.05,'thigh':0.09},
 'trampled':{'chest':0.30,'lower leg':0.15,'thigh':0.10,'foot':0.10,'upper arm':0.10,'forearm':0.05,'hand':0.05,'skull':0.10,'abdomen':0.05},
}
# a roundshot that leaves a man alive has mostly struck a limb; one that kills has struck the head or body (ASSUMED)
SHOT_WIA={'thigh':0.22,'knee':0.08,'lower leg':0.25,'foot':0.12,'upper arm':0.12,'forearm':0.08,'hand':0.05,'shoulder':0.05,'hip':0.03}
SHOT_KIA={'skull':0.20,'chest':0.35,'abdomen':0.20,'thigh':0.15,'hip':0.05,'shoulder':0.05}
STUN={'skull':0.5,'chest':0.3,'abdomen':0.1,'hip':0.05,'thigh':0.05}                  # spent balls, wind of a shot
# which wounds put a man down rather than let him walk (ASSUMED)
P_DOWN={'skull':0.6,'face':0.25,'eye':0.4,'jaw':0.4,'neck':0.5,'shoulder':0.3,'chest':0.8,'abdomen':0.95,'back':0.7,'hip':0.85,
        'upper arm':0.25,'elbow':0.2,'forearm':0.1,'hand':0.05,'thigh':0.85,'knee':0.8,'lower leg':0.6,'foot':0.5}
# how fast a downed man bleeds, relative (ASSUMED; normalised per era and outcome so the mean is 1)
BLEED={'skull':1.0,'face':0.8,'eye':0.6,'jaw':1.0,'neck':1.6,'shoulder':1.0,'chest':1.5,'abdomen':1.6,'back':1.0,'hip':1.3,
       'upper arm':0.8,'elbow':0.6,'forearm':0.5,'hand':0.3,'thigh':1.4,'knee':0.8,'lower leg':0.7,'foot':0.4}
# chance a hit on the part kills outright (WWII US Army 1942-44, Reister 1975 via DTIC ADA270766): used to weight the
# parts struck by blades, lances and hooves when the blow kills
KILLS={'skull':0.62,'face':0.18,'eye':0.05,'jaw':0.18,'neck':0.50,'shoulder':0.04,'chest':0.50,'abdomen':0.44,'back':0.08,
       'hip':0.11,'upper arm':0.04,'elbow':0.04,'forearm':0.04,'hand':0.04,'thigh':0.05,'knee':0.05,'lower leg':0.05,'foot':0.05}
P_FRACT={'ball':0.35,'canister':0.5,'case':0.35,'shell':0.4}       # bone broken, limb or skull hit by a missile (ASSUMED)
P_PEN={'chest':0.44,'abdomen':0.6}                                  # wound goes into the cavity (chest DERIVED, abdomen ASSUMED)
SHOT_LOST=0.8; SHELL_LOST=0.05
# the conical Minie bullet usually shattered a bone it struck, where a round ball was often deflected or lodged
# (Wikipedia 'Minie ball'; Confederate surgeon Deering Roberts via Bollet 2002, encyclopedia.com 'Battlefield Wounds').
# Factor ASSUMED.
MINIE_FRACT=1.4                                      # limb carried away (ASSUMED)

WEAPON_OF={'musket':'ball','rifle':'ball','canister':'canister','roundshot':'roundshot','shell':'case','sabre':'sabre',
           'lance':'lance','bayonet':'bayonet','trampled':'trampled','unknown':'ball','bled':'unknown','sword':'sword','assegai':'assegai'}

def _cond(table,w):
    keys=list(table); p=np.array([table[k]*w.get(k,1.0) for k in keys]); s=p.sum()
    return keys,(p/s if s>0 else np.full(len(keys),1/len(keys)))

class Wounds:
    """per-man wound records; World.on_casualty asks for one row per casualty (same order as the casualty rows)"""
    def __init__(self,W):
        self.W=W; self.era=W.spec.get('era','musket_1860s'); N=W.N
        self.last=np.full(N,-1,np.int16); self.side=np.full(N,-1,np.int8); self.flags=np.zeros(N,np.int8)
        self.weapon=np.full(N,-1,np.int8); self.nwounds=np.zeros(N,np.int8); self.pending={}
        wia=ERA_WIA.get(self.era,ERA_WIA['musket_1860s'])
        # bleeding factors normalised over the wounds that put a man down / let him walk
        self.bnorm={}
        for kind,wt in (('down',P_DOWN),('walking',{k:1-v for k,v in P_DOWN.items()})):
            ks,p=_cond(wia,wt); self.bnorm[kind]=float(sum(pi*BLEED[k] for k,pi in zip(ks,p)))
    # --------------------------------------------------------------------------------------------- drawing
    def _table(self,sev,weapon,j):
        W=self.W
        if sev=='stunned': return STUN,{}
        if weapon in BY_WEAPON: base=BY_WEAPON[weapon]
        elif weapon=='roundshot': base=SHOT_KIA if sev=='killed' else SHOT_WIA
        elif sev=='killed': base=ERA_KIA.get(self.era,KIA)
        else: base=ERA_WIA.get(self.era,ERA_WIA['musket_1860s'])
        w={}
        if sev=='killed' and weapon in BY_WEAPON: w=dict(KILLS)     # a cut or thrust that kills went into the head, neck or body
        if sev=='down': w=dict(P_DOWN)
        elif sev=='walking': w={k:1-v for k,v in P_DOWN.items()}
        # a man kneeling or behind a wall or bank shows his head and arms, not his legs (ASSUMED factors)
        if weapon in ('ball','canister','case','unknown'):
            leg=1.0
            if int(W.post[j])==1: leg=0.45
            try:
                if float(W.TER.front_top(W.pos[j][None],W.face[j:j+1])[0])>0.6: leg=min(leg,0.3)
            except Exception: pass
            if leg<1.0:
                for k in ('thigh','knee','lower leg','foot'): w[k]=w.get(k,1.0)*leg
                w['hip']=w.get('hip',1.0)*(0.5+0.5*leg)
        return base,w
    def draw(self,j,sev,cause):
        """draw a wound for man j who has just become a casualty of severity sev ('killed','down','stunned','walking')"""
        W=self.W; rng=W.rng; weapon=WEAPON_OF.get(cause,'ball')
        base,w=self._table(sev,weapon,j); ks,p=_cond(base,w); part=ks[int(rng.choice(len(ks),p=p))]
        side=int(rng.random()<0.5) if part in SIDED else -1
        fl=0
        if sev=='stunned': fl|=F_CONTUSION
        else:
            if part in LIMB and weapon=='roundshot' and rng.random()<SHOT_LOST: fl|=F_LOST
            elif part in LIMB and weapon=='case' and cause=='shell' and rng.random()<SHELL_LOST: fl|=F_LOST
            elif (part in LIMB or part=='skull') and rng.random()<P_FRACT.get(weapon,0.0)*(MINIE_FRACT if (weapon=='ball' and self.era=='musket_1860s') else 1.0): fl|=F_FRACT
            if part in P_PEN and weapon not in ('sabre','trampled'):
                if sev=='killed' or rng.random()<P_PEN[part]: fl|=F_PEN
        rec=dict(part=part,side=side,weapon=weapon,sev=sev,flags=fl)
        self.pending[j]=rec
        return rec
    def bleed_factor(self,rec):
        k='down' if rec['sev']=='down' else 'walking'
        return BLEED.get(rec['part'],1.0)/max(self.bnorm.get(k,1.0),1e-6)
    # --------------------------------------------------------------------------------------------- the casualty row
    def row(self,j,kind,cause):
        """one row per casualty, in step with World.casualties: part, side, weapon, severity, flags, wound number
        (-1 where the casualty is not a wound: captured, recovered, unhorsed, evacuated)"""
        sev={'killed':'killed','incapacitated':'down','stunned':'stunned','wounded':'walking'}.get(kind)
        if sev is not None:
            rec=self.pending.pop(j,None)
            if rec is None or rec['sev']!=sev: rec=self.draw(j,sev,cause); self.pending.pop(j,None)
            self.nwounds[j]=min(self.nwounds[j]+1,100); self.last[j]=P_IDX[rec['part']]; self.side[j]=rec['side']
            self.flags[j]=rec['flags']; self.weapon[j]=WEAPONS.index(rec['weapon'])
            return (P_IDX[rec['part']],rec['side'],WEAPONS.index(rec['weapon']),SEVERITY.index(sev),rec['flags'],int(self.nwounds[j]))
        if kind=='died_of_wounds' and self.last[j]>=0:
            return (int(self.last[j]),int(self.side[j]),int(self.weapon[j]),SEVERITY.index('died of wounds'),int(self.flags[j]),int(self.nwounds[j]))
        return (-1,-1,-1,-1,0,0)

# ================================================================================================= words
SIDE_W={0:'left',1:'right',-1:''}
PART_W={'skull':'head','face':'face','eye':'eye','jaw':'jaw','neck':'neck','shoulder':'shoulder','chest':'chest',
        'abdomen':'belly','back':'back','hip':'hip','upper arm':'arm','elbow':'elbow','forearm':'forearm','hand':'hand',
        'thigh':'thigh','knee':'knee','lower leg':'leg','foot':'foot'}
LIMB_LOST={'shoulder':'arm','upper arm':'arm','elbow':'arm','forearm':'arm','hand':'hand','thigh':'leg','knee':'leg',
           'lower leg':'leg','foot':'foot'}
BY_W={'ball':'a ball','canister':'canister','case':'shell fragments','shell':'a shell','roundshot':'a roundshot','sabre':'a sabre',
      'lance':'a lance','bayonet':'a bayonet','trampled':'horses','unknown':'a ball','sword':'a sword','assegai':'an assegai'}

def describe(part,side,weapon,sev,flags,era='musket_1860s'):
    """a short plain description, e.g. 'lost his right arm to a roundshot', 'ball through the left thigh, bone broken'"""
    s=SIDE_W.get(side,''); by=BY_W.get(weapon,'a ball')
    where=(f"{s} side of the chest" if part=='chest' and s else (s+' ' if s else '')+PART_W[part])
    if era=='musket_1860s' and weapon=='ball': by='a bullet'
    if flags&F_CONTUSION:
        return f"knocked down by a spent ball to the {PART_W[part]}" if weapon not in ('roundshot','case','shell') \
            else "stunned by the wind of a shot"
    if flags&F_LOST:
        lost=(s+' ' if s else '')+LIMB_LOST[part]
        return (f"{lost} carried away by {by}" if sev in ('killed','died of wounds') else f"lost his {lost} to {by}")
    if weapon=='sabre': t=f"sabre cut to the {where}"
    elif weapon=='assegai': t=f"assegai stab {'through' if flags&F_PEN else 'into'} the {where}"
    elif weapon=='sword': t=f"sword thrust {'through' if flags&F_PEN else 'into'} the {where}"
    elif weapon=='lance': t=f"lance thrust {'through' if flags&F_PEN else 'into'} the {where}"
    elif weapon=='bayonet': t=f"bayonet wound in the {where}"
    elif weapon=='trampled': t=f"trampled by horses, {where} crushed"
    elif weapon=='roundshot': t=f"{where} smashed by a roundshot" if part not in ('skull',) else "head taken off by a roundshot"
    else:
        if flags&F_PEN: t=f"{by} through the {where}"
        elif part=='skull': t=f"{by} to the head" + (", skull broken" if flags&F_FRACT else ", scalp torn")
        elif flags&F_FRACT: t=f"{by} through the {where}, bone broken"
        elif part in LIMB: t=f"flesh wound, {where}"
        else: t=f"{by} in the {where}"
    return t

# ================================================================================================= after the battle
# projected outcome of a wound (statistical, for the summaries; flagged 'projected' in the export)
P_AMP={'thigh':0.75,'knee':0.9,'lower leg':0.7,'foot':0.35,'upper arm':0.6,'elbow':0.8,'forearm':0.5,'hand':0.45,'shoulder':0.3}  # ASSUMED, given a broken bone
AMP_DIE={'thigh':0.38,'knee':0.38,'lower leg':0.30,'upper arm':0.14,'elbow':0.14,'forearm':0.12,'foot':0.10,'hand':0.05,'shoulder':0.30}  # CS 1864 primary; foot, hand, shoulder ASSUMED
DIE={'pen_chest':0.625,'chest':0.01,'pen_abdomen':0.9,'abdomen':0.05,'skull_frac':0.6,'skull':0.02,'face':0.05,'eye':0.05,'jaw':0.1,
     'neck':0.2,'back':0.15,'hip':0.3,'limb_frac':0.15,'thigh_frac':0.4,'flesh':0.02}      # chest, abdomen sourced; rest ASSUMED
AMP_PART={'thigh':'leg above the knee','knee':'leg above the knee','lower leg':'leg below the knee','foot':'foot','upper arm':'arm above the elbow',
          'elbow':'arm above the elbow','forearm':'arm below the elbow','hand':'fingers','shoulder':'arm at the shoulder'}

def fate(part,side,weapon,sev,flags,rng):
    """('died'|'amputated'|'amputated, died'|'recovered'|'returned to duty', text). A limb carried away is trimmed by
    the surgeon too (counted as an amputation)."""
    s=SIDE_W.get(side,''); s=(s+' ') if s else ''
    if sev=='killed': return 'killed','killed in action'
    if sev=='died of wounds': return 'died','died of wounds on the field'
    if flags&F_CONTUSION: return 'returned to duty','back in the ranks'
    if flags&F_LOST or (flags&F_FRACT and part in P_AMP and rng.random()<P_AMP[part]):
        txt=f"{s}{AMP_PART[part]} amputated" if not flags&F_LOST else f"lost the {s}{LIMB_LOST[part]}; the surgeon trimmed the stump"
        if rng.random()<AMP_DIE.get(part,0.2): return 'amputated, died',txt+'; died after the operation'
        return 'amputated',txt
    if part=='chest': p=DIE['pen_chest'] if flags&F_PEN else DIE['chest']
    elif part=='abdomen': p=DIE['pen_abdomen'] if flags&F_PEN else DIE['abdomen']
    elif part=='skull': p=DIE['skull_frac'] if flags&F_FRACT else DIE['skull']
    elif part in ('face','eye','jaw','neck','back','hip'): p=DIE[part]
    elif part in LIMB: p=(DIE['thigh_frac'] if part=='thigh' else DIE['limb_frac']) if flags&F_FRACT else DIE['flesh']
    else: p=0.05
    if rng.random()<p: return 'died','died of the wound days later'
    return ('recovered','recovered') if (flags&(F_FRACT|F_PEN) or sev=='down') else ('returned to duty','slight wound, back to duty in days or weeks')
