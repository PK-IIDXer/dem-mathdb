from pathlib import Path
from collections import Counter
import os
import uuid
import pytest
from sqlalchemy import text, select
from sqlalchemy.orm import Session
from dem.db.base import Base
from dem.db.engine import make_engine
from dem.db.seed import seed_language, seed_inference_rules
from dem.services.symbol import SymbolService
from dem.services.formula import FormulaService
from dem.services.axiom import AxiomService
from dem.services.theorem import TheoremService
from dem.services.proof import ProofService
from dem.services.definition import DefinitionService
from dem.types import (
    AxiomStepInput, DescriptiveFunctionDefinitionInput, FunctionDefinitionInput, GenStepInput,
    LogicalDefinitionInput, PredicateDefinitionInput, QuantPropDefinitionInput,
    PropSubst, QuantTermDefinitionInput, Substitution, SymbolTypeName, TermSubst,
    TheoremStepInput, Token,
)
from webapi.workspace_export import write_workspace_export, WorkspaceExportMetadata
from scripts.workspace_import import import_workspace

SEED_PHASE = "public_core"


@pytest.fixture
def engines(seed_snapshot_factory):
    from contextlib import ExitStack

    stack = ExitStack()
    made = []

    def create():
        url = stack.enter_context(seed_snapshot_factory.empty_database_url())
        engine = make_engine(url)
        made.append(engine)
        Base.metadata.create_all(engine)
        return engine

    try:
        yield create
    finally:
        for engine in reversed(made):
            engine.dispose()
        stack.close()


@pytest.fixture
def small_archive(tmp_path, engines):
    return write_small_archive(tmp_path / 'source.dempkg', engines())


def write_small_archive(source, engine):
    with Session(engine) as session:
        seed_language(session); seed_inference_rules(session)
        symbols=SymbolService(session)
        x=symbols.register('x',symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id,0)
        eq=symbols.get_by_role('equality')
        f=FormulaService(session).register([Token(symbol_id=eq.id),Token(symbol_id=x.id),Token(symbol_id=x.id)])
        DefinitionService(session).register(PredicateDefinitionInput('Reflexive', (x.id,), f.id))
        a=AxiomService(session).register('a',f.id)
        th=TheoremService(session).register('th',f.id)
        ps = ProofService(session)
        p = ps.create_proof(th.id)
        first = ps.add_step(p.id, AxiomStepInput(a.id))
        first.remarks = '最初のステップ'
        formulas = FormulaService(session)
        y = symbols.register('y', x.symbol_type_id, 0)
        y_term = formulas.register([Token(symbol_id=y.id)])
        term_subst = Substitution(term_substs=(TermSubst(x.id, y_term.id),))
        alternate = ps.add_step(p.id, AxiomStepInput(a.id, term_subst))
        ps.add_step(p.id, GenStepInput(0, x.id))
        prop_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
        prop = symbols.register('P', prop_type.id, 0)
        prop_formula = formulas.register([Token(symbol_id=prop.id)])
        prop_axiom = AxiomService(session).register('prop', prop_formula.id)
        ps.add_step(p.id, AxiomStepInput(prop_axiom.id, Substitution(prop_substs=(PropSubst(prop.id, f.id),))))
        ps.add_step(p.id, AxiomStepInput(a.id))
        ps.validate(p.id)

        alternate_theorem = TheoremService(session).register('alternate', alternate.conclusion_formula_id)
        alternate_proof = ps.create_proof(alternate_theorem.id)
        ps.add_step(alternate_proof.id, AxiomStepInput(a.id, term_subst))
        ps.validate(alternate_proof.id)
        th2=TheoremService(session).register('th2',f.id)
        p2=ps.create_proof(th2.id); ps.add_step(p2.id,TheoremStepInput(p.id)); ps.validate(p2.id)
        session.commit()
        write_workspace_export(session, source, WorkspaceExportMetadata('test.roundtrip', 'test'))
    return source


def test_small_roundtrip(tmp_path, engines, small_archive):
    with Session(engines()) as session:
        result = import_workspace(session, small_archive)
        out = tmp_path / 'out.dempkg'
        write_workspace_export(session, out, result.metadata)
        assert small_archive.read_bytes() == out.read_bytes()


