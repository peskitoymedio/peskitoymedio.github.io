#!/usr/bin/env python3
"""Genera previews.js con los previews de Apple para el juego de BSOs.

Apple redirige itunes.apple.com/search a musics:// cuando la petición viene de
un iPhone/iPad, por lo que el navegador no puede consultar la API en directo
desde iOS. Este script hace las búsquedas con un User-Agent de escritorio y
deja el resultado en un archivo JS estático que se sirve con la web.

Uso:
  python3 generar-previews.py                       # solo las que faltan
  python3 generar-previews.py --term "Jaws Main"    # regenera las que coincidan
  python3 generar-previews.py --forzar              # regenera todas
  python3 generar-previews.py --espera 2            # pausa entre consultas y descargas
  python3 generar-previews.py --no-medir            # no calcular los dB

Además del preview, el catálogo guarda `lufs`, `tp` y `db` (dB de ajuste para
llegar a -14 LUFS sin pasar de -1 dBTP). La medición se hace una sola vez por
URL con ffmpeg y se reutiliza en ejecuciones posteriores; si la URL cambia, se
vuelve a medir. Apple bloquea la IP si recibe demasiadas peticiones seguidas,
así que tanto las búsquedas como las descargas de audio se hacen de una en una
con la misma pausa.
"""
import argparse
import datetime
import json
import pathlib
import re
import shutil
import socket
import subprocess
import time
import urllib.parse
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent
PELICULAS = BASE / "peliculas.js"
SALIDA = BASE / "previews.js"

# User-Agent de escritorio: con un UA de iOS Apple responde 301 a musics://.
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
socket.setdefaulttimeout(15)
REINTENTOS = 2

# Normalización de loudness: -14 LUFS es el objetivo habitual de streaming.
# El pico se limita a -1 dBTP para que subir los temas silenciosos no recorte.
OBJETIVO_LUFS = -14.0
TECHO_DBTP = -1.0
MAX_SUBIDA_DB = 20.0


def consultas():
    texto = PELICULAS.read_text(encoding="utf-8")
    bloque = re.search(r"window\.PELICULAS_BSO\s*=\s*(\[.*\])\s*;", texto, re.S)
    if not bloque:
        raise SystemExit("No se ha podido leer el array de películas.")
    return [p["consulta"] for p in json.loads(bloque.group(1))]


def previews_actuales():
    """Conserva lo ya generado. La clave de cada entrada es su consulta."""
    if not SALIDA.exists():
        return {}
    texto = SALIDA.read_text(encoding="utf-8")
    bloque = re.search(r"window\.APPLE_PREVIEWS\s*=\s*(.*);\s*$", texto, re.S)
    if not bloque:
        return {}
    try:
        datos = json.loads(bloque.group(1)).get("previews", {})
    except (ValueError, AttributeError):
        return {}
    resultado = {}
    for clave, entrada in datos.items():
        if not isinstance(entrada, dict):
            continue
        entrada = dict(entrada)
        entrada.pop("consulta", None)  # campo redundante de versiones anteriores
        resultado[clave] = entrada
    return resultado


def formato(contenido):
    """Serializa el catálogo con una entrada por línea para que Git vea diffs útiles."""
    opciones = {"ensure_ascii": False, "separators": (",", ":")}
    previews = contenido.get("previews", {})
    entradas = ",\n".join(
        "    " + json.dumps(clave, **opciones) + ":" + json.dumps(entrada, **opciones)
        for clave, entrada in previews.items()
    )
    cuerpo = "\n" + entradas + "\n  " if entradas else ""
    return (
        "/* Generado por generar-previews.py. No editar a mano. */\n"
        "window.APPLE_PREVIEWS = {\n"
        '  "generado":' + json.dumps(contenido["generado"], **opciones) + ",\n"
        '  "total":' + json.dumps(contenido["total"], **opciones) + ",\n"
        '  "previews": {' + cuerpo + "}\n"
        "};\n"
    )


def guardar(previews, total):
    # Solo se actualiza la fecha si cambian los datos. Si no, se conserva el
    # contenido exacto: así el workflow no crea un commit en cada push.
    actual = {}
    if SALIDA.exists():
        texto_actual = SALIDA.read_text(encoding="utf-8")
        bloque = re.search(r"window\.APPLE_PREVIEWS\s*=\s*(.*);\s*$", texto_actual, re.S)
        if bloque:
            try:
                actual = json.loads(bloque.group(1))
            except ValueError:
                actual = {}
    if (
        actual.get("generado")
        and actual.get("total") == total
        and actual.get("previews") == previews
    ):
        return False

    contenido = {
        "generado": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"
        ),
        "total": total,
        "previews": previews,
    }
    SALIDA.write_text(formato(contenido), encoding="utf-8")
    return True


