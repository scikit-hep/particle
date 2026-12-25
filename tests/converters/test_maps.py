# Copyright (c) 2018-2026, Eduardo Rodrigues and Henry Schreiner.
#
# Distributed under the 3-clause BSD license, see accompanying file LICENSE
# or https://github.com/scikit-hep/particle for details.

from __future__ import annotations

import pytest

from particle import data
from particle.converters.bimap import BiMap, DirectionalMaps
from particle.converters.evtgen import EvtGen2PDGNameMap
from particle.exceptions import MatchingIDNotFound
from particle.pdgid import PDGID
from particle.pythia import PythiaID


def test_BiMap() -> None:
    bimap = BiMap(PDGID, PythiaID)

    assert len(bimap) == 544
    assert "BiMap(PDGID-PythiaID)" in str(bimap)

    with pytest.raises(MatchingIDNotFound):
        bimap[PDGID(9000221)]


def test_DirectionalMaps() -> None:
    filename = data.basepath / "pdgid_to_pythiaid.csv"
    PDG2PyIDMap, Py2PDGIDMap = DirectionalMaps(
        "PDGID", "PythiaID", filename=filename, converters=(int, int)
    )

    assert len(PDG2PyIDMap) == 544
    assert len(Py2PDGIDMap) == 544

    assert "DirectionalMap(PDGID->PYTHIAID)" in str(PDG2PyIDMap)
    assert "DirectionalMap(PYTHIAID->PDGID)" in str(Py2PDGIDMap)

    with pytest.raises(MatchingIDNotFound):
        PDG2PyIDMap[PDGID(9000221)]
    with pytest.raises(MatchingIDNotFound):
        Py2PDGIDMap[PythiaID(9000221)]


def test_directional_map_membership() -> None:
    assert "J/psi" in EvtGen2PDGNameMap
    assert "unknown-test-entry" not in EvtGen2PDGNameMap


def test_directional_map_get() -> None:
    assert EvtGen2PDGNameMap.get("J/psi") == "J/psi(1S)"
    assert EvtGen2PDGNameMap.get("unknown-test-entry") is None
    assert EvtGen2PDGNameMap.get("unknown-test-entry", "fallback") == "fallback"


def test_directional_map_item_membership() -> None:
    assert ("J/psi", "J/psi(1S)") in EvtGen2PDGNameMap.items()
    assert ("unknown-test-entry", "J/psi(1S)") not in EvtGen2PDGNameMap.items()


def test_directional_map_missing_index_preserves_domain_error() -> None:
    message = r"^Matching EVTGENNAME->PDGNAME for input unknown-test-entry not found !$"
    with pytest.raises(MatchingIDNotFound, match=message):
        EvtGen2PDGNameMap["unknown-test-entry"]