def test_import_reuses_validated_proof_prefix(engines, small_archive, monkeypatch):
    prior_judgements = ProofService._prior_judgements
    append_counts = Counter()
    replay_counts = Counter()

    def observe(service, proof, next_ord):
        session = service._session
        scope = session.get_nested_transaction() or session.get_transaction()
        cached_scope, cache = session.info.get('_proof_prior_cache', (None, {}))
        prefix = cache.get(proof.id)
        append_counts[proof.id] += 1
        if next_ord > 0 and (cached_scope is not scope or prefix is None or prefix.next_ord != next_ord):
            replay_counts[proof.id] += 1
        return prior_judgements(service, proof, next_ord)

    monkeypatch.setattr(ProofService, '_prior_judgements', observe)
    with Session(engines()) as session:
        import_workspace(session, small_archive)

    assert sorted(append_counts.values()) == [1, 1, 5]
    assert all(count <= 1 for count in replay_counts.values()), replay_counts


def test_seed_roundtrip(seeded_session, tmp_path, engines):
    src = tmp_path / 'seed.dempkg'
    write_workspace_export(seeded_session, src, WorkspaceExportMetadata('test.seed', 'public-demo'))
    with Session(engines()) as session:
        result = import_workspace(session, src)
        out = tmp_path / 'again.dempkg'
        write_workspace_export(session, out, result.metadata)
        assert src.read_bytes() == out.read_bytes()
        from dataclasses import asdict
        from scripts.import_workspace import peak_rss_bytes
        report = asdict(result)
        report['peak_rss_bytes'] = peak_rss_bytes()
        (tmp_path / 'measurement.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(report)


import json
from zipfile import ZipFile
from webapi.workspace_export import _zip_info, _json_bytes
from scripts.workspace_import import WorkspaceImportError


def tamper(source, destination, change):
    with ZipFile(source) as archive:
        content = {name: archive.read(name) for name in archive.namelist()}
    data = {name: json.loads(value) if name == 'manifest.json' else
            [json.loads(line) for line in value.splitlines()]
            for name, value in content.items() if name != 'NOTICE'}
    change(data)
    with ZipFile(destination, 'w') as archive:
        for name, value in data.items():
            archive.writestr(_zip_info(name), _json_bytes(value) if name == 'manifest.json' else b''.join(map(_json_bytes, value)))
    return destination


def corrupt(data, case):
    proofs = data['proofs.jsonl']
    steps = data['proof_steps.jsonl']
    if case == 'step_formula':
        step = steps[0]
        step['conclusion_formula_public_id'] = next(r['public_id'] for r in data['formulas.jsonl'] if r['public_id'] != step['conclusion_formula_public_id'])
    elif case == 'unproven_status':
        theorem = dict(data['theorems.jsonl'][0], public_id=str(uuid.uuid4()), name='fake', status='proven')
        data['theorems.jsonl'].append(theorem)
    elif case == 'incomplete_verified':
        pid = next(s['proof_public_id'] for s in steps if s['step_kind'] == 'theorem')
        data['proof_steps.jsonl'] = [s for s in steps if s['proof_public_id'] != pid]
    elif case == 'missing_reference':
        data['axioms.jsonl'] = [a for a in data['axioms.jsonl'] if a['origin_kind'] != 'primitive']
    elif case == 'token_hash':
        token = next(v for v in data['formula_tokens.jsonl'] if v['symbol_public_id'])
        token['symbol_public_id'] = next(s['public_id'] for s in data['symbols.jsonl'] if s['public_id'] != token['symbol_public_id'])
    elif case == 'duplicate_public_id':
        data['symbols.jsonl'].append(dict(data['symbols.jsonl'][0]))
    elif case == 'unknown_rule':
        steps[0]['step_kind'] = 'rule'
        steps[0]['inference_rule'] = 'unknown'
    elif case == 'catalog':
        data['inference_rules.jsonl'][0]['premise_count'] = 99
    elif case == 'schema':
        data['manifest.json']['schema_version'] += 1
    elif case == 'unverified_reference':
        pid = next(s['applied_proof_public_id'] for s in steps if s['step_kind'] == 'theorem')
        next(p for p in proofs if p['public_id'] == pid)['status'] = 'draft'
    elif case == 'definition_axiom':
        defining = next(a for a in data['axioms.jsonl'] if a['definition_public_id'])
        defining['formula_public_id'] = next(a['formula_public_id'] for a in data['axioms.jsonl'] if not a['definition_public_id'])
    elif case == 'orphan_detail':
        data['proof_step_args.jsonl'].append(dict(proof_public_id=str(uuid.uuid4()), step_ord=0, arg_ord=0, referenced_step_ord=0))
    elif case == 'hash_only':
        data['formulas.jsonl'][0]['hash'] = '0' * 64
    else:
        raise AssertionError(case)


CASES = ['step_formula', 'unproven_status', 'incomplete_verified', 'missing_reference',
         'token_hash', 'duplicate_public_id', 'unknown_rule', 'catalog', 'schema',
         'unverified_reference', 'definition_axiom', 'orphan_detail', 'hash_only']


@pytest.mark.parametrize('case', CASES)
def test_rejects_tampering_atomically(case, small_archive, tmp_path, engines):
    damaged = tamper(small_archive, tmp_path / 'bad.dempkg', lambda data: corrupt(data, case))
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError):
            import_workspace(session, damaged)
        for table in Base.metadata.sorted_tables:
            assert session.execute(select(table).limit(1)).first() is None, table.name


