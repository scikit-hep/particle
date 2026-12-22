# Copyright (c) 2018-2026, Eduardo Rodrigues and Henry Schreiner.
#
# Distributed under the 3-clause BSD license, see accompanying file LICENSE
# or https://github.com/scikit-hep/particle for details.


from __future__ import annotations

import contextlib
import re
from fractions import Fraction

import pytest
from hepunits import meter, second
from pdgids import PDGIDsEnum as PDGIDs
from pytest import approx

from particle import data
from particle.particle import Particle
from particle.particle.enums import Charge, Inv, Parity, SpinType, Status
from particle.particle.particle import InvalidParticle, ParticleNotFound
from particle.pdgid import PDGID
from particle.pdgid.functions import Location, _digit


def _particle(name_or_pdgid: str | int) -> Particle:
    """
    Get a particle from the table by name, or build one from its PDG ID.

    SUSY particles are not in the particle table. A squark gets the quark
    content of its quark partner, from which the flavour quantum numbers
    are derived.
    """
    if isinstance(name_or_pdgid, str):
        return Particle.from_name(name_or_pdgid)
    pdgid = PDGID(name_or_pdgid)
    quarks = ""
    if pdgid.is_squark:
        quarks = "duscbt"[abs(int(pdgid)) % 10 - 1]
        if pdgid < 0:
            quarks = quarks.upper()
    return Particle(pdgid, str(int(pdgid)), quarks=quarks)


def test_sorted_find() -> None:
    assert Particle.findall() == sorted(Particle.finditer())


def test_lambda_style_search() -> None:
    particles = Particle.findall(lambda p: p.pdg_name == "p")
    assert len(particles) == 4
    assert 2212 in particles
    assert -2212 in particles
    assert 1000010010 in particles
    assert -1000010010 in particles

    assert [
        p.pdgid for p in Particle.findall(lambda p: p.pdg_name == "p" and p > 0)
    ] == [
        2212,
        1000010010,
    ]
    assert [
        p.pdgid for p in Particle.findall(lambda p: p.pdg_name == "p" and p < 0)
    ] == [
        -2212,
        -1000010010,
    ]


def test_fuzzy_name_search() -> None:
    particles = Particle.findall("p~")
    assert len(particles) == 2
    assert -2212 in particles
    assert -1000010010 in particles


def test_keyword_style_search() -> None:
    particles = Particle.findall(pdg_name="p")
    assert len(particles) == 4
    assert 2212 in particles
    assert -2212 in particles
    assert 1000010010 in particles
    assert -1000010010 in particles


def test_keyword_style_search_with_except_catch() -> None:
    particles = Particle.findall(ctau=float("inf"))
    assert 11 in particles

    particles = Particle.findall(name="p")
    assert len(particles) == 2
    assert 2212 in particles
    assert 1000010010 in particles

    assert [p.pdgid for p in Particle.findall(pdg_name="p", particle=True)] == [
        2212,
        1000010010,
    ]
    assert [p.pdgid for p in Particle.findall(pdg_name="p", particle=False)] == [
        -2212,
        -1000010010,
    ]

    assert [p.pdgid for p in Particle.findall(name="p", particle=True)] == [
        2212,
        1000010010,
    ]
    assert [p.pdgid for p in Particle.findall(name="p~", particle=False)] == [
        -2212,
        -1000010010,
    ]


def test_keyword_lambda_style_search() -> None:
    particles = Particle.findall(pdg_name=lambda x: x == "p")
    assert len(particles) == 4
    assert 2212 in particles
    assert -2212 in particles
    assert 1000010010 in particles
    assert -1000010010 in particles

    # Fuzzy name
    particles = Particle.findall(name=lambda x: "p" in x)
    assert len(particles) > 2
    assert 2212 in particles
    assert -2212 in particles

    # Name and particle
    assert len(Particle.findall(name=lambda x: x == "p", particle=True)) == 2

    # Unit based comparison
    assert 2212 in Particle.findall(lifetime=lambda x: x > 1 * second)


def test_complex_search() -> None:
    # Find all strange mesons with c*tau > 1 meter
    particles = Particle.findall(
        lambda p: (
            p.pdgid.is_meson
            and p.pdgid.has_strange
            and p.width > 0  # type: ignore[operator]
            and p.ctau > 1000.0  # type: ignore[operator]
        ),
        particle=True,
    )
    assert len(particles) == 2  # K+ and KL0
    assert 130 in particles
    assert 321 in particles

    # Find all strange anti-mesons with c*tau > 1 meter
    particles = Particle.findall(
        lambda p: (
            p.pdgid.is_meson
            and p.pdgid.has_strange
            and p.width > 0  # type: ignore[operator]
            and p.ctau > 1000.0  # type: ignore[operator]
        ),
        particle=False,
    )
    assert len(particles) == 1  # only the K-
    assert -321 in particles


def test_pdg() -> None:
    assert Particle.from_pdgid(211).pdgid == 211
    with pytest.raises(InvalidParticle):
        Particle.from_pdgid(0)


def test_pdg_convert() -> None:
    p = Particle.from_pdgid(211)
    assert isinstance(p.pdgid, PDGID)
    assert p.pdgid == 211
    assert int(p.pdgid) == 211


def test_from_name() -> None:
    p = Particle.from_name("pi+")
    assert p.name == "pi+"


def test_from_name_ParticleNotFound() -> None:
    """
    Exception raised because the name given matches all pions,
    e.g. pi+, pi-, pi(2)(1670)+, etc.
    """
    with pytest.raises(ParticleNotFound):
        _ = Particle.from_name("pi")


def test_from_nucleus_info() -> None:
    p = Particle.from_nucleus_info(1, 2)
    assert p.pdgid == 1000010020
    p = Particle.from_nucleus_info(92, 235)
    assert p.pdgid == 1000922350
    p = Particle.from_nucleus_info(1, 2, anti=True)
    assert p.pdgid == -1000010020


