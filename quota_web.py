"""Lit le quota dans une fenetre Edge invisible, reservee au compagnon.

Chacun s'y connecte une fois, lui-meme, avec son compte (« connecter »). La
connexion reste dans un dossier de ce PC ; le compagnon ne lit ni le mot de passe,
ni la connexion de l'application, ni les discussions.
    python quota_web.py lire | connecter
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request

SITE = "https://ia.francestudent.org/"
PROFIL = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CompagnonFranceStudentIA", "navigateur")


def edge():
 for nom in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
  chemin = os.path.join(os.environ.get(nom, ""), "Microsoft", "Edge", "Application", "msedge.exe")
  if os.path.isfile(chemin):
   return chemin
 return None


def occupe():
 """Vrai si une fenetre Edge du compagnon est encore ouverte : elle garde alors ce fichier pour elle."""
 verrou = os.path.join(PROFIL, "lockfile")
 if not os.path.exists(verrou):
  return False
 try:
  os.remove(verrou)
  return False
 except OSError:
  return True


def deconnecter():
 """Efface la connexion du compagnon ; faux si une fenetre s'en sert encore."""
 if occupe():
  return False
 shutil.rmtree(PROFIL, ignore_errors=True)
 return True


def lancer(*options):
 """Ouvre Edge avec le dossier du compagnon ; rend le programme et la page a suivre."""
 os.makedirs(PROFIL, exist_ok=True)
 fichier = os.path.join(PROFIL, "DevToolsActivePort")
 if os.path.exists(fichier):
  os.remove(fichier)
 p = subprocess.Popen([edge(), "--user-data-dir=" + PROFIL, "--no-first-run", "--no-default-browser-check", "--remote-debugging-port=0", *options],
  creationflags=0x08000000, stdin=-3, stdout=-3, stderr=-3, close_fds=True)

 def port():
  try:
   with open(fichier) as f:
    return int(f.readline())
  except (OSError, ValueError):
   return None

 numero = attendre(port, 10)
 if not numero:
  p.kill()
  raise OSError("Edge n'a pas demarre")
 try:
  return p, Page(numero)
 except Exception:
  p.kill()  # jamais d'Edge invisible oublie
  raise


def fermer(p, page):
 try:
  page.demander("Browser.close")
 except Exception:
  pass
 try:
  p.wait(5)
 except subprocess.TimeoutExpired:
  p.kill()


def connecter(quota_de):
 """La fenetre de connexion : l'utilisateur tape lui-meme son mot de passe, puis elle se ferme et le quota est lu."""
 if not edge():
  return {"erreur": "Microsoft Edge est introuvable."}
 if occupe():
  return {"erreur": "La fenêtre de connexion est déjà ouverte."}
 try:
  p, page = lancer("--window-size=520,760", "--app=" + SITE)
 except (OSError, ValueError, StopIteration):
  return {"erreur": "La fenêtre de connexion ne s'est pas ouverte."}
 fin, dedans = time.monotonic() + 600, False
 try:
  while time.monotonic() < fin and p.poll() is None and not dedans:
   time.sleep(0.7)
   dedans = page.evaluer(ETAT) == "dedans"
  if dedans:
   time.sleep(1.5)  # la connexion finit de s'enregistrer
 except (OSError, ValueError):
  pass  # fenetre fermee a la main : il etait peut-etre deja connecte
 finally:
  fermer(p, page)
 attendre(lambda: not occupe(), 5)
 resultat = lire(quota_de)
 if resultat.get("connexion"):
  return resultat if dedans else dict(resultat, abandon=True)
 return dict(resultat, connecte=True)  # meme si la lecture a rate


