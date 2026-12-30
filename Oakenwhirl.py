"""Oakenwhirl — aventure ASCII infinie pour le terminal Windows, sans dépendance externe."""
from __future__ import annotations

import ctypes
import math
import os
import random
import shutil
import sys
import tempfile
import wave
from collections import Counter

CHUNK = 32
CRISTAUX_REQUIS = 5
HERBE, ARBRE, EAU, PIERRE, AMETHYSTE = ".", "♣", "≈", "o", "◆"
VILLAGEOIS, VACHE, MAISON = "V", "C", "⌂"
FER, OR, DIAMANT, GEMME = "f", "g", "d", "◇"
MUR, PLANCHER, GOLEM = "▓", ",", "G"
MONTAGNE, SELENITE, VILLAGE_LUNE, PIEGE, FUSEE = "▲", "☾", "Λ", "!", "U"
VIDES = {HERBE, "*", "+", AMETHYSTE, PLANCHER, VILLAGE_LUNE}
ARMURES = {
    "cuir": ("Cuir", 3, 1, "\033[38;5;180m"),
    "fer": ("Fer", 4, 2, "\033[38;5;250m"),
    "or": ("Or", 4, 2, "\033[38;5;220m"),
    "diamant": ("Diamant", 3, 3, "\033[38;5;51m"),
}
COULEURS = {
    ".": "\033[38;5;22m", "*": "\033[38;5;40m", "+": "\033[38;5;34m",
    "♣": "\033[38;5;28m", "≈": "\033[38;5;39m", "o": "\033[38;5;250m",
    "◆": "\033[38;5;135;1m", "X": "\033[97;1m", "M": "\033[91;1m",
    "O": "\033[93;1m", "P": "\033[93;1m", "V": "\033[38;5;220;1m",
    "C": "\033[38;5;208m", "⌂": "\033[38;5;180m", "f": "\033[38;5;245m",
    "g": "\033[38;5;220m", "d": "\033[38;5;51;1m", "v": "\033[38;5;196;1m",
    "◇": "\033[38;5;45;1m", "K": "\033[38;5;226;1m", "T": "\033[38;5;117m",
    "▓": "\033[38;5;94m", ",": "\033[38;5;180m", "L": "\033[38;5;220m",
    "D": "\033[38;5;160m", "G": "\033[38;5;250;1m", "Z": "\033[38;5;22;1m",
    "▲": "\033[38;5;245m", "☾": "\033[38;5;51;1m", "Λ": "\033[38;5;201;1m",
    "!": "\033[38;5;196;1m", "U": "\033[38;5;226;1m",
}
RESET = "\033[0m"


def ansi_windows() -> bool:
    if os.name != "nt":
        return True
    try:
        kernel = ctypes.windll.kernel32
        handle = kernel.GetStdHandle(-11)
        mode = ctypes.c_uint()
        return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode)) and
                    kernel.SetConsoleMode(handle, mode.value | 0x0004))
    except (AttributeError, OSError):
        return False


def touche() -> str:
    if os.name == "nt":
        import msvcrt
        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            return {"H": "UP", "P": "DOWN", "K": "LEFT", "M": "RIGHT"}.get(msvcrt.getwch(), "")
        return key.lower()
    return input("Touche puis Entrée : ").strip().lower()[:1]


def seed_chunk(seed: int, cx: int, cy: int) -> int:
    n = (seed ^ (cx * 0x45D9F3B) ^ (cy * 0x119DE1F3)) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    return n ^ (n >> 16)


