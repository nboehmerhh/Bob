"""Wertet alle FIT-Dateien im Ordner fit/ aus und schreibt eine Übersicht nach fit/uebersicht.csv.

Benutzung:  pip install fitparse
            python tools/analyse.py            (FTP 260)
            python tools/analyse.py 265        (andere FTP)
"""
import csv
import sys
from pathlib import Path

import numpy as np
from fitparse import FitFile

FTP = float(sys.argv[1]) if len(sys.argv) > 1 else 260.0
ROOT = Path(__file__).resolve().parent.parent
FIT_DIR = ROOT / "fit"


def auswerten(pfad):
    recs = [{d.name: d.value for d in r} for r in FitFile(str(pfad)).get_messages("record")]
    recs = [r for r in recs if r.get("timestamp")]
    if len(recs) < 60:
        return None
    hf = np.array([r.get("heart_rate") or np.nan for r in recs], dtype=float)
    watt = np.nan_to_num(np.array([r.get("power") if r.get("power") is not None else np.nan for r in recs], dtype=float))
    tempo = np.array([r.get("enhanced_speed") or r.get("speed") or np.nan for r in recs], dtype=float) * 3.6
    dist = [r.get("distance") for r in recs if r.get("distance")]

    zeile = {
        "datei": pfad.name,
        "stunden": round(len(recs) / 3600, 2),
        "km": round(dist[-1] / 1000, 1) if dist else "",
        "hf_avg": round(np.nanmean(hf)) if np.any(~np.isnan(hf)) else "",
        "hf_max": round(np.nanmax(hf)) if np.any(~np.isnan(hf)) else "",
    }
    if watt.max() > 0:
        roll = np.convolve(watt, np.ones(30) / 30, mode="valid")
        np_watt = (np.mean(roll ** 4)) ** 0.25
        zeile.update(watt_avg=round(watt.mean()), np=round(np_watt), IF=round(np_watt / FTP, 2), kj=round(watt.sum() / 1000))
        # Effizienz und Decoupling nur aus Tretphasen mit Puls
        treten = (watt > 40) & ~np.isnan(hf) & (np.nan_to_num(tempo, nan=10) > 5)
        idx = np.where(treten)[0]
        if len(idx) > 1200:
            h = len(idx) // 2
            r1 = watt[idx[:h]].mean() / np.nanmean(hf[idx[:h]])
            r2 = watt[idx[h:]].mean() / np.nanmean(hf[idx[h:]])
            zeile["watt_pro_schlag"] = round(watt[treten].mean() / np.nanmean(hf[treten]), 2)
            zeile["decoupling_%"] = round(100 * (r1 - r2) / r1, 1)
    return zeile


def main():
    dateien = sorted(FIT_DIR.rglob("*.fit"))
    zeilen = []
    for p in dateien:
        try:
            z = auswerten(p)
            if z:
                zeilen.append(z)
                print(f"{p.name:55s} {z.get('stunden', '')} h  NP {z.get('np', '-')}  HF {z.get('hf_avg', '-')}")
        except Exception as e:  # defekte Datei überspringen
            print(f"Fehler bei {p.name}: {e}")
    felder = ["datei", "stunden", "km", "watt_avg", "np", "IF", "kj", "hf_avg", "hf_max", "watt_pro_schlag", "decoupling_%"]
    with open(FIT_DIR / "uebersicht.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=felder, delimiter=";")
        w.writeheader()
        w.writerows(zeilen)
    print(f"\n{len(zeilen)} Fahrten -> {FIT_DIR / 'uebersicht.csv'}")


if __name__ == "__main__":
    main()
