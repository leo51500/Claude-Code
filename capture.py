"""Images a joindre depuis le mini-chat : capture d'ecran ou image copiee."""
import ctypes
import os
import tempfile
import time
from ctypes import byref, c_int, c_void_p, wintypes

from bulles import Dessin

DOSSIER = os.path.join(tempfile.gettempdir(), "compagnon_captures")


def nouveau_fichier():
    """Chemin d'une nouvelle image ; celles de plus d'un jour sont effacees."""
    os.makedirs(DOSSIER, exist_ok=True)
    for nom in os.listdir(DOSSIER):
        chemin = os.path.join(DOSSIER, nom)
        if nom.startswith("capture_") and time.time() - os.path.getmtime(chemin) > 86400:
            try:
                os.remove(chemin)
            except OSError:
                pass
    return os.path.join(DOSSIER, time.strftime("capture_%Y%m%d_%H%M%S.png"))


def enregistrer(bitmap):
    """Ecrit un bitmap de Windows en PNG et rend son chemin, ou None."""
    Dessin(1, 1).finir()  # demarre GDI+ si ce n'est pas deja fait
    g = Dessin.g
    image, genre = c_void_p(), (ctypes.c_ubyte * 16)()
    ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p("{557CF406-1A04-11D3-9A73-0000F81EF32E}"), genre)
    if g.GdipCreateBitmapFromHBITMAP(c_void_p(bitmap), None, byref(image)):
        return None
    chemin = nouveau_fichier()
    rate = g.GdipSaveImageToFile(image, ctypes.c_wchar_p(chemin), genre, None)
    g.GdipDisposeImage(image)
    return None if rate else chemin


def capturer(gauche, haut, droite, bas):
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    u.GetDC.restype = g.CreateCompatibleDC.restype = g.CreateCompatibleBitmap.restype = g.SelectObject.restype = c_void_p
    u.GetDC.argtypes = g.CreateCompatibleDC.argtypes = g.DeleteDC.argtypes = g.DeleteObject.argtypes = [c_void_p]
    u.ReleaseDC.argtypes = g.SelectObject.argtypes = [c_void_p, c_void_p]
    g.CreateCompatibleBitmap.argtypes = [c_void_p, c_int, c_int]
    g.BitBlt.argtypes = [c_void_p, c_int, c_int, c_int, c_int, c_void_p, c_int, c_int, wintypes.DWORD]
    ecran = u.GetDC(None)
    memoire = g.CreateCompatibleDC(ecran)
    bitmap = g.CreateCompatibleBitmap(ecran, droite - gauche, bas - haut)
    ancien = g.SelectObject(memoire, bitmap)
    g.BitBlt(memoire, 0, 0, droite - gauche, bas - haut, ecran, gauche, haut, 0x40CC0020)
    g.SelectObject(memoire, ancien)
    chemin = enregistrer(bitmap)
    g.DeleteObject(bitmap)
    g.DeleteDC(memoire)
    u.ReleaseDC(None, ecran)
    return chemin


def fichiers_copies():
    """Les fichiers copies dans l'Explorateur (Ctrl+C), prets a etre joints."""
    u, s = ctypes.WinDLL("user32"), ctypes.WinDLL("shell32")
    u.GetClipboardData.restype = c_void_p
    s.DragQueryFileW.argtypes = [c_void_p, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    if not u.IsClipboardFormatAvailable(15) or not u.OpenClipboard(None):
        return []
    try:
        liste, chemins = u.GetClipboardData(15), []
        for i in range(s.DragQueryFileW(liste, 0xFFFFFFFF, None, 0) if liste else 0):
            nom = ctypes.create_unicode_buffer(s.DragQueryFileW(liste, i, None, 0) + 1)
            s.DragQueryFileW(liste, i, nom, len(nom))
            chemins.append(nom.value)
        return [chemin for chemin in chemins if os.path.isfile(chemin)]
    finally:
        u.CloseClipboard()


def image_copiee():
    """L'image du presse-papiers (par exemple apres Windows+Maj+S), ou None."""
    u = ctypes.WinDLL("user32")
    u.GetClipboardData.restype = c_void_p
    if not u.IsClipboardFormatAvailable(2) or not u.OpenClipboard(None):
        return None
    try:
        bitmap = u.GetClipboardData(2)
        return enregistrer(bitmap) if bitmap else None
    finally:
        u.CloseClipboard()