def test_from_nucleus_info_special_cases() -> None:
    """
    The proton and the neutron should return the preferred quark representation
    rather than the representation as a nucleus.
    """
    assert Particle.from_nucleus_info(a=1, z=1).pdgid == 2212
    assert Particle.from_nucleus_info(a=1, z=0).pdgid == 2112


def test_from_nucleus_info_ParticleNotFound() -> None:
    with pytest.raises(ParticleNotFound):
        _ = Particle.from_nucleus_info(z=999, a=999)

    # No excited nuclei in the database
    with pytest.raises(ParticleNotFound):
        _ = Particle.from_nucleus_info(1, 2, i=1)

    # No strange nuclei in the database
    with pytest.raises(ParticleNotFound) as e:
        _ = Particle.from_nucleus_info(1, 2, l_strange=1)
    assert str(e.value) == "Could not find PDGID 1010010020"

    with pytest.raises(ParticleNotFound) as e:
        _ = Particle.from_nucleus_info(1, 3, l_strange=1)
    assert str(e.value) == "Could not find PDGID 1010010030"

    with pytest.raises(ParticleNotFound) as e:
        _ = Particle.from_nucleus_info(6, 30, l_strange=1)
    assert str(e.value) == "Could not find PDGID 1010060300"


def test_from_nucleus_info_InvalidParticle() -> None:
    with pytest.raises(InvalidParticle) as e:
        _ = Particle.from_nucleus_info(z=2, a=1)

    with pytest.raises(InvalidParticle) as e:
        _ = Particle.from_nucleus_info(z=1, a=1000)

    with pytest.raises(InvalidParticle) as e:
        _ = Particle.from_nucleus_info(z=1000, a=1)

    with pytest.raises(InvalidParticle) as e:
        _ = Particle.from_nucleus_info(z=1, a=1, l_strange=999)

    with pytest.raises(InvalidParticle) as e:
        _ = Particle.from_nucleus_info(z=1, a=1, i=999)
    assert str(e.value) == "Isomer level I=999 is invalid. Must be 0 <= I <= 9."


def test_sorting() -> None:
    assert Particle.from_pdgid(211) < Particle.from_pdgid(311)
    assert Particle.from_pdgid(211) < Particle.from_pdgid(-311)


def test_int_compare() -> None:
    assert Particle.from_pdgid(211) > 0
    assert Particle.from_pdgid(-211) < 0
    assert Particle.from_pdgid(211) >= 0
    assert Particle.from_pdgid(-211) <= 0

    assert Particle.from_pdgid(211) > 0
    assert Particle.from_pdgid(-211) < 0
    assert Particle.from_pdgid(211) >= 0
    assert Particle.from_pdgid(-211) <= 0


def test_str() -> None:
    pi = Particle.from_pdgid(211)
    assert str(pi) == "pi+"


def test_rep() -> None:
    pi = Particle.from_pdgid(211)
    assert "pdgid=211" in repr(pi)
    assert 'name="pi+"' in repr(pi)
    assert "mass=139.57" in repr(pi)


def test_basic_props() -> None:
    pi = Particle.from_pdgid(211)
    assert pi.pdg_name == "pi"
    assert pi.pdgid == 211
    assert pi.three_charge == Charge.p
    assert pi.charge == 1


def test_lifetime_props() -> None:
    pi = Particle.from_pdgid(211)
    assert pi.lifetime == approx(26.0327460625985)  # in nanoseconds
    assert pi.ctau == approx(7804.4209306)  # in millimeters


def test_charge_consistency() -> None:
    """
    The charge of a particle is presently stored in the CSV files
    (see Particle.charge for the motivation), but it can also be retrieved
    from the particle's PDG ID, *if* the latter is valid.
    This test makes sure both numbers are consistent for all particles in the PDG table.
    """
    for p in Particle.all():
        assert p.three_charge == p.pdgid.three_charge


def test_P_consistency_mesons() -> None:
    """
    The parity quantum number is stored in the (curated) data CSV files.
    For unflavoured mesons it can be calculated as P = (-1)^(L+1),
    and this relation can be checked against the CSV data.

    Note: mesons with PDGIDs of the kind 9XXXXXX (N=9) are not experimentally
    well-known particles and P is undefined.
    """
    for p in Particle.all():
        if not p.is_unflavoured_meson or _digit(p.pdgid, Location.N) == 9:
            continue

        if p.pdgid == 22:  # Special case of the photon
            assert p.P == -1
        else:
            assert (-1) ** (p.L + 1) == p.P  # type: ignore[operator]


def test_P_consistency_baryons() -> None:
    """
    The parity quantum number is stored in the (curated) data CSV files.
    For baryons the (intrinsic) parity flips sign for the antiparticle.
    As for baryons with undefined parity, that of the antibaryon
    is equally undefined, of course.
    """

    def pdgid(p: Particle) -> int:
        return p.pdgid

    pdgids_baryons_defined_P = [
        pdgid(b)
        for b in Particle.findall(
            lambda p: Parity.u != p.P and p.pdgid.is_baryon and p.pdgid > 0
        )
    ]

    pdgids_baryons_undefined_P = [
        pdgid(b)
        for b in Particle.findall(
            lambda p: Parity.u == p.P and p.pdgid.is_baryon and p.pdgid > 0
        )
    ]

    for pdgid_1 in pdgids_baryons_defined_P:
        assert -Particle.from_pdgid(-pdgid_1).P == Particle.from_pdgid(pdgid_1).P

    for pdgid_2 in pdgids_baryons_undefined_P:
        assert Particle.from_pdgid(pdgid_2).P == Particle.from_pdgid(-pdgid_2).P


