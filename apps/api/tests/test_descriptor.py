"""Descriptors: the same merchant across reference codes, different sellers kept apart."""

import pytest

from services.descriptor import descriptor_key, descriptor_stem


def test_keys_ignore_case_and_spacing():
    assert descriptor_key("  Amzn  Mktp US*2k4L ") == "AMZN MKTP US*2K4L"


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("AMZN Mktp US*2K4L87QZ1", "AMZN Mktp US*7H22K91PL"),
        ("COTO CICSA SUC 112", "COTO CICSA SUC 98"),
        ("WHOLEFDS MKT #10234", "WHOLEFDS MKT #552"),
        ("MERCADOLIBRE C.03/06", "MERCADOLIBRE C.04/06"),
    ],
)
def test_reference_codes_and_installments_share_a_stem(a, b):
    assert descriptor_stem(descriptor_key(a)) == descriptor_stem(descriptor_key(b))


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("MERPAGO*LAFAROLADEPAL", "MERPAGO*KDSGN"),
        ("PEDIDOSYA*MOSTAZA", "PEDIDOSYA*KANSAS"),
        ("DLO*NETFLIX", "DLO*SPOTIFY"),
    ],
)
def test_a_name_after_the_asterisk_is_a_different_seller(a, b):
    assert descriptor_stem(descriptor_key(a)) != descriptor_stem(descriptor_key(b))
