# Copyright (c) 2018-2026, Eduardo Rodrigues and Henry Schreiner.
#
# Distributed under the 3-clause BSD license, see accompanying file LICENSE
# or https://github.com/scikit-hep/particle for details.

"""
The Particle Data Group (PDG) defines the standard particle identification numbering scheme
in the form of a signed 7-digit number ``+/- n nr nL nq1 nq2 nq3 nJ``.

The scheme encodes information about the particle's spin, flavor content, and internal quantum numbers.

PDG IDs with more than 7 digits exist to extend beyond "common particles":

- Exotic hadron states, tetraquarks and pentaquarks, use a 9-digit extension.
- Nuclear and hyper-nuclear states use a distinct 10-digit scheme.
- Q-balls use a 9-digit extension.

The definite reference is the PDG document "Monte Carlo Particle Numbering Scheme".

This module provides the following:

- A pythonic version of the functions defined in HepPID and HepPDT,
  which work with PDG particle identification codes (PDG IDs).
- A few other functions extending the functionality of the HepXXX code.

References
----------

- PDG document "Monte Carlo Particle Numbering Scheme".
- HepPDT and HepPID versions 3.04.01.
"""

from __future__ import annotations

__lazy_modules__ = {"fractions"}

from enum import IntEnum
from fractions import Fraction
from typing import SupportsInt

PDGID_TYPE = SupportsInt


class Location(IntEnum):
    """
    Represents the location digit in the PDG numbering scheme, which provides a convenient index into the PID.
    """

    Nj = 1
    Nq3 = 2
    Nq2 = 3
    Nq1 = 4
    Nl = 5
    Nr = 6
    N = 7
    N8 = 8
    N9 = 9
    N10 = 10


# Maps fundamental PDG ID (1..100) to 3*charge.  Index i corresponds to fundamental ID i+1.
_CH100: tuple[int, ...] = (
    -1,
    2,
    -1,
    2,
    -1,
    2,
    -1,
    2,
    0,
    0,
    -3,
    0,
    -3,
    0,
    -3,
    0,
    -3,
    0,
    0,
    0,
    0,
    0,
    0,
    3,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    3,
    0,
    0,
    3,
    0,
    0,
    0,
    0,
    -1,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    6,
    3,
    6,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
)

# PDG IDs that are their own CP conjugate (self-conjugate fundamental particles).
_CP_CONJUGATES: frozenset[int] = frozenset({21, 22, 23, 25, 32, 33, 35, 36, 39, 40, 43})

# Fundamental IDs that are not assigned to any particle.
_UNASSIGNED: frozenset[int] = frozenset(
    {9, 10, 19, 20} | set(range(26, 32)) | set(range(45, 80))
)


def is_valid(pdgid: PDGID_TYPE) -> bool:
    """Is it a valid PDG ID?"""
    if is_gauge_boson_or_higgs(pdgid):  # test first since quickest check
        return True
    if _fundamental_id(pdgid) != 0:  # function always returns a number >= 0
        return True
    if is_meson(pdgid):
        return True
    if is_baryon(pdgid):
        return True
    if is_SUSY(pdgid):
        return True
    if is_Rhadron(pdgid):
        return True
    if is_dyon(pdgid):
        return True
    if is_diquark(pdgid):
        return True
    if is_generator_specific(pdgid):
        return True
    if is_technicolor(pdgid):
        return True
    if is_excited_quark_or_lepton(pdgid):
        return True
    if _extra_bits(pdgid) > 0:
        # No needed to invoke is_tetraquark or is_pentaquark explicitly
        # since they are mesons or baryons, respectively,
        # hence have already been dealt with above
        return is_Qball(pdgid) or is_nucleus(pdgid)
    return False


def abspid(pdgid: PDGID_TYPE) -> int:
    """Returns the absolute value of the PDG ID."""
    return abs(int(pdgid))