@pytest.mark.parametrize('guard,case', [('_check_hash', 'hash_only'), ('_check_status', 'unproven_status'), ('_validate_proof', 'incomplete_verified')])
def test_guard_mutations_are_detected(guard, case, small_archive, tmp_path, engines, monkeypatch):
    """Each production rejection assertion fails with its guard removed.

    Validation is disabled ONLY in this deliberately broken mutant; never in
    seed building, performance measurement, or the accepted roundtrip path.
    """
    import scripts.workspace_import as importer
    def change(data):
        corrupt(data, case)
        if guard == '_validate_proof':
            # No derived status is assigned by the mutant, so the forged input
            # also claims conjecture. L2 must still reject its verified proof.
            for theorem in data['theorems.jsonl']:
                theorem['status'] = 'conjecture'
    damaged = tamper(small_archive, tmp_path / 'mutant.dempkg', change)
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError):
            importer.import_workspace(session, damaged)
    monkeypatch.setattr(importer, guard, lambda *args: None)
    with Session(engines()) as session:
        # Assert that the normal rejection test would report DID NOT RAISE.
        with pytest.raises(pytest.fail.Exception, match='DID NOT RAISE'):
            with pytest.raises(WorkspaceImportError):
                importer.import_workspace(session, damaged)


def test_definition_kinds_birth_identity_and_ordinal_gaps(tmp_path, engines):
    from dem.services.definition import DefinitionPublicIdKeys
    with Session(engines()) as session:
        seed_language(session)
        seed_inference_rules(session)
        symbols, formulas = SymbolService(session), FormulaService(session)
        definitions, axioms = DefinitionService(session), AxiomService(session)
        theorems, proofs = TheoremService(session), ProofService(session)
        vt = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id
        x, y, z = [symbols.register(name, vt, 0) for name in ('param', 'value', 'witness')]
        term = formulas.register([Token(symbol_id=x.id)])
        definitions.register(FunctionDefinitionInput('identity', (x.id,), term.id))
        eq = symbols.get_by_role('equality')
        body = formulas.register([Token(symbol_id=eq.id), Token(symbol_id=y.id), Token(symbol_id=x.id)])
        statement = formulas.register(definitions.compute_existence_uniqueness_statement_tokens((x.id,), y.id, z.id, body.id))
        axiom = axioms.register('existence', statement.id)
        theorem = theorems.register('existence', statement.id, namespace='local.moved', public_id_key='local.birth::existence')
        early = proofs.create_proof(theorem.id)
        later = proofs.create_proof(theorem.id, import_identity_ordinal=3)
        proofs.add_step(later.id, AxiomStepInput(axiom.id))
        proofs.validate(later.id)
        proofs.add_step(early.id, TheoremStepInput(later.id))
        proofs.validate(early.id)
        discarded = proofs.create_proof(theorem.id)
        session.delete(discarded)
        session.flush()
        definitions.register(DescriptiveFunctionDefinitionInput('chosen', (x.id,), y.id, z.id, body.id, later.id),
            namespace='local.moved', public_id_keys=DefinitionPublicIdKeys('local.birth::chosen', 'local.birth::chosen', 'local.birth::chosen-axiom'))
        from dem.identity import ImportedPublicId
        implication = symbols.get_by_role('implication')
        symbols.register(implication.name, implication.symbol_type_id, implication.arity,
            namespace='local.other', public_id_key=ImportedPublicId('00000000-0000-0000-0000-000000000001'))
        pt = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id
        phi = symbols.register('Phi', pt, 0)
        prop = formulas.register([Token(symbol_id=phi.id)])
        definitions.register(LogicalDefinitionInput('identity_prop', (phi.id,), prop.id))
        psi = symbols.register('Psi', pt, 1)
        forall = symbols.get_by_role('universal_quantifier')
        quantified = formulas.register([Token(symbol_id=forall.id), Token(symbol_id=psi.id), Token(de_bruijn_index=0)])
        definitions.register(QuantPropDefinitionInput('all_like', psi.id, quantified.id))
        constant = symbols.register('constant', symbols.get_symbol_type_by_name(SymbolTypeName.FUNCTION.value).id, 0, is_primitive=True)
        constant_formula = formulas.register([Token(symbol_id=constant.id)])
        definitions.register(QuantTermDefinitionInput('term_binder', psi.id, constant_formula.id))
        session.commit()
        src = tmp_path / 'definitions.dempkg'
        write_workspace_export(session, src, WorkspaceExportMetadata('test.definitions', 'all kinds'))
    with Session(engines()) as session:
        result = import_workspace(session, src)
        out = tmp_path / 'again.dempkg'
        write_workspace_export(session, out, result.metadata)
        assert src.read_bytes() == out.read_bytes()