class Musique:
    """Bande-son ambient générée en WAV et lue par le lecteur natif Windows."""
    def __init__(self) -> None:
        self.player = self.path = None
        self.active = False
        try:
            import winsound
            self.player = winsound
            self.path = self._creer_morceau()
            self.jouer()
        except (ImportError, OSError, RuntimeError):
            self.player = None

    @staticmethod
    def _creer_morceau() -> str:
        rate, duration = 22050, 16
        # Mélodie ambient plus riche : arpège lent, basses douces, notes tenues.
        chords = [
            (110.00, 164.81, 220.00, 261.63),
            (87.31, 130.81, 174.61, 220.00),
            (98.00, 146.83, 196.00, 246.94),
            (73.42, 110.00, 146.83, 220.00),
        ]
        data = bytearray()
        for i in range(rate * duration):
            t = i / rate
            chord = chords[int(t // 4) % len(chords)]
            beat = t % 4.0
            melody = chord[int(beat * 1.5) % 4]
            fade = min(1.0, beat * 2.0, (4.0 - beat) * 1.5)
            slow = 0.5 + 0.5 * math.sin(2 * math.pi * t / 12.0)
            value = (math.sin(2 * math.pi * melody * t) * 0.34 +
                     math.sin(2 * math.pi * chord[0] * t) * 0.22 +
                     math.sin(2 * math.pi * (melody * 2) * t) * 0.07 +
                     math.sin(2 * math.pi * (chord[1] / 2) * t) * 0.12)
            sample = int(value * 5200 * max(0.0, fade) * (0.72 + 0.28 * slow))
            data.extend(max(-32767, min(32767, sample)).to_bytes(2, "little", signed=True))
        fd, path = tempfile.mkstemp(prefix="oakenwhirl_", suffix=".wav")
        os.close(fd)
        with wave.open(path, "wb") as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(rate); out.writeframes(data)
        return path

    def jouer(self) -> None:
        if self.player and self.path:
            try:
                self.player.PlaySound(self.path, self.player.SND_FILENAME | self.player.SND_ASYNC | self.player.SND_LOOP)
                self.active = True
            except (OSError, RuntimeError):
                self.active = False

    def basculer(self) -> bool:
        if not self.player:
            return False
        if self.active:
            self.player.PlaySound(None, 0); self.active = False
        else:
            self.jouer()
        return True

    def fermer(self) -> None:
        if self.player:
            try: self.player.PlaySound(None, 0)
            except (OSError, RuntimeError): pass
        if self.path:
            try: os.unlink(self.path)
            except OSError: pass


class Oakenwhirl:
    def __init__(self, ansi: bool = True) -> None:
        self.ansi = ansi
        self.seed = random.randrange(1 << 30)
        self.chunks: dict[tuple[int, int], list[list[str]]] = {}
        # Seules les différences avec la génération procédurale sont sauvegardées.
        self.modifications: dict[tuple[int, int], dict[tuple[int, int], str]] = {}
        self.x = self.y = 0
        self.dx, self.dy = 1, 0
        self.sac: Counter[str] = Counter()
        self.tours = 0
        self.message = "Explore les bois, rencontre les villages et récupère 5 cristaux ◆."
        self.portal = self.combat = False
        self.vie, self.boss_vie, self.boss_tour = 5, 10, 0
        self.boss_etat = "approche"
        self.boss_charge = 0
        self.boss_zones: set[tuple[int, int]] = set()
        self.armure, self.defense_armure = "aucune", 0
        self.quete: tuple[int, int] | None = None
        self.quete_village: tuple[int, int] | None = None
        self.quete_progress = 0
        self.villages_recompenses: set[tuple[int, int]] = set()
        self.village_nom = ""
        self.coffres: dict[tuple[int, int], Counter[str]] = {}
        self.maison_origine: tuple[int, int] | None = None
        self.maison_mode = False
        self.maison_coffre = Counter({"Potion": 2, "Épée sylvestre": 1, "Coin": 8})
        self.coffre_selection = 0
        self.malediction = False
        self.village_actuel: tuple[int, int] | None = None
        self.maison_instance = False
        self.maison_tuiles: dict[tuple[int,int], str] = {}
        self.golem_actif = False
        self.golem_x = self.golem_y = 0
        self.golem_village: tuple[int, int] | None = None
        self.golem_attente = 0
        self.golem_suivi_tour = 0
        self.golem_pas = 0
        self.mort = False
        self.jour = 0
        self.heure_jour = 0
        self.cycle_actions = 0
        self.animaux: dict[tuple[int,int], dict[str,int]] = {}
        self.chunks_visites_animaux: set[tuple[int,int]] = set()
        self.zombies: set[tuple[int,int]] = set()
        self.derniere_action_zombie=-100
        self.dimension_lune = False
        self.position_terre: tuple[int,int] | None = None
        self.chunks_terre: dict[tuple[int,int], list[list[str]]] = {}
        self.chunks_visites_animaux_terre: set[tuple[int,int]] = set()
        self.modifications_terre: dict[tuple[int,int], dict[tuple[int,int],str]] = {}
        self.animaux_terre: dict[tuple[int,int], dict[str,int]] = {}
        self.invisibilite = 0
        self.pieges_actives: set[tuple[int,int]] = set()
        self.coffres_lune: dict[tuple[int,int], Counter[str]] = {}
        self.village_lune_actuel: tuple[int,int] | None = None
        self.terminale = shutil.get_terminal_size((94, 32))
        self.music = Musique()
        self._tuile(0, 0)
        for yy in range(-2, 3):
            for xx in range(-3, 4): self._ecrire(xx, yy, ".")

    def _generer_chunk(self, cx: int, cy: int) -> list[list[str]]:
        rng = random.Random(seed_chunk(self.seed, cx, cy))
        if self.dimension_lune:
            grid=[["." for _ in range(CHUNK)] for _ in range(CHUNK)]
            # Monde lunaire minéral : montagnes en chaînes, rares veines de sélénite,
            # et campements extraterrestres parfois piégés.
            for _ in range(5):
                gx,gy=rng.randrange(CHUNK),rng.randrange(CHUNK)
                radius=rng.randint(2,6)
                for yy in range(max(0,gy-radius),min(CHUNK,gy+radius+1)):
                    for xx in range(max(0,gx-radius),min(CHUNK,gx+radius+1)):
                        if abs(xx-gx)+abs(yy-gy)<=radius and rng.random()<0.76:
                            grid[yy][xx]=MONTAGNE
            for _ in range(2):
                xx,yy=rng.randrange(CHUNK),rng.randrange(CHUNK)
                if grid[yy][xx]==".": grid[yy][xx]=PIERRE
            if rng.random()<0.055:
                for _ in range(40):
                    xx,yy=rng.randrange(CHUNK),rng.randrange(CHUNK)
                    if grid[yy][xx] in (".",PIERRE):
                        grid[yy][xx]=SELENITE; break
            if rng.random()<0.035:
                vx,vy=rng.randrange(5,CHUNK-5),rng.randrange(5,CHUNK-5)
                for yy in range(vy-2,vy+3):
                    for xx in range(vx-3,vx+4): grid[yy][xx]="."
                grid[vy][vx]=VILLAGE_LUNE
                # Un sas d'accueil avec panneau interactif et un coffre fiable.
                grid[vy][vx-1]="T"
                grid[vy][vx+1]=VILLAGEOIS
                grid[vy-1][vx]="K"
                grid[vy+1][vx]="K"
                # Quelques pièges cachés dans la cour et un passage dégagé vers le camp.
                for _ in range(rng.randint(1,3)):
                    tx,ty=vx+rng.choice([-2,-1,1,2]),vy+rng.choice([-2,-1,1,2])
                    if grid[ty][tx]==".": grid[ty][tx]=PIEGE
            return grid

        grid = [["." for _ in range(CHUNK)] for _ in range(CHUNK)]

        # De grandes masses de forêt, avec une piste sinueuse garantie au travers.
        forest = rng.random() < 0.69
        if forest:
            # Massif continu : bordure irrégulière mais intérieur dense, sans bruit isolé.
            phase_x, phase_y = rng.random()*6, rng.random()*6
            for yy in range(CHUNK):
                for xx in range(CHUNK):
                    edge = (2.5 * math.sin(xx/6 + phase_x) +
                            2.0 * math.cos(yy/7 + phase_y) +
                            1.2 * math.sin((xx+yy)/9))
                    if 1 < xx + edge < CHUNK-1 and 1 < yy - edge/2 < CHUNK-1 and rng.random() < 0.86:
                        grid[yy][xx] = ARBRE
            # Deux clairières de tailles différentes brisent la masse sans la morceler.
            for _ in range(2):
                cx, cy = rng.randrange(5,CHUNK-5), rng.randrange(5,CHUNK-5)
                radius = rng.randint(2,4)
                for yy in range(max(0,cy-radius),min(CHUNK,cy+radius+1)):
                    for xx in range(max(0,cx-radius),min(CHUNK,cx+radius+1)):
                        if (xx-cx)**2+(yy-cy)**2 <= radius**2:
                            grid[yy][xx] = HERBE
            # Une piste sinueuse traverse toute la forêt et rejoint les bords du chunk.
            path_y = rng.randrange(5, CHUNK-5)
            for xx in range(CHUNK):
                path_y = max(2, min(CHUNK-3, path_y + rng.choice([-1, 0, 0, 1])))
                for yy in range(max(0,path_y-1), min(CHUNK,path_y+2)):
                    grid[yy][xx] = HERBE

        # Rivières longues et continues à travers les frontières de chunks : leur
        # lit dépend des coordonnées mondiales, pas du chunk en cours de génération.
        origin_x, origin_y = cx*CHUNK, cy*CHUNK
        for ly in range(CHUNK):
            gy=origin_y+ly
            lane=round(gy/220)
            lane_rng=random.Random(seed_chunk(self.seed,lane,913))
            river_base=lane*220+lane_rng.randint(-28,28)
            phase=lane_rng.random()*math.tau
            for lx in range(CHUNK):
                gx=origin_x+lx
                center=river_base + 22*math.sin(gx/75+phase) + 8*math.sin(gx/29+phase*1.7)
                width=2 + int(1.1*(1+math.sin(gx/43+phase)))
                if abs(gy-center)<=width/2:
                    grid[ly][lx]=EAU

        # Quelques baies de mer arrondies, très rares, aux contours naturels.
        if rng.random() < 0.002:
            cx_sea,cy_sea=CHUNK//2+rng.randint(-2,2),CHUNK//2+rng.randint(-2,2)
            rx,ry=rng.randint(10,13),rng.randint(9,12)
            phase=rng.random()*math.tau
            for yy in range(CHUNK):
                for xx in range(CHUNK):
                    angle=math.atan2((yy-cy_sea)/ry,(xx-cx_sea)/rx)
                    shoreline=1+0.13*math.sin(3*angle+phase)+0.07*math.cos(5*angle-phase)
                    dx=(xx-cx_sea)/rx; dy=(yy-cy_sea)/ry
                    if dx*dx+dy*dy < shoreline:
                        grid[yy][xx]=EAU

        # Quelques roches et minerais dans les clairières (l'or/diamant sont très rares).
        for _ in range(5):
            gx, gy = rng.randrange(CHUNK), rng.randrange(CHUNK)
            if grid[gy][gx] == EAU: continue
            terrain = rng.choices([PIERRE, FER, OR, DIAMANT, GEMME],
                                  [0.80, 0.195, 0.003, 0.00005, 0.00195])[0]
            grid[gy][gx] = terrain
        # Les veines sont volontairement rares. Les villageois donnent des cristaux en récompense.
        if rng.random() < .035:
            for _ in range(30):
                xx, yy = rng.randrange(CHUNK), rng.randrange(CHUNK)
                if grid[yy][xx] == HERBE:
                    grid[yy][xx] = AMETHYSTE
                    break
        if rng.random() < 0.045:
            # Village rare : toute son emprise doit être sèche; jamais de place dans l'eau.
            candidats=[]
            for _ in range(12):
                xx,yy=rng.randrange(12,CHUNK-12),rng.randrange(12,CHUNK-12)
                # Quelques points de contrôle évitent un balayage imbriqué de toute la ville.
                if all(grid[yy+oy][xx+ox] != EAU for ox,oy in
                       ((0,0),(-11,-10),(11,-10),(-11,10),(11,10),(0,-10),(0,10))):
                    candidats.append((xx,yy))
            if candidats:
                vx,vy=rng.choice(candidats)
                for yy in range(vy-10,vy+11):
                    for xx in range(vx-11,vx+12): grid[yy][xx]=HERBE
                maisons=[(vx-8,vy-6),(vx+3,vy-6),(vx-8,vy+3),(vx+3,vy+3)]
                rng.shuffle(maisons)
                for hx,hy in maisons[:rng.randint(2,4)]:
                    # Façade extérieure compacte, intérieur plus vaste (9 x 7).
                    for yy in range(hy,hy+7):
                        for xx in range(hx,hx+9):
                            grid[yy][xx]=MUR if xx in (hx,hx+8) or yy in (hy,hy+6) else PLANCHER
                    grid[hy+6][hx+4]=MAISON
                    if rng.random()<0.32: grid[hy+1][hx+1]="T"
                    # Un habitant est rare; deux habitants dans une maison le sont encore plus.
                    if rng.random()<0.24: grid[hy+2][hx+6]=VILLAGEOIS
                    if rng.random()<0.01: grid[hy+4][hx+6]=VILLAGEOIS
                grid[vy][vx]=VILLAGEOIS
                # Un chemin relie la place au bord terrestre du chunk, sans couper l'eau.
                for xx in range(vx-1,vx+2): grid[vy+1][xx]=HERBE
        # Vaches très rares, au maximum une par chunk.
        if rng.random() < 0.04:
            for _ in range(12):
                ax, ay = rng.randrange(CHUNK), rng.randrange(CHUNK)
                if grid[ay][ax] == HERBE:
                    grid[ay][ax] = VACHE
                    self.animaux[(origin_x+ax,origin_y+ay)]={"hors_ecran":0,"anim":0}
                    break
        return grid

    def _tuile(self, x: int, y: int) -> str:
        cx, lx = x // CHUNK, x % CHUNK
        cy, ly = y // CHUNK, y % CHUNK
        key = (cx, cy)
        if key not in self.chunks:
            self.chunks[key] = self._generer_chunk(cx, cy)
            for (mx, my), value in self.modifications.get(key, {}).items():
                self.chunks[key][my][mx] = value
            if not self.dimension_lune and key not in self.chunks_visites_animaux:
                self.chunks_visites_animaux.add(key)
                found=False
                for yy in range(CHUNK):
                    for xx in range(CHUNK):
                        if self.chunks[key][yy][xx] == VACHE:
                            self.animaux[(cx*CHUNK+xx, cy*CHUNK+yy)] = {"hors_ecran": 0, "anim": 0}
                            found=True
                            break
                    if found: break
        return self.chunks[key][ly][lx]

    def _ecrire(self, x: int, y: int, value: str) -> None:
        cx, lx, cy, ly = x // CHUNK, x % CHUNK, y // CHUNK, y % CHUNK
        self._tuile(x, y)
        self.chunks[(cx, cy)][ly][lx] = value
        self.modifications.setdefault((cx, cy), {})[(lx, ly)] = value

    def _deplacer_golem(self) -> None:
        if not self.golem_actif or self.maison_mode:
            return
        if self.golem_attente>0:
            self.golem_attente-=1
            return
        self.golem_suivi_tour+=1
        if self.golem_suivi_tour%2:
            return
        dx,dy=self.x-self.golem_x,self.y-self.golem_y
        distance=abs(dx)+abs(dy)
        if distance<=1:
            self._ecran()
            print("╔══════════════ LE GOLEM DE FER ══════════════╗")
            print("║ Il t'a retrouvé. Son poing s'abat comme    ║")
            print("║ un marteau sur la forêt.                    ║")
            print("║ Le golem te tue : la garde du village a eu ║")
            print("║ raison du voleur.                           ║")
            print("╚═════════════════════════════════════════════╝")
            self.vie=0
            self.mort=True
            self.message="Le golem t'a rattrapé et tué. L'aventure s'arrête ici."
            touche()
            return
        # L'IA choisit parfois un détour, mais la tendance moyenne pointe vers le joueur.
        options=[]
        if abs(dx)>=abs(dy):
            options.append((1 if dx>0 else -1,0))
            if dy: options.append((0,1 if dy>0 else -1))
        else:
            options.append((0,1 if dy>0 else -1))
            if dx: options.append((1 if dx>0 else -1,0))
        if random.random()<0.28:
            options.extend([(1,0),(-1,0),(0,1),(0,-1)])
        step=random.choice(options)
        self.golem_x+=step[0]; self.golem_y+=step[1]
        self._tuile(self.golem_x,self.golem_y)

    def _nettoyer_chunks(self) -> None:
        pcx, pcy = self.x // CHUNK, self.y // CHUNK
        proches={k:v for k,v in self.chunks.items()
                 if abs(k[0]-pcx)<=2 and abs(k[1]-pcy)<=2}
        self.chunks=proches
        if self.animaux:
            self.animaux={pos:state for pos,state in self.animaux.items()
                          if abs(pos[0]//CHUNK-pcx)<=2 and abs(pos[1]//CHUNK-pcy)<=2}
        self.zombies.clear()

    def _vue(self) -> tuple[int, int]:
        return max(24, min(72, self.terminale.columns-4)), max(8, min(24, self.terminale.lines-10))

    def est_jour(self) -> bool:
        return (self.heure_jour % 1000) < 500

    def _symbole(self, x: int, y: int, terrain: str) -> str:
        if self.combat and (x, y) == (self.boss_x, self.boss_y): return "M"
        if self.combat and (x, y) in self.boss_zones: return "v"
        if self.golem_actif and (x,y)==(self.golem_x,self.golem_y): return GOLEM
        if self.maison_instance and (x,y) in self.maison_tuiles:
            return self.maison_tuiles[(x,y)]
        if (x, y) == (self.x, self.y): return "X" if self.invisibilite==0 else " "
        if (x, y) == (0, 0): return "O" if self.portal else "P"
        if terrain == PLANCHER: return ","
        if not self.est_jour() and terrain==VACHE: return "v"
        if terrain==PIEGE: return "!" if (x,y) in self.pieges_actives else "."
        if (x,y) in self.zombies: return "Z"
        if terrain==VILLAGE_LUNE: return "Λ"
        if terrain==SELENITE: return "☾"
        if terrain==MONTAGNE: return "▲"
        if terrain==FUSEE: return "U"
        return terrain

    def dessiner(self) -> None:
        width, height = self._vue()
        left, top = self.x-width//2, self.y-height//2
        print("\033[H" if self.ansi else "\n"*(height+8), end="")
        print("╔"+"═"*width+"╗")
        titre=" OAKENWHIRL | LUNE" if self.dimension_lune else " OAKENWHIRL | LES BOIS SANS FIN "
        print("║"+titre.center(width)+"║")
        print("╠"+"═"*width+"╣")
        for yy in range(top, top+height):
            chars=[]
            for xx in range(left, left+width):
                char=self._symbole(xx, yy, self._tuile(xx, yy))
                color=COULEURS.get(char, "")
                chars.append(f"{color}{char}{RESET}" if self.ansi and color else char)
            print("║"+"".join(chars)+"║")
        print("╠"+"═"*width+"╣")
        cycle="☀ JOUR" if self.est_jour() else "☾ NUIT"
        if self.dimension_lune: cycle="☾ LUNE"
        if self.combat:
            stats=f"BOSS {'♥'*max(0,self.boss_vie)}{'♡'*max(0,10-self.boss_vie)} | Toi {'♥'*max(0,self.vie)} Armure {self.armure} | {self.boss_etat.upper()}"
        else:
            stats=f"{cycle} {self.heure_jour%1000:03}/1000 | ◆ {self.sac['Cristal']}/{CRISTAUX_REQUIS} | Vie {'♥'*self.vie} | Armure {self.armure} | Coins {self.sac['Coin']} ◇{self.sac['Gemmes']} | {self.x},{self.y}"
        print("║"+stats[:width].ljust(width)+"║")
        print("║"+self.message[:width].ljust(width)+"║")
        print("║"+"H  •  AIDE / LISTE DES TOUCHES".center(width)+"║")
        print("╚"+"═"*width+"╝")
        sys.stdout.flush()

    def avancer_temps(self) -> None:
        """Avance le cycle sans mise à jour coûteuse d'entités à chaque action."""
        self.heure_jour += 1
        self.cycle_actions += 1
        self.tours += 1

        # Aucun zombie simulé : jour/nuit reste un indicateur visuel très léger.

        # Une seule vache proche peut bouger, rarement. Aucun scan global du troupeau.
        if (not self.dimension_lune and self.cycle_actions % 16 == 0 and self.animaux
                and random.random() < 0.40):
            pos = next(iter(self.animaux))
            if abs(pos[0] - self.x) + abs(pos[1] - self.y) <= 20:
                dx, dy = random.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
                dest = (pos[0] + dx, pos[1] + dy)
                if dest not in self.animaux and self._tuile(*dest) == HERBE:
                    state = self.animaux.pop(pos)
                    self._ecrire(*pos, HERBE)
                    self._ecrire(*dest, VACHE)
                    self.animaux[dest] = state

        # Hors écran 20 actions : tente un déplacement local une fois, sans rechercher une zone entière.
        if self.cycle_actions % 20 == 0 and self.animaux:
            pos = next(iter(self.animaux))
            visible = abs(pos[0] - self.x) <= 36 and abs(pos[1] - self.y) <= 12
            state = self.animaux[pos]
            state["hors_ecran"] = 0 if visible else state.get("hors_ecran", 0) + 20
            if state["hors_ecran"] >= 20:
                for _ in range(4):
                    dest = (self.x + random.randint(-12, 12), self.y + random.randint(-8, 8))
                    if dest not in self.animaux and self._tuile(*dest) == HERBE:
                        self.animaux.pop(pos)
                        self._ecrire(*pos, HERBE)
                        self._ecrire(*dest, VACHE)
                        self.animaux[dest] = {"hors_ecran": 0, "anim": 0}
                        break

        # Une vache adjacente mord/sabote seulement la nuit, pas à chaque frame.
        if (not self.est_jour() and not self.dimension_lune and self.animaux
                and self.invisibilite==0 and self.cycle_actions%3==0):
            # Les troupeaux étant très rares, une proximité directe suffit; on vérifie les voisins immédiats.
            for dx,dy in ((0,-1),(1,0),(0,1),(-1,0)):
                pos=(self.x+dx,self.y+dy)
                if pos in self.animaux:
                    self.vie=max(0,self.vie-max(0,1-self.defense_armure))
                    self.message="Une vache affolée te frappe d'un coup de sabot !"
                    if self.vie==0:
                        self.mort=True
                    break

        if self.invisibilite > 0:
            self.invisibilite -= 1
            if self.invisibilite == 0:
                self.message = "L'effet de la sélénite se dissipe."

    def _direction(self, key: str) -> tuple[int,int] | None:
        return {"z":(0,-1),"w":(0,-1),"UP":(0,-1),"s":(0,1),"DOWN":(0,1),
                "q":(-1,0),"a":(-1,0),"LEFT":(-1,0),"d":(1,0),"RIGHT":(1,0)}.get(key)

    def bouger(self, key: str) -> None:
        direction=self._direction(key)
        if not direction: return
        self.dx,self.dy=direction
        nx,ny=self.x+self.dx,self.y+self.dy
        terrain=self._tuile(nx,ny)
        if self.maison_instance:
            nx=max(0,min(5,nx)); ny=max(0,min(4,ny))
            if self.maison_tuiles.get((nx,ny)) not in (MUR,):
                self.x,self.y=nx,ny
            self.maison_x,self.maison_y=self.x,self.y
            return
        if terrain==EAU:
            self.message="Le cours d'eau est infranchissable et ne peut pas être cassé."
            return
        if terrain not in VIDES and terrain not in (VILLAGEOIS, VACHE, "T", GEMME, MUR, PIEGE, SELENITE):
            self.message="Bloqué ? Espace casse instantanément la tuile devant toi."
            return
        self.x,self.y=nx,ny
        if terrain==VILLAGE_LUNE and self.dimension_lune:
            self.x-=self.dx; self.y-=self.dy
            self.message="Campement lunaire : approche-toi prudemment."
            return
        if not self.dimension_lune and terrain==FUSEE:
            self.x-=self.dx; self.y-=self.dy
            self.message="Fusée : F pour embarquer et voyager vers la Lune."
            return
        if self.dimension_lune and terrain==SELENITE:
            self.sac["Sélénite"]+=1
            self.message="Sélénite lunaire extraite."
        self.avancer_temps()
        if self.mort: return
        if terrain==AMETHYSTE:
            self._ecrire(nx,ny,".")
            if self.malediction:
                self.sac["Gemmes"]+=1
                self.message="La malédiction détourne le cristal en gemme d'ombre !"
            else:
                self.sac["Cristal"]+=1
                self.message=f"Améthyste trouvée ! {self.sac['Cristal']}/{CRISTAUX_REQUIS}."
        elif terrain==VILLAGEOIS:
            self.x-=self.dx; self.y-=self.dy
            self.message="Villageois : F pour parler; Espace pour voler (attention au golem !)."
        elif terrain==VACHE:
            self.x-=self.dx; self.y-=self.dy
            self.message="Vache : F pour cuir et viande."
        elif terrain==PIEGE:
            self.vie=max(1,self.vie-2)
            self.pieges_actives.add((nx,ny))
            self._ecrire(nx,ny,HERBE)
            self.message="Piège lunaire déclenché ! Tu perds 2 cœurs."
        elif terrain==MAISON:
            self.x-=self.dx; self.y-=self.dy
            self.message="F pour entrer dans la maison et découvrir son intérieur."
        elif terrain=="K":
            self.x-=self.dx; self.y-=self.dy
            self.message="Console du camp lunaire : approche-toi puis F pour activer le relais."
        elif terrain=="T":
            self.x-=self.dx; self.y-=self.dy
            self.message="Coffre : approche-toi puis appuie sur F pour fouiller."
        elif terrain==PLANCHER:
            self.message="À l'intérieur : F près du coffre pour l'ouvrir; explore la maison."
        elif terrain==GEMME:
            self.x-=self.dx; self.y-=self.dy
            self.message="Gemme d'azur : approche-toi puis casse-la avec Espace."
        elif terrain==MUR:
            self.x-=self.dx; self.y-=self.dy
            self.message="Mur de maison; cherche la porte ⌂."
        elif terrain=="L":
            self.x-=self.dx; self.y-=self.dy
            self.message="Un lit douillet dans le refuge."
        elif terrain=="D":
            self.x-=self.dx; self.y-=self.dy
            self.message="Porte du refuge. Appuie sur F pour revenir au monde."
        elif terrain==FUSEE:
            self.x-=self.dx; self.y-=self.dy
            self.message="Fusée : U pour décoller; Espace la récupère pour la reposer ailleurs."
        elif terrain==VILLAGE_LUNE:
            self.x-=self.dx; self.y-=self.dy
            self.message="Camp lunaire : approche-toi prudemment."
        else: self.message="Explore les environs. Les veines de cristaux sont rares !"
        self._nettoyer_chunks()

    def casser(self) -> None:
        tx,ty=self.x+self.dx,self.y+self.dy
        terrain=self._tuile(tx,ty)
        if terrain==FUSEE:
            self._ecrire(tx,ty,HERBE)
            self.sac["Fusée posée"]=max(0,self.sac["Fusée posée"]-1)
            self.sac["Fusée"]+=1
            self.message="Fusée récupérée dans le sac. Tu peux la reposer avec U où tu veux."
            return
        if self.dimension_lune and terrain==SELENITE:
            self._ecrire(tx,ty,HERBE)
            self.sac["Sélénite"]+=1
            self.message="Sélénite extraite. Avec une armure, appuie sur V pour devenir invisible 30 actions."
            return
        if self.maison_instance:
            self.message="Le refuge protège ses meubles : la porte et le coffre s'utilisent avec F."
            return
        if terrain == EAU:
            self.message="L'eau est infranchissable et ne peut pas être cassée."; return
        if terrain in (HERBE, "*", "+", VACHE, MAISON, "T", PLANCHER, MUR, VILLAGEOIS, MONTAGNE, VILLAGE_LUNE, PIEGE, FUSEE, EAU, "Z"):
            self.message="Rien à casser devant toi."; return
        self._ecrire(tx,ty,".")
        if terrain==VILLAGEOIS:
            self.voler_villageois(tx,ty)
            self.avancer_temps()
            return
        self.avancer_temps()
        if self.mort: return
        if terrain==ARBRE:
            self.sac["Bois"]+=2; self.quete_progress+=1
            self.message="Arbre coupé : +2 bois."
        elif terrain==PIERRE:
            self.sac["Pierre"]+=1; self.message="Roche cassée : +1 pierre."
        elif terrain==GEMME:
            self.sac["Gemmes"]+=1; self.sac["Coin"]+=3; self.message="Gemme d'azur extraite : +1 gemme rare, +3 coins."
        elif terrain==FER:
            self.sac["Fer"]+=1; self.message="Minerai de fer extrait."
        elif terrain==OR:
            self.sac["Or"]+=1; self.sac["Coin"]+=2; self.message="Minerai d'or extrait : +1 or et +2 coins."
        elif terrain==DIAMANT:
            self.sac["Diamant"]+=1; self.message="Diamant extrait !"
        elif terrain==SELENITE:
            self.sac["Sélénite"]+=1; self.message="Sélénite lunaire extraite ! Armure équipée + touche V : invisibilité."
        elif terrain==AMETHYSTE:
            if self.malediction:
                self.sac["Gemmes"]+=1
                self.message="Le Fil du Larcin détourne le cristal en gemme d'ombre."
            else:
                self.sac["Cristal"]+=1
                self.message=f"Cristal extrait ! {self.sac['Cristal']}/{CRISTAUX_REQUIS}."
        else: self.message="Le passage est dégagé."

    def voler_villageois(self, x: int, y: int) -> None:
        # Vol discret, mais jamais gratuit : le golem reçoit la position du village.
        self.sac["Coin"]+=random.randint(5,12)
        loot=random.choice(["Potion","Cuir","Fer","Gemme"])
        self.sac[loot]+=1
        self._ecrire(x,y,".")
        if self.village_actuel is None:
            self.village_actuel=(x,y)
        self.golem_actif=True
        self.golem_village=(x,y)
        self.golem_x,self.golem_y=x+6,y+4
        self.golem_attente=3
        self.message=f"Vol réussi : +{loot} et des coins. Le village sonne l'alarme : le golem de fer part à ta recherche !"

    def interaction(self) -> None:
        # Interaction sur une case adjacente, jamais sur la case occupée.
        adjacent=[(self.x+dx,self.y+dy) for dx,dy in ((0,-1),(1,0),(0,1),(-1,0))]
        cow=next(((x,y) for x,y in adjacent if self._tuile(x,y)==VACHE),None)
        if cow:
            self._ecrire(*cow,".")
            self.sac["Cuir"]+=2; self.sac["Viande"]+=1
            self.message="Vache chassée : +2 cuir et +1 viande."; return
        villager=next(((x,y) for x,y in adjacent if self._tuile(x,y)==VILLAGEOIS),None)
        if villager:
            if self.malediction:
                self.malediction=False
                self.message="Le villageois tranche le Fil du Larcin; la malédiction est levée !"
                return
            self.parler_village(*villager); return
        house=next(((x,y) for x,y in adjacent if self._tuile(x,y)==MAISON),None)
        if house:
            self.entrer_maison(*house); return
        if self.maison_instance and any(self._tuile(x,y)=="D" for x,y in adjacent):
            self.maison_instance=False
            self.message="Tu retournes dans le village."; return
        inside=next(((x,y) for x,y in adjacent if self._tuile(x,y)==PLANCHER),None)
        if inside:
            self.entrer_maison(*inside); return
        if self.dimension_lune:
            console=next(((x,y) for x,y in adjacent if self._tuile(x,y)=="K"),None)
            if console:
                self.interface_camp_lunaire(*console); return
            lunar_chest=next(((x,y) for x,y in adjacent if self._tuile(x,y)=="T"),None)
            if lunar_chest:
                self.coffre_lunaire(*lunar_chest); return
        rocket=next(((x,y) for x,y in adjacent if self._tuile(x,y)==FUSEE),None)
        if rocket:
            self.voyager_lune(*rocket); return
        chest=next(((x,y) for x,y in adjacent if self._tuile(x,y)=="T"),None)
        if chest:
            self.coffre(*chest); return
        self.message="Aucun villageois, animal ou bâtiment à portée. Approche-toi puis appuie sur F."

    def coffre_lunaire(self, x: int, y: int) -> None:
        key=(x,y)
        if key not in self.coffres_lune:
            rng=random.Random(seed_chunk(self.seed,x,y)^0x51E1)
            self.coffres_lune[key]=Counter({
                "Sélénite":rng.randint(1,3), "Potion":rng.randint(1,2),
                "Gemme":rng.randint(2,5), "Coin":rng.randint(12,30),
                "Cristal":rng.randint(0,1)})
        items=self.coffres_lune[key]
        selected=0
        while True:
            names=[name for name,count in items.items() if count>0]
            self._ecran()
            print("╔════════════ CACHETTE LUNAIRE ════════════╗")
            print("║ ↑/↓ choisir • Entrée récupérer • Échap fermer ║")
            print("╠═════════════════════════════════════════╣")
            if not names: print("║       Le coffre lunaire est vide.        ║")
            for index,name in enumerate(names):
                cursor="❯" if index==selected else " "
                print(f"║ {cursor} {name:<18} x {items[name]:<3}               ║")
            print("╚═════════════════════════════════════════╝")
            choice=touche()
            if choice in ("\x1b","p","q","f"):
                self.message="Tu refermes la cachette lunaire."; return
            if choice in ("UP","z") and names: selected=(selected-1)%len(names)
            elif choice in ("DOWN","s") and names: selected=(selected+1)%len(names)
            elif choice in ("\r","\n"," ") and names:
                name=names[selected]
                amount=items.pop(name)
                self.sac[name]+=amount
                self.message=f"Tu récupères {name} (x{amount}) dans le coffre lunaire."
                selected=min(selected,max(0,len(names)-2))

    def interface_camp_lunaire(self, x: int, y: int) -> None:
        self.village_lune_actuel=(x,y)
        while True:
            self._ecran()
            print("╔══════════════════ STATION SÉLÈNE ══════════════════╗")
            print("║ Un relais de recherche s'allume sous la poussière. ║")
            print("║ 1 — Scanner les crêtes (révèle un filon proche)    ║")
            print("║ 2 — Échanger 2 gemmes contre une sélénite          ║")
            print("║ 3 — Recharger le bouclier (3 gemmes, +3 cœurs)     ║")
            print("║ 4 — Partir                                       ║")
            print("╚══════════════════════════════════════════════════╝")
            print(f"Gemmes {self.sac['Gemmes']} | Sélénite {self.sac['Sélénite']} | Vie {self.vie}/5")
            choice=touche()
            if choice=="1":
                target=None
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(2,0),(-2,0),(0,2),(0,-2),
                              (3,0),(-3,0),(0,3),(0,-3),(4,0),(-4,0),(0,4),(0,-4)):
                    px,py=x+dx,y+dy
                    if self._tuile(px,py)==SELENITE:
                        target=(px,py); break
                if target:
                    self.message=f"Le scanner détecte un filon de sélénite à {target[0]-self.x:+d},{target[1]-self.y:+d}."
                else: self.message="Aucun filon repéré dans le rayon du scanner."
                return
            if choice=="2" and self.sac["Gemmes"]>=2:
                self.sac["Gemmes"]-=2; self.sac["Sélénite"]+=1
                self.message="Échange conclu : +1 sélénite. L'armure permet de l'activer avec V."; return
            if choice=="3" and self.sac["Gemmes"]>=3:
                self.sac["Gemmes"]-=3; self.vie=min(5,self.vie+3)
                self.message="Le bouclier lunaire te restaure jusqu'à trois cœurs."; return
            if choice in ("4","p","\x1b"):
                self.message="Tu quittes le relais lunaire."; return
            self.message="Il te manque des gemmes pour cet échange."

    def admin_debug(self) -> None:
        self._ecran()
        print("╔════════════ CONSOLE D'ADMINISTRATION ════════════╗")
        print("║ Saisis le code secret pour remplir l'inventaire. ║")
        print("╚═══════════════════════════════════════════════════╝")
        code=input("Code Admin : ").strip()
        if code=="OAKEN-ADMIN-2026":
            for item in ("Cristal","Bois","Pierre","Fer","Or","Diamant","Gemme","Sélénite",
                         "Cuir","Viande","Potion","Coin","Quête","Fusée","Fusée posée","Épée"):
                self.sac[item]=1_000_000_000
            self.message="Console admin activée : 1 milliard de chaque objet, coin et gemme ajouté."
        else: self.message="Code refusé. La console se verrouille."

    def voyager_lune(self, rx: int, ry: int) -> None:
        if self.dimension_lune:
            self.dimension_lune=False
            self.coffres_lune.clear()
            self.village_lune_actuel=None
            self.chunks=self.chunks_terre
            self.modifications=self.modifications_terre
            self.animaux=self.animaux_terre
            self.chunks_visites_animaux=self.chunks_visites_animaux_terre
            self.zombies.clear()
            if self.position_terre:
                self.x,self.y=self.position_terre
            self.message="La fusée te ramène sur Terre."
            return
        self.position_terre=(self.x,self.y)
        self.chunks_terre=self.chunks
        self.modifications_terre=self.modifications
        self.animaux_terre=self.animaux
        self.chunks_visites_animaux_terre=self.chunks_visites_animaux
        self.dimension_lune=True
        self.chunks={}; self.modifications={}; self.animaux={}
        self.zombies.clear()
        self.heure_jour=0; self.invisibilite=0
        self.x=self.y=0
        self._tuile(0,0)
        for yy in range(-2,3):
            for xx in range(-2,3): self._ecrire(xx,yy,".")
        self.coffres_lune.clear()
        self.village_lune_actuel=None
        self.message="Décollage ! Bienvenue sur la Lune. Les stations Λ offrent scanner, échanges, soins et cachettes."

    def interface_village(self) -> None:
        anecdotes = [
            "Les anciennes cartes disent qu'Oakenwhirl s'enroule autour d'un arbre géant.",
            "Les cristaux d'améthyste chantent quand un portail est proche.",
            "Les vaches des bois reconnaissent les voyageurs à leur odeur de feu de camp.",
            "Un vieux proverbe : un arbre coupé ouvre un chemin, mais trois ouvrent une amitié.",
        ]
        while True:
            self._ecran()
            print("╔══════════════════════════════════════════════════════════╗")
            print("║               ✦  HALTE DU VIEUX CHÊNE  ✦               ║")
            print("╠══════════════════════════════════════════════════════════╣")
            print(f"║  ☼ {self.village_nom:<54}║")
            print("║  ──────────────────────────────────────────────────────  ║")
            print("║  ‘Voyageur, les sentiers ont des oreilles et les arbres  ║")
            print("║   ont une mémoire plus longue que les rois.’             ║")
            print("║                                                          ║")
            print("║  [1] Écouter un savoir ancien                            ║")
            print("║  [2] Prendre / rendre une quête                          ║")
            print("║  [3] Marchander : potion (3 coins)                       ║")
            print("║  [4] Quitter la conversation                             ║")
            print("╚══════════════════════════════════════════════════════════╝")
            print(f"  Bourse : {self.sac['Coin']} coins   Gemmes : {self.sac['Gemmes']}   Potion(s) : {self.sac['Potion']}")
            choice=touche()
            if choice=="1":
                self._ecran(); print("╔══════════════ CHRONIQUES DU BÛCHERON ══════════════╗")
                print(f"║  « {random.choice(anecdotes):<50}║")
                print("╚═══════════════════════════════════════════════════╝\nAppuie sur une touche…")
                touche()
            elif choice=="2":
                key=getattr(self,"village_actuel",(self.x+self.dx,self.y+self.dy))
                self._ecran()
                if key in self.villages_recompenses:
                    if self.malediction:
                        self.malediction=False
                        print("Le villageois tranche le Fil du Larcin : la malédiction est levée !")
                    else:
                        print("Le villageois te remercie : sa quête est déjà accomplie.")
                elif self.quete_village==key and self.quete_progress>=3:
                    self.sac["Cristal"]+=2; self.sac["Quête"]+=1
                    self.sac["Coin"]+=5; self.villages_recompenses.add(key)
                    self.quete_village=None; self.quete_progress=0
                    if self.malediction:
                        self.malediction=False
                        print("Quête accomplie ! Le villageois brise aussi le Fil du Larcin.")
                    else:
                        print("Quête accomplie ! Récompense : 2 cristaux + 5 coins.")
                elif self.quete_village==key:
                    print(f"Quête en cours : coupe encore {3-self.quete_progress} arbres puis reviens ici.")
                elif self.quete_village is not None:
                    print("Tu as déjà une quête en cours. Termine-la avant d'en prendre une autre.")
                else:
                    self.quete_village=key; self.quete_progress=0
                    print("Quête acceptée : coupe 3 arbres (Espace face à un arbre), puis reviens ici.")
                print("\nAppuie sur une touche…"); touche()
            elif choice=="3":
                if self.sac["Coin"]>=3:
                    self.sac["Coin"]-=3; self.sac["Potion"]+=1
                    self.message="Le marchand te remet une potion de soin."; return
                self._ecran(); print("Le marchand demande 3 coins pour une potion.")
                print("\nAppuie sur une touche…"); touche()
            elif choice in ("4","\x1b","p"):
                self.message="La conversation s'achève; bonne route, voyageur."; return

    def parler_village(self, vx: int, vy: int) -> None:
        self.village_actuel=(vx,vy)
        self.village_nom=random.choice(["Aélis la Tisseuse", "Borin des Brumes", "Ysilde l'Herboriste", "Maître Corvin"])
        self.interface_village()

    def coffre(self, x: int, y: int) -> None:
        key=(x,y)
        rng=random.Random(seed_chunk(self.seed,x,y) ^ 0xC0FFEE)
        loot=Counter()
        for _ in range(rng.randint(2,5)):
            loot[rng.choice(["Potion","Coin","Gemme","Cuir","Fer","Viande","Cristal"])] += rng.randint(1,3)
        items=self.coffres.setdefault(key, loot)
        selected=0
        mode="coffre"
        while True:
            self._ecran()
            print("╔════════════════════ COFFRE ANCIEN ════════════════════╗")
            print("║ ↑/↓ choisir • Entrée transférer • Tab changer côté   ║")
            print("╠═══════════════════════════════════════════════════════╣")
            chest_names=sorted(n for n,count in items.items() if count>0)
            bag_names=sorted(n for n,count in self.sac.items() if count>0)
            names=chest_names if mode=="coffre" else bag_names
            print("║ " + ("[COFFRE]" if mode=="coffre" else " Coffre ") + "                 [SAC]".ljust(36) + "║")
            for i in range(max(len(chest_names),len(bag_names),1)):
                left_name=(chest_names[i] if i<len(chest_names) else "—")
                right_name=(bag_names[i] if i<len(bag_names) else "—")
                if mode=="coffre" and i==selected: left_name="❯ "+left_name
                if mode=="sac" and i==selected: right_name="❯ "+right_name
                left_count=items.get(chest_names[i],0) if i<len(chest_names) else 0
                right_count=self.sac.get(bag_names[i],0) if i<len(bag_names) else 0
                print(f"║ {left_name:<20} x{left_count:<3}  {right_name:<18} x{right_count:<3}║")
            print("╚═══════════════════════════════════════════════════════╝")
            keypress=touche()
            if keypress in ("\x1b","p","q","f"): break
            if keypress=="\t":
                mode="sac" if mode=="coffre" else "coffre"; selected=0
                continue
            if keypress in ("UP","z") and names: selected=(selected-1)%len(names)
            elif keypress in ("DOWN","s") and names: selected=(selected+1)%len(names)
            elif keypress in ("\r","\n"," ") and names:
                name=names[selected]
                if mode=="coffre":
                    items[name]-=1; self.sac[name]+=1
                    if items[name]<=0: del items[name]
                    self.message=f"Tu récupères : {name}."
                else:
                    self.sac[name]-=1; items[name]+=1
                    self.message=f"Tu déposes : {name}."
            if names: selected=min(selected,max(0,len(names)-1))
        self.message="Tu refermes le coffre."

    def entrer_maison(self, hx: int, hy: int) -> None:
        px, py = 2, 3
        chest, bed, door = (1, 1), (4, 1), (2, 4)
        self.x,self.y=px,py
        self.maison_instance=True
        self.maison_tuiles={}
        for yy in range(5):
            for xx in range(6):
                if xx in (0,5) or yy in (0,4): self.maison_tuiles[(xx,yy)]=MUR
                else: self.maison_tuiles[(xx,yy)]=PLANCHER
        self.maison_tuiles[chest]="T"; self.maison_tuiles[bed]="L"; self.maison_tuiles[door]="D"
        self.maison_position=(hx,hy)
        self.maison_x,self.maison_y=px,py
        chest_rng=random.Random(seed_chunk(self.seed,hx,hy)^0x1A2B3C)
        self.maison_coffre=self.coffres.setdefault((hx,hy), Counter({"Potion":chest_rng.randint(0,2),"Épée sylvestre":chest_rng.randint(0,1),"Coin":chest_rng.randint(2,8)}))
        while True:
            self._ecran()
            print("╔══════════════ LA MAISON ENTRE LES MONDES ══════════════╗")
            for yy in range(5):
                row=[]
                for xx in range(6):
                    if (xx,yy)==(px,py): char="X"
                    elif (xx,yy)==chest: char="T"
                    elif (xx,yy)==bed: char="L"
                    elif (xx,yy)==door: char="D"
                    elif xx in (0,5) or yy in (0,4): char="#"
                    else: char="."
                    row.append(char)
                print("║                    "+" ".join(row)+"                    ║")
            print("║ X toi | T coffre | L lit | D porte                      ║")
            print("║ Flèches/ZQSD : marcher | F : utiliser | Échap : sortir ║")
            print("╚═══════════════════════════════════════════════════════╝")
            key=touche()
            if key in ("\x1b","p"):
                self.maison_instance=False
                if self.maison_position: self.x,self.y=self.maison_position
                self.message="Tu franchis le seuil et retrouves la forêt."; return
            if key=="f":
                if abs(px-chest[0])+abs(py-chest[1])<=1: self.coffre_maison()
                elif abs(px-bed[0])+abs(py-bed[1])<=1:
                    self.vie=5; self.message="Le lit enchanté restaure tous tes cœurs."
                    self._ecran(); print(self.message+"\nAppuie sur une touche…"); touche()
                else:
                    self._ecran(); print("Approche-toi du coffre ou du lit avant d'utiliser F.\nAppuie sur une touche…"); touche()
                continue
            direction=self._direction(key)
            if direction:
                nx,ny=px+direction[0],py+direction[1]
                if 1<=nx<=4 and 1<=ny<=3:
                    px,py=nx,ny
                    self.x,self.y=px,py
                elif (nx,ny)==door:
                    self.maison_instance=False
                    if self.maison_position: self.x,self.y=self.maison_position
                    self.message="Tu franchis le seuil et retrouves la forêt."; return

    def coffre_maison(self) -> None:
        items=self.maison_coffre
        names=sorted(items)
        selected=0
        while True:
            self._ecran()
            print("╔════════════ COFFRE DU REFUGE ════════════╗")
            print("║ ↑/↓ choisir • Entrée prendre • D déposer ║")
            print("╠═════════════════════════════════════════╣")
            names=sorted(items)
            if not names: print("║              Le coffre est vide          ║")
            for i,name in enumerate(names):
                print(f"║ {'❯' if i==selected else ' '} {name:<20} x {items[name]:<3}       ║")
            print("╚═════════════════════════════════════════╝")
            key=touche()
            if key in ("\x1b","q","p"): return
            if key in ("UP","z") and names: selected=(selected-1)%len(names)
            elif key in ("DOWN","s") and names: selected=(selected+1)%len(names)
            elif key in ("\r","\n"," ") and names:
                name=names[selected]; items[name]-=1; self.sac[name]+=1
                if items[name]<=0: del items[name]
                if name=="Épée sylvestre": self.sac["Épée"]+=1
                if name=="Potion": self.message="Potion récupérée. M pour la boire."
            elif key=="d":
                carried=[n for n,count in self.sac.items() if count>0]
                if carried:
                    name=carried[0]; self.sac[name]-=1; items[name]+=1
            if names: selected=min(selected,max(0,len(names)-1))

    def fabriquer(self) -> None:
        names=list(ARMURES)
        self._ecran()
        print("ATELIER — 1-4 armures | 5 portail | 6 fusée | 7 armure sélénite")
        for i,name in enumerate(names,1):
            material,cost,defense,_=ARMURES[name]
            print(f"{i}. Armure {name.capitalize()} — {cost} {material.lower()} (défense {defense}) | possédé : {self.sac[material]}")
        print(f"5. Portail (5 cristaux) | 6. Fusée (10 cristaux) | 7. Armure sélénite (5 Sélénite + 2 Fer)")
        print(f"Cristaux {self.sac['Cristal']} | Sélénite {self.sac['Sélénite']} | Fer {self.sac['Fer']}")
        choice=touche()
        if choice not in "1234567": self.message="Fabrication annulée."; return
        if choice=="5":
            if self.sac["Cristal"]>=CRISTAUX_REQUIS and not self.portal:
                self.sac["Cristal"]-=CRISTAUX_REQUIS; self.portal=True
                self.message="Portail crafté et posé au point de départ ! Reviens à l'origine pour invoquer le boss."
            else: self.message="Il faut 5 cristaux et aucun portail déjà posé."
            return
        if choice=="6":
            if self.sac["Cristal"]>=10 and self.sac["Fusée"]==0:
                self.sac["Cristal"]-=10; self.sac["Fusée"]+=1
                self.message="Fusée assemblée ! Appuie sur U pour la poser près de toi."
            else: self.message="Il faut 10 cristaux et ne pas déjà porter de fusée."
            return
        if choice=="7":
            if self.sac["Sélénite"]>=5 and self.sac["Fer"]>=2:
                self.sac["Sélénite"]-=5; self.sac["Fer"]-=2
                self.armure="sélénite"; self.defense_armure=2
                self.message="Armure de sélénite équipée : défense 2, compatible avec le camouflage V."
            else: self.message="Il faut 5 sélénites et 2 minerais de fer."
            return
        name=names[int(choice)-1]; material,cost,defense,_=ARMURES[name]
        if self.sac[material]<cost:
            self.message=f"Ressources insuffisantes : il faut {cost} {material.lower()}."; return
        self.sac[material]-=cost; self.armure=name; self.defense_armure=defense
        self.message=f"Armure {name} équipée : défense {defense}."

    def soin(self) -> None:
        if self.sac["Potion"]>0 and self.vie<5:
            self.sac["Potion"]-=1; self.vie=5; self.message="Potion bue : tous tes cœurs sont restaurés."
        elif self.sac["Viande"]>0 and self.vie<5:
            self.sac["Viande"]-=1; self.vie=min(5,self.vie+2); self.message="Viande consommée : tu récupères jusqu'à 2 cœurs."
        else: self.message="Il faut une potion/viande et avoir perdu des cœurs pour te soigner."

    def aide(self) -> None:
        pages=[
            [
                ("Z / ↑", "Marcher vers le nord"), ("Q / ←", "Marcher vers l'ouest"),
                ("S / ↓", "Marcher vers le sud"), ("D / →", "Marcher vers l'est"),
                ("Espace", "Miner/couper devant toi; voler un villageois; frapper en combat"),
                ("F", "Parler, quête, commerce, coffre, maison ou chasse à la vache"),
                ("H", "Afficher cette aide complète"),
                ("Y", "Console Admin; entrer OAKEN-ADMIN-2026 pour le mode debug"),
            ],
            [
                ("I", "Ouvrir le sac et consulter objets/ressources"),
                ("C", "Fabriquer une armure avec les minerais et le cuir"),
                ("M", "Boire une potion pendant l'exploration"),
                ("R", "Manger de la viande pour récupérer des cœurs"),
                ("V", "Armure + sélénite : devenir invisible pendant 30 actions"),
                ("T", "Activer ou couper la musique"),
                ("P / Échap", "Menu; durant le boss, proposer une fuite pactisée"),
                ("B", "Démarrer le combat contre le boss pour le débogage"),
                ("Y", "Ouvrir la console Admin; code OAKEN-ADMIN-2026 (debug)"),
            ],
            [
                ("Village", "1 anecdote, 2 quête, 3 acheter potion, 4 fermer"),
                ("Coffre", "↑/↓ choisir, Entrée transférer, Tab changer coffre/sac"),
                ("Maison", "Déplace-toi; F coffre/lit/porte; H aide; Échap sortir"),
                ("Boss", "Esquive les zones rouges v, frappe proche; P pactiser/fuir"),
                ("Vol / golem", "Espace vole un villageois; le golem G te traquera"),
                ("Lune", "10 cristaux : C fusée; Espace récupère; U repose/décolle"),
                ("Objectif", "Portail craftable : C, puis cristaux et portail pour le boss"),
            ],
        ]
        page=0
        while True:
            self._ecran()
            print("╔══════════════════════ MANUEL DU VOYAGEUR ══════════════════════╗")
            print("║                     TOUCHES & CONSEILS                         ║")
            print("╠═════════════════════════════════════════════════════════════════╣")
            for key,description in pages[page]:
                print(f"║  {key:<13} — {description:<47}║")
            print("╠═════════════════════════════════════════════════════════════════╣")
            print(f"║               Page {page+1}/3 • ←/→ changer • H/Échap fermer              ║")
            print("╚═════════════════════════════════════════════════════════════════╝")
            key=touche()
            if key in ("h","\x1b","p"): return
            if key in ("RIGHT","d"," "): page=(page+1)%len(pages)
            elif key in ("LEFT","q"): page=(page-1)%len(pages)

    def inventaire(self) -> None:
        self._ecran(); print("╔══════════════ SAC D'AVENTURIER ══════════════╗")
        for name in ("Cristal","Bois","Pierre","Fer","Or","Diamant","Gemme","Cuir","Viande","Potion","Coin","Quête"):
            print(f"║ {name:<12} x {self.sac[name]:<3}                              ║")
        print(f"║ Armure équipée : {self.armure:<30} ║")
        print("╚═════════════════════════════════════════════╝\nAppuie sur une touche…")
        touche()

    def _ecran(self) -> None:
        print("\033[2J\033[H" if self.ansi else "\n"*4,end="")

    def menu(self) -> bool:
        while True:
            self._ecran()
            print("╔══════════════════════════════════════╗\n║          O A K E N W H I R L         ║")
            print("╠══════════════════════════════════════╣\n║  1 — Reprendre l'aventure            ║")
            print("║  2 — Nouveau monde                   ║\n║  3 — Objectif et commandes           ║\n║  4 — Quitter                         ║\n╚══════════════════════════════════════╝")
            key=touche()
            if key in ("1","\r","\n",""): return True
            if key=="2":
                self.dimension_lune=False; self.position_terre=None
                self.heure_jour=0; self.zombies.clear(); self.animaux.clear()
                self.chunks={}; self.modifications={}; self.chunks_terre={}; self.modifications_terre={}; self.animaux_terre={}
                self.chunks_visites_animaux=set(); self.chunks_visites_animaux_terre=set()
                self.seed=random.randrange(1<<30)
                self.x=self.y=self.tours=0; self.sac.clear(); self.portal=self.combat=False
                self.vie=5; self.quete_village=None; self.quete_progress=0
                self.villages_recompenses.clear(); self.armure="aucune"; self.defense_armure=0
                self.coffres.clear(); self.maison_coffre=Counter({"Potion":2,"Épée sylvestre":1,"Coin":8})
                self.malediction=False; self.quete_village=None; self.quete_progress=0
                self.golem_actif=False; self.golem_attente=0; self.golem_suivi_tour=0
                for yy in range(-2,3):
                    for xx in range(-3,4): self._ecrire(xx,yy,".")
                self.message="Nouveau monde. Cherche les villages et leurs quêtes !"; return True
            if key=="3":
                self._ecran()
                print("OBJECTIF : fabrique le portail avec 5 cristaux; retourne au point de départ pour invoquer le boss.")
                print("C : atelier portail 5 cristaux/fusée 10 cristaux/armures. U : poser ou utiliser fusée.")
                print("Le cycle jour/nuit dure 40 actions. Les zombies ont été retirés pour garder le jeu fluide.")
                print("Espace mine/coupe. V avec une armure et sélénite : invisibilité 30 actions.")
                print("F près d'une vache : cuir/viande. R consomme viande pour se soigner. H : aide complète.")
                print("B lance le boss debug. En combat, déplace-toi pour esquiver les zones rouges (v).")
                print("\nAppuie sur une touche…"); touche()
            elif key=="4": return False

    def commencer_boss(self) -> None:
        if self.dimension_lune:
            self.message="Le portail terrestre ne peut pas invoquer le boss depuis la Lune."
            return
        self.combat=True; self.boss_vie=10; self.vie=5; self.boss_tour=0
        self.boss_etat="approche"; self.boss_charge=0; self.boss_zones=set()
        self.boss_x,self.boss_y=self.x+4,self.y
        self.x,self.y=self.x-4,self.y
        self.message="L'Ancien Sylvestre apparaît ! Approche-toi et frappe avec Espace."

    def _teleporter_boss(self) -> None:
        candidates=[]
        for dx,dy in ((3,0),(-3,0),(0,3),(0,-3),(2,2),(-2,2),(2,-2),(-2,-2)):
            pos=(self.x+dx,self.y+dy)
            if pos!=(self.boss_x,self.boss_y): candidates.append(pos)
        self.boss_x,self.boss_y=random.choice(candidates)
        self.boss_etat="étourdi"
        self.message="Le boss se téléporte dans un éclair violet ! Il est étourdi un instant."

    def fuir_boss(self) -> None:
        self._ecran()
        if self.ansi:
            try:
                sys.stdout.reconfigure(encoding="utf-8")
            except (AttributeError, OSError):
                pass
        print("╔══════════════════ PACTE DE RETRAITE ══════════════════╗")
        print("║ Le Sylvestre te laisse fuir… mais réclame ton sac.    ║")
        print("║ Tu perdras tes objets, tes coins et tes gemmes.       ║")
        print("║ Il nouera à ton ombre la MALÉDICTION DU LARCIN :       ║")
        print("║ chaque cristal trouvé sera changé en gemme d'ombre,   ║")
        print("║ jusqu'à ce qu'un villageois lève la malédiction.     ║")
        print("║ Accepter le pacte ? [O]ui / [N]on                    ║")
        print("╚═══════════════════════════════════════════════════════╝")
        if touche()!="o":
            self.message="Tu refuses le pacte. Le combat continue : déplace-toi pour t'éloigner."
            return
        protected={"Cristal":0,"Quête":0}
        for item in list(self.sac):
            if item not in protected: self.sac[item]=0
        self.malediction=True
        self.combat=False; self.boss_zones.clear(); self.vie=max(1,self.vie)
        self.x,self.y=0,0
        self.message="Tu as fui. Le boss a pris ton sac et noué le Fil du Larcin à ton ombre."

    def activer_invisibilite(self) -> None:
        if self.armure=="aucune":
            self.message="L'invisibilité exige une armure équipée."; return
        if self.invisibilite>0:
            self.message=f"Déjà invisible pendant {self.invisibilite} actions."; return
        if self.sac["Sélénite"]<=0:
            self.message="Il faut une sélénite pour activer le camouflage."; return
        self.sac["Sélénite"]-=1
        self.invisibilite=30
        self.message="Camouflage lunaire activé ! Le boss ne peut pas te cibler pendant 30 actions."

    def _combat_action(self, key: str) -> None:
        if key=="p":
            self.fuir_boss(); return
        if key in (" ","e"):
            distance=abs(self.x-self.boss_x)+abs(self.y-self.boss_y)
            if distance<=1 and self.boss_etat!="charge":
                damage=2 if self.armure=="diamant" else 1
                if self.sac["Épée"]>0: damage+=2
                self.boss_vie-=damage
                if self.boss_vie<=0:
                    self.boss_vie=0; self.combat=False; self.portal=False
                    self.sac["Gemmes"]+=3; self.sac["Coin"]+=25
                    self.message="VICTOIRE ! L'Ancien Sylvestre est vaincu. Appuie sur une touche."
                    touche(); return
                self.message=f"Coup porté ! Le boss perd {damage} PV."
            else: self.message="Trop loin ou boss en charge : rapproche-toi après son attaque !"
            self._boss_turn(); return
        direction=self._direction(key)
        if direction:
            dx,dy=direction; self.dx,self.dy=dx,dy
            self.x+=dx; self.y+=dy
            self._boss_turn()

    def _boss_turn(self) -> None:
        self.boss_tour+=1
        # Zones de frappe annoncées un tour à l'avance : le joueur peut les esquiver.
        if self.boss_zones and self.invisibilite==0:
            if (self.x,self.y) in self.boss_zones:
                damage=max(0,2-self.defense_armure)
                self.vie-=damage
                self.message=f"L'onde du boss te touche (-{damage} cœur). Esquive les zones rouges !"
            self.boss_zones.clear()
            if self.vie<=0:
                self._vaincu(); return
        if self.boss_etat=="étourdi":
            self.boss_etat="approche"; self.message="Le boss reprend ses esprits. Profite de l'ouverture !"; return
        if self.invisibilite>0:
            self.boss_zones.clear()
            self.boss_etat="cherche"
            self.message="Invisible ! Le boss frappe à l'aveugle et ne parvient pas à te viser."
            return
        if self.boss_etat=="charge":
            self.boss_etat="approche"
            self.boss_zones={(self.x,self.y),(self.x+self.dx,self.y+self.dy)}
            self.message="Le boss libère son onde ! Les cases rouges vont exploser : esquive !"
            return
        distance=abs(self.x-self.boss_x)+abs(self.y-self.boss_y)
        if self.boss_tour%7==0:
            self._teleporter_boss(); return
        if self.boss_tour%4==0:
            self.boss_etat="charge"
            self.message="Le boss concentre son énergie… prépare-toi à esquiver !"; return
        if distance<=1 and random.random()<0.55:
            damage=max(1,1-self.defense_armure)
            self.vie-=damage
            self.message=f"Coup du boss ! -{damage} cœur. Recule ou esquive."
            if self.vie<=0: self._vaincu()
            return
        # Poursuite volontairement imparfaite : déplacements aléatoires et pauses.
        if random.random()<0.28:
            self.message="Le boss hésite et feinte. C'est le moment d'attaquer ou de s'éloigner !"; return
        if random.random()<0.16:
            dx,dy=random.choice([(1,0),(-1,0),(0,1),(0,-1)])
        else:
            options=[]
            if self.x>self.boss_x: options.append((1,0))
            elif self.x<self.boss_x: options.append((-1,0))
            if self.y>self.boss_y: options.append((0,1))
            elif self.y<self.boss_y: options.append((0,-1))
            dx,dy=random.choice(options) if options else (0,0)
        self.boss_x+=dx; self.boss_y+=dy
        self.boss_etat="approche"

    def _vaincu(self) -> None:
        self._ecran()
        print("╔══════════════════ DÉFAITE ══════════════════╗")
        print("║ Le Sylvestre t'a vaincu. P : pactiser/fuir  ║")
        print("║ sinon il te laisse reprendre le combat.     ║")
        print("╚═════════════════════════════════════════════╝")
        self.vie=1
        self.message="Le boss t'a repoussé. P pour fuir contre ton inventaire, ou continue le combat."
        # La fuite depuis l'état vaincu est proposée à l'action suivante sans verrou de mouvement.
        self.boss_vulnerable=True
        self.boss_vie=max(1,self.boss_vie)
        self.combat=True
        self.boss_zones.clear()

    def jouer(self) -> None:
        if self.ansi: print("\033[?25l\033[2J\033[H",end="")
        try:
            if not self.menu(): return
            while True:
                self.terminale=shutil.get_terminal_size((94,32)); self.dessiner(); key=touche()
                if key in ("\x1b","p"):
                    if self.combat:
                        self.fuir_boss()
                    elif not self.menu(): break
                elif self.combat and key=="v":
                    self.activer_invisibilite()
                    self._combat_action("attendre")
                elif self.combat: self._combat_action(key)
                elif key=="i": self.inventaire()
                elif key=="h": self.aide()
                elif key=="f":
                    if self.maison_instance:
                        if self.maison_tuiles.get((self.x,self.y))=="D":
                            self.maison_instance=False
                            if self.maison_position: self.x,self.y=self.maison_position
                            self.message="Tu franchis la porte et retrouves le village."
                        elif abs(self.x-1)+abs(self.y-1)<=1: self.coffre_maison()
                        elif abs(self.x-4)+abs(self.y-1)<=1:
                            self.vie=5; self.message="Le lit enchanté restaure tous tes cœurs."
                        else: self.message="Approche-toi du coffre T, du lit L ou de la porte D."
                    else: self.interaction()
                elif key=="c": self.fabriquer()
                elif key=="r": self.soin()
                elif key=="y": self.admin_debug()
                elif key=="v": self.activer_invisibilite()
                elif key=="u":
                    if self.dimension_lune and self.position_terre is not None and self.sac["Fusée posée"]>0:
                        self.sac["Fusée posée"]-=1
                        self.voyager_lune(self.x,self.y)
                    elif self.sac["Fusée"]>0:
                        tx,ty=self.x+self.dx,self.y+self.dy
                        if self._tuile(tx,ty)==HERBE:
                            self.sac["Fusée"]-=1; self.sac["Fusée posée"]+=1
                            self._ecrire(tx,ty,FUSEE)
                            self.message="Fusée posée. Approche-toi et appuie sur F pour décoller vers la Lune."
                        else: self.message="Il faut un emplacement libre devant toi pour poser la fusée."
                    elif self.dimension_lune: self.message="Il faut d'abord poser une fusée avec U pour rentrer."
                    else: self.message="Fabrique une fusée avec 10 cristaux depuis l'atelier C."
                elif key=="t": self.message="Musique activée." if self.music.basculer() else "Musique indisponible hors Windows."
                elif key=="b": self.commencer_boss()
                elif key=="m":
                    if self.sac["Potion"]>0:
                        self.sac["Potion"]-=1; self.vie=min(5,self.vie+3); self.message="Potion bue : +3 cœurs."
                    else: self.message="Tu n'as pas de potion. Achète-en au village ou trouve-en dans les coffres."
                elif key in (" ","e"):
                    if self.dimension_lune and self._tuile(self.x+self.dx,self.y+self.dy)==MONTAGNE:
                        self.message="Les montagnes lunaires sont infranchissables."
                        devant=None
                    else:
                        devant=self._tuile(self.x+self.dx,self.y+self.dy)
                    if devant is None:
                        pass
                    elif devant==VILLAGEOIS:
                        self.voler_villageois(self.x+self.dx,self.y+self.dy)
                    elif devant==EAU:
                        self.message="L'eau est infranchissable et ne peut pas être détruite."
                    else:
                        self.casser()
                else: self.bouger(key)
                if not self.maison_instance and not self.combat and key not in ("h","i","c","f","r","m","v","u","t","p","\x1b"):
                    self.avancer_temps()
                self._deplacer_golem()
                if self.mort:
                    self._ecran()
                    print("╔════════════════════ FIN DE L'AVENTURE ════════════════════╗")
                    print("║ Le golem de fer a mis fin à ton voyage.                    ║")
                    print("║ Appuie sur une touche pour retourner au menu.              ║")
                    print("╚════════════════════════════════════════════════════════════╝")
                    touche()
                    self.mort=False
                    if not self.menu(): break
                if not self.combat and not self.dimension_lune and (self.x,self.y)==(0,0) and self.portal:
                    self.commencer_boss()
        finally:
            self.music.fermer()
            if self.ansi: print("\033[0m\033[?25h",end="",flush=True)
        print("\nMerci d'avoir joué à Oakenwhirl !")


def main() -> None:
    ansi=ansi_windows()
    if ansi:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    Oakenwhirl(ansi).jouer()


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: print("\033[0m\033[?25h\nAventure interrompue.")
