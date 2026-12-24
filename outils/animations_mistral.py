"""Animations ajoutees au chat de Mistral, dessinees pour ce compagnon.

Le chat vient de Mistral Vibe (mistral_petit_chat.data, licence Apache 2.0).
Plusieurs idees de scenes viennent du projet Mistral T3, de heylyfe (licence
MIT) ; aucun de ses dessins n'est repris.
Tout est pose sur une grille : une case = 3 pixels, la case (0, 0) est le coin
du chat d'origine, la ligne 10 est le sol.
"""
import random

BORD = "#1e1e1e"
PELAGE = ["#ffd800", "#ffaf00", "#ff8205", "#fa500f", "#e10500"]
COULEURS = {
 "k": BORD, "w": "#ffffff", "y": "#ffd800", "a": "#ffaf00", "o": "#ff8205", "r": "#fa500f", "R": "#e10500",
 "g": "#d5d9e1", "G": "#6b7080", "b": "#5aa9ff", "B": "#2f6fdb", "l": "#cdeaff", "n": "#a8703a", "N": "#6b4423",
 "t": "#e8a33d", "p": "#ff8fa3", "v": "#43b05c",
}
PATTE = [".kk.", "kaak", "kook", "krrk", "krk.", "kk.."]
ALLONGEE = ["kkkk.", "ooaak", "kkkk."]
PORTABLE = [".GGGGGGGGG.", ".GgggggggG.", ".GggwwwggG.", "GGGGGGGGGGG"]
MINI = ["a...a..", "aaaaa.a", "akaka.a", "aaaaaa.", ".a..a.."]
COEUR = ["p.p", "ppp", ".p."]
PETIT_Z, GRAND_Z = ["aaa", ".a.", "aaa"], ["aaaa", "..a.", ".a..", "aaaa"]
NOTES = (["..RR", "..R.", "RRR.", "RR.."], ["BBBB", "B..B", "B..B", "B..B"])
YEUX = {
 "normal": [(2, 4), (4, 4)], "gauche": [(1, 4), (3, 4)], "droite": [(3, 4), (5, 4)], "haut": [(2, 3), (4, 3)],
 "ferme": [(1, 4), (2, 4), (4, 4), (5, 4)], "content": [(1, 4), (2, 3), (4, 3), (5, 4)],
 "rond": [(2, 3), (2, 4), (4, 3), (4, 4)], "aucun": [],
}


class Dessin:
 """Des cases de couleur, et la position de la tete du chat."""

 def __init__(self, cases=None, tx=0, ty=0):
  self.cases, self.tx, self.ty = cases or {}, tx, ty

 def art(self, x, y, lignes):
  for j, ligne in enumerate(lignes):
   for i, lettre in enumerate(ligne):
    if lettre != ".":
     self.cases[x + i, y + j] = COULEURS[lettre]
  return self

 def tete(self, x, y, lignes):
  """Comme art(), mais accroche a la tete du chat."""
  return self.art(self.tx + x, self.ty + y, lignes)