def buscar(term):
    params = urllib.parse.urlencode({
        "media": "music",
        "entity": "song",
        "limit": 5,
        "country": "ES",
        "term": term,
    })
    for intento in range(REINTENTOS):
        req = urllib.request.Request(
            "https://itunes.apple.com/search?" + params,
            headers={
                "User-Agent": UA,
                "Accept": "application/json",
                "X-Apple-Client": "web",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                datos = json.load(resp)
            item = next(
                (z for z in datos.get("results", []) if z.get("previewUrl")), None
            )
            if not item:
                return term, None
            return term, {
                "url": item["previewUrl"],
                "pista": item.get("trackName", ""),
                "artista": item.get("artistName", ""),
                "album": item.get("collectionName", ""),
            }
        except Exception:
            if intento == REINTENTOS - 1:
                return term, None
            time.sleep(5 * (intento + 1))
    return term, None


def recalcular_db(previews):
    """Calcula `db` a partir de la loudness ya medida, sin volver a descargar."""
    for entrada in previews.values():
        if not isinstance(entrada, dict):
            continue
        entrada.pop("db", None)
        if entrada.get("lufs") is None or entrada.get("tp") is None:
            continue
        db = min(
            OBJETIVO_LUFS - entrada["lufs"],
            TECHO_DBTP - entrada["tp"],
            MAX_SUBIDA_DB,
        )
        entrada["db"] = round(db, 2)


def medir(previews, espera, total):
    """Mide LUFS y pico de las URLs aún no medidas, con pausa entre descargas."""
    if not shutil.which("ffmpeg"):
        print("ffmpeg no disponible: se omiten los dB (el juego suena como antes).")
        return
    pendientes = [
        clave for clave, entrada in previews.items()
        if isinstance(entrada, dict) and entrada.get("url")
        and (entrada.get("lufs") is None or entrada.get("tp") is None)
    ]
    if not pendientes:
        return
    print(f"Midiendo loudness de {len(pendientes)} previews…")
    for i, clave in enumerate(pendientes, 1):
        entrada = previews[clave]
        audio = b""
        for intento in range(REINTENTOS):
            try:
                req = urllib.request.Request(
                    entrada["url"], headers={"User-Agent": UA}
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    audio = resp.read()
                break
            except Exception:
                if intento == REINTENTOS - 1:
                    audio = b""
                else:
                    time.sleep(5 * (intento + 1))
        if audio:
            proc = subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-i", "pipe:0",
                 "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
                 "-f", "null", "-"],
                input=audio,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            salida = proc.stderr.decode("utf-8", "replace")
            lufs = re.search(r'"input_i"\s*:\s*"([^"]+)"', salida)
            pico = re.search(r'"input_tp"\s*:\s*"([^"]+)"', salida)
            try:
                valor_lufs = float(lufs.group(1))
                valor_tp = float(pico.group(1))
                if valor_lufs != float("-inf") and valor_tp != float("-inf"):
                    entrada["lufs"] = round(valor_lufs, 2)
                    entrada["tp"] = round(valor_tp, 2)
            except (AttributeError, ValueError):
                pass
        if i % 10 == 0:
            recalcular_db(previews)
            guardar(previews, total)
            print(f"  medidas {i}/{len(pendientes)}")
        if i < len(pendientes):
            time.sleep(espera)
    recalcular_db(previews)


def main():
    ap = argparse.ArgumentParser(description="Genera previews.js para el juego de BSOs.")
    ap.add_argument("--term", action="append", default=[],
                    help="Regenera solo las consultas que contengan este texto (repetible).")
    ap.add_argument("--forzar", action="store_true",
                    help="Regenera todas las consultas, incluidas las ya guardadas.")
    ap.add_argument("--espera", type=float, default=1.5,
                    help="Pausa entre consultas y entre descargas de audio (1.5 s).")
    ap.add_argument("--no-medir", action="store_true",
                    help="No medir la loudness ni calcular los dB de ajuste.")
    args = ap.parse_args()

    terms = consultas()
    previews = previews_actuales()

    # Una consulta que ya no está en peliculas.js no debe quedar en el catálogo.
    for clave in list(previews):
        if clave not in terms:
            del previews[clave]

    if args.forzar:
        pendientes = terms
    elif args.term:
        pendientes = [t for t in terms
                      if any(b.lower() in t.lower() for b in args.term)]
    else:
        # Una consulta cambiada ya no está como clave: se regenera sola.
        pendientes = [t for t in terms if t not in previews]

    print(f"Catálogo: {len(previews)}/{len(terms)}. Buscando {len(pendientes)}…")
    for i, term in enumerate(pendientes, 1):
        _, resultado = buscar(term)
        if resultado:
            previews[term] = resultado
        # Checkpoint: si Apple corta la conexión o se agota el tiempo,
        # lo ya encontrado no se pierde.
        if i % 10 == 0:
            guardar(previews, len(terms))
            print(f"  {i}/{len(pendientes)}")
        if i < len(pendientes):
            time.sleep(args.espera)
    if not args.no_medir:
        medir(previews, args.espera, len(terms))
    recalcular_db(previews)
    cambiado = guardar(previews, len(terms))
    estado = "Actualizado" if cambiado else "Sin cambios"
    print(f"{estado}: previews.js {len(previews)}/{len(terms)} previews")


if __name__ == "__main__":
    main()
