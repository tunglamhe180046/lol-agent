"""Đặc điểm của từng lõi ARAM: lõi hợp với kiểu tướng nào. Sửa tay thoải mái.

Mỗi dòng: khóa lõi (bỏ tiền tố ARAM_) và các đặc điểm kèm trọng số.
    crit3 attack2   hợp tướng chí mạng (nặng 3) và dựa vào đòn đánh (nặng 2)
    !dash3          bắt buộc: tướng không có lướt thì lõi gần như vô dụng
    any1            tướng nào cũng dùng được (điểm trung bình)
Tên đặc điểm: xem TRAITS trong advisor.py.
"""

RULES = """
# ---- Vàng ----
AllForYou               !ally3
ApexInventor            ap1 tank1 any1
ArcaneAxiom             any2 spell1
ArmoredImpact           tank2 melee2 spell1
BEES                    spell2 any1
Bonk                    any1
BigBrain                ap3
BrassBlast              any1
BreadAndButter          spell3
BreadAndJam             spell3
BreadAndCheese          spell3
CrimsonCobalt           spell1 attack1 any1
CelestialBody           tank3 melee1
ChainReaction           !cc3
CriticalHealing         ally2 selfheal1 crit2
CriticalRhythm          crit3 attack2
GoH_PentakillAug_Q      spell2 any1
GoH_PentakillAug_W      spell2 any1
GoH_PentakillAug_E      spell2 any1
GoH_PentakillAug_R      spell2 any1
DawnbringersResolve     tank2 melee2
DivineIntervention      any1
Donation                any1
DoubleTime              spell3 ap1
EnchantingButterflies   !ally3
EndlessDecimation       melee3 tank1
EtherealWeapon          spell2 attack2
Firebrand               attack3
Flashy                  any1
FromBeginningToEnd      squishy2 spell1 ranged1
BangBang                any1
GetExcited              attack2 any1
GetJinxed               any1
GrowthSpurt             melee2 tank1
HeavyIsTheCrown         any1
Impassable              !cc3 tank2
ItsCritical             crit4
ItsKillingTime          spell2 squishy1
JeweledBracelet         spell2 crit1
LittleExtraHelp         attack3
MagicMissile            spell3
Marksmage               ap2 attack2
MercysStrike            !ally2 attack1
Minionmancer            !summon3
NatureIsHealing         melee2 tank1 any1
Nightstalking           squishy2 melee1
OkBoomerang             any1
OneHitWonder            spell3
OutlawsGrit             !dash3 melee1 tank1
Overextender            any1
Overflow                !mana1 spell2 ap1
PhenomenalEvil          ap3 spell2
PinballSnowball         melee2 any1
PinCushion              tank3 melee1
PressureCooker          any1
SpecializedRecursion    any1
SpecializedEmpowerment  any1
Quickstep               melee1 any1
DarkWind                !cc2 spell1
Recoil                  ranged2 spell1
Recursion               spell3
RabbleRousing           spell2 melee1
KeepGoing               attack3
Salvation               tank1 melee1 any1
SapMagic                attack2 melee1
ScopierWeapons          ranged2 attack3
SearingDawn             spell2 any1
FishBait                melee1 any1
ShrinkEngine            spell2 any1
ShrinkRay               attack3
SkilledSniper           !ranged3 spell2
SnapBack                any1
Snowbomb                melee2 any1
Sonata                  any1
SoulEater               !cc3 tank1
SoulSiphon              crit4
StatsOnStats            any1
SteadfastPresence       tank3
Quest_SteelYourHeart    tank4 melee1
StillHere               attack2 melee1
TakeemDownDownDown      any1
TankEngine              tank3 melee1
Terraind                any1
Terror                  melee2 any1
TheBoomAndTheBass       attack2 spell1
ThreadtheNeedle         squishy2 any1
TickleMonster           attack3 ad1
BurstingTeeth           squishy2 spell1
TransmutePrismatic      any1
Upgrade_IE              crit4
Upgrade_Ravenous        ad2 melee1 spell1
Upgrade_Sheen           attack1 spell1 any1
Upgrade_Stormsurge      ap3
Upgrade_SunderedSky     ad2 melee2
Vulnerability           crit1 ap1 any1
WarlockJuicebox         melee1 spell1 any1
WeaponOfDestiny         any1
WeeWooWeeWoo            !ally3
WithHaste               any1
# ---- Kim cương ----
Archmage                spell3
BacktoBasics            spell3
BigShot                 crit3 ad2
BiggestSnowballEver     melee2 any1
BladeWaltz              melee2 ad1
BouncingBees            attack1 spell1
CantTouchThis           melee1 any1
CircleofDeath           selfheal2 ally2 tank1
ClownCollege            melee2 squishy1
CourageoftheColossus    !cc3 tank2
Cruelty                 !cc3 ap1
Dashing                 !dash4
DoubleTap               crit3 attack2
DrawYourSword           !ranged1 ad2 attack2
DualWield               attack4
Earthwake               !dash3 any1
EchoCast                spell3
EmpoweredByTheFaithful  !ally3
EmpyreanPromise         ally2 any1
EndlessHunt             attack1 ad1 melee1
Eureka                  ap3 spell2
FeyMagic                spell2 any1
FinalForm               tank3 melee1
GiantSlayer             squishy2 any1
GlassCannon             squishy3 ranged2
Goldrend                any1
Goliath                 tank2 melee2
GroupHug                !ally4
HandOfBaron             any1
Hellbent                melee2 tank1 any1
GoldenSnowball          melee3
Quest_VoidImmolation    tank4 melee1
InfernalConduit         spell4
InfiniteRecursion       spell3
JeweledGauntlet         spell2 ap2
KingMe                  any1
MadScientist            any1
MasterofDuality         attack2 ap1 spell1
MoshMonster             tank2 melee1
Multishot               spell2 any1
MysticPunch             attack3 spell1
OminousPact             ap3
OmniSoul                any1
Overloaded              spell3
PandorasBox             any1
Overkill                attack3
PromQueen               melee2 any1
ProteinShake            tank2 ally2 selfheal1
RISE                    spell2 squishy1
DivineDomain            any1
ScopiestWeapons         ranged2 attack3
Quest_Sneakerhead       any1
Missile_Split           spell2 ranged1
SpiritBomb              ally3 selfheal1
SquishySlappyGrab       melee1 attack1
StatsOnStatsOnStats     any1
StuckInHereWithMe       tank3 melee2
SurgeField              spell2 any1
SymphonyofWar           attack3
TapDancer               attack4
ThirdTimesTheHarm       attack4
ImTheJuggernaut         tank2 melee2
Totentanz               any1
TransmuteChaos          any1
InfernoTriggered        spell1 any1
SpellVolley             spell3
UltimateAwakening       spell3
UltimateRevolution      any2 spell1
Quest_UltraHydra        ad3 melee2
Upgrade_SwordOfBlossom  ally2 attack1
Quest_UrfsChampion      any1
WindspeakersBlessing    !ally4
Quest_WoogletsWitchcap  ap4
# ---- Bạc ----
ADAPt                   ap3
WardingWeapon           tank1 any1
BlueBarrier             !mana2 spell1
BluntForce              ad3
DoubleDefense           !shield2 any1
Deft                    attack4
DiveBomber              melee1 any1
DontBlink               any1
DontChangeTheChannel    any1
Erosion                 spell1 attack1 any1
EscapePlan              squishy2 any1
Firefox                 any1
FirstAidKit             ally3 selfheal1 shield1
Flash2                  any1
Flashbang               any1
FlowOfSpirit            attack3
ForgedByTheMaster       any1
Fortified               tank3
Fruitify                any1
GiftoftheDrowned        ad2 tank1
Goredrink               melee1 spell1 any1
HandsOffTheTalent       !ranged3 attack2
HeavyHitter             tank2 attack2
HextechSoul             any1
Homeguard               any1
IceCold                 !slow3
InfernalSoul            any1
ItsGoTime               any1
Juiced                  attack3
KillSecured             melee2 any1
LegDay                  any1
LichBrain               ap3
LightemUp               attack3
LonelyWarrior           melee3 tank1
MightyShield            !shield3
MindtoMatter            !mana2 tank1
MountainSoul            any1
MysticGuard             tank3
NoManaNoProblem         !mana2 ap2
OceanSoul               any1
Poltergeist             any1
Purist_Caster           spell3
ScopedWeapons           ranged2 attack3
ShadowRunner            !dash3 any1
SustainingStrike        spell1 melee1
SlapAround              !cc4
SlimeTime               tank3 melee2
Snowday                 melee2 any1
SonicBoom               !ally4
Sound_Barrier           !ally3
YouSpinMeRightRound     melee2 any1
SpinToWin               !spin4
StackosaurusRex         !stack4
Stats                   any1
TitansPulse             tank1 any1
SwiftAndSafe            !dash3 any1
TankItOrLeaveIt         crit4
TransmuteGold           any1
TrustyWeapon            any1
Twinfire                spell3
Typhoon                 attack4
UltimateRecursion       any2 spell1
UltimateUnstoppable     melee2 any1
Upgrade_Collector       crit2 ad2
Upgrade_DeathDance      ad2 melee2
Upgrade_Immolate        tank4
Upgrade_ZH              ap3
VeilOfWarding           any1
WitchfulThinking        ap4
Zealot                  crit2 attack2
escAPADe                ad3
"""