def is_quark(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a quark?

    Standard Model and fourth-generation quarks are included, but not excited (composite) quarks.

    Codes 1-8 are reserved for Standard Model or fourth-generation quarks,
    and exclude codes for excited, i.e. composite, quarks (see ``is_excited_quark_or_lepton``).
    """
    return 1 <= abspid(pdgid) <= 8


def is_sm_quark(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a Standard Model quark?

    Fourth-generation quarks are not included.

    Codes 1-8 are reserved for Standard Model (SM) or fourth-generation quarks,
    and exclude codes for excited, i.e. composite, quarks (see ``is_excited_quark_or_lepton``),
    but only the codes 1-6 actually correspond to SM quarks.
    """
    return 1 <= abspid(pdgid) <= 6


def is_lepton(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a lepton?

    Standard Model and fourth-generation leptons are included, but not excited (composite) leptons.

    Codes 11-18 are reserved for Standard Model or fourth-generation leptons,
    and exclude codes for excited, i.e. composite, leptons (see ``is_excited_quark_or_lepton``).
    """
    return 11 <= abspid(pdgid) <= 18


def is_sm_lepton(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a Standard Model lepton?

    Fourth-generation leptons are not included.

    Codes 11-18 are reserved for Standard Model (SM) or fourth-generation leptons,
    and exclude codes for excited, i.e. composite, leptons (see ``is_excited_quark_or_lepton``),
    but only the codes 11-16 actually correspond to SM leptons.
    """
    return 11 <= abspid(pdgid) <= 16


def is_hadron(pdgid: PDGID_TYPE) -> bool:
    """Does this PDG ID correspond to a hadron?"""
    # Special case of proton and neutron:
    # needs to be checked first since _extra_bits(pdgid) > 0 for nuclei
    if abs(int(pdgid)) in {1000000010, 1000010010}:
        return True
    # Tetraquarks and pentaquarks are meson and baryons, respectively, hence hadrons,
    # albeit with extra digits beyond the standard 7-digit scheme.
    # Catch them early, even if is_meson and is_baryon would cover as well
    if _extra_bits(pdgid) > 0:
        return is_tetraquark(pdgid) or is_pentaquark(pdgid)
    if is_meson(pdgid):
        return True
    if is_baryon(pdgid):
        return True
    return bool(is_Rhadron(pdgid))


def is_meson(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a meson?

    In the standard 7-digit number ``+/- n nr nL nq1 nq2 nq3 nJ``
    the quark numbers nq1 to nq3 specify the quark content
    while nJ = 2J + 1 gives the spin.
    Mesons have nq1=0 and nq2 >= nq3 (except the K_L).

    Tetraquarks are also mesons but use a different,
    9-digit extension of the standard scheme, see `is_tetraquark`.
    They require special treatment.
    """
    # Tetraquarks are mesons, albeit with extra digits beyond the standard 7-digit scheme.
    # Catch them early.
    if _extra_bits(pdgid) > 0:
        return is_tetraquark(pdgid)
    aid = abspid(pdgid)
    if aid <= 100:
        return False
    if 0 < int(_fundamental_id(pdgid)) <= 100:
        return False
    # Special IDs - K(L)0, ???, K(S)0
    if aid in {130, 210, 310}:
        return True
    # Special IDs - B(L)0, B(sL)0, B(H)0, B(sH)0
    if aid in {150, 350, 510, 530}:
        return True
    # Special particles - reggeon, pomeron, odderon
    if int(pdgid) in {110, 990, 9990}:
        return True
    # Generator-specific "particles" for GEANT tracking purposes
    if aid in {998, 999}:
        return False
    if (
        _digit(pdgid, Location.Nj) > 0
        and _digit(pdgid, Location.Nq3) > 0
        and _digit(pdgid, Location.Nq2) > 0
        and _digit(pdgid, Location.Nq1) == 0
    ):
        # check for illegal antiparticles - K(L)0 is the only exception but is taken into account above
        return (
            _digit(pdgid, Location.Nq2) > _digit(pdgid, Location.Nq3)
            if int(pdgid) < 0
            else _digit(pdgid, Location.Nq2) >= _digit(pdgid, Location.Nq3)
        )

    return False


def is_baryon(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a baryon?

    In the 7-digit number ``+/- n nr nL nq1 nq2 nq3 nJ``
    the quark numbers nq1 to nq3 specify the quark content
    while nJ = 2J + 1 gives the spin.

    Pentaquarks are also mesons but use a different,
    9-digit extension of the standard scheme, see `is_pentaquark`.
    They require special treatment.
    """
    aid = abspid(pdgid)
    if aid <= 100:
        return False
    # Special case of proton and neutron:
    # needs to be checked first since _extra_bits(pdgid) > 0 for nuclei
    if aid in {1000000010, 1000010010}:
        return True

    # Pentaquarks are baryons, albeit with extra digits beyond the standard 7-digit scheme.
    # Catch them early.
    if _extra_bits(pdgid) > 0:
        return is_pentaquark(pdgid)

    if 0 < _fundamental_id(pdgid) <= 100:
        return False

    # Old codes for diffractive p and n (MC usage)
    if aid in {2110, 2210}:
        return True

    return (
        _digit(pdgid, Location.Nj) > 0
        and _digit(pdgid, Location.Nq3) > 0
        and _digit(pdgid, Location.Nq2) > 0
        and _digit(pdgid, Location.Nq1) > 0
    )


def is_diquark(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a diquark?

    Diquark IDs have 4-digit numbers ``+/- nq1 nq2 nq3 nJ``
    with nq1 >= nq2 and nq3 = 0.

    The quark numbers nq1 to nq3 specify the quark content
    while nJ = 2J + 1 gives the spin.
    """
    if _extra_bits(pdgid) > 0:
        return False
    if abspid(pdgid) <= 100:
        return False
    if 0 < int(_fundamental_id(pdgid)) <= 100:
        return False
    return (
        _digit(pdgid, Location.Nj) > 0
        and _digit(pdgid, Location.Nq3) == 0
        and _digit(pdgid, Location.Nq2) > 0
        and _digit(pdgid, Location.Nq1) > 0
    )


def is_nucleus(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a nuclear or hyper-nuclear state?

    Nuclear and hyper-nuclear states use a distinct
    10-digit scheme ``+/- 10LZZZAAAI``, where:
    AAA is A, the total baryon number of protons + neutrons + Lambda baryons;
    ZZZ is Z, the total charge as given by the number of protons;
    L is the total number of strange quarks;
    I is the isomer number, with I = 0 corresponding to the ground state
    and I > 0 to excitations.
    """
    # A proton can be a Hydrogen nucleus
    # A neutron can be considered as a nucleus when given the PDG ID 1000000010,
    # hence consistency demands that is_nucleus(neutron) is True
    if abspid(pdgid) in {2112, 2212}:
        return True
    if _digit(pdgid, Location.N10) == 1 and _digit(pdgid, Location.N9) == 0:
        # Charge should always be less than or equal to the baryon number
        A_pdgid = A(pdgid)
        Z_pdgid = Z(pdgid)

        # At this point neither A_pdgid nor Z_pdgid can be None,
        # see the definitions of the A and Z functions
        if not (A_pdgid is None or Z_pdgid is None) and (A_pdgid >= abs(Z_pdgid)):
            return True
    return False


def is_tetraquark(pdgid: PDGID_TYPE) -> bool:
    """
    Does the PDG ID correspond to a tetraquark?

    Tetraquark IDs are of the form ``+/- 1 nr nL nq1 nq2 0 nq3 nq4 nJ``,
    using a 9-digit extension of the standard scheme.

    For the particle q1 q2 is a diquark and q3bar q4bar an antidiquark,
    sorted such that nq1 >= nq2, nq3 >= nq4, nq1 >= nq3,
    and nq2 >= nq4 if nq1 = nq3.
    For the antiparticle, given with a negative sign, q1bar q2bar is an antidiquark
    and q3 q4 a diquark, with the same sorting except that either nq1 > nq3 or nq2 > nq4
    (so that flavour-diagonal states are particles).
    The nr and nL numbers do not have physical meaning;
    instead, they are used as a two-digit indexing, from 00 to 99
    and incrementing with new additions.
    As for the standard scheme, nJ = 2J + 1 gives the spin.
    """
    if _digit(pdgid, Location.N10) != 0 or _digit(pdgid, Location.N9) != 1:
        return False
    if _digit(pdgid, Location.Nj) == 0:
        return False
    if _digit(pdgid, Location.Nq1) != 0:  # location 4
        return False

    # In the 9-digit number the quark digits nq1 to nq4
    # sit at positions 6 to 5 and 3 to 2, hence locations Nr-Nl and Nq2-Nq3.
    nq1 = _digit(pdgid, Location.Nr)
    nq2 = _digit(pdgid, Location.Nl)
    nq3 = _digit(pdgid, Location.Nq2)
    nq4 = _digit(pdgid, Location.Nq3)
    if 0 in {nq1, nq2, nq3, nq4}:
        return False

    if not (nq1 >= nq2 and nq3 >= nq4):
        return False

    if nq1 > nq3 or nq2 > nq4:
        return True
    return nq1 == nq3 and nq2 == nq4


def is_pentaquark(pdgid: PDGID_TYPE) -> bool:
    """
    Does the PDG ID correspond to a pentaquark?

    Pentaquark IDs are of the form ``+/- 1 nr nL nq1 nq2 nq3 nq4 nq5 nJ``,
    using a 9-digit extension of the standard scheme.

    For the particle the numbers nq1 to nq4 are quarks and nq5 an antiquark,
    while the opposite holds for an antiparticle, which is given with a negative sign.
    Sorting follows nq1 >= nq2 >= nq3 >= nq4.
    The nr and nL numbers do not have physical meaning;
    instead, they are used as a two-digit indexing, from 00 to 99
    and incrementing with new additions.
    As for the standard scheme, nJ = 2J + 1 gives the spin.
    """
    if _digit(pdgid, Location.N10) != 0 or _digit(pdgid, Location.N9) != 1:
        return False
    if _digit(pdgid, Location.Nj) == 0:
        return False

    # In the 9-digit number the quark digits nq1 to nq5
    # sit at positions 6 to 2, hence locations Nr to Nq3.
    nq = [
        _digit(pdgid, loc)
        for loc in (Location.Nr, Location.Nl, Location.Nq1, Location.Nq2, Location.Nq3)
    ]
    if any(q == 0 for q in nq):
        return False

    return nq[0] >= nq[1] >= nq[2] >= nq[3]  # nq1 >= nq2 >= nq3 >= nq4


def is_gauge_boson_or_higgs(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a gauge boson or a Higgs?

    Codes 21-30 are reserved for the Standard Model gauge bosons and the Higgs.
    The graviton and the boson content of a two-Higgs-doublet scenario
    and of additional SU(2)xU(1) groups are found in the range 31-40.
    """
    return 21 <= abspid(pdgid) <= 40


def is_sm_gauge_boson_or_higgs(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a Standard Model (SM) gauge boson or Higgs?

    Codes 21-30 are reserved for the SM gauge and Higgs bosons,
    but only the codes 21-25 actually correspond to SM particles.
    """
    if abspid(pdgid) == 24:  # W is the only SM gauge boson not its antiparticle
        return True

    return 21 <= int(pdgid) <= 25


def is_generator_specific(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to internal, generator-specific pseudoparticles or concepts?

    Codes 81-100 are reserved for internal, generator-specific pseudoparticles and concepts
    not corresponding to physical states.
    Codes 901-930, 1901-1930, 2901-2930, and 3901-393
    are for additional components of Standard Model parton distribution functions,
    where the latter three ranges are intended to distinguish
    left/right/longitudinal components.
    Codes 998 and 999 are reserved for GEANT tracking purposes.
    """
    aid = abspid(pdgid)
    if 81 <= aid <= 100:
        return True
    if 901 <= aid <= 930:
        return True
    if 1901 <= aid <= 1930:
        return True
    if 2901 <= aid <= 2930:
        return True
    if 3901 <= aid <= 3930:
        return True
    if aid in {998, 999}:
        return True
    if aid in {20022, 480000000}:  # Special cases of opticalphoton and geantino
        return True
    return False


def is_special_particle(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a special particle?

    Special particle in the sense of the classification in the PDG MC particle numbering scheme document,
    hence the graviton, the DM (S = 0, 1/2, 1) particles, the reggeons (reggeon, pomeron and odderon),
    and all generator-specific pseudo-particles and concepts, see ``is_generator_specific``.
    """
    return pdgid in {39, 41, 42, 51, 52, 53, 110, 990, 9990} or is_generator_specific(
        pdgid
    )


def is_Rhadron(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to an R-hadron?

    An R-hadron is of the form ``10abcdj``, ``100abcj``, or ``1000abj``,
    where j = 2J + 1 gives the spin; b, c, and d are quarks or gluons;
    and a (the digit following the zero's) is a SUSY particle.
    """
    if _extra_bits(pdgid) > 0:
        return False
    if _digit(pdgid, Location.N) != 1:
        return False
    if _digit(pdgid, Location.Nr) != 0:
        return False
    if is_SUSY(pdgid):
        return False
    # All R-hadrons have at least 3 core digits
    return (
        _digit(pdgid, Location.Nq2) != 0
        and _digit(pdgid, Location.Nq3) != 0
        and _digit(pdgid, Location.Nj) != 0
    )


def is_Qball(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a Q-ball or any exotic particle with electric charge beyond the qqq scheme?

    Ad-hoc numbering for such particles is ``+/- 100XXXY0``, where XXX.Y is the charge.
    """
    if _extra_bits(pdgid) != 1:
        return False
    if _digit(pdgid, Location.N) != 0:
        return False
    if _digit(pdgid, Location.Nr) != 0:
        return False
    if (abspid(pdgid) // 10) % 10000 == 0:
        return False
    return _digit(pdgid, Location.Nj) == 0


def is_dyon(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a Dyon, a magnetic monopole?

    Magnetic monopoles and Dyons are assumed to have one unit of Dirac monopole charge
    and a variable integer number ``nq1 nq2 nq3`` units of electric charge
    in the 7-digit number scheme ``+/- n nr nL nq1 nq2 nq3 nJ``.

    Codes ``4 1 1 nq1 nq2 nq3 0`` are used when the magnetic and electrical charge sign agree
    and ``4 1 2 nq1 nq2 nq3 0`` when they disagree,
    with the overall sign of the particle set by the magnetic charge.
    For now, no spin information is provided.
    """
    if _extra_bits(pdgid) > 0:
        return False
    if _digit(pdgid, Location.N) != 4:
        return False
    if _digit(pdgid, Location.Nr) != 1:
        return False
    if _digit(pdgid, Location.Nl) not in {1, 2}:
        return False
    if _digit(pdgid, Location.Nq3) == 0:
        return False
    return _digit(pdgid, Location.Nj) == 0


def is_SUSY(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a SUSY particle?

    Fundamental SUSY particles have N = 1 or 2.
    """
    if _extra_bits(pdgid) > 0:
        return False
    if _digit(pdgid, Location.N) not in {1, 2}:
        return False
    if _digit(pdgid, Location.Nr) != 0:
        return False
    return _fundamental_id(pdgid) != 0


def is_squark(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a squark?

    Squarks are the SUSY partners of the Standard Model quarks,
    i.e. fundamental SUSY particles with fundamental ID 1-6.
    """
    return is_SUSY(pdgid) and 1 <= _fundamental_id(pdgid) <= 6


def is_slepton(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a slepton?

    Sleptons (including sneutrinos) are the SUSY partners of the Standard Model
    leptons, i.e. fundamental SUSY particles with fundamental ID 11-16.
    """
    return is_SUSY(pdgid) and 11 <= _fundamental_id(pdgid) <= 16


def is_technicolor(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to a Technicolor state?

    Technicolor states have n = 3
    in the 7-digit number ``+/- n nr nL nq1 nq2 nq3 nJ``.
    """
    if _extra_bits(pdgid) > 0:
        return False
    return _digit(pdgid, Location.N) == 3


def is_excited_quark_or_lepton(pdgid: PDGID_TYPE) -> bool:
    """
    Does this PDG ID correspond to an excited (composite) quark or lepton?

    Excited (composite) quarks and leptons have n = 4 and nr = 0,
    in the 7-digit number ``+/- n nr nL nq1 nq2 nq3 nJ``.
    hence numbers of the form ``+/- 4 0 nL nq1 nq2 nq3 nJ``.
    """
    if _extra_bits(pdgid) > 0:
        return False
    if _fundamental_id(pdgid) == 0:
        return False
    return _digit(pdgid, Location.N) == 4 and _digit(pdgid, Location.Nr) == 0


def has_down(pdgid: PDGID_TYPE) -> bool:
    """Does this particle contain a down quark?"""
    return _has_quark_q(pdgid, 1)


def has_up(pdgid: PDGID_TYPE) -> bool:
    """Does this particle contain an up quark?"""
    return _has_quark_q(pdgid, 2)


def has_strange(pdgid: PDGID_TYPE) -> bool:
    """Does this particle contain a strange quark?"""
    return _has_quark_q(pdgid, 3)


def has_charm(pdgid: PDGID_TYPE) -> bool:
    """Does this particle contain a charm quark?"""
    return _has_quark_q(pdgid, 4)


def has_bottom(pdgid: PDGID_TYPE) -> bool:
    """Does this particle contain a bottom quark?"""
    return _has_quark_q(pdgid, 5)


def has_top(pdgid: PDGID_TYPE) -> bool:
    """Does this particle contain a top quark?"""
    return _has_quark_q(pdgid, 6)


def has_fundamental_anti(pdgid: PDGID_TYPE) -> bool:
    """
    If this is a fundamental particle, does it have a valid antiparticle?

    Notes
    -----
    Based on the current list of defined particles/concepts
    in the PDG Monte Carlo Particle Numbering Scheme document.
    """
    fid = _fundamental_id(pdgid)  # always a positive integer

    # Check generator-specific PDGIDs
    if 81 <= fid <= 100:
        return fid in {82, 84, 85, 86, 87}

    # Check PDGIDs from 1 to 79
    if (1 <= fid <= 79) and fid not in _CP_CONJUGATES:
        return fid not in _UNASSIGNED

    return False


def charge(pdgid: PDGID_TYPE) -> Fraction | None:
    """Returns the charge."""

    three_charge_pdgid = three_charge(pdgid)
    if three_charge_pdgid is None:
        return None
    if not is_Qball(pdgid):
        return Fraction(three_charge_pdgid, 3)
    return Fraction(three_charge_pdgid, 30)


def three_charge(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns 3 times the charge.

    None is returned if the PDGID is not valid.
    """
    if not is_valid(pdgid):
        return None

    aid = abspid(pdgid)
    charge = None  # pylint: disable=redefined-outer-name
    q1 = _digit(pdgid, Location.Nq1)
    q2 = _digit(pdgid, Location.Nq2)
    q3 = _digit(pdgid, Location.Nq3)
    sid = _fundamental_id(pdgid)

    if _extra_bits(pdgid) > 0:
        if is_pentaquark(pdgid):
            # In the 9-digit number the quark digits nq1 to nq5
            # # sit at positions 6 to 2, hence locations Nr to Nq3.
            charge = (
                sum(
                    _CH100[_digit(pdgid, loc) - 1]
                    for loc in (Location.Nr, Location.Nl, Location.Nq1, Location.Nq2)
                )
                - _CH100[_digit(pdgid, Location.Nq3) - 1]
            )
        elif is_tetraquark(pdgid):
            # In the 9-digit number the quark digits nq1 to nq4
            # # sit at positions 6 to 5 and 3 to 2, hence locations Nr-Nl and Nq2-Nq3.
            charge = (
                _CH100[_digit(pdgid, Location.Nr) - 1]
                + _CH100[_digit(pdgid, Location.Nl) - 1]
                - _CH100[_digit(pdgid, Location.Nq2) - 1]
                - _CH100[_digit(pdgid, Location.Nq3) - 1]
            )
        elif is_nucleus(pdgid):  # ion
            Z_pdgid = Z(pdgid)
            return None if Z_pdgid is None else 3 * Z_pdgid
        elif is_Qball(pdgid):  # Qball
            charge = 3 * ((aid // 10) % 10000)
        else:  # this should never be reached in the present numbering scheme
            return None  # since extra bits exist only for Q-balls and nuclei
    elif is_dyon(pdgid):  # Dyon
        charge = 3 * ((aid // 10) % 1000)
        # this is half right
        # the charge sign will be changed below if pid < 0
        if _digit(pdgid, Location.Nl) == 2:
            charge = -charge
    elif 0 < sid <= 100:  # use table
        charge = _CH100[sid - 1]
        if aid in {1000017, 1000018, 1000034, 1000052, 1000053, 1000054}:
            charge = 0
        if aid in {5100061, 5100062}:
            charge = 6
    elif _digit(pdgid, Location.Nj) == 0:  # KL, KS, or undefined
        return 0
    elif q1 == 0 or (is_Rhadron(pdgid) and q1 == 9):  # mesons
        if q2 in {3, 5}:
            charge = _CH100[q3 - 1] - _CH100[q2 - 1]
        else:
            charge = _CH100[q2 - 1] - _CH100[q3 - 1]
    elif q3 == 0:  # diquarks
        charge = _CH100[q2 - 1] + _CH100[q1 - 1]
    elif is_baryon(pdgid) or (
        is_Rhadron(pdgid) and _digit(pdgid, Location.Nl) == 9
    ):  # baryons
        charge = _CH100[q3 - 1] + _CH100[q2 - 1] + _CH100[q1 - 1]

    if charge is not None and int(pdgid) < 0:
        charge = -charge
    return charge


def j_spin(pdgid: PDGID_TYPE) -> int | None:
    """Returns the total spin as 2J+1."""
    if not is_valid(pdgid):
        return None
    if _fundamental_id(pdgid) > 0:
        fund = _fundamental_id(pdgid)
        if is_SUSY(pdgid):  # susy particles
            if 0 < fund < 17:
                return 1
            if 21 <= fund < 38:
                return 2
            if fund == 39:
                return 4
        else:  # other particles
            if 0 < fund < 7:  # 4th generation quarks not dealt with !
                return 2
            if (
                fund == 9
            ):  # Alternative ID for the gluon in codes for glueballs to allow a notation in close analogy with that of hadrons
                return 3
            if 10 < fund < 17:  # 4th generation leptons not dealt with !
                return 2
            if 20 < fund < 25:
                return 3
            if fund == 25:
                return 1
            return None
    if abs(int(pdgid)) in {1000000010, 1000010010}:  # neutron, proton
        return 2
    if _extra_bits(pdgid) > 0:
        # Deal with tetraquarks and pentaquarks
        if is_tetraquark(pdgid) or is_pentaquark(pdgid):
            return abspid(pdgid) % 10

        return None
    if pdgid in {130, 310}:
        return 1  # Special cases of the KS and KL !
    return abspid(pdgid) % 10


def J(pdgid: PDGID_TYPE) -> Fraction | None:
    """Returns the total spin J."""
    value = j_spin(pdgid)
    return Fraction(value - 1, 2) if value is not None else None


def S(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns the spin S.

    Notes
    -----
    - This is valid for mesons only. None is returned otherwise.
    - Tetraquark IDs encode only J, so None is returned.
    - Mesons with PDGIDs of the kind 9XXXXXX (N=9) are not experimentally well-known particles
      and None is returned too.
    """
    if not is_meson(pdgid) or is_tetraquark(pdgid):
        return None

    if (abspid(pdgid) // 1000000) % 10 == 9:
        return None  # no knowledge so far

    nl = (abspid(pdgid) // 10000) % 10
    js = abspid(pdgid) % 10

    if js != 1 and js < 3:
        return 0

    if nl == 0:
        return 0 if js == 1 else 1
    if nl == 1:
        return 1 if js == 1 else 0
    if nl in {2, 3}:
        return 1 if js >= 3 else 0

    return 0


def s_spin(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns the spin S as 2S+1.

    Notes
    -----
    - This is valid for mesons only. None is returned otherwise.
    - Tetraquark IDs encode only J, so None is returned.
    - Mesons with PDGIDs of the kind 9XXXXXX (N=9) are not experimentally well-known particles
      and None is returned too.
    """
    value = S(pdgid)
    return (2 * value + 1) if value is not None else value


def L(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns the orbital angular momentum L.

    Notes
    -----
    - This is valid for mesons only. None is returned otherwise.
    - Tetraquark IDs encode only J, so None is returned.
    - Mesons with PDGIDs of the kind 9XXXXXX (N=9) are not experimentally well-known particles
      and None is returned too.
    """
    if not is_meson(pdgid) or is_tetraquark(pdgid):
        return None

    if (abspid(pdgid) // 1000000) % 10 == 9:
        return None  # no knowledge so far

    nl = (abspid(pdgid) // 10000) % 10
    js = abspid(pdgid) % 10

    # L values from (nl, js) combinations using pattern matching
    match (nl, js):
        case (0, 1 | 3):
            return 0
        case (0, 5) | (1, 1 | 3) | (2, 3):
            return 1
        case (0, 7) | (1, 5) | (2, 5) | (3, 3):
            return 2
        case (0, 9) | (1, 7) | (2, 7) | (3, 5):
            return 3
        case (1, 9) | (2, 9) | (3, 7):
            return 4
        case (3, 9):
            return 5
        case _:
            return 0


def l_spin(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns the orbital angular momentum L as 2L+1.

    Notes
    -----
    - This is valid for mesons only. None is returned otherwise.
    - Tetraquark IDs encode only J, so None is returned.
    - Mesons with PDGIDs of the kind 9XXXXXX (N=9) are not experimentally well-known particles
      and None is returned too.
    """
    value = L(pdgid)
    return (2 * value + 1) if value is not None else value


def A(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns the atomic mass number A if the PDG ID corresponds to a nucleus, else it returns None.

    The (atomic) mass number is also known as the nucleon number, the total number of protons and neutrons.
    The number of neutrons is hence N = A - Z.
    """
    # A proton can be a Hydrogen nucleus
    # A neutron can be considered as a nucleus when given the PDG ID 1000000010,
    # hence consistency demands that A(neutron) = 1
    if abspid(pdgid) in {2112, 2212}:
        return 1
    if _digit(pdgid, Location.N10) != 1 or _digit(pdgid, Location.N9) != 0:
        return None
    return (abspid(pdgid) // 10) % 1000


def Z(pdgid: PDGID_TYPE) -> int | None:
    """
    Returns the nuclear charge Z if the PDG ID corresponds to a nucleus, else it returns None.

    The nuclear charge number Z is also known as the atomic number.
    For ordinary nuclei Z is equal to the number of protons.
    """
    # A proton can be a Hydrogen nucleus
    if abspid(pdgid) == 2212:
        return int(pdgid) // 2212
    # A neutron can be considered as a nucleus when given the PDG ID 1000000010,
    # hence consistency demands that Z(neutron) = 0
    if abspid(pdgid) == 2112:
        return 0
    if _digit(pdgid, Location.N10) != 1 or _digit(pdgid, Location.N9) != 0:
        return None
    return ((abspid(pdgid) // 10000) % 1000) * (int(pdgid) // abs(int(pdgid)))


def _digit(pdgid: PDGID_TYPE, loc: int) -> int:
    """
    Provides a convenient index into the PDGID number, whose format is in base 10.

    Returns the digit at position 'loc' >0 given that the right-most digit is at position 1.
    """
    assert loc > 0, (
        "Internal inconsistency: `loc` is supposed to be > 0, an attribute of `Location`"
    )
    sid: float = (abspid(pdgid) % 10**loc) // (10 ** (loc - 1))
    return int(sid)


def _extra_bits(pdgid: PDGID_TYPE) -> int:
    """
    Returns everything beyond the 7th digit, so anything outside the
    'standard' PDG numbering scheme that does not include
    tetraquarks, pentaquarks and (hyper)nuclear states.
    """
    return abspid(pdgid) // 10000000


def _fundamental_id(pdgid: PDGID_TYPE) -> int:
    """
    Returns the first 2 digits if this is a "fundamental" particle.
    Returns 0 if the particle is not fundamental or not standard (PDG ID with more than 7 digits).

    PDGID=100 is a special case (internal generator ID's are 81-100).

    Notes
    -----
    Function always returns a number >= 0.
    """
    if _extra_bits(pdgid) > 0:
        return 0
    if abspid(pdgid) <= 100:
        return abspid(pdgid)
    if _digit(pdgid, Location.Nq2) == _digit(pdgid, Location.Nq1) == 0:
        return abspid(pdgid) % 10000
    return 0


def _has_quark_q(pdgid: PDGID_TYPE, q: int) -> bool:
    """
    Helper function - does this particle contain a quark q?

    Note that q is always positive, so [1, 6] for Standard Model quarks
    and [7, 8] for fourth-generation quarks.
    """
    # Nuclei can also contain strange quarks,
    # cf. the definition of a nucleus PDG ID in is_nucleus.
    # This check needs to be done first since _extra_bits(pdgid) > 0 for nuclei
    if is_nucleus(pdgid):
        if q in {1, 2}:
            return True  # Nuclei by construction contain up and down quarks
        if q == 3 and pdgid not in {2112, 2212}:
            return _digit(pdgid, Location.N8) > 0

    if is_dyon(pdgid):
        return False

    if _extra_bits(pdgid) > 0:
        # Need only to deal with tetraquarks and pentaquarks
        # since (hyper)nuclear states are already dealt with above.
        if is_tetraquark(pdgid):
            nq = [
                _digit(pdgid, loc)
                for loc in (Location.Nr, Location.Nl, Location.Nq2, Location.Nq3)
            ]
            return any(iq == q for iq in nq)
        if is_pentaquark(pdgid):
            nq = [
                _digit(pdgid, loc)
                for loc in (
                    Location.Nr,
                    Location.Nl,
                    Location.Nq1,
                    Location.Nq2,
                    Location.Nq3,
                )
            ]
            return any(iq == q for iq in nq)
        return False

    if _fundamental_id(pdgid) > 0:
        return False

    if is_Rhadron(pdgid):
        iz = 7
        for loc in range(6, 1, -1):
            if _digit(pdgid, loc) == 0:
                iz = loc
            elif loc != iz - 1 and _digit(pdgid, loc) == q:
                return True
            # ignore squark or gluino
        return False

    if (
        _digit(pdgid, Location.Nq3) == q
        or _digit(pdgid, Location.Nq2) == q
        or _digit(pdgid, Location.Nq1) == q
    ):
        return True

    return False