def test_C_consistency() -> None:
    """
    The charge conjugation parity is stored in the (curated) data CSV files.
    For neutral unflavoured mesons it can be calculated as C = (-1)^(L+S),
    and this relation can be checked against the CSV data.

    Note
    ----
    - Mesons with PDGIDs of the kind 9XXXXXX (N=9) are not experimentally
      well-known particles and C is undefined.
    - Tetraquarks are mesons but this C formula does not apply to them.
    """
    for p in Particle.all():
        if not (p.is_unflavoured_meson and p.three_charge == 0):
            continue
        if _digit(p.pdgid, Location.N) == 9:
            continue
        if p.pdgid.is_tetraquark:
            continue
        if p.pdgid == 22:  # Special case of the photon
            assert p.C == -1
        elif p.pdgid in [130, 310]:  # Special case of the KS and KL
            assert Parity.u == p.C
        else:
            assert (-1) ** (p.L + p.S) == p.C  # type: ignore[operator]


checklist_describe = (
    # Test undefined width value
    [1, "Width = None"],  # d quark
    # Test print-out of zero width values
    [22, "Width = 0.0 MeV"],  # photon
    # Test print-out of symmetric width errors
    [413, "Width = 0.0834 ± 0.0018 MeV"],  # D*(2010)+
    [443, "Width = 0.0926 ± 0.0017 MeV"],  # J/psi
    # Test print-out of asymmetric width errors
    [4222, "Width = 1.89 + 0.09 - 0.18 MeV"],  # Sigma_c(2455)++
    [23, "Width = 2495.5 ± 2.3 MeV"],  # H0
    # Test print-out of symmetric lifetime errors
    [5332, "Lifetime = 1.65e-03 ± 1.8e-04 ns"],  # Omega_b-
    [211, "Lifetime = 26.033 ± 0.005 ns"],  # pion
    # Test print-out of asymmetric lifetime errors
    [4332, "Lifetime = 2.73e-04 ± 1.1e-05 ns"],  # Omega_c^0
    # Test particles with at present an upper limit on their width
    [423, "Width < 2.1 MeV"],  # D*(2007)0
    [10431, "Width < 10.0 MeV"],  # D(s0)*(2317)+
    [20433, "Width < 6.3 MeV"],  # D(s1)(2460)+
)


@pytest.mark.parametrize(("pid", "description"), checklist_describe)
def test_describe(pid: int, description: str) -> None:
    part = Particle.from_pdgid(pid)
    assert description in part.describe()


def test_default_table_loading() -> None:
    assert Particle.table_names() == ("particle2026.csv", "nuclei2026.csv")


def test_default_table_loading_bis() -> None:
    Particle.all()
    p = Particle.from_pdgid(211)
    assert p.table_loaded() is True
    assert p.table_names() == ("particle2026.csv", "nuclei2026.csv")


def test_explicit_table_loading() -> None:
    Particle.load_table(data.basepath / "particle2026.csv")
    assert Particle.table_loaded()
    assert len(Particle.table_names()) == 1
    assert Particle.all() is not None


def test_all_particles_are_loaded() -> None:
    Particle.load_table(data.basepath / "particle2026.csv")
    assert len(Particle.all()) == 670
    Particle.load_table(data.basepath / "particle2025.csv")
    assert len(Particle.all()) == 626

    Particle.load_table(data.basepath / "nuclei2026.csv")
    assert len(Particle.all()) == 5880

    # Load default table to restore global state
    Particle.load_table()


def test_load_table_append_true_no_duplicate_on_fresh_state() -> None:
    """
    load_table(append=True) on a completely unloaded table (i.e. _table is None)
    with filename=None should produce exactly the default two-file table,
    not duplicate it.  This guards against a regression where defaults were read twice.
    """
    saved_table = Particle._table
    saved_hash = Particle._hash_table
    saved_names = Particle._table_names
    try:
        # Simulate the "never loaded" state
        Particle._table = None
        Particle._hash_table = None
        Particle._table_names = None
        assert not Particle.table_loaded()
        Particle.load_table(append=True)
        assert Particle.table_names() == ("particle2026.csv", "nuclei2026.csv")
    finally:
        Particle._table = saved_table
        Particle._hash_table = saved_hash
        Particle._table_names = saved_names
        Particle.load_table()  # restore global state


@pytest.mark.parametrize(
    "name",
    ["p", "n", "p~", "n~"],
)
def test_from_name_special_particles_partinotfound_on_empty_table(
    name: str,
) -> None:
    """
    from_name raises ParticleNotFound (not bare StopIteration) for the special
    p/n/p~/n~ branch when the table does not contain those entries.
    """
    import io

    # Load a minimal table that has no p/n entries
    minimal_csv = (
        "ID,Mass,MassUpper,MassLower,Width,WidthUpper,WidthLower,"
        "I,G,P,C,Anti,Charge,Rank,Status,Name,Quarks,Latex\n"
        "22,0.0,0.0,0.0,0.0,0.0,0.0,5,5,5,5,5,0,0,0,gamma,,\\gamma\n"
    )
    try:
        Particle.load_table(io.StringIO(minimal_csv), _name="minimal_test.csv")
        with pytest.raises(ParticleNotFound):
            Particle.from_name(name)
    finally:
        Particle.load_table()  # restore global state


