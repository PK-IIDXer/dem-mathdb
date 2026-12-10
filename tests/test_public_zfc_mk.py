"""Independent boundaries for the public equivalence, set and class packages."""
import json
from pathlib import Path
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from dem.db.models import Base, AxiomSystem, AxiomSystemMember, Definition, Package, PackageRelease, Proof, Symbol, Theorem
from dem.db.seeds import seed_public_equivalences
from dem.db.seeds.public_zfc import _Proofs, seed_public_zfc
from dem.db.seeds.public_mk import seed_public_mk
from dem.db.seeds.public_packages import assign_public_releases
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from dem.services.symbol import SymbolService
from dem.services.package import publish_release
from dem.errors import ValidationError
from dem.types import SymbolTypeName

SEED_PHASE = 'public_mk'
SYSTEMS = ('hilbert_core','hilbert_classical','直観主義論理','古典論理',
           '直観主義論理（同値つき）','古典論理（同値つき）','ZF','ZFC','MK')


@pytest.fixture
def empty_session(tmp_path):
    engine=create_engine('sqlite+pysqlite:///'+str(tmp_path/'empty.db'))
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session: yield session
    finally: engine.dispose()


SPEC = json.loads((Path(__file__).parent / 'fixtures/public-zfc-mk-spec.json').read_text(encoding='utf-8'))


def test_shared_identities_and_requested_statements(fresh_seeded_session):
    s=fresh_seeded_session; fs=FormulaService(s)
    spec = SPEC
    for expected in spec['symbols']:
        assert SymbolService(s).get_by_name(expected['name']).public_id==expected['actual']
    for expected in spec['axioms']:
        axiom=AxiomService(s).get_by_name(expected['name'])
        assert axiom.public_id==expected['expected_id']
        assert fs.register(fs.parse_text(expected['dss'])[0]).hash==expected['expected_hash']
        assert fs.register(fs.parse_text(expected['dss'])[0]).id==axiom.formula_id
    for expected in spec['definitions']:
        definition = s.scalar(select(Definition).where(Definition.name == expected['name']))
        symbol = SymbolService(s).get_by_name(expected['name'])
        assert (definition.public_id, definition.kind) == (expected['expected_id'], expected['kind'])
        assert (symbol.arity, symbol.latex_template) == (0, expected['latex'])
        for dss in (expected['name'], 'IsSet(∅)'):
            tokens = fs.parse_text(dss)[0]
            assert fs.print_text(tokens) == dss
            assert fs.parse_text(fs.print_text(tokens))[0] == tokens
    for name,text in spec['statements'].items():
        theorem=TheoremService(s).get_by_name(name)
        assert fs.register(fs.parse_text(text)[0]).id==theorem.conclusion_formula_id


def test_proposition_variable_attributes_match(fresh_seeded_session):
    s = fresh_seeded_session
    symbols = SymbolService(s)
    type_id = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id
    variables = list(s.scalars(select(Symbol).where(Symbol.symbol_type_id == type_id)))
    assert variables and all(not variable.is_primitive for variable in variables)
    assert [symbols.get_by_name(name).latex_template for name in ('φ¹', 'φ²', 'φ³')] == [None, None, None]


def test_all_new_proofs_in_all_systems(fresh_seeded_session):
    s = fresh_seeded_session; ps = ProofService(s); axs = AxiomService(s)
    fs, ts = FormulaService(s), TheoremService(s)
    new = [t for t in s.scalars(select(Theorem)) if t.name.startswith(('ZF:','MK:'))]
    assert len(new) == 30
    for theorem in new:
        proofs = ps.list_for_theorem(theorem.id)
        assert len(proofs) == 1 and proofs[0].status == 'verified' and theorem.status == 'proven'
        row = SPEC['proofs'][theorem.name]
        assert len(ps.list_steps(proofs[0].id)) == row['steps'] <= 200
        assert theorem.conclusion_formula.hash == row['hash']
        assert fs.parse_text(row['dss'])[0] == ps._tokens_for_formula(theorem.conclusion_formula_id)
        assert [(formula.hash, ps._tokens_for_formula(formula.id))
                for _, formula in ts.list_premises(theorem.id)] == [
                    (premise['hash'], fs.parse_text(premise['dss'])[0]) for premise in row['premises']
                ]
        assert sorted(a.name for a in ps.list_used_axioms(proofs[0].id)) == row['axioms']
        assert [n for n in SYSTEMS if ps.is_valid_in_system(proofs[0].id, axs.get_system_by_name(n).id)] == row['valid']
        expected = ([False]*8+[True] if theorem.name.startswith('MK:') else
                    [False,False]+[True]*7 if theorem.name == 'ZF:対の共通成分消去' else [False]*6+[True]*3)
        assert [ps.is_valid_in_system(proofs[0].id,axs.get_system_by_name(n).id) for n in SYSTEMS] == expected, theorem.name
        for step in ps.list_steps(proofs[0].id):
            if step.applied_proof_id:
                cited = ps.get(step.applied_proof_id)
                assert TheoremService(s).get(cited.theorem_id).name.startswith(('ZF:','MK:'))