def test_import_attribution_is_rejected(tmp_path, engines):
    from datetime import datetime, timezone
    from dem.db.models import ImportRecord
    with Session(engines()) as session:
        seed_language(session)
        seed_inference_rules(session)
        symbols = SymbolService(session)
        atom = symbols.register('AttributionProp', symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id, 0)
        formula = FormulaService(session).register([Token(symbol_id=atom.id)])
        theorem = TheoremService(session).register('imported conjecture', formula.id)
        session.add(ImportRecord(theorem_id=theorem.id, source_system='test', source_system_version='1',
            library='example', library_version='1', library_commit='abc', declaration='example.a', module='example',
            file='example.txt', line=1, source_statement='original proposition', source_statement_hash='0'*64,
            universe_params=0, source_axioms='[]', translator_version='1', mapping_table_version='1', prop_encoding='[]',
            check_model='not_run', check_roundtrip='not_run', license='MIT', upstream_origin='unknown',
            retrieved_at=datetime(2026, 10, 17, tzinfo=timezone.utc)))
        session.commit()
        src = tmp_path / 'attribution.dempkg'
        write_workspace_export(session, src, WorkspaceExportMetadata('test.attribution', 'attribution'))
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError, match='External verification records'):
            import_workspace(session, src)
        for table in Base.metadata.sorted_tables:
            assert session.execute(select(table).limit(1)).first() is None, table.name


