# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System


import pytest

from scorify.mappings import (
    DiscreteMapping,
    Identity,
    LinearMapping,
    Mapping,
    MappingError,
    PassthroughMapping,
)


def test_identity():
    i = Identity()
    test_vals = (0, "foo")
    for v in test_vals:
        assert v == i.transform(v)


def test_good_mappings():
    sets = [((1, 5), (1, 5)), ((1, 5), (5, 1)), ((1, 5), (2, 6)), ((1, 5), (0, 10))]
    for inrange, outrange in sets:
        m = LinearMapping(inrange, outrange)
        assert m.transform(inrange[0]) == outrange[0]
        assert m.transform(inrange[1]) == outrange[1]


def test_linear_mapping_strings():
    m = LinearMapping((1, 5), (2, 6))
    assert m.transform("1") == 2


def test_mapping_fails_with_small_inrange():
    with pytest.raises(MappingError):
        LinearMapping((1, 1), (2, 3))


def test_mapping_fails_with_letter_ranges():
    with pytest.raises(MappingError):
        LinearMapping(("a", 1), (1, 5))  # ty: ignore[invalid-argument-type]

    with pytest.raises(MappingError):
        LinearMapping((1, 5), ("a", 1))  # ty: ignore[invalid-argument-type]


def test_linear_mapping_from_string():
    m = LinearMapping.from_string("map( -1:3,2.5: 4)")
    assert m.input_domain == (-1.0, 3.0)
    assert m.output_domain == (2.5, 4.0)
    with pytest.raises(MappingError):
        LinearMapping.from_string("braboz")
    with pytest.raises(MappingError):
        LinearMapping.from_string("map(a:b,3:4)")


def test_discrete_mapping_from_string():
    m = DiscreteMapping.from_string('discrete_map("1":"f","2":"m")')
    assert m.map_dict == {"1": "f", "2": "m"}
    # And let's get trickier
    m = DiscreteMapping.from_string(r'discrete_map("1\"": "f" , "2" :"m")')
    assert m.map_dict == {r'1"': "f", "2": "m"}


def test_discrete_mapping_transform():
    m = DiscreteMapping({"1": "f", "2": "m"})
    assert m.transform("1") == "f"
    assert m.transform("2") == "m"
    assert m.transform("3") == ""


def test_passthrough_mapping_from_string():
    m = PassthroughMapping.from_string('passthrough_map("1":"f","2":"m")')
    assert m.map_dict == {"1": "f", "2": "m"}


def test_passthrough_mapping_transform():
    m = PassthroughMapping({"1": "f", "2": "m"})
    assert m.transform("1") == "f"
    assert m.transform("3") == "3"


def test_mapping_types():
    assert type(Mapping.from_string("")) is Identity
    assert type(Mapping.from_string("i")) is Identity
    assert type(Mapping.from_string("Identity")) is Identity
    assert type(Mapping.from_string("map(1:3,2:4)")) is LinearMapping
    assert type(Mapping.from_string('discrete_map("a":"b")')) is DiscreteMapping

    assert type(Mapping.from_string('passthrough_map("a":"b")')) is PassthroughMapping


def test_mapping_types_ignore_case():
    assert type(Mapping.from_string("Map(1:5,5:1)")) is LinearMapping
    assert type(Mapping.from_string('Discrete_Map("a":"b")')) is DiscreteMapping
    assert type(Mapping.from_string('PASSTHROUGH_MAP("a":"b")')) is PassthroughMapping


@pytest.mark.parametrize("fx", ["inverse(1:5,5:1)", "mapp(1:5,5:1)", "reverse"])
def test_unknown_mapping_raises(fx):
    with pytest.raises(MappingError, match="I don't understand"):
        Mapping.from_string(fx)


def test_discrete_mapping_non_ascii():
    m = DiscreteMapping.from_string('discrete_map("café":"1","oui":"sí","是":"✓")')
    assert m.map_dict == {"café": "1", "oui": "sí", "是": "✓"}
    assert m.transform("café") == "1"
    assert m.transform("oui") == "sí"


def test_discrete_mapping_unescapes_backslash():
    m = DiscreteMapping.from_string(r'discrete_map("a\\b":"c\"d")')
    assert m.map_dict == {"a\\b": 'c"d'}