checklist_html_name = (
    (22, "&#x03b3;"),  # photon
    (1, "d"),  # d quark
    (-2, "u&#773;"),  # u antiquark
    (11, "e<SUP>-</SUP>"),  # e-
    (-13, "&#x03bc;<SUP>+</SUP>"),  # mu+
    (-14, "&#x03bd;&#773;<SUB>&#x03bc;</SUB>"),  # nu_mu_bar
    (18, "&#x03bd;<SUB>&#x03c4;<SUP>&#8242;</SUP></SUB>"),  # nu_tau_prime
    (111, "&#x03c0;<SUP>0</SUP>"),  # pi0
    (-211, "&#x03c0;<SUP>-</SUP>"),  # pi-
    (-213, "&#x03c1;(770)<SUP>-</SUP>"),  # rho(770)-
    (331, "&#x03b7;<SUP>&#8242;</SUP>(958)"),  # eta_prime
    (335, "f<SUB>2</SUB><SUP>&#8242;</SUP>(1525)"),  # f2'(1525)
    (20213, "a<SUB>1</SUB>(1260)<SUP>+</SUP>"),  # a_1(1260)+
    (321, "K<SUP>+</SUP>"),  # K+
    (130, "K<SUB>L</SUB><SUP>0</SUP>"),  # K_L
    (10321, "K<SUB>0</SUB><SUP>*</SUP>(1430)<SUP>+</SUP>"),  # K(0)*(1430)+
    (-10321, "K<SUB>0</SUB><SUP>*</SUP>(1430)<SUP>-</SUP>"),  # K(0)*(1430)-
    (10433, "D<SUB>s1</SUB>(2536)<SUP>+</SUP>"),  # D_s1(2536)+
    (-511, "B&#773;<SUP>0</SUP>"),  # B0_bar
    (443, "J/&#x03c8;(1S)"),  # J/psi
    (10441, "&#x03c7;<SUB>c0</SUB>(1P)"),  # chi_c0(1P)
    (300553, "&#x03a5;(4S)"),  # Upsilon(4S)
    (2212, "p"),  # proton
    (-2112, "n&#773;"),  # antineutron
    (-2224, "&#x0394;&#773;(1232)<SUP>--</SUP>"),  # Delta_bar(1232)--
    (3322, "&#x039e;<SUP>0</SUP>"),  # Xi0
    (-3322, "&#x039e;&#773;<SUP>0</SUP>"),  # Xi0_bar
    (4312, "&#x039e;<SUB>c</SUB><SUP>&#8242; 0</SUP>"),  # Xi_c'0
    (-5122, "&#x039b;&#773;<SUB>b</SUB><SUP>0</SUP>"),  # Lb0_bar
    (2101, "(ud)<SUB>0</SUB>"),  # (ud)(0)
    (-5403, "(b&#773;c&#773;)<SUB>1</SUB>"),  # (bc)(1)~
)


@pytest.mark.parametrize(("pid", "html_name"), checklist_html_name)
def test_html_name(pid: int, html_name: str) -> None:
    particle = Particle.from_pdgid(pid)

    assert particle.html_name == html_name


checklist_is_self_conjugate = (
    (1, False),  # d quark
    (-13, False),  # mu+
    (111, True),  # pi0
    (211, False),  # pi+
    (-211, False),  # pi-
    (443, True),  # J/psi
    (300553, True),  # Upsilon(4S)
    (130, True),  # K_L
    (2212, False),  # proton
    (-2112, False),  # antineutron
    (3322, False),  # Xi0
    (-3322, False),  # Xi0_bar
    (-511, False),  # B0_bar
    (5122, False),  # Lb0
    (2101, False),  # (ud)(0)
    (-5403, False),  # (bc)(1)~
)


@pytest.mark.parametrize(("pid", "is_self_conjugate"), checklist_is_self_conjugate)
def test_is_self_conjugate(pid: int, is_self_conjugate: bool) -> None:
    particle = Particle.from_pdgid(pid)

    assert particle.is_self_conjugate == is_self_conjugate


def test_self_conjugation_consistency() -> None:
    """
    The logic implemented in ``Particle.invert()`` and ``Particle.is_self_conjugate``
    should be consistent. In other words, the inverse of
    ``self.anti_flag == Inv.ChargeInv and self.three_charge != Charge.o``
    in ``Particle.invert()`` should match ``Particle.is_self_conjugate``.
    """
    n_inconsistencies = sum(
        (p.anti_flag == Inv.ChargeInv and p.three_charge == Charge.o)
        and not p.is_self_conjugate
        for p in Particle.all()
    )

    assert n_inconsistencies == 0


def test_charged_particle_conjugation_consistency() -> None:
    """No charged particle can be its antiparticle."""
    n_inconsistencies = sum(
        Particle.from_pdgid(p.pdgid).is_self_conjugate
        for p in Particle.all()
        if p.charge != 0
    )

    assert n_inconsistencies == 0


checklist_is_name_barred = (
    (1, False),  # d quark
    (-2, True),  # u antiquark
    (11, False),  # e-
    (-13, False),  # mu+
    (111, False),  # pi0
    (211, False),  # pi+
    (-211, False),  # pi-
    (-213, False),  # rho(770)-
    (443, False),  # J/psi
    (300553, False),  # Upsilon(4S)
    (130, False),  # K_L
    (2212, False),  # proton
    (-2112, True),  # antineutron
    (3322, False),  # Xi0
    (-3322, True),  # Xi0_bar
    (-511, True),  # B0_bar
    (-5122, True),  # Lb0_bar
    (2101, False),  # (ud)(0)
    (-5403, True),  # (bc)(1)~
)


@pytest.mark.parametrize(("pid", "has_bar"), checklist_is_name_barred)
def test_is_name_barred(pid: int, has_bar: bool) -> None:
    particle = Particle.from_pdgid(pid)

    assert particle.is_name_barred == has_bar


def test_is_unflavoured_meson() -> None:
    _unflavoured_mesons = (
        PDGIDs.Pi0,
        PDGIDs.PiPlus,
        PDGIDs.eta,
        PDGIDs.eta_prime,
        PDGIDs.a_0_1450_plus,
        PDGIDs.rho_770_minus,
        PDGIDs.phi,
        PDGIDs.omega,
        PDGIDs.rho_1700_0,
        PDGIDs.a2_1320_minus,
        PDGIDs.omega_3_1670,
        PDGIDs.f_4_2050,
        PDGIDs.f_4_2300,
        PDGIDs.pi_2_1880_0,
        PDGIDs.jpsi,
        PDGIDs.psi_2S,
        PDGIDs.psi_3770,
        PDGIDs.Upsilon_1S,
        PDGIDs.Upsilon_4S,
        PDGIDs.Upsilon_3_2D,
        PDGIDs.h_b_3P,
        PDGIDs.Tcc1_3900_plus,
        PDGIDs.AntiTcc1_3900_minus,
        PDGIDs.Tcc1_3900_0,
        PDGIDs.Tcc1_4430_plus,
        PDGIDs.Tbb1_10610_0,
    )
    _non_unflavoured_mesons = [pid for pid in PDGIDs if pid not in _unflavoured_mesons]
    for pid in _unflavoured_mesons:
        with contextlib.suppress(ParticleNotFound, InvalidParticle):
            assert Particle.from_pdgid(pid).is_unflavoured_meson
    for pid in _non_unflavoured_mesons:
        with contextlib.suppress(ParticleNotFound, InvalidParticle):
            assert not Particle.from_pdgid(pid).is_unflavoured_meson


