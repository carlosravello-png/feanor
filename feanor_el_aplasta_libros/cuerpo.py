"""El cuerpo de una tesis, para contar palabras (análisis léxico).

Se arma solo en el modo lote con --cuerpo, en un archivo aparte
(<nombre>_cuerpo.md); el .md de siempre no cambia. Lo que se deja fuera:

- las referencias y todo lo que viene después (anexos), desde el título de la
  sección (ver referencias.py);
- las páginas tipo índice;
- los encabezados y pies de página repetidos: una línea de las 3 primeras o
  las 3 últimas de la página que, normalizada (minúsculas, sin números ni
  signos), aparece en el margen de más de la mitad de las páginas con texto. Así
  «Universidad …» o el título de la tesis arriba de cada página no se cuentan
  150 veces. Solo se quita en el margen: la misma frase dentro del texto queda.
  Con menos de 3 páginas con texto no se quita nada (en una sola página, cada
  línea «se repetiría en más de la mitad»).

Al texto que queda se le aplica la limpieza de siempre (ver markdown.limpiar),
después de normalizarlo con NFKC: las ligaduras tipográficas («ﬁ», «ﬂ», un solo
carácter en muchos PDF) pasan a sus letras, para que «conﬁanza» y «confianza»
cuenten como la misma palabra. NFKC también cambia otros caracteres de
compatibilidad (superíndices, fracciones, «…»): para contar palabras da igual.
El .md de siempre no se normaliza.
Lo que se quitó se cuenta y va al resumen.
"""
from __future__ import annotations

import re
import unicodedata

from .markdown import compuestos_del_documento, es_indice, limpiar
from .referencias import parece_indice

MARGEN = 3              # líneas de arriba y de abajo que se miran
REPETIDA = 0.5          # fracción de páginas con texto en la que debe repetirse
PALABRAS_POR_PAGINA_MINIMAS = 100   # por debajo, la tesis se marca para revisar


def _normal(linea: str) -> str:
    t = re.sub(r"[^a-záéíóúüñ ]", " ", linea.lower())
    return " ".join(t.split())


PAGINAS_MINIMAS_MARGEN = 3   # con menos páginas con texto, nada cuenta como encabezado repetido


def margenes_repetidos(textos: list[str]) -> set[str]:
    con_texto = [t for t in textos if t.strip()]
    if len(con_texto) < PAGINAS_MINIMAS_MARGEN:
        return set()
    cuenta: dict[str, int] = {}
    for t in con_texto:
        lineas = [l for l in t.splitlines() if l.strip()]
        vistas = {_normal(l) for l in lineas[:MARGEN] + lineas[-MARGEN:]}
        for n in vistas:
            if len(n) >= 3:
                cuenta[n] = cuenta.get(n, 0) + 1
    return {n for n, c in cuenta.items() if c >= 2 and c > REPETIDA * len(con_texto)}


def cuerpo(textos: list[str], ref: dict | None, tipos: list[str] | None = None) -> tuple[str, dict]:
    """`textos`: el texto crudo de cada página. `tipos`: el tipo de cada página
    (tipo_pdf.clasificar); decide cómo se quita el folio (ver
    markdown._sin_folio). Sin `tipos`, todas se limpian como OCR.
    Devuelve el cuerpo y su resumen."""
    textos = [unicodedata.normalize("NFKC", t) for t in textos]     # antes de todo: ligaduras → letras
    hasta = ref["pagina"] if ref else len(textos)
    repetidas = margenes_repetidos(textos)
    paginas, quitadas, indices = [], 0, 0
    for i in range(1, hasta + 1):
        texto = textos[i - 1]
        if ref and i == ref["pagina"]:
            texto = "\n".join(texto.splitlines()[:ref["linea"]])
        if es_indice(texto) or parece_indice(texto):
            indices += 1
            continue
        lineas = [l for l in texto.splitlines() if l.strip()]
        n = len(lineas)
        quedan = []
        for k, l in enumerate(lineas):
            if (k < MARGEN or k >= n - MARGEN) and _normal(l) in repetidas:
                quitadas += 1
                continue
            quedan.append(l)
        if quedan:
            paginas.append((i, "\n".join(quedan)))
    compuestos = compuestos_del_documento("\n".join(t for _, t in paginas))
    limpias = [(i, limpiar(t, compuestos, digital=bool(tipos) and i <= len(tipos) and tipos[i - 1] == "digital"))
               for i, t in paginas]
    palabras = sum(len(t.split()) for _, t in limpias)
    resumen = {"paginas": len(limpias), "palabras": palabras,
               "palabras_por_pagina": round(palabras / len(limpias), 1) if limpias else 0.0,
               "paginas_indice_fuera": indices, "lineas_de_margen_quitadas": quitadas,
               "margenes_repetidos": sorted(repetidas), "hasta_pagina": hasta,
               "paginas_lista": [i for i, _ in limpias],
               "palabras_por_pagina_lista": [len(t.split()) for _, t in limpias],
               "corta_en_referencias": bool(ref)}
    texto = "\n\n".join(f"<!-- página {i} del visor -->\n\n{t}" for i, t in limpias)
    return texto, resumen


def cuerpo_de_registro(registro: dict) -> tuple[str, dict]:
    """El cuerpo de una tesis a partir de su registro (.json): texto crudo,
    referencias y tipo de cada página. Es la única entrada a `cuerpo()` desde el
    lote y desde --comparar-ocr, para que ninguna de las dos olvide los tipos."""
    return cuerpo([p["texto_crudo"] for p in registro["paginas_md"]], registro.get("referencias"),
                  [p["tipo"] for p in registro.get("paginas_pdf", [])])