def test_cli_migrates_empty_database_and_refuses_occupied(seed_snapshot_factory, tmp_path, small_archive):
    import subprocess
    import sys
    report_path = tmp_path / 'cli-report.json'
    with seed_snapshot_factory.empty_database_url() as destination_url:
        command = [sys.executable, '-m', 'scripts.import_workspace', str(small_archive),
                   '--database-url', destination_url,
                   '--roundtrip', str(tmp_path / 'cli-again.dempkg'),
                   '--report', str(report_path)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr
        assert json.loads(report_path.read_text())['byte_identical'] is True
        engine = make_engine(destination_url)
        try:
            with Session(engine) as session:
                before = tmp_path / 'before.dempkg'
                write_workspace_export(session, before, WorkspaceExportMetadata('test.roundtrip', 'test'))
            result = subprocess.run(command, capture_output=True, text=True, timeout=60)
            assert result.returncode != 0
            assert 'destination is not empty' in json.loads(report_path.read_text())['error']
            with Session(engine) as session:
                after = tmp_path / 'after.dempkg'
                write_workspace_export(session, after, WorkspaceExportMetadata('test.roundtrip', 'test'))
            assert after.read_bytes() == before.read_bytes()
        finally:
            engine.dispose()


@pytest.fixture
def proof_state_archive(tmp_path, engines):
    from dem.errors import ProofValidationError
    def build(kind):
        with Session(engines()) as session:
            seed_language(session)
            seed_inference_rules(session)
            symbols = SymbolService(session)
            prop_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id
            formulas = FormulaService(session)
            p, q = [formulas.register([Token(symbol_id=symbols.register(name, prop_type, 0).id)])
                    for name in ('P', 'Q')]
            axiom = AxiomService(session).register('p', p.id)
            theorem = TheoremService(session).register('goal', p.id if kind in ('complete', 'mixed') else q.id)
            proofs = ProofService(session)
            if kind == 'mixed':
                verified = proofs.create_proof(theorem.id)
                proofs.add_step(verified.id, AxiomStepInput(axiom.id))
                proofs.validate(verified.id)
            draft = proofs.create_proof(theorem.id)
            if kind != 'empty':
                proofs.add_step(draft.id, AxiomStepInput(axiom.id))
            if kind == 'rejected':
                with pytest.raises(ProofValidationError, match='final step'):
                    proofs.validate(draft.id)
                assert draft.status == 'rejected'
            session.commit()
            source = tmp_path / (kind + '.dempkg')
            write_workspace_export(session, source, WorkspaceExportMetadata('test.states', kind))
            return source
    return build


@pytest.mark.parametrize('kind', ['incomplete', 'empty', 'rejected', 'mixed', 'complete'])
def test_proof_states_roundtrip(kind, proof_state_archive, tmp_path, engines):
    source = proof_state_archive(kind)
    with Session(engines()) as session:
        result = import_workspace(session, source)
        output = tmp_path / 'states-again.dempkg'
        write_workspace_export(session, output, result.metadata)
        assert source.read_bytes() == output.read_bytes()


def _claim_rejected(data):
    next(p for p in data['proofs.jsonl'] if p['status'] == 'draft')['status'] = 'rejected'


def test_completed_rejected_proof_is_refused(proof_state_archive, tmp_path, engines):
    source = tamper(proof_state_archive('mixed'), tmp_path / 'false-rejected.dempkg', _claim_rejected)
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError, match='rejected proof passed revalidation'):
            import_workspace(session, source)
        for table in Base.metadata.sorted_tables:
            assert session.execute(select(table).limit(1)).first() is None, table.name


def test_draft_step_tampering_is_refused(proof_state_archive, tmp_path, engines):
    source = tamper(proof_state_archive('incomplete'), tmp_path / 'bad-draft.dempkg',
                    lambda data: corrupt(data, 'step_formula'))
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError, match='conclusion'):
            import_workspace(session, source)
        for table in Base.metadata.sorted_tables:
            assert session.execute(select(table).limit(1)).first() is None, table.name


def test_rejected_failure_guard_mutation(proof_state_archive, tmp_path, engines, monkeypatch):
    import inspect
    import scripts.workspace_import as importer
    source = tamper(proof_state_archive('mixed'), tmp_path / 'mutant-rejected.dempkg', _claim_rejected)
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError, match='rejected proof passed revalidation'):
            import_workspace(session, source)
    # Remove only the successful-revalidation rejection, leaving the real
    # validate() call and its rejected-status check intact.
    code = inspect.getsource(importer._validate_rejected_proof)
    guard = "raise WorkspaceImportError('rejected proof passed revalidation')"
    assert guard in code
    namespace = dict(vars(importer))
    exec(code.replace(guard, 'pass'), namespace)
    monkeypatch.setattr(importer, '_validate_rejected_proof', namespace['_validate_rejected_proof'])
    with Session(engines()) as session:
        with pytest.raises(pytest.fail.Exception, match='DID NOT RAISE'):
            with pytest.raises(WorkspaceImportError):
                import_workspace(session, source)


def write_legacy_archive(tmp_path, filename):
    path = Path(__file__).parent / 'fixtures' / filename
    members = json.loads(path.read_text(encoding='utf-8'))
    assert members['manifest.json'][0]['depends'] == {}
    archive = tmp_path / 'legacy-zfc.dempkg'
    with ZipFile(archive, 'w') as target:
        for name, rows in members.items():
            if name == 'manifest.json':
                target.writestr(_zip_info(name), _json_bytes(rows[0]))
            else:
                with target.open(_zip_info(name), 'w', force_zip64=True) as member:
                    for row in rows:
                        member.write(_json_bytes(row))
    return archive


@pytest.fixture
def legacy_zfc_archive(tmp_path):
    return write_legacy_archive(tmp_path, 'workspace-zfc-1.0.0.json')


@pytest.fixture
def legacy_theorem_archive(tmp_path):
    return write_legacy_archive(tmp_path, 'workspace-public-theorem-legacy.json')