spin_type_classification = (
    # Gauge bosons
    (23, SpinType.Unknown),  # Z0 - no parity defined for it
    # Leptons aren't assigned a SpinType
    (11, SpinType.NonDefined),  # e-
    # Only mesons are given a SpinType
    # - Pseudo-scalars J^P = 0^-
    (211, SpinType.PseudoScalar),  # pi+
    (310, SpinType.PseudoScalar),  # K_S
    (-421, SpinType.PseudoScalar),  # D0_bar
    # - Scalars J^P = 0^+
    (9000211, SpinType.Scalar),  # a_0(980)+
    (9010221, SpinType.Scalar),  # f_0(980)
    # - Vector J^P = 1^-
    (333, SpinType.Vector),  # phi(1020)
    (443, SpinType.Vector),  # J/psi
    # Axial-vector - J^P = 1^+
    (20213, SpinType.Axial),  # a_1(1260)+
    (20313, SpinType.Axial),  # K_1(1400)0
    (10433, SpinType.Axial),  # D_s1(2536)+
    # Tensor - J^P = 2^+
    (225, SpinType.Tensor),  # f_2(1270)
    (315, SpinType.Tensor),  # K*_2(1430)0
    # Pseudo-tensor - J^P = 2^-
    (10225, SpinType.PseudoTensor),  # eta_2(1645)
    # J > 2 mesons
    (329, SpinType.Unknown),  # K*_4(2045)+
    # Baryons aren't assigned a SpinType
    (2212, SpinType.NonDefined),  # proton
    # Diquarks
    (2101, SpinType.Unknown),  # (ud)(0)
    (-5403, SpinType.Unknown),  # (bc)(1)~
)


@pytest.mark.parametrize(("pid", "stype"), spin_type_classification)
def test_spin_type(pid: int, stype: SpinType) -> None:
    particle = Particle.from_pdgid(pid)

    assert particle.spin_type == stype


checklist_isospin = (
    # Quarks
    (1, Fraction(1, 2)),  # d
    # Gauge bosons
    (22, None),  # photon
    (23, None),  # Z0
    # Leptons
    (11, None),  # e-
    (-12, None),  # nu(e)_bar
    # Mesons
    (211, 1),  # pi+
    (310, Fraction(1, 2)),  # K_S
    (-421, Fraction(1, 2)),  # D0_bar
    (333, 0),  # phi(1020)
    (443, 0),  # J/psi
    (521, Fraction(1, 2)),  # B+
    (531, 0),  # Bs
    # Baryons
    (2212, Fraction(1, 2)),  # proton
    (2214, Fraction(3, 2)),  # Delta+
)


@pytest.mark.parametrize(("pid", "isospin"), checklist_isospin)
def test_isospin(pid: int, isospin: Fraction | None) -> None:
    particle = Particle.from_pdgid(pid)

    assert isospin == particle.I


def test_default_particle() -> None:
    p = Particle.empty()

    assert repr(p) == '<Particle: name="Unknown", pdgid=0, mass=None>'
    assert "Name: Unknown" in p.describe()
    assert p.mass is None
    assert p.width is None
    assert p.spin_type == SpinType.NonDefined
    assert p.programmatic_name == "Unknown"
    assert p.status == Status.NotInPDT


def test_to_list() -> None:
    tbl = Particle.to_list(
        filter_fn=lambda p: (
            p.pdgid.is_meson and p.pdgid.has_strange and p.ctau > 1 * meter  # type: ignore[operator]
        ),
        exclusive_fields=["pdgid", "name"],
    )
    assert tbl == [["pdgid", "name"], [130, "K(L)0"], [321, "K+"], [-321, "K-"]]

    tbl = Particle.to_list(
        filter_fn=lambda p: (
            p.pdgid > 0
            and p.pdgid.is_meson
            and p.pdgid.has_strange
            and p.pdgid.has_charm
        ),
        exclusive_fields=["name"],
        n_rows=2,
    )
    assert ["D(s)+"] in tbl
    assert ["D(s)*+"] in tbl


def test_to_dict() -> None:
    query_as_dict = Particle.to_dict(
        filter_fn=lambda p: p.pdgid.is_lepton and p.charge != 0,
        exclusive_fields=["name", "charge"],
        particle=False,
    )

    assert set(query_as_dict["name"]) == {"e+", "mu+", "tau+", "tau'+"}


def test_to_list_search_terms_without_filter_fn() -> None:
    # Test the search when filter_fn is not given.
    tbl = Particle.to_list(pdg_name="tau", exclusive_fields=["pdgid"])
    # Header row + tau (15) + anti-tau (-15)
    assert len(tbl) == 3
    assert ["pdgid"] in tbl
    assert [15] in tbl
    assert [-15] in tbl


def test_to_list_particle_kwarg_without_filter_fn() -> None:
    # Test that the particle= keyword is not silently ignored when filter_fn is not given.
    tbl = Particle.to_list(particle=True, n_rows=5, exclusive_fields=["pdgid"])
    pdgids = [int(row[0]) for row in tbl[1:]]  # skip header
    assert all(pid > 0 for pid in pdgids)


