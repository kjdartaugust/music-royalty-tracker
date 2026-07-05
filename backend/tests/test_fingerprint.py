import random

from app.services.fingerprint import compare, is_match, pack_vector, unpack_vector


def _vec(seed, n=120):
    r = random.Random(seed)
    return [r.getrandbits(32) for _ in range(n)]


def test_identical_distance_zero():
    v = _vec(1)
    assert compare(v, v) == 0.0
    assert is_match(compare(v, v))


def test_noisy_copy_is_close_match():
    v = _vec(2)
    noisy = list(v)
    r = random.Random(9)
    for _ in range(30):  # flip a handful of bits across 120*32
        i = r.randrange(len(noisy))
        noisy[i] ^= 1 << r.randrange(32)
    assert compare(v, noisy) < 0.15


def test_random_vectors_are_far():
    assert compare(_vec(3), _vec(4)) > 0.3


def test_pack_roundtrip():
    v = _vec(5)
    assert unpack_vector(pack_vector(v)) == v


def test_empty_returns_max_distance():
    assert compare([], _vec(1)) == 1.0