@pytest.mark.parametrize('archive', ['legacy_zfc_archive', 'legacy_theorem_archive'])
def test_public_workspace_has_no_import_endpoint(request, archive, monkeypatch):
    import asyncio
    from beta_http import asgi_request
    from webapi.main import app

    monkeypatch.delenv('DEM_READ_ONLY', raising=False)
    legacy_archive = request.getfixturevalue(archive)
    status, response, _ = asyncio.run(asgi_request(
        app, 'POST', '/workspace/import', chunks=[legacy_archive.read_bytes()],
        headers=[(b'content-type', b'application/vnd.dem.workspace+zip')],
    ))
    assert (status, response) == (404, {'detail': 'Not Found'})


@pytest.mark.parametrize('occupied', [True, False])
def test_cli_does_not_rebind_legacy_zfc(tmp_path, legacy_zfc_archive, seed_snapshot_factory, occupied):
    import subprocess
    import sys
    from sqlalchemy import func
    from dem.db.models import Axiom, Formula, PackageRelease, Symbol

    cm = (
        seed_snapshot_factory.writable_clone_url('public_mk')
        if occupied
        else seed_snapshot_factory.empty_database_url()
    )
    with cm as url:
        if occupied:
            engine = make_engine(url)
            try:
                with engine.connect() as connection:
                    assert_current_set_releases(connection)
                    before = tuple(
                        connection.scalar(select(func.count()).select_from(model))
                        for model in (Symbol, Axiom, Formula, PackageRelease)
                    )
            finally:
                engine.dispose()
        output = tmp_path / 'roundtrip.dempkg'
        report = tmp_path / 'import.json'
        run = subprocess.run(
            [sys.executable, '-m', 'scripts.import_workspace', str(legacy_zfc_archive),
             '--database-url', url, '--roundtrip', str(output), '--report', str(report)],
            capture_output=True, text=True, timeout=90,
        )
        result = json.loads(report.read_text(encoding='utf-8'))
        if occupied:
            assert run.returncode == 1, run.stderr
            assert 'destination is not empty' in result['error']
            engine = make_engine(url)
            try:
                with engine.connect() as connection:
                    assert_current_set_releases(connection)
                    after = tuple(
                        connection.scalar(select(func.count()).select_from(model))
                        for model in (Symbol, Axiom, Formula, PackageRelease)
                    )
                    assert after == before
            finally:
                engine.dispose()
            assert not output.exists()
            return
        assert run.returncode == 0, run.stderr
        assert result['byte_identical'] and output.read_bytes() == legacy_zfc_archive.read_bytes()
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                axiom = session.scalar(select(Axiom).where(Axiom.public_id == '2ed34631-aed9-524c-a1de-256f6a0703fe'))
                assert session.get(Formula, axiom.formula_id).hash == '92f176edf90d3572983301bac6a8f12dd70f8a430f63fb357413f08351e22e56'
                assert session.scalar(select(Symbol).where(Symbol.name == '∅')) is None
                assert session.scalar(select(PackageRelease)) is None
        finally:
            engine.dispose()
        verify = subprocess.run(
            [sys.executable, '-m', 'scripts.beta_base', 'verify', '--database-url', url],
            capture_output=True, text=True, timeout=60,
        )
        assert verify.returncode == 1
        base = json.loads(verify.stdout)
        assert base['ok'] is False
        assert base['checks']['ownership']['ok'] is False


def assert_current_set_releases(connection):
    from dem.db.seeds import public_packages
    keys = {'public-zfc', 'public-mk'}
    packages = [row for row in public_packages.PACKAGES if row['key'] in keys]
    assert len(packages) == 2 and {row['key'] for row in packages} == keys
    assert len({row['name'] for row in packages}) == 2
    expected = [(row['name'], row['version']) for row in packages]
    query = (
        "SELECT package.name, package_release.version FROM package_release "
        "JOIN package ON package.id = package_release.package_id "
        "WHERE package.name IN (:n0, :n1)"
    )
    if hasattr(connection, "dialect"):
        actual = connection.execute(
            text(query), {"n0": packages[0]['name'], "n1": packages[1]['name']}
        ).fetchall()
    else:
        actual = connection.execute(
            "SELECT package.name, package_release.version FROM package_release "
            "JOIN package ON package.id = package_release.package_id "
            "WHERE package.name IN (?, ?)", tuple(row['name'] for row in packages),
        ).fetchall()
    assert Counter(actual) == Counter(expected)