decfile_style_names = (
    ("s", 3),
    ("anti-b", -5),
    ("anti-K*0", -313),
    ("eta", 221),
    ("eta'", 331),
    ("a_0+", 9000211),
    ("a_00", 9000111),
    ("a_1-", -20213),
    ("a_10", 20113),
    ("f_0", 9010221),
    ("f'_0", 10221),
    ("f_1", 20223),
    ("f'_1", 20333),
    ("f'_2", 335),
    ("h_1", 10223),
    ("h'_1", 10333),
    ("rho+", 213),
    ("rho(2S)0", 100113),
    ("omega", 223),
    ("omega(1650)", 30223),
    ("Delta++", 2224),
    ("Delta+", 2214),
    ("Delta0", 2114),
    ("Delta-", 1114),
    ("D+", 411),
    # ("D'_1+", 10413),
    # ("anti-D'_10", -10423),
    ("D_2*+", 415),
    ("D_s+", 431),
    ("anti-B0", -511),
    ("B+", 521),
    ("B-", -521),
    ("B*+", 523),
    ("B*-", -523),
    ("N(1440)+", 12212),
    ("anti-N(1440)-", -12212),
    ("anti-Lambda_b0", -5122),
    ("Sigma_b+", 5222),
    # ("Sigma_b0", 5212),
    ("Sigma_b-", 5112),
    ("anti-Sigma_b-", -5222),
    # ("anti-Sigma_b0", -5212),
    ("anti-Sigma_b+", -5112),
    ("Sigma_b*+", 5224),
    # ("Sigma_b*0", 5214),
    ("Sigma_b*-", 5114),
    ("anti-Sigma_b*-", -5224),
    # ("anti-Sigma_b*0", -5214),
    ("anti-Sigma_b*+", -5114),
    ("anti-ud_0", -2101),
    ("sd_0", 3101),
)


@pytest.mark.parametrize(("name", "pid"), decfile_style_names)
def test_decfile_style_names(name: str, pid: int) -> None:
    assert Particle.from_evtgen_name(name).pdgid == pid


@pytest.mark.parametrize(("name", "pid"), decfile_style_names)
def test_evtgen_name(name: str, pid: int) -> None:  # noqa: ARG001
    assert Particle.from_evtgen_name(name).evtgen_name == name


@pytest.mark.parametrize(
    ("pdgid1", "pdgid2"),
    [
        pytest.param(2212, 1000010010, id="p"),
        pytest.param(2112, 1000000010, id="n"),
        pytest.param(-2212, -1000010010, id="p~"),
        pytest.param(-2112, -1000000010, id="n~"),
    ],
)
def test_eq_non_unique_pdgids(pdgid1: int, pdgid2: int) -> None:
    """The proton and the neutron have two PDG ID representations. Make sure they still compare equal."""

    p1 = Particle.from_pdgid(pdgid1)
    p2 = Particle.from_pdgid(pdgid2)
    assert p1.pdgid != p2.pdgid
    assert p1 == p2
    assert p2 == p1
    assert hash(p1) == hash(p2)


@pytest.mark.parametrize(
    ("name", "pdgid"),
    [
        pytest.param("p", 2212, id="p"),
        pytest.param("n", 2112, id="n"),
        pytest.param("p~", -2212, id="p~"),
        pytest.param("n~", -2112, id="n~"),
    ],
)
def test_from_name_non_unique_pdgids(name: str, pdgid: int) -> None:
    """
    Test that Particle.from_name works for p and n, returning the preferred quark representation
    rather than the representation as a nucleus.
    """

    p = Particle.from_name(name)
    assert p.name == name
    assert p.pdgid == pdgid


@pytest.mark.parametrize(
    ("name", "pdgid"),
    [
        pytest.param("psi(4040)", 9000443, id="psi(4040)"),
        pytest.param("psi(4160)", 9010443, id="psi(4160)"),
        pytest.param("psi(4415)", 9020443, id="psi(4415)"),
    ],
)
def test_from_name_duplicate_psi_pdgids(name: str, pdgid: int) -> None:
    """
    Test that Particle.from_name works for psi states that appear with both old and new PDG IDs,
    returning the PDG ID that carries the measured mass and width.
    """

    p = Particle.from_name(name)
    assert p.name == name
    assert p.pdgid == pdgid
    assert p.mass is not None


def test_from_name_ambiguous_raises_informative_error() -> None:
    """
    from_name reports matching PDG IDs when a name matches multiple particles.
    """
    import io

    ambiguous_csv = (
        "ID,Mass,MassUpper,MassLower,Width,WidthUpper,WidthLower,"
        "I,G,P,C,Anti,Charge,Rank,Status,Name,Quarks,Latex\n"
        "9900001,-1,-1,-1,-1,-1,-1,5,5,5,5,0,50,0,0,custom_state,,custom\n"
        "9900002,-1,-1,-1,-1,-1,-1,5,5,5,5,0,50,0,0,custom_state,,custom\n"
    )
    try:
        Particle.load_table(io.StringIO(ambiguous_csv), _name="ambiguous_test.csv")
        with pytest.raises(
            ParticleNotFound,
            match=r"Name 'custom_state' matches 2 particles \(9900001, 9900002\); use Particle\.from_pdgid",
        ):
            Particle.from_name("custom_state")
    finally:
        Particle.load_table()  # restore global state


@pytest.mark.parametrize("sign", [1, -1])
def test_particle_hash(sign: int) -> None:
    proton1 = Particle.from_pdgid(sign * 2212)
    proton2 = Particle.from_pdgid(sign * 1000010010)
    neutron1 = Particle.from_pdgid(sign * 2112)
    neutron2 = Particle.from_pdgid(sign * 1000000010)

    s1 = {proton1, neutron1}

    assert proton1 in s1
    assert proton2 in s1
    assert neutron1 in s1
    assert neutron2 in s1

    assert len({proton1, proton2}) == 1
    assert len({neutron1, neutron2}) == 1

    d = {proton1: 5, neutron2: 3}
    assert d[proton2] == 5
    assert d[neutron1] == 3


