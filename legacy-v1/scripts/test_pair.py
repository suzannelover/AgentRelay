"""Isolated protocol tests. Never invokes dsh or a real model."""
import contextlib
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name('pair.py')
spec = importlib.util.spec_from_file_location('agent_pair', SCRIPT)
pair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pair)
BASE = Path(os.environ['AGENT_PAIR_TEST_ROOT']).resolve()


@contextlib.contextmanager
def cwd(path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


class Protocol(unittest.TestCase):
    def setUp(self):
        BASE.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix='case-', dir=BASE)).resolve()
        if not pair.inside(self.root, BASE):
            raise ValueError('Fixture outside approved validation root')
        # Fixtures deliberately retained as auditable local test evidence. No recursive deletion.
        self.codex, self.dsh, self.shared = [self.root / s for s in ('codex', 'dsh', 'shared')]
        self.codex.mkdir()
        self.dsh.mkdir()

    def call(self, action, role='codex', expect=True, **kwargs):
        argv = [sys.executable, str(SCRIPT), action, '--shared', str(self.shared)]
        if action != 'status':
            argv += ['--role', role]
        for name, value in kwargs.items():
            if value is True:
                argv += ['--' + name.replace('_', '-')]
            elif value is not False and value is not None:
                argv += ['--' + name.replace('_', '-'), str(value)]
        result = subprocess.run(argv, cwd=self.codex if role == 'codex' else self.dsh,
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0 if expect else 2, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        return data.get('result') if expect else data['error']

    def connect(self, first='codex'):
        other = 'dsh' if first == 'codex' else 'codex'
        peer = self.dsh if first == 'codex' else self.codex
        data = self.call('init', role=first, peer=peer, user_approved=True)
        self.assertFalse(data['file_verified'])
        self.pid = data['pair_id']
        self.call('join', role=other, pair_id=self.pid, user_approved=True)
        data = self.call('finish-handshake', role=first)
        self.assertTrue(data['file_verified'])
        self.assertEqual(data['owner'], 'codex')
        self.assertIsNone(data['cli_verified'])

    def evidence(self, role='codex', name='review.txt'):
        path = (self.codex if role == 'codex' else self.dsh) / name
        path.write_text('ISOLATED MOCK ONLY: not a real DSH invocation.\n', encoding='utf-8')
        return path

    def launch_approval(self, purpose='cli-smoke', status='approved'):
        source = self.codex / 'input.txt'
        source.write_text('frozen mock input', encoding='utf-8')
        contract = dict(task_id='test-task', status=status, approved_by='test-user', cwd=str(self.dsh),
                        authorization_id='auth-test-user',
                        objective='isolated fixture', allowed_inputs=[str(source)], forbidden=['no real dsh'],
                        write_scope=['evidence.txt'], acceptance=['mock evidence'], evidence_required=['mock exit'],
                        shared_write_scope=['activity/dsh.md', 'mailbox/to-codex/'])
        contract_path = self.shared / 'contracts/test-task.yaml'
        contract_path.write_text(json.dumps(contract), encoding='utf-8')
        value = dict(approved_by='test-user', approved_at=pair.now(), purpose=purpose,
                     contract=pair.ref(contract_path), inputs=[pair.ref(source)], model='MOCK-NO-MODEL',
                     account_label='NO-ACCOUNT', cost_estimate='0; mock only', scope='isolated fixture',
                     deadline=(dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).isoformat())
        authorization_evidence = self.codex / 'user-authorization.txt'
        authorization_evidence.write_text('MOCK USER authorized test-task in Codex, applying to both Codex and DSH; no real model call.\n', encoding='utf-8')
        value['authorization'] = dict(schema='agent-pair-single-source/v1', authorization_id='auth-test-user',
                                     pair_id=pair.readj(self.shared / 'pair.json')['pair_id'], task_id='test-task',
                                     received_by='codex', applies_to=['codex', 'dsh'], evidence=pair.ref(authorization_evidence))
        path = self.codex / 'approval.json'
        path.write_text(json.dumps(value), encoding='utf-8')
        return path, value, contract_path

    def prepare(self):
        path, _, _ = self.launch_approval()
        return self.call('prepare-task', approval=path, user_approved=True)

    def test_single_source_approval_requires_no_executor_confirmation(self):
        self.connect()
        path, value, _ = self.launch_approval()
        self.assertNotIn('executor_approval', value)
        state = self.call('prepare-task', approval=path, user_approved=True)
        self.assertEqual(state['authorization_id'], value['authorization']['authorization_id'])
        snapshot = pair.readj(Path(state['approval']['path']))
        self.assertEqual(snapshot['authorization'], value['authorization'])
        pair.check_ref(snapshot['authorization']['evidence'])
        self.assertEqual(self.call('status')['active']['phase'], 'prepared')

    def test_full_access_requires_explicit_one_run_user_acknowledgement(self):
        self.connect()
        path, value, _ = self.launch_approval()
        for permission in (
            {'mode': 'danger-full-access', 'scope': 'one-run'},
            {'mode': 'danger-full-access', 'scope': 'permanent', 'full_host_write_acknowledged': True, 'approved_by': 'test-user'},
            {'mode': 'danger-full-access', 'scope': 'one-run', 'full_host_write_acknowledged': True, 'approved_by': 'other-user'},
        ):
            with self.subTest(permission=permission):
                value['execution_sandbox'] = permission
                path.write_text(json.dumps(value), encoding='utf-8')
                self.call('prepare-task', approval=path, user_approved=True, expect=False)
                self.assertIsNone(self.call('status')['active'])

    def test_explicit_full_access_reaches_only_mocked_child_arguments(self):
        self.connect()
        path, value, _ = self.launch_approval()
        value['execution_sandbox'] = {'mode': 'danger-full-access', 'scope': 'one-run',
                                      'full_host_write_acknowledged': True, 'approved_by': 'test-user'}
        path.write_text(json.dumps(value), encoding='utf-8')
        state = self.call('prepare-task', approval=path, user_approved=True)
        if os.name != 'nt':
            self.skipTest('Windows launcher')
        args = pair.parser().parse_args(['run-task', '--shared', str(self.shared), '--role', 'codex',
                                        '--run-id', state['run_id'], '--user-approved'])
        original_permission = os.environ.get('DSH_PERMISSION_MODE')
        with cwd(self.codex), patch.object(pair.subprocess, 'Popen') as popen:
            popen.return_value.pid = 987654
            popen.return_value.wait.return_value = 0
            result = pair.operate(args)
        argv = popen.call_args.args[0]
        self.assertEqual(argv[argv.index('-PermissionMode') + 1], 'danger-full-access')
        self.assertEqual(result['execution_sandbox_mode'], 'danger-full-access')
        self.assertEqual(os.environ.get('DSH_PERMISSION_MODE'), original_permission)

    def test_user_authorized_local_contract_avoids_shared_write(self):
        self.connect()
        path, value, shared_contract = self.launch_approval()
        original = shared_contract.read_bytes()
        local_contract = self.codex / 'user-approved-contract.json'
        local_contract.write_bytes(original)
        value['contract'] = pair.ref(local_contract)
        path.write_text(json.dumps(value), encoding='utf-8')
        state = self.call('prepare-task', approval=path, user_approved=True)
        self.assertEqual(pair.readj(state['approval']['path'])['contract']['path'], str(local_contract))
        self.assertEqual(shared_contract.read_bytes(), original)
        local_contract.write_bytes(original + b' ')
        self.call('run-task', run_id=state['run_id'], user_approved=True, expect=False)
        self.assertEqual(self.call('status')['active']['phase'], 'prepared')

    def test_executor_workspace_cannot_supply_authorizing_contract(self):
        self.connect()
        path, value, shared_contract = self.launch_approval()
        foreign_contract = self.dsh / 'self-approved-contract.json'
        foreign_contract.write_bytes(shared_contract.read_bytes())
        value['contract'] = pair.ref(foreign_contract)
        path.write_text(json.dumps(value), encoding='utf-8')
        self.call('prepare-task', approval=path, user_approved=True, expect=False)
        self.assertIsNone(self.call('status')['active'])

    def test_single_source_binding_and_origin_rejected_when_invalid(self):
        self.connect()
        path, value, _ = self.launch_approval()
        mutations = [
            lambda v: v.pop('authorization'),
            lambda v: v['authorization'].update(pair_id='foreign-pair'),
            lambda v: v['authorization'].update(task_id='other-task'),
            lambda v: v['authorization'].update(authorization_id='other-authorization'),
            lambda v: v['authorization'].update(received_by='dsh'),
            lambda v: v['authorization'].update(applies_to=['codex']),
            lambda v: v.update(approved_by='not-the-contract-user'),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                changed = json.loads(json.dumps(value))
                mutate(changed)
                path.write_text(json.dumps(changed), encoding='utf-8')
                self.call('prepare-task', approval=path, user_approved=True, expect=False)
                self.assertIsNone(self.call('status')['active'])

    def test_single_source_receipt_outside_origin_or_changed_is_rejected(self):
        self.connect()
        path, value, _ = self.launch_approval()
        value['authorization']['evidence'] = pair.ref(self.evidence('dsh'))
        path.write_text(json.dumps(value), encoding='utf-8')
        self.call('prepare-task', approval=path, user_approved=True, expect=False)
        path, value, _ = self.launch_approval()
        Path(value['authorization']['evidence']['path']).write_text('changed user authorization')
        self.call('prepare-task', approval=path, user_approved=True, expect=False)

    def test_single_source_receipt_is_rechecked_before_process_launch(self):
        self.connect()
        path, value, _ = self.launch_approval()
        state = self.call('prepare-task', approval=path, user_approved=True)
        Path(value['authorization']['evidence']['path']).write_text('changed after prepare')
        self.call('run-task', run_id=state['run_id'], user_approved=True, expect=False)
        self.assertEqual(self.call('status')['active']['phase'], 'prepared')

    def test_single_call_authorization_cannot_be_replayed_with_new_timestamp(self):
        self.connect()
        path, value, _ = self.launch_approval()
        state = self.call('prepare-task', approval=path, user_approved=True)
        self.call('resolve-run', run_id=state['run_id'], reason='fixture stopped', confirmed_stopped=True, user_approved=True)
        self.call('close-task', run_id=state['run_id'], verdict='failed', evidence=self.evidence(), user_approved=True)
        value['approved_at'] = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=1)).isoformat()
        path.write_text(json.dumps(value), encoding='utf-8')
        self.call('prepare-task', approval=path, user_approved=True, expect=False)

    def legacy(self):
        for name in ('activity', 'contracts', 'reference', 'mailbox/to-codex',
                     'mailbox/to-dsh', 'mailbox/archive', 'handoff'):
            (self.shared / name).mkdir(parents=True, exist_ok=True)
        (self.shared / 'README.md').write_bytes(b'\xef\xbb\xbf# Legacy rules\r\nKeep history.\r\n')
        for role in ('codex', 'dsh'):
            (self.shared / 'activity' / (role + '.md')).write_text('# ' + role + '\n', encoding='utf-8')
        (self.shared / 'events.jsonl').write_bytes(b'{"event":"old"}\n')
        (self.shared / 'contracts/old.yaml').write_text('status: proposed\n', encoding='utf-8')
        (self.shared / 'reference/probe.sh').write_text('# immutable baseline\n', encoding='utf-8')
        (self.shared / 'mailbox/to-dsh/old-1-codex.md').write_text('old message\n', encoding='utf-8')

    def plan_legacy(self):
        out = self.codex / 'migration-draft'
        result = self.call('plan-migration', peer=self.dsh, out=out, user_approved=True)
        return out, result

    def migrate_legacy(self, out, expect=True, confirmed=True):
        path = out / 'migration.plan.json'
        plan = pair.readj(path)
        return self.call('migrate', plan=path, plan_sha256=pair.digest(path),
                         readme_sha256=plan['drafts']['README.proposed.md']['sha256'],
                         confirmed_idle=confirmed, user_approved=True, expect=expect)

    def install_reviewed_readme(self, out):
        # Simulate the USER installing the draft, only inside the isolated fixture.
        (self.shared / 'README.md').write_bytes((out / 'README.proposed.md').read_bytes())

    def test_migration_preparation_is_readonly_and_preserves_readme_bytes(self):
        self.legacy()
        before = {p.relative_to(self.shared).as_posix(): p.read_bytes() for p in self.shared.rglob('*') if p.is_file()}
        out, result = self.plan_legacy()
        self.assertFalse(result['shared_written'])
        after = {p.relative_to(self.shared).as_posix(): p.read_bytes() for p in self.shared.rglob('*') if p.is_file()}
        self.assertEqual(before, after)
        original = before['README.md']
        self.assertEqual(original, (out / 'README.before.md').read_bytes())
        self.assertEqual((out / 'README.proposed.md').read_bytes(), original + b'\n\n' +
                         (out / 'README.addendum.md').read_bytes())
        self.call('plan-migration', peer=self.dsh, out=out, user_approved=True, expect=False)

    def test_migration_requires_reviewed_readme_and_idle_confirmation(self):
        self.legacy()
        out, _ = self.plan_legacy()
        self.migrate_legacy(out, expect=False)
        self.install_reviewed_readme(out)
        self.migrate_legacy(out, expect=False, confirmed=False)
        self.assertFalse((self.shared / 'pair.json').exists())
        self.assertFalse((self.shared / '.control.lock').exists())

    def test_migration_preserves_history_and_continues_handshake(self):
        self.legacy()
        out, _ = self.plan_legacy()
        self.install_reviewed_readme(out)
        before = {p.relative_to(self.shared).as_posix(): p.read_bytes() for p in self.shared.rglob('*') if p.is_file()}
        # Appending a legitimate activity entry while waiting for approval is permitted.
        with (self.shared / 'activity/codex.md').open('ab') as stream:
            stream.write(b'new progress\n')
        result = self.migrate_legacy(out)
        self.assertTrue(result['legacy_history_preserved'])
        self.assertFalse(result['status']['file_verified'])
        self.assertIsNone(result['status']['cli_verified'])
        for name, original in before.items():
            actual = (self.shared / name).read_bytes()
            if name in ('activity/codex.md', 'events.jsonl'):
                self.assertTrue(actual.startswith(original))
            else:
                self.assertEqual(actual, original)
        pid = result['status']['pair_id']
        self.call('join', role='dsh', pair_id=pid, user_approved=True)
        self.assertTrue(self.call('finish-handshake')['file_verified'])
        member_hash = pair.digest(self.shared / 'members/codex.json')
        self.migrate_legacy(out, expect=False)
        self.assertEqual(pair.digest(self.shared / 'members/codex.json'), member_hash)

    def test_migration_rejects_mutated_contract_and_changed_tree(self):
        self.legacy()
        out, _ = self.plan_legacy()
        self.install_reviewed_readme(out)
        contract = self.shared / 'contracts/old.yaml'
        original = contract.read_bytes()
        contract.write_bytes(b'status: approved\n')
        self.migrate_legacy(out, expect=False)
        self.assertFalse((self.shared / 'pair.json').exists())
        contract.write_bytes(original)
        (self.shared / 'mailbox/to-codex/new.md').write_text('new activity')
        self.migrate_legacy(out, expect=False)
        self.assertFalse((self.shared / 'control.json').exists())

    def test_migration_rejects_rewritten_activity_history(self):
        self.legacy()
        out, _ = self.plan_legacy()
        self.install_reviewed_readme(out)
        (self.shared / 'activity/dsh.md').write_text('rewritten history\n')
        self.migrate_legacy(out, expect=False)
        self.assertFalse((self.shared / 'members').exists())

    def test_migration_rejects_draft_or_plan_hash_drift(self):
        self.legacy()
        out, _ = self.plan_legacy()
        self.install_reviewed_readme(out)
        plan_path = out / 'migration.plan.json'
        original_hash = pair.digest(plan_path)
        with (out / 'README.addendum.md').open('a', encoding='utf-8') as stream:
            stream.write('unreviewed change')
        self.migrate_legacy(out, expect=False)
        self.call('migrate', plan=plan_path, plan_sha256='0' * 64,
                  readme_sha256=pair.digest(out / 'README.proposed.md'),
                  confirmed_idle=True, user_approved=True, expect=False)
        self.assertEqual(original_hash, pair.digest(plan_path))
        self.assertFalse((self.shared / 'pair.json').exists())

    def test_migration_refuses_partial_v1_and_wrong_role(self):
        self.legacy()
        self.call('plan-migration', role='dsh', peer=self.codex, out=self.dsh / 'draft',
                  user_approved=True, expect=False)
        (self.shared / 'control.json').write_text('{"partial":true}')
        self.call('plan-migration', peer=self.dsh, out=self.codex / 'draft',
                  user_approved=True, expect=False)
        self.assertFalse((self.codex / 'draft').exists())

    def test_migration_rejects_credential_like_files_without_copying(self):
        self.legacy()
        (self.shared / 'reference/private.key').write_text('test placeholder, not a credential')
        self.call('plan-migration', peer=self.dsh, out=self.codex / 'draft',
                  user_approved=True, expect=False)
        self.assertFalse((self.codex / 'draft').exists())

    def test_explicit_initialization_and_overlap(self):
        self.call('init', peer=self.dsh, expect=False)
        self.assertFalse(self.shared.exists())
        self.call('init', peer=self.codex, user_approved=True, expect=False)
        self.shared = self.codex / 'nested'
        self.call('init', peer=self.dsh, user_approved=True, expect=False)
        self.shared = self.root
        self.call('init', peer=self.dsh, user_approved=True, expect=False)

    def test_nonempty_shared_not_overwritten(self):
        self.shared.mkdir()
        sentinel = self.shared / 'sentinel'
        sentinel.write_text('keep')
        self.call('init', peer=self.dsh, user_approved=True, expect=False)
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_both_start_orders_and_idempotent_join(self):
        self.connect(first='dsh')
        before = pair.digest(self.shared / 'members/codex.json')
        self.call('join', pair_id=self.pid, user_approved=True)
        self.assertEqual(before, pair.digest(self.shared / 'members/codex.json'))

    def test_shared_cannot_be_nested_under_another_shared(self):
        self.connect()
        outer = self.shared
        self.shared = outer / 'second-pair'
        self.call('init', peer=self.dsh, user_approved=True, expect=False)
        self.assertFalse(self.shared.exists())

    def test_foreign_pair_wrong_cwd_and_stale_challenge(self):
        self.connect()
        self.call('join', role='dsh', pair_id='foreign', user_approved=True, expect=False)
        result = subprocess.run([sys.executable, str(SCRIPT), 'sync', '--shared', str(self.shared),
                                 '--role', 'dsh'], cwd=self.codex, capture_output=True)
        self.assertEqual(result.returncode, 2)
        path = self.shared / 'members/dsh.json'
        value = pair.readj(path)
        value['nonce'] = 'a' * 64
        path.write_text(json.dumps(value))
        self.call('status', expect=False)

    def test_actual_path_alias_overlap(self):
        alias = self.root / 'alias'
        try:
            alias.symlink_to(self.codex, target_is_directory=True)
        except OSError:
            if os.name != 'nt':
                self.skipTest('directory symlinks unavailable')
            result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(alias), str(self.codex)],
                                    capture_output=True)
            if result.returncode:
                self.skipTest('directory junction unavailable')
        self.call('init', peer=alias, user_approved=True, expect=False)

    def test_append_checkpoint_and_tamper_detection(self):
        self.connect()
        log = self.shared / 'activity/codex.md'
        before = log.read_bytes()
        check = self.evidence()
        self.call('record', checkpoint=check, summary='做完模拟检查；文件在本工作区；下一步复核')
        self.assertTrue(log.read_bytes().startswith(before))
        self.assertIn('codex', self.call('sync')['checkpoints'])
        self.call('record', checkpoint=self.evidence('dsh'), summary='bad', expect=False)
        check.write_text('tampered')
        self.call('sync', expect=False)

    def test_exclusive_control_and_user_approval(self):
        self.connect()
        self.call('offer-control', target='dsh', expect=False)
        offer = self.call('offer-control', target='dsh', user_approved=True)
        self.call('accept-control', role='dsh', offer_id='wrong', user_approved=True, expect=False)
        self.call('offer-control', target='dsh', user_approved=True, expect=False)
        self.call('accept-control', role='dsh', offer_id=offer['id'], user_approved=True)
        self.call('offer-control', target='dsh', user_approved=True, expect=False)
        offer = self.call('offer-control', role='dsh', target='codex', user_approved=True)
        self.call('accept-control', offer_id=offer['id'], user_approved=True)

    def test_stale_lock_not_removed(self):
        self.connect()
        path = self.shared / '.control.lock'
        path.write_text('stale test lock')
        self.call('offer-control', target='dsh', user_approved=True, expect=False)
        self.assertEqual(path.read_text(), 'stale test lock')

    def test_contract_approval_inputs_deadline_and_scopes(self):
        self.connect()
        approval_path, value, contract_path = self.launch_approval(status='proposed')
        self.call('prepare-task', approval=approval_path, user_approved=True, expect=False)
        contract = pair.readj(contract_path)
        contract['status'] = 'approved'
        contract['write_scope'] = ['../escape.txt']
        contract_path.write_text(json.dumps(contract))
        value['contract'] = pair.ref(contract_path)
        approval_path.write_text(json.dumps(value))
        self.call('prepare-task', approval=approval_path, user_approved=True, expect=False)
        contract['write_scope'] = ['safe.txt']
        contract['shared_write_scope'] = ['activity/dsh.md', 'mailbox/to-codex/', 'contracts/']
        contract_path.write_text(json.dumps(contract))
        value['contract'] = pair.ref(contract_path)
        approval_path.write_text(json.dumps(value))
        self.call('prepare-task', approval=approval_path, user_approved=True, expect=False)
        approval_path, value, _ = self.launch_approval()
        value['deadline'] = '2000-01-01T00:00:00+00:00'
        approval_path.write_text(json.dumps(value))
        self.call('prepare-task', approval=approval_path, user_approved=True, expect=False)
        approval_path, value, _ = self.launch_approval()
        (self.codex / 'input.txt').write_text('changed')
        self.call('prepare-task', approval=approval_path, user_approved=True, expect=False)
        self.assertIsNone(self.call('status')['active'])

    def test_normal_task_requires_cli_and_prepared_run_not_ready(self):
        self.connect()
        path, _, _ = self.launch_approval(purpose='task')
        self.call('prepare-task', approval=path, user_approved=True, expect=False)
        state = self.prepare()
        self.call('verify-cli', run_id=state['run_id'], evidence=self.evidence(), user_approved=True, expect=False)
        self.call('offer-control', target='dsh', user_approved=True, expect=False)
        self.call('close-task', run_id=state['run_id'], verdict='passed', evidence=self.evidence(),
                  user_approved=True, expect=False)
        self.call('prepare-task', approval=path, user_approved=True, expect=False)

    def test_mock_launch_command_frozen_inputs_and_verdict(self):
        self.connect()
        state = self.prepare()
        run_id = state['run_id']
        args = pair.parser().parse_args(['run-task', '--shared', str(self.shared), '--role', 'codex',
                                         '--run-id', run_id, '--user-approved'])
        if os.name != 'nt':
            self.skipTest('Windows-only launcher')
        class FakeProcess:
            pid = 987654
            def wait(self):
                return 0
        with cwd(self.codex), patch.object(pair.subprocess, 'Popen', return_value=FakeProcess()) as popen:
            result = pair.operate(args)
        self.assertEqual(result['phase'], 'exited')
        argv = popen.call_args.args[0]
        self.assertIn('-File', argv)
        self.assertEqual(argv[argv.index('-PermissionMode') + 1], 'workspace-write')
        self.assertEqual(popen.call_args.kwargs['cwd'], str(self.dsh))
        self.assertEqual(popen.call_args.kwargs['stdout'], subprocess.DEVNULL)
        self.assertEqual(popen.call_args.kwargs['stderr'], subprocess.DEVNULL)
        self.assertNotIn('shell', popen.call_args.kwargs)
        evidence = self.evidence()
        self.call('close-task', run_id=run_id, verdict='passed', evidence=evidence, user_approved=True)
        verified = self.call('verify-cli', run_id=run_id, evidence=evidence, user_approved=True)
        self.assertEqual(verified['cli_verified']['run_id'], run_id)
        # Readiness is only in this MOCK fixture, never in the actual project shared root.

    def test_frozen_prompt_drift_blocks_launch_without_starting_process(self):
        self.connect()
        state = self.prepare()
        Path(state['prompt']['path']).write_text('injected')
        self.call('run-task', run_id=state['run_id'], user_approved=True, expect=False)
        self.assertEqual(self.call('status')['active']['phase'], 'prepared')

    def test_failed_run_resolution_does_not_pass(self):
        self.connect()
        state = self.prepare()
        self.call('resolve-run', run_id=state['run_id'], reason='test', user_approved=True, expect=False)
        self.call('resolve-run', run_id=state['run_id'], reason='fixture confirmed stopped',
                  confirmed_stopped=True, user_approved=True)
        self.call('close-task', run_id=state['run_id'], verdict='passed', evidence=self.evidence(),
                  user_approved=True, expect=False)
        self.call('close-task', run_id=state['run_id'], verdict='failed', evidence=self.evidence(), user_approved=True)
        self.assertIsNone(self.call('status')['cli_verified'])
        self.call('prepare-task', approval=self.codex / 'approval.json', user_approved=True, expect=False)

    def test_cannot_launch_after_contract_changed(self):
        self.connect()
        state = self.prepare()
        contract = self.shared / 'contracts/test-task.yaml'
        contract.write_text(contract.read_text() + ' ')
        self.call('run-task', run_id=state['run_id'], user_approved=True, expect=False)
        self.assertEqual(self.call('status')['active']['phase'], 'prepared')

    def test_emergency_takeover_preserves_peer_workspace_and_reconciliation(self):
        self.connect()
        state = self.prepare()
        state_path = Path(state['approval']['path']).parent / 'state.json'
        before = state_path.read_bytes()
        proof = self.evidence('dsh')
        self.call('recover-control', role='dsh', reason='old process confirmed stopped', evidence=proof,
                  user_approved=True, expect=False)
        data = self.call('recover-control', role='dsh', reason='user confirms old process tree stopped',
                         evidence=proof, confirmed_stopped=True, user_approved=True)
        self.assertEqual(data['owner'], 'dsh')
        self.assertIsNone(data['active'])
        self.assertEqual(before, state_path.read_bytes(), 'DSH recovery must not write Codex workspace')
        self.assertEqual(data['recoveries'][-1]['abandoned']['run_id'], state['run_id'])
        offer = self.call('offer-control', role='dsh', target='codex', user_approved=True)
        self.call('accept-control', offer_id=offer['id'], user_approved=True)
        result = self.call('reconcile-run', run_id=state['run_id'], evidence=self.evidence(), user_approved=True)
        self.assertEqual(result['verdict'], 'failed')


if __name__ == '__main__':
    unittest.main(verbosity=2)
