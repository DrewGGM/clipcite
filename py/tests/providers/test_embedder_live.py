"""How far apart the hosted and the local copy of the same model place the same sentences.

Not a gate: the index and the queries of a corpus always use one adapter (`moment.embedding_model`
says which). Needs CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN and the local-embeddings extra;
run it with `-s` to see the value it reports, which goes into models.toml by hand.
"""

import math
import sys

import pytest

from clipcite.providers.registry import get_embedder

SENTENCES = [
    "La clave primaria identifica de forma única cada fila de una tabla.",
    "Una clave foránea apunta a la clave primaria de otra tabla.",
    "La normalización reduce la redundancia de los datos.",
    "La tercera forma normal elimina las dependencias transitivas.",
    "Un índice acelera las búsquedas a costa de escrituras más lentas.",
    "La batería de ion de litio almacena energía en forma química.",
    "El almacenamiento térmico guarda calor en sales fundidas.",
    "La eficiencia de ida y vuelta mide la energía recuperada.",
    "El bombeo hidráulico sube agua a un embalse cuando sobra electricidad.",
    "La densidad energética se expresa en vatios hora por kilogramo.",
    "La derivada mide la tasa de cambio instantánea de una función.",
    "La integral definida calcula el área bajo una curva.",
    "Un vector propio no cambia de dirección al aplicar la matriz.",
    "La viscosidad es la resistencia de un fluido a fluir.",
    "El número de Reynolds distingue el flujo laminar del turbulento.",
    "La ecuación de Bernoulli relaciona presión, velocidad y altura.",
    "Un algoritmo voraz elige en cada paso la mejor opción local.",
    "La recursión resuelve un problema a partir de casos más pequeños.",
    "La complejidad temporal describe cómo crece el tiempo con la entrada.",
    "Una transacción se confirma entera o no se aplica.",
]


@pytest.mark.live
def test_mean_cosine_between_the_hosted_and_the_local_embeddings() -> None:
    hosted = get_embedder("workers_ai", "public").embed(SENTENCES, "document")
    local = get_embedder("local_st", "public").embed(SENTENCES, "document")
    cosines = [
        math.fsum(x * y for x, y in zip(a, b, strict=True))
        / math.sqrt(math.fsum(x * x for x in a) * math.fsum(y * y for y in b))
        for a, b in zip(hosted, local, strict=True)
    ]
    mean = math.fsum(cosines) / len(cosines)
    sys.stderr.write(f"mean cosine hosted-local over {len(cosines)} sentences: {mean:.4f}\n")
    assert [len(v) for v in hosted + local] == [1024] * 40
    assert -1.0 <= mean <= 1.0