@pytest.mark.parametrize('future', [False, True])
@pytest.mark.parametrize('damage', [None, 'wrong_version', 'missing', 'duplicate'])
def test_current_set_release_lookup_uses_exact_table_pairs(seed_snapshot_factory, monkeypatch, future, damage):
    from dem.db.seeds import public_packages
    keys = {'public-zfc', 'public-mk'}
    if future:
        packages = tuple(dict(row, version='9.4.17') if row['key'] in keys else row
                         for row in public_packages.PACKAGES)
        monkeypatch.setattr(public_packages, 'PACKAGES', packages)
    packages = [row for row in public_packages.PACKAGES if row['key'] in keys]
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql('CREATE TABLE package (id INTEGER PRIMARY KEY, name TEXT)')
                connection.exec_driver_sql('CREATE TABLE package_release (package_id INTEGER, version TEXT)')
                for index, row in enumerate(packages, 1):
                    connection.execute(text('INSERT INTO package VALUES (:id, :name)'), {'id': index, 'name': row['name']})
                    connection.execute(text('INSERT INTO package_release VALUES (:pid, :ver)'), {'pid': index, 'ver': row['version']})
                if damage == 'wrong_version':
                    connection.exec_driver_sql("UPDATE package_release SET version = '0.0.0' WHERE package_id = 1")
                elif damage == 'missing':
                    connection.exec_driver_sql('DELETE FROM package_release')
                elif damage == 'duplicate':
                    connection.exec_driver_sql('INSERT INTO package_release SELECT * FROM package_release WHERE package_id = 1')
                if damage:
                    with pytest.raises(AssertionError):
                        assert_current_set_releases(connection)
                else:
                    assert_current_set_releases(connection)
        finally:
            engine.dispose()


@pytest.mark.parametrize('occupied', [True, False])
def test_cli_does_not_rebind_old_public_theorem(tmp_path, legacy_theorem_archive, seed_snapshot_factory, occupied):
    import subprocess
    import sys
    from sqlalchemy import func
    from dem.db.models import PackageRelease, Theorem, TheoremPremise

    cm = (
        seed_snapshot_factory.writable_clone_url('public_class_relations')
        if occupied
        else seed_snapshot_factory.empty_database_url()
    )
    with cm as url:
        if occupied:
            engine = make_engine(url)
            try:
                with engine.connect() as connection:
                    before = tuple(
                        connection.scalar(select(func.count()).select_from(model))
                        for model in (Theorem, TheoremPremise, PackageRelease)
                    )
            finally:
                engine.dispose()
        output, report = tmp_path / 'roundtrip.dempkg', tmp_path / 'import.json'
        run = subprocess.run(
            [sys.executable, '-m', 'scripts.import_workspace', str(legacy_theorem_archive),
             '--database-url', url, '--roundtrip', str(output), '--report', str(report)],
            capture_output=True, text=True, timeout=90,
        )
        result = json.loads(report.read_text(encoding='utf-8'))
        if occupied:
            assert run.returncode == 1 and 'destination is not empty' in result['error']
            engine = make_engine(url)
            try:
                with engine.connect() as connection:
                    after = tuple(
                        connection.scalar(select(func.count()).select_from(model))
                        for model in (Theorem, TheoremPremise, PackageRelease)
                    )
                    assert after == before
            finally:
                engine.dispose()
            assert not output.exists()
            return

        assert run.returncode == 0, run.stderr
        assert result['byte_identical'] and output.read_bytes() == legacy_theorem_archive.read_bytes()
        from test_public_theorem_premises import BASELINE
        expected = BASELINE['theorems']['写像:写像は関係']
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                theorem = session.scalar(select(Theorem).where(Theorem.public_id == expected['id']))
                assert theorem.conclusion_formula.hash == expected['hash']
                assert session.scalar(select(TheoremPremise).where(TheoremPremise.theorem_id == theorem.id)) is None
                assert session.scalar(select(PackageRelease)) is None
        finally:
            engine.dispose()
        verify = subprocess.run(
            [sys.executable, '-m', 'scripts.beta_base', 'verify', '--database-url', url],
            capture_output=True, text=True, timeout=60,
        )
        assert verify.returncode == 1
        summary = json.loads(verify.stdout)
        assert summary['ok'] is False and summary['checks']['ownership']['ok'] is False
