"""Radar de dades obertes, fase 1: INE (Tempus) + Idescat (calendari de difusió).
Compara amb radar_estat.json i escriu novetats.md si hi ha canvis."""
import json, datetime as dt
from pathlib import Path
import requests

DIR = Path(__file__).parent
ESTAT = DIR / "radar_estat.json"
NOVETATS = Path("novetats.md")          # a l'arrel del repo, on el busca el YAML

# Operacions INE a vigilar: codi Tempus -> nom llegible
INE_OPS = {"353": "ADRH (renda per secció)", "463": "Cens de població"}
# Estadístiques Idescat a vigilar (codis del calendari)
IDESCAT_IDS = {"ist", "censph", "degurba", "pmh"}


def ine(estat, avisos):
    for op, nom in INE_OPS.items():
        url = f"https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/{op}"
        taules = requests.get(url, timeout=60).json()
        vist = estat.setdefault("ine", {}).setdefault(op, {})
        noves, actualitzades = [], []
        for t in taules:
            tid, mod = str(t["Id"]), t.get("Ultima_Modificacion") or 0
            if tid not in vist:
                noves.append(t)
            elif mod > vist[tid]:
                actualitzades.append(t)
            vist[tid] = mod
        if estat.get("primera_vegada"):
            continue                      # la primera execució només fa la línia de base
        for etiqueta, llista in (("taules noves", noves), ("taules actualitzades", actualitzades)):
            if llista:
                avisos.append(f"### INE · {nom}: {len(llista)} {etiqueta}")
                for t in llista[:15]:
                    data = dt.datetime.fromtimestamp(t["Ultima_Modificacion"] / 1000).date()
                    avisos.append(f"- {t['Id']} · {t['Nombre']} (fins {t.get('Anyo_Periodo_fin')}, mod. {data})")


def ids_dins(obj):
    """Recorre el JSON i recull tots els valors de claus 'id' (l'estructura exacta pot variar)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "id" and isinstance(v, str):
                yield v.lower()
            yield from ids_dins(v)
    elif isinstance(obj, list):
        for x in obj:
            yield from ids_dins(x)


def idescat(estat, avisos):
    avui = dt.date.today()
    des_de = estat.get("idescat_ultima", (avui - dt.timedelta(days=31)).isoformat())
    periode = f"{des_de.replace('-', '')}-{avui.strftime('%Y%m%d')}"
    url = f"https://api.idescat.cat/cal/v1/nodes.json?t={periode}&lang=ca"
    trobats = IDESCAT_IDS & set(ids_dins(requests.get(url, timeout=60).json()))
    if trobats:
        avisos.append(f"### Idescat: resultats publicats ({des_de} → {avui})")
        avisos += [f"- {i}" for i in sorted(trobats)]
    estat["idescat_ultima"] = avui.isoformat()


def main():
    estat = json.loads(ESTAT.read_text()) if ESTAT.exists() else {"primera_vegada": True}
    avisos = []
    for font in (ine, idescat):
        try:
            font(estat, avisos)
        except Exception as e:            # una font caiguda no atura les altres
            avisos.append(f"### ⚠️ {font.__name__} ha fallat: {e}")
    estat.pop("primera_vegada", None)
    ESTAT.write_text(json.dumps(estat, indent=1, ensure_ascii=False))
    if avisos:
        NOVETATS.write_text("# Radar de dades obertes\n\n" + "\n".join(avisos) + "\n")
        print("\n".join(avisos))
    else:
        print("Sense novetats.")


if __name__ == "__main__":
    main()