@pytest.mark.parametrize(
    ("name", "lepton_number"),
    [
        # Leptons
        ("e-", 1),
        ("e+", -1),
        ("nu(e)", 1),
        ("nu(e)~", -1),
        ("mu-", 1),
        ("mu+", -1),
        ("nu(mu)", 1),
        ("nu(mu)~", -1),
        ("tau-", 1),
        ("tau+", -1),
        ("nu(tau)", 1),
        ("nu(tau)~", -1),
        # Non-leptons
        ("gamma", 0),
        ("Z0", 0),
        ("H0", 0),
        ("pi+", 0),
        ("p", 0),
        ("n", 0),
        # SUSY particles (not in the particle table)
        (1000011, 1),  # ~e(L)-
        (-2000013, -1),  # ~mu(R)+
        (1000012, 1),  # ~nu(e)(L)
        (-1000016, -1),  # ~nu(tau)(L)~
        (1000001, 0),  # ~d(L)
        (1000021, 0),  # ~g
        (1000022, 0),  # ~chi(1)0
        # Diquarks
        (-2101, 0),  # anti-ud_0
        (3101, 0),  # sd_0
    ],
)
def test_lepton_number(name: str | int, lepton_number: int) -> None:
    assert _particle(name).lepton_number == lepton_number


def test_lepton_number_all_sm_leptons() -> None:
    for p in Particle.findall(lambda p: p.pdgid.is_lepton and p > 0):
        assert p.lepton_number == +1
    for p in Particle.findall(lambda p: p.pdgid.is_lepton and p < 0):
        assert p.lepton_number == -1
    for p in Particle.findall(lambda p: not p.pdgid.is_lepton):
        assert p.lepton_number == 0


@pytest.mark.parametrize(
    ("name", "baryon_number"),
    [
        # Quarks
        ("d", Fraction(1, 3)),
        ("d~", Fraction(-1, 3)),
        ("u", Fraction(1, 3)),
        ("u~", Fraction(-1, 3)),
        ("s", Fraction(1, 3)),
        ("s~", Fraction(-1, 3)),
        ("c", Fraction(1, 3)),
        ("c~", Fraction(-1, 3)),
        ("b", Fraction(1, 3)),
        ("b~", Fraction(-1, 3)),
        ("t", Fraction(1, 3)),
        ("t~", Fraction(-1, 3)),
        # Baryons
        ("p", 1),
        ("p~", -1),
        ("n", 1),
        ("n~", -1),
        ("Lambda", 1),
        ("Lambda~", -1),
        ("Sigma+", 1),
        ("Sigma~-", -1),
        ("Lambda(c)+", 1),
        ("Lambda(c)~-", -1),
        # Nuclei
        ("D2", 2),
        ("D2~", -2),
        ("He4", 4),
        ("He4~", -4),
        # Other particles
        ("pi+", 0),
        ("pi0", 0),
        ("K+", 0),
        ("e-", 0),
        ("gamma", 0),
        ("Z0", 0),
        ("H0", 0),
        # SUSY particles (not in the particle table)
        (1000001, Fraction(1, 3)),  # ~d(L)
        (-2000006, Fraction(-1, 3)),  # ~t(R)~
        (1000011, 0),  # ~e(L)-
        (1000021, 0),  # ~g
        (1000024, 0),  # ~chi(1)+
        # Diquarks
        ("(ud)(0)", Fraction(2, 3)),
        ("(ud)(0)~", Fraction(-2, 3)),
        ("(sd)(0)", Fraction(2, 3)),
        ("(bb)(1)~", Fraction(-2, 3)),
    ],
)
def test_baryon_number(name: str | int, baryon_number: int | Fraction) -> None:
    assert _particle(name).baryon_number == baryon_number


def test_baryon_number_all_baryons() -> None:
    for p in Particle.findall(lambda p: p.pdgid.is_baryon and p > 0):
        assert p.baryon_number == +1
    for p in Particle.findall(lambda p: p.pdgid.is_baryon and p < 0):
        assert p.baryon_number == -1
    for p in Particle.findall(lambda p: p.pdgid.is_meson):
        assert p.baryon_number == 0


@pytest.mark.parametrize(
    ("name", "r_parity"),
    [
        # Leptons
        ("e-", 1),
        ("e+", 1),
        ("nu(e)", 1),
        ("mu-", 1),
        ("tau-", 1),
        # Bosons
        ("g", 1),
        ("gamma", 1),
        ("Z0", 1),
        ("W+", 1),
        ("H0", 1),
        # Mesons
        ("pi+", 1),
        ("pi0", 1),
        ("K+", 1),
        ("J/psi(1S)", 1),
        # Baryons
        ("p", 1),
        ("n", 1),
        ("Lambda", 1),
        # SUSY particles (not in the particle table)
        (1000001, -1),  # ~d(L)
        (-2000006, -1),  # ~t(R)~
        (1000011, -1),  # ~e(L)-
        (-2000013, -1),  # ~mu(R)+
        (1000012, -1),  # ~nu(e)(L)
        (1000021, -1),  # ~g
        (1000022, -1),  # ~chi(1)0
        (1000024, -1),  # ~chi(1)+
        (1000039, -1),  # ~G
    ],
)
def test_r_parity(name: str | int, r_parity: int) -> None:
    assert _particle(name).r_parity == r_parity


def test_r_parity_all_sm_particles() -> None:
    for p in Particle.findall():
        if p.pdgid.J is not None and not p.pdgid.is_SUSY:
            assert p.r_parity == 1


@pytest.mark.parametrize(
    ("name", "strangeness"),
    [
        ("s", -1),
        ("s~", 1),
        ("u", 0),
        ("d", 0),
        ("c", 0),
        ("b", 0),
        ("K+", 1),
        ("K0", 1),
        ("K-", -1),
        ("K(L)0", 0),
        ("K(S)0", 0),
        ("Lambda", -1),
        ("Lambda~", 1),
        ("p", 0),
        ("n", 0),
        ("pi+", 0),
        ("pi0", 0),
        ("D+", 0),
        ("D0", 0),
        # SUSY particles (not in the particle table)
        (1000003, -1),  # ~s(L)
        (-2000003, 1),  # ~s(R)~
        (1000001, 0),  # ~d(L)
        (1000011, 0),  # ~e(L)-
        (1000021, 0),  # ~g
        # Diquarks
        ("(ud)(0)", 0),
        ("(ud)(0)~", 0),
        ("(sd)(0)", -1),
        ("(bc)(0)", 0),
    ],
)
def test_strangeness(name: str | int, strangeness: int) -> None:
    assert _particle(name).strangeness == strangeness


