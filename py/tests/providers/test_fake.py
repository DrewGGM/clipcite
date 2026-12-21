import math

from clipcite.providers.registry import get_embedder


def test_the_fake_embedder_is_local_and_gives_unit_vectors_of_1024_dimensions() -> None:
    embedder = get_embedder("fake", "private")
    [vector] = embedder.embed(["La clave primaria identifica cada fila."], "document")
    assert embedder.hosted is False
    assert len(vector) == 1024
    assert math.isclose(math.fsum(x * x for x in vector), 1.0)


def test_the_fake_vector_depends_only_on_the_text() -> None:
    first, second = get_embedder("fake", "public"), get_embedder("fake", "public")
    texts = ["clave primaria", "clave foránea", "clave primaria"]
    vectors = first.embed(texts, "document")
    assert vectors[0] == vectors[2] != vectors[1]
    assert second.embed(texts, "query") == vectors


def test_the_fake_embedder_names_its_vector_space() -> None:
    assert get_embedder("fake", "public").model == "fake:shake256-v1"
