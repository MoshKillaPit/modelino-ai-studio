"""Silhouette and pose targets for the 50 individual art briefs in dragons50.py."""
motifs="""winged dragon guarding a mountain ledge, folded wings like shields
sea serpent dragon curled around a breaking wave, broad scalloped fins
sleeping baby dragon nestled inside a cracked egg
forest dragon with stag antlers and a mane of roots
crouching glacial wyvern on clustered quartz crystals
coiled Chinese dragon cradling a pearl in a spiral cloud
turtle dragon lumbering over pebbles beneath a ridged shell
storm dragon spreading wings above a stone turret
cave dragon hauling its massive forelegs through a grotto arch
scholar dragon lying across an open book
desert dragon with a flared frill perched on a sand dune
blacksmith dragon hugging an anvil, hammer shaped tail
moon dragon curving along a crescent moon
feather winged dragon alighting upon an ancient altar
snail dragon carrying a high spiralled shell
seated samurai dragon wearing a layered kabuto helmet
low magma dragon with basalt dorsal plates
koi dragon leaping out of a waterfall
polar dragon with shaggy mane and broad bear paws
tiny dragon peeking over the rim of a teacup
sail backed dragon riding in a small longboat
griffin dragon sheltering a nest of eggs
cat eared dragon stretching with front paws reaching forward
crouching gargoyle dragon clinging to a cathedral cornice
sphinx dragon with a halo of solar rays
flower dragon with overlapping lotus petal scales
charging dragon with curled ram horns on a steep slope
alchemist dragon entwined around a round potion flask
butterfly winged dragon resting on a mushroom cap
two headed cliff dragon sharing one powerful body
dragon wrapping around a lighthouse tower
open jawed crocodile dragon emerging from marsh reeds
small knight dragon behind a circular shield
porcupine dragon rolled into a spiny ball
vine dragon growing from a tree stump
mechanical dragon with large dorsal cogwheels
bat dragon hanging upside down under a stone arch
owl faced dragon folding wings on ruined masonry
vineyard dragon looping its tail around a barrel
upright seahorse dragon balanced on a coral reef
treasure dragon lifting the lid of a chest
chubby chef dragon carrying a round cauldron
rearing heraldic dragon braced against a crest shield
peacock dragon displaying a wide tail fan on steps
burrowing dragon punching through a broken wall
arctic dragon with walrus tusks on an ice floe
bell tower dragon perched inside a tilted bronze bell
meditating dragon with closed eyes sitting on a cushion
armoured mammoth dragon with short curved tusks
timekeeper dragon twined around a large hourglass""".splitlines()
def apply(config,idea):
 if config.get('batch_id')!='dragon-premium-50-v1':return
 from dragons50 import briefs
 assert len(motifs)==len(briefs)==50
 motif=motifs[briefs.index(config['theme'])]
 idea['generated_prompt']=idea['prompt']
 idea['prompt']=motif+', one complete sculpted figurine, heavy connected silhouette, deep carved scales, sturdy base, '+idea['prompt']
 return idea