@pytest.mark.parametrize(
    ("name", "charmness"),
    [
        ("c", 1),
        ("c~", -1),
        ("d", 0),
        ("u", 0),
        ("s", 0),
        ("b", 0),
        ("pi+", 0),
        ("D+", 1),
        ("D0", 1),
        ("D(s)+", 1),
        ("D-", -1),
        ("D~0", -1),
        ("K+", 0),
        ("Lambda", 0),
        ("Lambda(c)+", 1),
        ("p", 0),
        ("B0", 0),
        # SUSY particles (not in the particle table)
        (2000004, 1),  # ~c(R)
        (-1000004, -1),  # ~c(L)~
        (1000003, 0),  # ~s(L)
        (1000022, 0),  # ~chi(1)0
        # Diquarks
        ("(ud)(0)", 0),
        ("(ud)(0)~", 0),
        ("(sd)(0)", 0),
        ("(bc)(0)", 1),
    ],
)
def test_charmness(name: str | int, charmness: int) -> None:
    assert _particle(name).charmness == charmness


@pytest.mark.parametrize(
    ("name", "bottomness"),
    [
        ("b~", 1),
        ("b", -1),
        ("d", 0),
        ("u", 0),
        ("s", 0),
        ("c", 0),
        ("B0", 1),
        ("B+", 1),
        ("B(s)0", 1),
        ("B~0", -1),
        ("B-", -1),
        ("D+", 0),
        ("K+", 0),
        ("Lambda", 0),
        ("p", 0),
        ("pi+", 0),
        # SUSY particles (not in the particle table)
        (1000005, -1),  # ~b(1)
        (-2000005, 1),  # ~b(2)~
        (1000021, 0),  # ~g
        # Diquarks
        ("(ud)(0)", 0),
        ("(ud)(0)~", 0),
        ("(sd)(0)", 0),
        ("(bc)(0)", -1),
    ],
)
def test_bottomness(name: str | int, bottomness: int) -> None:
    assert _particle(name).bottomness == bottomness


@pytest.mark.parametrize(
    ("name", "topness"),
    [
        ("t", 1),
        ("t~", -1),
        ("d", 0),
        ("u", 0),
        ("s", 0),
        ("c", 0),
        ("b", 0),
        ("pi+", 0),
        ("K+", 0),
        ("D+", 0),
        ("B0", 0),
        ("p", 0),
        # SUSY particles (not in the particle table)
        (2000006, 1),  # ~t(2)
        (-1000006, -1),  # ~t(1)~
        (1000024, 0),  # ~chi(1)+
        # Diquarks
        ("(ud)(0)", 0),
        ("(ud)(0)~", 0),
        ("(sd)(0)", 0),
        ("(bc)(0)", 0),
    ],
)
def test_topness(name: str | int, topness: int) -> None:
    assert _particle(name).topness == topness


@pytest.mark.parametrize(
    ("name", "hypercharge"),
    [
        # Quarks
        ("u", Fraction(1, 3)),
        ("s", Fraction(-2, 3)),
        ("c", Fraction(4, 3)),
        # Mesons
        ("pi+", 0),
        ("pi0", 0),
        ("K+", 1),
        ("K0", 1),
        ("D+", 1),
        ("D0", 1),
        ("D(s)+", 2),
        ("B0", 1),
        ("B+", 1),
        ("B(s)0", 0),
        # Baryons
        ("p", 1),
        ("n", 1),
        ("Lambda", 0),
        ("Sigma+", 0),
        # Diquarks
        ("(ud)(0)", Fraction(2, 3)),
        ("(ud)(0)~", Fraction(-2, 3)),
        ("(sd)(0)", Fraction(-1, 3)),
        ("(bc)(0)", Fraction(2, 3)),
    ],
)
def test_hypercharge(name: str, hypercharge: int | Fraction) -> None:
    assert Particle.from_name(name).hypercharge == hypercharge


@pytest.mark.parametrize(
    ("name", "expected_i3_over_two"),
    [
        # Mesons
        ("pi+", 1),
        ("pi0", 0),
        ("pi-", -1),
        ("K+", Fraction(1, 2)),
        ("K0", Fraction(-1, 2)),
        # Baryons
        ("p", Fraction(1, 2)),
        ("n", Fraction(-1, 2)),
        ("Lambda", 0),
        ("Sigma+", 1),
    ],
)
def test_gell_mann_nishijima(name: str, expected_i3_over_two: int | Fraction) -> None:
    """Test the Gell-Mann–Nishijima formula relating charge to isospin and hypercharge."""
    p = Particle.from_name(name)
    Y = p.hypercharge
    Q = p.charge
    if Q is None:
        pytest.skip(f"Particle {p.name} has no charge")
    i3 = Q - Y / 2
    assert i3 == expected_i3_over_two


def test_gell_mann_nishijima_database_consistency() -> None:
    """Verify the Gell-Mann–Nishijima formula relating charge to isospin and hypercharge for all particles in the database."""
    violations: list[tuple[Particle, Fraction, Fraction, Fraction, Fraction]] = []
    n_checked = 0
    for p in Particle.all():
        if re.match(r"\([udscb]{2}\)~?", p.name):
            continue
        if p.charge is None or p.I is None:
            continue
        n_checked += 1
        Q = Fraction(p.charge)
        Y = Fraction(p.hypercharge)
        computed_i3 = Q - Y / 2
        if abs(computed_i3) > p.I + 1e-6:
            I = Fraction(p.I)
            violations.append((p, Q, Y, I, computed_i3))

    if violations:
        violation_lines = [
            f"  {p.name!r} ({int(p.pdgid)}): Q={Q}, Y={Y}, I={I}, computed Iz={i3:+} (exceeds |I|={I})"
            for p, Q, Y, I, i3 in violations
        ]
        pytest.fail(
            f"\nFound {len(violations)} violations in {n_checked} checked particles:\n"
            + "\n".join(violation_lines)
        )