def test_system_members(fresh_seeded_session):
    s=fresh_seeded_session; ax=AxiomService(s)
    members=[]
    for name in SYSTEMS:
        sid=ax.get_system_by_name(name).id
        members.append(set(s.scalars(select(AxiomSystemMember.axiom_id).where(AxiomSystemMember.axiom_system_id==sid))))
    assert list(map(len,members)) == [7,8,18,19,21,22,33,34,36]
    equiv={ax.get_by_name(n).id for n in ('同値導入公理','同値除去公理（左）','同値除去公理（右）')}
    assert members[4]==members[2]|equiv and members[5]==members[3]|equiv
    assert members[7]==members[6]|{ax.get_by_name('ZF選択公理').id}
    assert members[8]==members[7]|{ax.get_by_name(n).id for n in ('MK類内包公理図式','MK類外延性公理')}


def test_existing_digest_members_and_validity_unchanged(empty_session):
    s=empty_session; seed_public_equivalences(s)
    ps=ProofService(s); axs=AxiomService(s)
    proofs=list(s.scalars(select(Proof))); systems=list(s.scalars(select(AxiomSystem)))
    validity={(p.id,a.id):ps.is_valid_in_system(p.id,a.id) for p in proofs for a in systems}
    members=set(s.execute(select(AxiomSystemMember.axiom_system_id,AxiomSystemMember.axiom_id)))
    old=list(s.scalars(select(PackageRelease).order_by(PackageRelease.id)))
    digests={r.id:publish_release(s,r.id).content_digest for r in old}
    seed_public_zfc(s); seed_public_mk(s); assign_public_releases(s)
    assert {r.id:publish_release(s,r.id).content_digest for r in old}==digests
    assert {(p.id,a.id):ps.is_valid_in_system(p.id,a.id) for p in proofs for a in systems}==validity
    assert set(s.execute(select(AxiomSystemMember.axiom_system_id,AxiomSystemMember.axiom_id).where(
        AxiomSystemMember.axiom_system_id.in_([a.id for a in systems]))))==members


@pytest.mark.parametrize(('old_to_new', 'steps'), [(False, 6), (True, 10)])
def test_infinity_formulas_are_interderivable(fresh_seeded_session, old_to_new, steps):
    s = fresh_seeded_session
    builder = _Proofs(s, 'zfc')
    old = builder.parse(SPEC['old_infinity']['dss'])
    infinity = AxiomService(s).get_by_name('ZF無限公理')
    new = builder.parse(next(row['dss'] for row in SPEC['axioms'] if row['name'] == infinity.name))
    assert builder.fs.register(new).id == infinity.formula_id
    assert builder.fs.register(old).hash == SPEC['old_infinity']['expected_hash']
    predicate = builder.parse(
        '∃ u. (IsSet(u) ∧ (v ∈ u ∧ (∀ z. (z ∈ u → ({|} w. (w ∈ z ∨ w = z)) ∈ u))))'
    )
    source, target = (old, new) if old_to_new else (new, old)
    premise = builder.assume(source)
    equality = builder.definition('∅')
    if old_to_new:
        equality = builder.sym(equality)
    builder.close(premise, builder.transport(equality, premise, 'v', predicate))
    proof = builder.finish('Infinity equivalence', builder.imp(source, target))
    assert len(builder.ps.list_steps(proof.id)) == steps
    allowed = {'∅ 定義公理', builder.logic['subst'].name}
    if old_to_new:
        allowed.add(builder.logic['refl'].name)
    assert {axiom.name for axiom in builder.ps.list_used_axioms(proof.id)} == allowed


def assert_release_digests(session, expected):
    actual = {
        f'{session.get(Package, release.package_id).name}@{release.version}':
            publish_release(session, release.id).content_digest
        for release in session.scalars(select(PackageRelease))
    }
    assert actual == expected


def test_mutation_old_package_versions_change_digest(empty_session, monkeypatch):
    from dem.db.seeds import public_packages

    for key in ('public-core', 'public-demo', 'public-natural-deduction', 'public-equivalence'):
        monkeypatch.setitem(public_packages.VERSIONS, key, '1.1.0')
    seed_public_equivalences(empty_session)
    expected = {name: digest for name, digest in SPEC['release_digests'].items()
                if name.split('@')[0] in {package['name'] for package in public_packages.PACKAGES[:4]}}
    with pytest.raises(AssertionError):
        assert_release_digests(empty_session, expected)
    assert all(release.content_digest not in expected.values()
               for release in empty_session.scalars(select(PackageRelease)))


@pytest.mark.parametrize(('mutation', 'message'), [
    ('infinity', 'Shared axiom identity mismatch: ZF無限公理'),
    ('birth_key', 'Shared empty-set identity mismatch'),
])
def test_mutation_shared_identity_is_rejected(empty_session, monkeypatch, mutation, message):
    from dem.db.seeds import public_zfc

    seed_public_equivalences(empty_session)
    if mutation == 'infinity':
        legacy = SPEC['old_infinity']
        monkeypatch.setattr(public_zfc, 'AXIOMS', tuple(
            (name, legacy['dss'] if name == legacy['name'] else dss, pid, digest)
            for name, dss, pid, digest in public_zfc.AXIOMS
        ))
    else:
        monkeypatch.setattr(public_zfc, 'EMPTY_SET_KEY', 'dem.public.zfc::∅')
    with pytest.raises(ValidationError, match=message):
        seed_public_zfc(empty_session)