class Scenes:
 def __init__(self, poses, large):
  self.poses, self.large = poses, large
  self.h = 2 if large > 22 else 0  # la tete du gros chat est 2 cases plus a droite
  self.sol_g, self.sol_d = (7, 22) if self.h else (9, 20)

 # ------------------------------------------------------------- le chat
 def chat(self, pose=0, oeil="normal", dx=0, dy=0, forme="", pattes=None):
  """pose : numero officiel ; forme : bas (tasse), haut (etire) ou rond (dos rond)."""
  h, bas = self.h, pose in (13, 14)
  points = set(self.poses[pose]) - {(x + h, 6 if bas else 5) for x in (16, 17, 18, 19)}
  tete = 1 if bas else 0
  if forme == "rond" and h:
   points -= {(x, 1) for x in range(11, 16)}
   points |= {(x, 0) for x in range(11, 16)} | {(10, 1), (16, 1)}
  elif forme == "rond":
   points -= {(10, 4), (11, 4), (12, 4), (9, 5)}
   points |= {(8, 5), (9, 4), (10, 3), (11, 3), (12, 3), (13, 4)}
  elif forme == "bas":
   points = {(x, y + 1 if y < 9 else y) for x, y in points if y != 9}
   if not h:
    points |= {(6, 10), (7, 10), (8, 10)}
   tete += 1
  elif forme == "haut":
   points = {(x, y - 1 if y < 9 else y) for x, y in points} | {(x, 8) for x, y in points if y == 8}
   tete -= 1
  dehors, pile = set(), [(-2, -3)]
  while pile:
   x, y = pile.pop()
   if (x, y) in dehors or (x, y) in points or not (-2 <= x <= self.large and -3 <= y <= 12):
    continue
   dehors.add((x, y))
   pile += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
  cases = {}
  for y in range(-2, 12):
   for x in range(self.large):
    if (x, y) in points:
     cases[x + dx, y + dy] = BORD
    elif (x, y) not in dehors:
     cases[x + dx, y + dy] = PELAGE[max(0, min(4, (y - 1) // 2))]
  d = Dessin(cases, 14 + h + dx, 1 + tete + dy)
  for x, y in YEUX[oeil]:
   d.cases[d.tx + x, d.ty + y] = BORD
  if oeil == "content":
   d.tete(1, 5, ["p...p"])
  for x in pattes or ():
   d.art(x + dx, 11 + dy, ["krk", "kkk"])
  return d

 def pas(self, i, oeil="droite", dx=0, saut=0):
  """Debout sur ses quatre pattes, a l'etape i de la marche."""
  g, d = self.sol_g, self.sol_d
  pattes = [(g, g + 4, d - 5, d - 2), (g + 1, g + 3, d - 5, d - 3), (g + 2, d - 4), (g + 1, g + 3, d - 5, d - 3)][i % 4]
  return self.chat((0, 4, 7, 4)[i % 4], oeil, dx, -2 - saut, pattes=pattes)

 def miroir(self, d):
  return Dessin({(self.large - 1 - x, y): c for (x, y), c in d.cases.items()}, d.tx, d.ty)

 def bulle(self, d, contenu, x, y):
  large = len(contenu[0])
  cadre = ["k" * (large + 4)] + ["kw%swk" % ligne.replace(".", "w") for ligne in contenu] + ["k" * (large + 4)]
  return d.tete(x, y, cadre).tete(x + large, y + len(cadre), ["kk"])

 # ----------------------------------------------------- etats du compagnon
 def reflexion(self):
  """Une barre se remplit aux couleurs de Mistral."""
  images = []
  for i, n in enumerate((0, 1, 2, 3, 4, 5, 5)):
   barre = "Gk" + "k".join(["yy", "aa", "oo", "rr", "RR"][:n] + ["kk"] * (5 - n)) + "kG"
   d = self.chat((0, 4, 7, 7, 4, 0, 0)[i], "aucun" if i == 6 else "haut")
   images.append((d.tete(-7, -6, ["G" * 18, barre, barre, "G" * 18]), 380))
  return images

 def besoin(self):
  images = []
  for i in range(4):
   d = self.chat(0, "aucun" if i == 3 else "normal").tete(6 + i % 2, 1 - i % 2, PATTE)
   images.append((self.bulle(d, [".RR.", "R..R", "..R.", "....", "..R."], -8, -9), 260))
  return images

 def salut(self):
  return [(self.chat(0, "content" if i > 3 else "normal").tete(6 + i % 2, 1 - i % 2, PATTE), 170) for i in range(8)]

 def saut(self):
  return [(self.chat(0, "content", forme="bas"), 110), (self.chat(4, "content", dy=-4, forme="haut"), 90), (self.chat(7, "content", dy=-7), 130),
   (self.chat(4, "content", dy=-4), 90), (self.chat(0, "content", forme="bas"), 130), (self.chat(0, "content"), 250)]

 def dort(self, i):
  d = self.chat(14, "ferme", forme="bas" if i % 4 < 2 else "")
  for x, y, lettre in ((4, -1, PETIT_Z), (8, -5, PETIT_Z), (4, -10, GRAND_Z))[:i % 4]:
   d.art(14 + self.h + x, y, lettre)
  return d, 700

 def sieste(self):
  return [(self.chat(0, "ferme"), 400), (self.chat(13, "aucun"), 300), (self.chat(14, "ferme"), 500)] + [self.dort(i) for i in range(8)]

 def etirement(self):
  baille = self.chat(4, "ferme", forme="haut").tete(2, 5, ["kkk", "kpk"])
  return [(self.chat(14, "ferme", forme="bas"), 400), (self.chat(4, "ferme", forme="bas").art(20 + self.h, 8, ALLONGEE), 500),
   (self.chat(7, "ferme", forme="bas").art(21 + self.h, 8, ALLONGEE), 700), (baille, 800), (self.chat(0, "ferme"), 200), (self.chat(0, "content"), 500)]

 def ordinateur(self):
  hasard, images = random.Random(4), []
  for i in range(14):
   d = self.chat((0, 4)[i // 4 % 2], "aucun" if i == 8 else ("gauche", "normal", "droite")[i // 2 % 3])
   d.tete(-2, 6, PORTABLE)
   for cote in (-1, 6):
    d.tete(cote, 8 - (i % 2 == (cote > 0)), ["kaak"])
   for j in range(3):
    d.tete(-8 + hasard.randrange(6), -1 - (i + 2 * j) % 6, [hasard.choice(("yy", "o", "RR", "a"))])
   images.append((d, 130))
  return images

 def marche(self, sens):
  return [(self.pas(i) if sens > 0 else self.miroir(self.pas(i)), 120) for i in range(4)]

 # ----------------------------------------------------------- jeux du menu
 def LookingAround(self):
  return [(self.chat(p, o), ms) for p, o, ms in ((0, "gauche", 700), (0, "aucun", 120), (4, "droite", 700), (7, "haut", 600), (7, "aucun", 120),
   (4, "gauche", 500), (13, "droite", 600), (0, "normal", 400))]

 def Reading(self):
  images = []
  for i in range(12):
   d = self.chat((0, 4, 7, 4)[i // 3], "aucun" if i == 7 else ("gauche", "normal", "droite")[i % 3])
   livre = ["kkkkkkkkkkk", "kwwwwkwwwwk", "kwGGwkwGGwk", "kwwwwkwwwwk"]
   if i in (5, 11):  # il tourne la page
    livre = ["kkkkkwwkkkk", "kwwwwkwkwwk", "kwGGwkwwkwk", "kwwwwkwwwwk"]
   images.append((d.tete(-2, 6, livre), 330))
  return images

 def Terminal(self):
  images = []
  for i in range(14):
   d, ecran = self.chat(0, "aucun" if i == 9 else "gauche"), ["G" * 11]
   for j, ligne in enumerate(("vv.www", "wwwww", "aaa.ww", "vv.R")):
    n = 2 * (i - 2 * j)
    vu = ligne[:max(0, n)].replace(".", "k")
    ecran.append("Gk" + (vu + ("g" if 0 <= n < len(ligne) and i % 2 == 0 else "")).ljust(8, "k") + "G")
   images.append((d.tete(-14, -8, ecran + ["G" * 11]), 240))
  return images

 def Planning(self):
  images = []
  for i in range(11):
   fait, feuille = min(3, (i + 1) // 3), ["kkkGGGkkk", "kwwwwwwwk"]
   for j in range(3):
    feuille += ["kwvwggggk" if j < fait else "kwgwGGGGk", "kwwwwwwwk"]
   images.append((self.chat((0, 4)[i % 2], "content" if i > 8 else "gauche").tete(-13, -9, feuille + ["k" * 9]), 330))
  return images

 def Browsing(self):
  terre = ["bbbvvbbbbb", "bvvvvbbbvb", "bbvvvbbvvb", "bbbvbbbvvb", "bbbvvbbbbv", "bvbbvvbbbb", "bbbbvbbbbb"]
  images = []
  for i in range(12):
   globe = ["." * m + (ligne * 3)[i % 10 + m:i % 10 + 7 - m] for ligne, m in zip(terre, (2, 1, 0, 0, 0, 1, 2))]
   d = self.chat((0, 4, 7, 4)[i // 2 % 4], "gauche").tete(-12, -10, globe)
   for j, y in enumerate((-9, -6, -4)):
    d.tete(-3 + (i * 2 + 5 * j) % 11, y, ["lll"])
   images.append((d, 170))
  return images

 def Kneading(self):
  images = []
  for i in range(12):
   d = self.chat((0, 4)[i // 4 % 2], "ferme" if i < 8 else "content", forme="bas" if i % 2 else "")
   d.art(12 + self.h, 9, [".ppppppppp.", "ppppppppppp"])
   d.art(13 + self.h, 8 - i % 2, ["kaak", "kkkk"]).art(18 + self.h, 7 + i % 2, ["kaak", "kkkk"])
   images.append((d, 230))
  return images

 def Grooming(self):
  images = [(self.chat(0), 250)]
  for i in range(10):
   d = self.chat((0, 4, 7)[i // 4], "ferme").tete(-1, 3 + i % 2, [".kk.", "kaak", "kook", "krrk", "kkkk"])
   images.append((d if i % 2 else d.tete(3, 5, ["p"]), 210))
  return images + [(self.chat(0, "content"), 450)]

 def Listening(self):
  images = []
  for i in range(9):
   d = self.chat(0, "aucun" if i == 5 else "haut", forme="haut" if i % 3 else "")
   images.append((self.bulle(d, [".....", ("k....", "k.k..", "k.k.k")[i % 3], "....."], -9, -6), 300))
  return images

 def Painting(self):
  images = []
  for i in range(13):
   n, toile = min(5, i // 2), ["n" * 9]
   for j in range(5):
    plein = 7 if j < n else (i % 2) * 4 if j == n else 0
    toile.append("n" + ("yaorR"[j] * plein).ljust(7, "w") + "n")
   d = self.chat(0, "content" if i > 10 else "gauche").tete(-14, -7, toile + ["n" * 9, ".n.....n."])
   if i < 11:
    d.tete(-6 + i % 2, -5 + min(4, n), ["yaorR"[min(4, n)] + "NN", "...N"])
   images.append((d, 240))
  return images

 def Yarn(self):
  pelote = ([".rrr.", "ryrrr", "rryrr", "rrryr", ".rrr."], [".rrr.", "rrryr", "rryrr", "ryrrr", ".rrr."])
  images = []
  for tour in range(2):
   for i, x in enumerate((22, 23, 24, 24, 23, 22)):
    d = self.chat((0, 4)[i % 2], "droite", dx=-3, forme="bas" if i in (4, 5) else "")
    if i in (0, 1):
     d.art(17 + self.h + i, 7, ALLONGEE)
    d.art(17 + self.h, 10, ["r" * (x - 18)]).art(x + self.h - 2, 6 - (i in (2, 3)), pelote[i % 2])
    images.append((d, 170))
  return images + [(self.chat(0, "content", dx=-3).art(20 + self.h, 6, pelote[0]), 500)]

 def Chase(self):
  images = []
  for i in range(16):
   souris = (["..GG.", "GGGGk", "G..G."], ["..GG.", "GGGGk", ".GG.."])[i % 2]
   images.append((self.pas(i, dx=-4 + (i // 4) % 2, saut=i % 2).art(21 + self.h + (i // 3) % 2, 8, souris), 90))
  return images

 def Croissant(self):
  beret, images = ["..BBBB.", ".BBBBBB"], []
  for i in range(12):
   d = self.chat((0, 4)[i // 3 % 2], "ferme" if i % 3 else "normal").tete(0, -1, beret)
   for j, ligne in enumerate((".ttnt..", "tntntnt", "tt...tt")):
    d.tete(0, 6 + j - (i % 3 == 0), [ligne[:7 - i // 3 * 2]])
   if i % 3:
    d.tete(5 + i % 2, 7 + i % 2, ["t"]).tete(1, 9, ["t"])
   images.append((d, 230))
  return images + [(self.chat(0, "content").tete(0, -1, beret), 700)]

 def Pushing(self):
  """Il pousse la tasse de la table, l'air de rien."""
  suite = [(20, 6, "normal", 0, 500), (20, 6, "droite", 1, 350), (21, 6, "droite", 1, 350), (20, 6, "gauche", 0, 400), (21, 6, "droite", 1, 250),
   (22, 6, "droite", 1, 250), (24, 7, "rond", 0, 120), (24, 8, "rond", 0, 200), (24, 9, "gauche", 0, 700), (24, 9, "haut", 0, 700), (24, 9, "content", 0, 700)]
  images = []
  for x, y, oeil, patte, ms in suite:
   d = self.chat(0, oeil, dx=-2, dy=-2).art(1, 9, ["n" * (22 + self.h), ".N" + "." * (18 + self.h) + "N."])
   d.art(x + self.h, y, ["w..w", "wbww"] if y == 9 else ["www.", "wbww", "www."])
   if patte:
    d.art(x - 5 + self.h, 6, ALLONGEE)
   images.append((d, ms))
  return images

 def Delegating(self):
  images = []
  for i in range(12):
   d = self.chat(0, "content" if i > 8 else ("gauche", "droite")[i // 3 % 2])
   for depart, sens in ((0, -1), (3, 1), (6, -1)):
    n = i - depart
    if 0 <= n < 6:
     mini = MINI if sens > 0 else [ligne[::-1] for ligne in MINI]
     d.art(9 + self.h // 2 + sens * 2 * n + (2 if sens > 0 else 0), 6 - (0, 3, 4, 3, 0, 1)[n], mini)
   images.append((d, 170))
  return images

 def Sleeping(self):
  return [(self.chat(14, "ferme"), 300)] + [self.dort(i) for i in range(8)] + [(self.chat(0, "ferme"), 200), (self.chat(0), 300)]

 def Walking(self):
  return [(self.pas(i, "aucun" if i == 9 else "droite", dx=(-1, 0, 1, 0)[i // 4 % 4]), 140) for i in range(16)]

 def Running(self):
  images = []
  for i in range(20):
   d = self.pas(i, dx=(i // 5) % 2, saut=i % 2)
   for j, y in enumerate((3, 6, 9)):
    d.art(-3 - (i + j) % 2, y, ["gg"])
   images.append((d, 80))
  return images

 def DancingHappy(self):
  images = []
  for i in range(16):
   d = self.chat((0, 4, 7, 4)[i % 4], "content", dx=(-1, 0, 1, 0)[i % 4], dy=-(i % 2), forme="" if i % 2 else "bas")
   if i // 4 % 2:
    d = self.miroir(d)
   images.append((d.art(1 + i % 2, -6 - i % 4, NOTES[0]).art(21 + self.h, -8 + i % 4, NOTES[1]), 180))
  return images

 def Confetti(self):
  hasard = random.Random(3)
  bouts = [(hasard.randrange(-4, 27), hasard.randrange(26), hasard.choice("yorRbvp")) for _ in range(34)]
  images = []
  for i in range(16):
   d = self.chat((0, 4, 7, 4)[i % 4], "content", dy=(0, -2, -3, -2)[i % 4], forme="bas" if i % 4 == 0 else "")
   d.tete(1, -2, ["..y..", ".yRy.", "yRyRy"])
   for x, y, c in bouts:
    d.art(x + self.h // 2, (y + i) % 26 - 15, [c])
   images.append((d, 140))
  return images

 def Cocoa(self):
  images = []
  for i in range(14):
   boit = i % 7 in (4, 5)
   y = 4 if boit else 5
   d = self.chat(0, "ferme" if boit else "content" if i % 7 == 6 else "normal")
   d.tete(0, y, ["wwwww..", "wNNNwww", "wRRRw.w", "wRRRwww", ".www..."]).tete(-1, y + 3, ["ka"]).tete(7, y + 3, ["ak"])
   if not boit:
    d.tete(-2 - i % 2, 2, ["g"]).tete(-1 - i % 2, 0, ["g"]).tete(8 + i % 2, 1, ["g"])
   images.append((d, 300))
  return images

 def Shades(self):
  lunettes = ["kkkkkkk", ".kk.kk."]
  images = [(self.chat(0, "haut").tete(0, y, lunettes), 110) for y in (-9, -6, -3, 0)]
  for i in range(8):
   d = self.chat((0, 4, 7, 4)[i // 2], "aucun", forme="bas" if i % 4 == 3 else "").tete(0, 3, lunettes)
   if i in (1, 2, 5, 6):
    d.tete(1 + (i in (2, 6)) * 3, 3, ["w"])
   images.append((d, 300))
  return images

 def Santa(self):
  hasard = random.Random(8)
  neige = [(hasard.randrange(-4, 27), hasard.randrange(26)) for _ in range(20)]
  images = []
  for i in range(14):
   d = self.chat((0, 4, 7, 4)[i // 2 % 4], "content" if i > 8 else "aucun" if i == 5 else "normal")
   d.tete(0, -4, [".....ww", "..RRRww", ".RRRRR.", "RRRRRRR", "wwwwwww"])
   for j, (x, y) in enumerate(neige):
    d.cases.setdefault((x + (i + j) // 3 % 2, (y + i) % 26 - 15), COULEURS["w" if j % 2 else "l"])
   images.append((d, 230))
  return images

 def Lightbulb(self):
  images = [(self.chat(0, "gauche"), 350), (self.chat(4, "haut"), 450)]
  for i in range(8):
   d = self.chat(0, "content" if i > 3 else "rond", forme="haut" if i % 2 else "")
   d.art(15 + self.h, -9, [".yyy.", "yywyy", "yyyyy", ".yyy.", ".GGG.", "..G.."])
   if i % 2 == 0:
    d.art(12 + self.h, -11, ["y.........y", "...........", "...........", "y.........y"])
   images.append((d, 230))
  return images

 def Shivering(self):
  images = []
  for i in range(18):
   d = self.chat(4 if i % 2 else 0, "ferme" if i // 6 % 2 else "rond", dx=i % 2).tete(-1, 6, ["bBbBbBbBb"]).tete(-1, 7, ["bb"])
   for j in range(4):
    d.art(1 + 7 * j, (5 * j + i // 2) % 12 - 12, ["l.l", ".w.", "l.l"])
   images.append((d, 100))
  return images

 def glace(self, haut, fissure=0):
  d, g, droite = self.chat(0, "rond"), 0 if self.h else 2, 22 + self.h
  for x in range(g, droite + 1):
   for y in range(haut, 11):
    part = 0.8 if x in (g, droite) or y in (haut, 10) else 0.5
    c = d.cases.get((x, y), "#cdeaff")
    d.cases[x, y] = "#" + "".join("%02x" % round(int(c[k:k + 2], 16) * (1 - part) + v * part) for k, v in ((1, 0xa8), (3, 0xdc), (5, 0xff)))
  for n in range(fissure):
   d.art(7 + n + n % 2, n, ["w"])
  return d

 def Frozen(self):
  images = [(self.chat(0, "rond", dx=i % 2), 120) for i in range(4)]
  images += [(self.glace(y), 130) for y in (8, 4, 0)] + [(self.glace(-1), 1100), (self.glace(-1, 5), 250), (self.glace(-1, 10), 350)]
  for i in range(4):
   d = self.chat(0, "content" if i > 1 else "ferme", dx=i % 2)
   for j in range(8):
    d.art(12 + (-1 if j % 2 else 1) * (2 + i + j), min(10, 1 + j + i * 2), ["l"])
   images.append((d, 140))
  return images

 def Hot(self):
  soleils = (["...y...", ".yyyyy.", ".yyyyy.", "yyyayyy", ".yyyyy.", ".yyyyy.", "...y..."],
   ["y..y..y", "..yyy..", ".yyyyy.", "yyyayyy", ".yyyyy.", "..yyy..", "y..y..y"])
  images = []
  for i in range(14):
   d = self.chat(0, "ferme" if i // 4 % 2 else "normal", forme="bas" if i % 4 < 2 else "").tete(3, 5, ["p", "p"])
   d.art(-1 + self.h, -12, soleils[i % 2]).tete(8, i % 5, ["b", "b"]).tete(-2, (i + 2) % 5 - 1, ["b"])
   images.append((d, 200))
  return images

 def Purring(self):
  images = []
  for i in range(12):
   d = self.chat((0, 4, 7, 4)[i // 2 % 4], "content", forme="bas" if i % 4 < 2 else "")
   for j, x in enumerate((9, 15, 21)):
    n = (i + 4 * j) % 12
    if n < 9:
     d.art(x + self.h + (n // 2) % 2, -2 - n, COEUR)
   images.append((d, 190))
  return images

 def Butterfly(self):
  chemin = [(2, -9), (4, -11), (7, -10), (9, -8), (12, -9), (15, -11), (18, -9), (21, -7), (19, -5), (17, -3), (16, -2), (16, -2), (16, -2), (19, -6), (22, -10), (24, -13)]
  images = []
  for i, (x, y) in enumerate(chemin):
   aile, pose = (["b.b", "BkB", "b.b"], [".b.", ".k.", ".b."])[i % 2], 10 <= i <= 12
   d = self.chat((0, 4)[i // 3 % 2], "rond" if pose else "gauche" if x < 13 else "droite" if x > 18 else "haut", forme="haut" if 6 <= i < 10 else "")
   images.append((d.art(x + self.h, y, aile), 300 if pose else 170))
  return images

 def ArchedBack(self):
  images = [(self.chat(0, "droite"), 300)]
  for i in range(8):
   d = self.chat(4, "rond", dy=-2, dx=i % 2, forme="rond", pattes=(self.sol_g, self.sol_g + 3, self.sol_d - 4, self.sol_d - 2))
   d.art((11 if self.h else 9) + i % 2, -3 if self.h else 0, ["k.k.k"])
   images.append((d.tete(7, -5, ["R", "R", "R", ".", "R"]), 150))
  return images + [(self.chat(0, "ferme"), 350), (self.chat(0), 300)]

 def Tie(self):
  images = []
  for i in range(10):
   d = self.chat((0, 4)[i // 2 % 2], "content" if i > 7 else ("normal", "droite", "aucun", "gauche")[i // 2])
   d.tete(2, 7, ["BBB", ".B."]).tete(3, 9 - (i in (4, 5)), ["B"])
   d.art(21 + self.h, 6, [".kkk.", "NNNNN", "NNyNN", "NNNNN", "NNNNN"])
   images.append((d, 330))
  return images

 def Surprised(self):
  images = [(self.chat(0), 250)]
  for i in range(8):
   d = self.chat(4 if i % 2 else 0, "rond", dy=(-3, -4, -2, 0, 0, 0, 0, 0)[i])
   images.append((d.art(17 + self.h, -10, ["RR", "RR", "RR", "..", "RR"]), 110 if i < 3 else 240))
  return images

 def Flipping(self):
  images = [(self.chat(0, "ferme", forme="bas"), 180)]
  for quarts, dy, ms in ((0, -4, 80), (1, -3, 110), (2, -7, 110), (3, -3, 110), (0, -3, 80)):
   d, cx, cy = self.chat(0, "content", dy=dy), self.large // 2, 5 + dy
   for _ in range(quarts):
    d.cases = {(cx - (y - cy), cy + (x - cx)): c for (x, y), c in d.cases.items()}
   images.append((d, ms))
  return images + [(self.chat(0, "content", forme="bas"), 160), (self.chat(0, "content"), 600)]

 def Meditating(self):
  images = []
  for i in range(16):
   haut = (0, 1, 2, 3, 3, 3, 2, 1)[i % 8]
   d = self.chat((0, 4)[i // 4 % 2], "ferme", dy=-haut)
   if haut:
    d.art(9 + self.h, 10, ["g" * (12 - 2 * haut)])
   images.append((d.tete(0, -3 - i // 2 % 2, [".yyyyy.", "y.....y", ".yyyyy."]), 260))
  return images

 def Fish(self):
  poissons = (["..bbbb.b", ".bbbbbbb", "bkbbbbbb", "..bbbb.b"], ["..bw.w.b", ".bbwwwwb", "bkbw.w.b"], ["..b.w.w.", ".bbwwwwb", "bkb.w.w."])
  images = []
  for i in range(9):
   d = self.chat((0, 4)[i % 2], "ferme" if i % 3 else "normal").tete(-1, 6 - (i % 3 == 1), poissons[i // 3])
   images.append((d, 280))
  return images + [(self.chat(0, "content").tete(4, 5, ["p"]), 700)]

 def Box(self):
  images = []
  g, droite = 11 + self.h, 24 + self.h
  for dy, oeil, ms in ((4, "normal", 700), (1, "normal", 250), (-2, "gauche", 500), (-2, "droite", 500), (-2, "aucun", 130), (-2, "normal", 300),
    (1, "normal", 150), (5, "normal", 600), (-1, "content", 130), (-3, "content", 800), (-2, "ferme", 700)):
   chat = self.chat(0, oeil, dy=dy)
   d = Dessin({(x, y): c for (x, y), c in chat.cases.items() if 13 + self.h <= x < droite and y < 6}, chat.tx, chat.ty)
   plein = "n" * (droite - g + 1)
   d.art(g - 2, 5, ["nn" + "N" * len(plein) + "nn"]).art(g, 6, [plein, plein, "nnnnntttt" + plein[9:], plein, plein])
   images.append((d, ms))
  return images

 def Dizzy(self):
  images, ronde = [], [(-1, -2), (1, -3), (4, -3), (7, -2), (4, -1), (1, -1)]
  for i in range(18):
   d = self.chat((0, 4)[i // 2 % 2], ("gauche", "haut", "droite", "normal")[i % 4], dx=(0, 1, 0, -1)[i // 2 % 4])
   for j in (0, 2, 4):
    d.tete(*ronde[(i + j) % 6], [".y.", "yyy", ".y."] if j == 0 else ["a"])
   images.append((d, 140))
  return images

 # -------------------------------------------------------------- la liste
 def tout(self):
  """{etat: (images avec leur duree, etape ou la boucle reprend)}."""
  p = {"reflexion": (self.reflexion(), 0), "travail": (self.ordinateur(), 0), "besoin": (self.besoin(), 0), "salut": (self.salut(), None),
   "saut": (self.saut(), None), "sieste": (self.sieste(), 3), "etirement": (self.etirement(), None), "ordinateur": (self.ordinateur() * 2, None),
   "marche_droite": (self.marche(1), None), "marche_gauche": (self.marche(-1), None)}
  p["jeu_Waving"], p["jeu_Jumping"], p["jeu_Stretching"], p["jeu_Laptop"] = p["salut"], p["saut"], p["etirement"], p["ordinateur"]
  p["jeu_Thinking"] = (self.reflexion() * 2, None)
  for nom in dir(self):
   if nom[0].isupper():
    p["jeu_" + nom] = (getattr(self, nom)(), None)
  return p