class Page:
 """Le strict necessaire pour parler a la fenetre invisible (protocole DevTools, en local)."""

 def __init__(self, port):
  ouvrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
  pages = json.loads(ouvrir("http://127.0.0.1:%d/json/list" % port, timeout=3).read())
  chemin = next(p for p in pages if p["type"] == "page")["webSocketDebuggerUrl"].split(str(port), 1)[1]
  self.s, self.numero, self.reste = socket.create_connection(("127.0.0.1", port), 10), 0, b""
  cle = base64.b64encode(os.urandom(16)).decode()
  self.s.sendall(("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (chemin, port, cle)).encode())
  while b"\r\n\r\n" not in self.reste:
   self.remplir()
  tete, self.reste = self.reste.split(b"\r\n\r\n", 1)
  if b" 101 " not in tete.split(b"\r\n")[0]:
   raise OSError("connexion refusee")

 def remplir(self):
  bloc = self.s.recv(65536)
  if not bloc:
   raise OSError("fenetre fermee")
  self.reste += bloc

 def prendre(self, n):
  while len(self.reste) < n:
   self.remplir()
  bloc, self.reste = self.reste[:n], self.reste[n:]
  return bloc

 def recevoir(self):
  message = b""
  while True:
   a, b = self.prendre(2)
   n = b & 127
   if n > 125:
    n = struct.unpack(">H" if n == 126 else ">Q", self.prendre(2 if n == 126 else 8))[0]
   bloc = self.prendre(n)
   if a & 15 in (0, 1, 2):
    message += bloc
    if a & 128:
     return json.loads(message)

 def demander(self, methode, **options):
  self.numero += 1
  corps, masque = json.dumps({"id": self.numero, "method": methode, "params": options}).encode(), os.urandom(4)
  n = len(corps)
  tete = bytes([129, 128 | n]) if n < 126 else bytes([129, 254]) + struct.pack(">H", n)
  self.s.sendall(tete + masque + bytes(c ^ masque[i % 4] for i, c in enumerate(corps)))
  while True:
   reponse = self.recevoir()
   if reponse.get("id") == self.numero:
    return reponse.get("result", {})

 def evaluer(self, code):
  return self.demander("Runtime.evaluate", expression=code, returnByValue=True).get("result", {}).get("value")

 def trouver(self, choix):
  """Le milieu du premier element visible accepte par « choix » (condition sur e, son cadre r et son texte t)."""
  return self.evaluer("""(() => { for (const e of document.querySelectorAll('button,a,[role=menuitem],[role=button]')) {
   const t = (e.innerText || '').trim(), r = e.getBoundingClientRect();
   if (r.width && r.height && (%s)) return [r.x + r.width / 2, r.y + r.height / 2]; } return null; })()""" % choix)

 def cliquer(self, choix):
  point = self.trouver(choix)
  if not point:
   return False
  for genre, bouton, fois in (("mouseMoved", "none", 0), ("mousePressed", "left", 1), ("mouseReleased", "left", 1)):
   self.demander("Input.dispatchMouseEvent", type=genre, x=point[0], y=point[1], button=bouton, clickCount=fois)
  return True

 def cliquer_pose(self, choix):
  """Attend que l'element ne bouge plus : pendant une ouverture animee, le clic serait perdu."""
  avant = self.trouver(choix)
  for _ in range(15):
   time.sleep(0.15)
   point = self.trouver(choix)
   if point and point == avant:
    return self.cliquer(choix)
   avant = point
  return False


def attendre(essai, duree):
 fin = time.monotonic() + duree
 while time.monotonic() < fin:
  resultat = essai()
  if resultat:
   return resultat
  time.sleep(0.1)
 return None


ETAT = """(() => { if (location.origin + '/' !== '%s') return '';  // la page du mot de passe n'est jamais lue
 const t = document.body ? document.body.innerText : '';
 if (/Continuer avec France Student/.test(t)) return 'dehors';
 return document.querySelector('textarea,[contenteditable=true]') ? 'dedans' : ''; })()""" % SITE
# La plus avancee d'abord : la premiere visible est l'etape a faire.
ETAPES = (
 ("usage", "/^Usage/.test(t) && e.closest('[role=dialog]')"),
 ("parametres", "t === 'Paramètres' && e.getAttribute('role') === 'menuitem'"),
 ("compte", "e.getAttribute('aria-haspopup') === 'menu' && r.x < 60 && r.bottom > innerHeight - 60 && !document.querySelector('[role=dialog]')"),
)
LIGNES = """(() => { const d = document.querySelector('[role=dialog]');
 return d ? d.innerText.split('\\n').map(x => x.trim()).filter(Boolean) : []; })()"""


def aller_au_quota(page, quota_de, noter):
 """Compte, Paramètres, Usage : regarde ou en est la page et fait l'etape suivante ; un clic perdu est refait."""
 fin, etape, pause = time.monotonic() + 25, None, 0.55
 while time.monotonic() < fin:
  quota = quota_de(page.evaluer(LIGNES) or [])
  if quota:
   noter("quota")
   return quota
  nom, choix = next(((n, c) for n, c in ETAPES if page.trouver(c)), (None, None))
  if nom == "parametres":  # le site ignore les clics faits juste apres l'ouverture du menu
   time.sleep(pause)
   pause += 0.4
  if nom and page.cliquer_pose(choix):
   if nom != etape:
    noter(nom)
   etape = nom
   attendre(lambda: quota_de(page.evaluer(LIGNES) or []) or any(page.trouver(c) for n, c in ETAPES if n != nom and n != "compte"), 1.5)
  else:
   time.sleep(0.1)
 return None


def lire(quota_de, trace=None):
 """{"utilise", "minutes"}, ou {"erreur"} ; "connexion" est vrai s'il faut d'abord se connecter."""
 noter = trace or (lambda etape: None)
 if not edge():
  return {"erreur": "Microsoft Edge est introuvable."}
 if not os.path.isdir(os.path.join(PROFIL, "Default")):
  return {"erreur": "Pas encore connecté.", "connexion": True}
 if occupe():
  return {"erreur": "La fenêtre de connexion est encore ouverte.", "ouverte": True}
 p = page = None
 try:
  p, page = lancer("--headless=new", "--disable-gpu", "--mute-audio", "--disable-extensions", "--window-size=1280,900", SITE)
  etat = attendre(lambda: page.evaluer(ETAT), 20)
  if etat == "dehors":  # la page verifie peut-etre encore la connexion
   time.sleep(1.5)
   etat = page.evaluer(ETAT)
  noter("page : %s" % etat)
  if etat == "dehors":
   return {"erreur": "Pas encore connecté.", "connexion": True}
  if not etat:
   return {"erreur": "La page de France Student n'a pas répondu."}
  quota = aller_au_quota(page, quota_de, noter)
  return {"utilise": quota[0], "minutes": quota[1]} if quota else {"erreur": "La page « Usage » ne s'est pas ouverte."}
 except (OSError, ValueError, StopIteration):
  return {"erreur": "La lecture du quota a échoué."}
 finally:
  if p:
   fermer(p, page)


if __name__ == "__main__":
 import connecteur
 print(json.dumps((connecter if sys.argv[1:] == ["connecter"] else lire)(connecteur.quota_de)))
