"""Mock-only lifecycle, identity and trust tests. No AWS writes are made."""
import base64
import datetime
import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from decimal import Decimal

from compute_aws import AWS, AWSFailure
from compute_security import SecurityFailure, console_output_text, host_fingerprint_matches, match_key_pair
from compute_runtime import Blocked, Journal, apply, exact_ssh_ingress, stop_owned, wait_until, ssh_bootstrap, launch_args, resume_validation, fresh_plan, trusted_known_host, validate_running, read_instance_health, wait_for_instance_health
from compute import completed_running_seconds, cumulative_known_cost_usd, known_cost_usd

NETWORK={'vpc':'vpc-example','public':'subnet-example'}
IMAGE={'ImageId':'ami-example','RootDeviceName':'/dev/xvda'}
CIDR='1.1.1.1/32'  # synthetic, never an actual student address

def ssh_key_blob(algorithm='ssh-ed25519'):
    name=algorithm.encode('ascii')
    return len(name).to_bytes(4,'big')+name+b'x'*32

def fingerprint_console(raw):
    digest=base64.b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')
    return 'ec2: -----BEGIN SSH HOST KEY FINGERPRINTS-----\r\r\nec2: 256 SHA256:'+digest+' no comment (ED25519)\r\r\nec2: -----END SSH HOST KEY FINGERPRINTS-----'

def obj_tags(run,name):
    values={'Name':name,'Project':'CampusLostAndFound','ManagedBy':'Member2','Phase':'03','Environment':'learner-lab','RunId':run}
    return [{'Key':k,'Value':v} for k,v in values.items()]

class FakeAWS:
    def __init__(self,j,ambiguous=False,stop_error=False,start_ambiguous=False,status_sequence=None,status_error=None):
        self.j=j;self.ambiguous=ambiguous;self.stop_error=stop_error;self.start_ambiguous=start_ambiguous;self.status_sequence=list(status_sequence or []);self.status_error=status_error;self.run_count=0;self.stop_count=0;self.start_count=0;self.sg_count=0;self.state='running'
    def call(self,args,**kwargs):
        op=args[1]
        if kwargs.get('dry'):return None
        if op=='create-security-group':self.sg_count+=1;return {'GroupId':'sg-example'}
        if op=='authorize-security-group-ingress':return {'Return':True}
        if op=='run-instances':
            self.run_count+=1
            if self.ambiguous:raise AWSFailure('Timeout')
            return {'Instances':[{'InstanceId':'i-example'}]}
        if op=='describe-instances':
            if '--filters' in args and self.run_count==0:return []
            return [{'InstanceId':'i-example','ImageId':IMAGE['ImageId'],'VpcId':NETWORK['vpc'],'SubnetId':NETWORK['public'],
                     'State':{'Name':self.state},'Tags':obj_tags(self.j.data['run_id'],'campus-lf-ec2')}]
        if op=='describe-instance-status':
            if self.status_error:raise AWSFailure(self.status_error)
            if self.status_sequence:
                value=self.status_sequence.pop(0)
                if isinstance(value,BaseException):raise value
                return value
            return [{'InstanceId':'i-example','InstanceStatus':{'Status':'ok','Details':[{'Name':'reachability','Status':'passed'}]},'SystemStatus':{'Status':'ok','Details':[{'Name':'reachability','Status':'passed'}]},'AttachedEbsStatus':{'Status':'ok'}}]
        if op=='start-instances':
            self.start_count+=1;self.state='running'
            if self.start_ambiguous:raise AWSFailure('Timeout')
            return {}
        if op=='stop-instances':
            self.stop_count+=1
            if self.stop_error:raise AWSFailure('ExpiredToken')
            self.state='stopped';return {}
        raise AssertionError(op)

class RecoveryTests(unittest.TestCase):
    def make_journal(self,tmp):return Journal(pathlib.Path(tmp)/'journal.json')
    def test_exclusive_journal_and_stable_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);token=j.data['client_token'];j.event('test','PASS')
            self.assertEqual(Journal.load(j.path).data['client_token'],token)
            with self.assertRaises(Blocked):self.make_journal(tmp)
    def test_fresh_plan_rejects_duplicate_resources(self):
        labels=('local_manifest_consistency','identity','project_vpc','dns_support','dns_hostnames','project_subnets','project_gateway','project_routes','t3_small_az_offering')
        rows=[{'check':k,'status':'PASS','result':True} for k in labels]
        rows += [{'check':'other_vpc_conflicts','status':'PASS','result':{'conflicts':0}},
                 {'check':'instances','status':'PASS','result':{'in_project_vpc':2,'phase03_tagged':1}},
                 {'check':'security_groups','status':'PASS','result':{'phase03_or_compute_name':1}},
                 {'check':'candidate_amazon_linux_2023','status':'PASS','result':{'ImageId':'ami-abcd','Name':'al2023-ami-2023.1-kernel-x86_64','Architecture':'x86_64','RootDeviceType':'ebs','RootDeviceName':'/dev/xvda','BlockDevices':[{'DeviceName':'/dev/xvda','Size':8}]}}]
        def runner(args,**kw):
            pathlib.Path(kw['env']['M2_PREFLIGHT_OUTPUT']).write_text(json.dumps({'checks':rows}),encoding='utf-8')
            return subprocess.CompletedProcess(args,0,b'',b'')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Blocked):fresh_plan(pathlib.Path(tmp)/'plan.json',runner=runner,expected_security_groups=1,expected_instances=1)
    def test_launch_args_use_one_instance_and_security_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data['group_id']='sg-example';a=launch_args(j,NETWORK,IMAGE,'synthetic')
            self.assertEqual(a[a.index('--count')+1],'1:1')
            self.assertNotIn('--min-count',a);self.assertNotIn('--max-count',a)
            self.assertEqual(a[a.index('--credit-specification')+1],'CpuCredits=standard')
            self.assertIn('HttpTokens=required',a[a.index('--metadata-options')+1])
    def test_expired_and_denied_credentials_are_not_bypassed(self):
        for code in ('ExpiredToken','UnauthorizedOperation'):
            p=subprocess.CompletedProcess([],254,b'',('An error occurred ('+code+')').encode())
            aws=AWS(runner=lambda *a,**kw:p);aws.executable='aws'
            with self.assertRaises(AWSFailure) as ctx:aws.call(['ec2','describe-vpcs'])
            self.assertEqual(ctx.exception.code,code)
    def test_enabled_cli_history_is_rejected(self):
        p=subprocess.CompletedProcess([],0,b'enabled\n',b'')
        aws=AWS(runner=lambda *a,**kw:p);aws.executable='aws'
        with self.assertRaises(AWSFailure):aws.require_history_disabled()
    def test_mismatched_local_key_rejected(self):
        class Keys:
            def call(self,*a,**kw):return [{'Name':'synthetic','Public':'ssh-rsa BBB','Fingerprint':''}]
        with patch('compute_security.local_public_and_fingerprints',return_value=('ssh-rsa AAA',set())):
            with self.assertRaises(SecurityFailure):match_key_pair(Keys(),'unused')
    def test_aws_json_and_text_console_outputs_are_not_base64_decoded(self):
        console = fingerprint_console(ssh_key_blob())
        result = subprocess.CompletedProcess([], 0, json.dumps(console).encode(), b'')
        aws = AWS(runner=lambda *args, **kwargs: result)
        aws.executable = 'aws'
        value = aws.call([
            'ec2', 'get-console-output', '--instance-id', 'i-example',
            '--latest', '--query', 'Output',
        ])
        self.assertEqual(console_output_text(value), console)
        self.assertEqual(console_output_text({'Output': console}), console)
        self.assertEqual(console_output_text(console.encode()), console)
        text_variant = console.replace('\r\r\n', '\r\n')
        self.assertEqual(console_output_text(text_variant), text_variant)
        encoded = base64.b64encode(console.encode()).decode()
        self.assertEqual(console_output_text(encoded), encoded)
        scanned_key = 'host ssh-ed25519 ' + base64.b64encode(ssh_key_blob()).decode()
        self.assertFalse(host_fingerprint_matches(encoded, scanned_key))

    def test_host_key_requires_exact_console_fingerprint_and_wire_type(self):
        raw = ssh_key_blob()
        payload = base64.b64encode(raw).decode()
        line = 'host ssh-ed25519 ' + payload
        console = fingerprint_console(raw)
        self.assertTrue(host_fingerprint_matches(console, line))
        self.assertFalse(host_fingerprint_matches(console, line + 'bad'))
        outside_block = 'SHA256:' + console.split('SHA256:')[1].split()[0]
        self.assertFalse(host_fingerprint_matches(outside_block, line))
        self.assertFalse(host_fingerprint_matches(console, 'host ssh-rsa ' + payload))
        malformed = (
            '-----BEGIN SSH HOST KEY FINGERPRINTS-----\n'
            'SHA256:not-a-fingerprint!!\n'
            '-----END SSH HOST KEY FINGERPRINTS-----'
        )
        self.assertFalse(host_fingerprint_matches(malformed, line))
        keyblock = (
            'ec2: -----BEGIN SSH HOST KEY KEYS-----\r\n'
            'ec2: ssh-ed25519 ' + payload + '\r\n'
            'ec2: -----END SSH HOST KEY KEYS-----'
        )
        self.assertTrue(host_fingerprint_matches(keyblock, line))

    def test_trusted_host_uses_fresh_ip_and_rejects_existing_key_conflict(self):
        raw = ssh_key_blob()
        payload = base64.b64encode(raw).decode()
        line = '198.51.100.23 ssh-ed25519 ' + payload
        class Console:
            def __init__(self):
                self.calls = 0

            def call(self, *args, **kwargs):
                self.calls += 1
                return fingerprint_console(raw)

        seen = []

        def scan(args, **kwargs):
            seen.append(args[-1])
            return subprocess.CompletedProcess(args, 0, line + '\n', '')

        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'known_hosts'
            aws = Console()
            self.assertTrue(trusted_known_host(
                aws, 'i-example', '198.51.100.23', path, 100,
                runner=scan, clock=lambda: 1, sleep=lambda _: None,
            ))
            self.assertEqual(seen,['198.51.100.23'])
            self.assertEqual(path.read_text(), 'campus-phase03 ssh-ed25519 ' + payload + '\n')
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'known_hosts'
            path.write_text('campus-phase03 ssh-ed25519 old-key\n')
            with self.assertRaises(Blocked):
                trusted_known_host(
                    Console(), 'i-example', '198.51.100.23', path, 100,
                    runner=scan, clock=lambda: 1, sleep=lambda _: None,
                )

    def test_trusted_host_deadline_prevents_console_or_scan_calls(self):
        class Console:
            def call(self, *args, **kwargs):
                raise AssertionError('console read beyond deadline')
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'known_hosts'
            with self.assertRaises(Blocked):
                trusted_known_host(
                    Console(), 'i-example', '198.51.100.23', path, 1,
                    runner=lambda *args, **kwargs: None, clock=lambda: 2,
                )

    def test_health_wait_treats_initializing_and_missing_status_as_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            snapshots=[
                {'instance_state':'running','instance_status':'initializing','system_status':'ok','attached_ebs_status':'ok','reason_codes':['instancestatus:reachability:initializing'],'readiness':'pending'},
                {'instance_state':'running','instance_status':'missing','system_status':'missing','attached_ebs_status':'missing','reason_codes':[],'readiness':'pending'},
                {'instance_state':'running','instance_status':'ok','system_status':'ok','attached_ebs_status':'ok','reason_codes':[],'readiness':'ok'},
            ]
            now=[0];pauses=[]
            def read(*args,**kwargs):return snapshots.pop(0)
            def sleep(seconds):pauses.append(seconds);now[0]+=seconds
            result=wait_for_instance_health(FakeAWS(j),j,NETWORK,10000,clock=lambda:now[0],sleep=sleep,status_reader=read)
            self.assertEqual(result['health']['readiness'],'ok')
            self.assertEqual(pauses,[15,15])
            self.assertEqual(len(j.data['health_checks']),3)

    def test_empty_exact_instance_status_response_is_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            aws=FakeAWS(j,status_sequence=[[]])
            with patch('compute_runtime.describe_owned',return_value={'State':{'Name':'running'}}):
                result=read_instance_health(aws,j,NETWORK)
            self.assertEqual(result['readiness'],'pending')
            self.assertEqual((result['instance_status'],result['system_status']),('missing','missing'))

    def test_impaired_health_fails_immediately_with_sanitized_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            status=[{'InstanceId':'i-example','InstanceStatus':{'Status':'impaired','Details':[{'Name':'reachability','Status':'failed'}]},'SystemStatus':{'Status':'ok'},'AttachedEbsStatus':{'Status':'ok'}}]
            aws=FakeAWS(j,status_sequence=[status])
            with patch('compute_runtime.describe_owned',return_value={'State':{'Name':'running'}}):
                result=read_instance_health(aws,j,NETWORK)
            self.assertEqual(result['readiness'],'impaired')
            self.assertIn('instancestatus:reachability:failed',result['reason_codes'])

    def test_expired_credentials_abort_health_polling(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            aws=FakeAWS(j,status_error='ExpiredToken')
            with patch('compute_runtime.describe_owned',return_value={'State':{'Name':'running'}}):
                with self.assertRaises(AWSFailure) as ctx:
                    wait_for_instance_health(aws,j,NETWORK,10000,clock=lambda:100,status_reader=read_instance_health)
            self.assertEqual(ctx.exception.code,'ExpiredToken')

    def test_health_deadline_is_bounded_and_preserves_final_reserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            now=[0];calls=[]
            pending={'instance_state':'running','instance_status':'initializing','system_status':'ok','attached_ebs_status':'ok','reason_codes':[],'readiness':'pending'}
            def read(*args,**kwargs):calls.append(1);return pending
            def sleep(seconds):now[0]+=seconds
            with self.assertRaises(Blocked):
                wait_for_instance_health(FakeAWS(j),j,NETWORK,500,clock=lambda:now[0],sleep=sleep,status_reader=read)
            self.assertEqual(len(calls),6)
            self.assertEqual(now[0],80)

    def test_transient_health_cli_timeout_retries_once_with_bounded_read_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            now=[0];calls=[]
            healthy={'instance_state':'running','instance_status':'ok','system_status':'ok','attached_ebs_status':'ok','reason_codes':[],'readiness':'ok'}
            def read(*_args,timeout,**_kwargs):
                calls.append(timeout)
                if len(calls)==1:raise AWSFailure('Timeout')
                return healthy
            result=wait_for_instance_health(FakeAWS(j),j,NETWORK,10000,clock=lambda:now[0],
                sleep=lambda seconds:now.__setitem__(0,now[0]+seconds),status_reader=read)
            self.assertEqual(result['health']['readiness'],'ok')
            self.assertEqual(calls,[25,25])
            self.assertEqual(sum(e['status']=='read_timeout' for e in j.data['events']),1)

    def test_repeated_health_cli_timeouts_fail_after_one_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            calls=[]
            def read(*_args,timeout,**_kwargs):
                calls.append(timeout);raise AWSFailure('Timeout')
            with self.assertRaises(Blocked):
                wait_for_instance_health(FakeAWS(j),j,NETWORK,10000,clock=lambda:0,
                    sleep=lambda _seconds:None,status_reader=read)
            self.assertEqual(calls,[25,25])

    def test_serial_diagnostics_start_while_instance_checks_are_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='running',instance_id='i-example')
            now=[0];calls=[0];diagnostics=[]
            pending={'instance_state':'running','instance_status':'initializing','system_status':'ok','attached_ebs_status':'ok','reason_codes':[],'readiness':'pending'}
            healthy={**pending,'instance_status':'ok','readiness':'ok'}
            def read(*args,**kwargs):
                calls[0]+=1
                return pending if calls[0]==1 else healthy
            def diagnostic():diagnostics.append('started');return {'status':'connected','trusted_evidence':'synthetic'}
            result=wait_for_instance_health(FakeAWS(j),j,NETWORK,10000,clock=lambda:now[0],sleep=lambda seconds:now.__setitem__(0,now[0]+seconds),status_reader=read,diagnostic=diagnostic)
            self.assertEqual(diagnostics,['started'])
            self.assertEqual(result['diagnostic']['trusted_evidence'],'synthetic')
            self.assertNotIn('trusted_evidence',j.data['health_diagnostic'])

    def test_validation_uses_the_current_ephemeral_ip(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = self.make_journal(tmp)
            j.data.update(state='running', group_id='sg-example', instance_id='i-example')
            aws = FakeAWS(j)
            aws.state = 'running'
            seen = []
            row = {'State': {'Name': 'running'}}
            current_ip = '198.51.100.24'
            patches = (
                patch('compute_runtime.describe_owned', return_value=row),
                patch('compute_runtime.verify_instance', return_value=current_ip),
                patch(
                    'compute_runtime.trusted_known_host',
                    side_effect=lambda *args, **kwargs: seen.append(args[2]) or True,
                ),
                patch('compute_runtime.serial_console_boot_diagnostic',return_value={'status':'unavailable','trusted_evidence':''}),
                patch('compute_runtime.ssh_bootstrap', return_value={'OS': 'al2023'}),
            )
            with patches[0], patches[1], patches[2], patches[3], patches[4]:
                validate_running(aws, j, NETWORK, IMAGE, 'synthetic', CIDR, 10**12, clock=lambda: 100)
            self.assertEqual(seen,['198.51.100.24'])
    def test_ingress_rejects_extra_or_broad_rules(self):
        group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
        self.assertTrue(exact_ssh_ingress(group,CIDR))
        group['IpPermissions'][0]['IpRanges'].append({'CidrIp':'0.0.0.0/0'})
        self.assertFalse(exact_ssh_ingress(group,CIDR))
    def test_deadline_does_not_wait_forever(self):
        with self.assertRaises(Blocked):wait_until(lambda:False,0,clock=lambda:1,sleep=lambda _:None)
    def test_bootstrap_output_must_be_complete_and_allowlisted(self):
        ok='CPU=2\nMEM_KIB=1800000\nROOT_KIB=7000000\nUPTIME_SECONDS=60\nDOCKER=27.0.1\nDOCKER_INFO=27.0.1|0|0\nDOCKER_PS=0\nOS=al2023\nARCH=x86_64\nCLOUD_INIT=done\nCLOUD_INIT_LOG_ERROR_MARKERS=0\nBOOTSTRAP=completed\nDOCKER_PACKAGE=docker\nDOCKER_ENABLED=yes\nDOCKER_ACTIVE=yes\nFILESYSTEM=xfs\n'
        result=ssh_bootstrap('unused','203.0.113.10','unused',30,runner=lambda *a,**k:subprocess.CompletedProcess([],0,ok,''))
        self.assertEqual(result['CPU'],'2')
        with self.assertRaises(Blocked):ssh_bootstrap('unused','203.0.113.10','unused',30,runner=lambda *a,**k:subprocess.CompletedProcess([],0,ok+'UNEXPECTED=x\n',''))
        errors=ok.replace('CLOUD_INIT_LOG_ERROR_MARKERS=0','CLOUD_INIT_LOG_ERROR_MARKERS=1')
        with self.assertRaises(Blocked):ssh_bootstrap('unused','203.0.113.10','unused',30,runner=lambda *a,**k:subprocess.CompletedProcess([],0,errors,''))
    def test_cumulative_cost_includes_prior_intervals_and_retention_age(self):
        journal={'state':'stopped','events':[
            {'step':'run_instances','status':'PASS','time_utc':'2026-11-01T00:00:00+00:00'},
            {'step':'stop_instances','status':'PASS','time_utc':'2026-11-01T00:05:00+00:00'},
            {'step':'start_existing','status':'PASS','time_utc':'2026-11-01T00:10:00+00:00'},
            {'step':'stop_instances','status':'PASS','time_utc':'2026-11-01T00:15:00+00:00'}]}
        self.assertEqual(completed_running_seconds(journal),720)
        estimate=cumulative_known_cost_usd(journal,'2026-11-01T00:00:00Z',now=datetime.datetime(2026,11,1,1,tzinfo=datetime.timezone.utc))
        self.assertGreater(estimate,known_cost_usd('0.25','30')+Decimal('0.15'))

    def test_cumulative_cost_refuses_incomplete_or_running_journal(self):
        with self.assertRaises(ValueError):completed_running_seconds({'events':[{'step':'run_instances','status':'PASS','time_utc':'2026-11-01T00:00:00+00:00'}]})
        with self.assertRaises(ValueError):cumulative_known_cost_usd({'state':'running','events':[]},'2026-11-01T00:00:00Z')

    def test_cost_journal_accepts_only_explicit_conservative_unreconciled_interval(self):
        journal={'events':[
            {'step':'unreconciled_running_interval_start','status':'PASS','time_utc':'2026-11-01T00:00:00+00:00'},
            {'step':'stop_instances','status':'PASS','time_utc':'2026-11-01T00:02:00+00:00'},
        ]}
        # The estimator counts at least one billed minute plus one minute of
        # request/stop uncertainty, even when the observed interval exceeds a minute.
        self.assertEqual(completed_running_seconds(journal),180)

    def test_apply_requires_confirmation_and_current_budget(self):
        import compute
        class ReadOnly:
            def require_history_disabled(self):pass
            def identity(self):pass
        with patch('compute.AWS',return_value=ReadOnly()),patch('compute.fresh_plan',return_value=IMAGE),patch('compute.Journal') as journal:
            with patch('sys.argv',['compute.py','--apply']):self.assertEqual(compute.main(),2)
            with patch('sys.argv',['compute.py','--apply','--confirm-authorized-scope']):self.assertEqual(compute.main(),2)
            journal.assert_not_called()
    def run_failed_apply(self,*,ambiguous=False,stop_error=False):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);aws=FakeAWS(j,ambiguous=ambiguous,stop_error=stop_error)
            group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.verify_instance',return_value='203.0.113.10'),patch('compute_runtime.trusted_known_host',return_value=True),patch('compute_runtime.ssh_bootstrap',side_effect=Blocked('bootstrap failed')):
                with self.assertRaises((Blocked,AWSFailure)) as ctx:apply(aws,j,NETWORK,IMAGE,'synthetic','unused',CIDR,10**12)
            return aws.run_count,aws.stop_count,j.data['state'],str(ctx.exception)
    def test_bootstrap_failure_stops_instance(self):
        runs,stops,state,_=self.run_failed_apply()
        self.assertEqual((runs,stops,state),(1,1,'stopped'))
    def test_ambiguous_launch_reconciles_without_relaunch(self):
        runs,stops,state,_=self.run_failed_apply(ambiguous=True)
        self.assertEqual((runs,stops,state),(1,1,'stopped'))
    def test_stop_denial_is_reported_and_not_claimed(self):
        runs,stops,state,message=self.run_failed_apply(stop_error=True)
        self.assertEqual((runs,stops,state),(1,1,'STOP_UNVERIFIED'))
        self.assertIn('STOP UNVERIFIED',message)
    def test_recovery_refuses_wrong_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data['instance_id']='i-example';a=FakeAWS(j)
            with patch('compute_runtime.owned_instance',return_value=False):
                with self.assertRaises(Blocked):stop_owned(a,j,NETWORK)
            self.assertEqual(a.stop_count,0)
    def test_host_verification_failure_stops_instance(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);aws=FakeAWS(j)
            group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.verify_instance',return_value='203.0.113.10'),patch('compute_runtime.trusted_known_host',side_effect=Blocked('host mismatch')):
                with self.assertRaises(Blocked):apply(aws,j,NETWORK,IMAGE,'synthetic','unused',CIDR,10**12)
            self.assertEqual((aws.run_count,aws.stop_count,j.data['state']),(1,1,'stopped'))
    def test_keyboard_interrupt_still_attempts_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);aws=FakeAWS(j)
            group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.verify_instance',return_value='203.0.113.10'),patch('compute_runtime.trusted_known_host',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):apply(aws,j,NETWORK,IMAGE,'synthetic','unused',CIDR,10**12)
            self.assertEqual((aws.run_count,aws.stop_count,j.data['state']),(1,1,'stopped'))
    def test_verified_partial_resume_reuses_group_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='partial_before_launch',group_id='sg-example',aws_calls=[{'operation':'ec2 run-instances','dry_run':True,'exit_code':252}]);j.save();aws=FakeAWS(j)
            group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.verify_instance',return_value='203.0.113.10'),patch('compute_runtime.trusted_known_host',return_value=True),patch('compute_runtime.ssh_bootstrap',side_effect=Blocked('bootstrap failed')):
                with self.assertRaises(Blocked):apply(aws,j,NETWORK,IMAGE,'synthetic','unused',CIDR,10**12,resume=True)
            self.assertEqual((aws.sg_count,aws.run_count,aws.stop_count,j.data['state']),(0,1,1,'stopped'))
    def test_resume_refuses_possible_prior_launch_and_preserves_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='launch_attempted',group_id='sg-example');j.save();aws=FakeAWS(j)
            with self.assertRaises(Blocked):apply(aws,j,NETWORK,IMAGE,'synthetic','unused',CIDR,10**12,resume=True)
            self.assertEqual((aws.run_count,j.data['state']),(0,'launch_attempted'))
    def test_resume_validation_refuses_expired_deadline_before_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = self.make_journal(tmp)
            j.data.update(state='stopped', group_id='sg-example', instance_id='i-example')
            j.save()
            aws = FakeAWS(j)
            aws.state = 'stopped'
            group = {'IpPermissions': [{
                'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22,
                'IpRanges': [{'CidrIp': CIDR}],
            }]}
            with patch('compute_runtime.owned_group', return_value=group):
                with self.assertRaises(Blocked):
                    resume_validation(aws, j, NETWORK, IMAGE, 'unused', CIDR, 1, clock=lambda: 2)
            self.assertEqual((aws.start_count, aws.stop_count, aws.run_count), (0, 0, 0))

    def test_resume_validation_reconciles_ambiguous_start_without_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = self.make_journal(tmp)
            j.data.update(state='stopped', group_id='sg-example', instance_id='i-example')
            j.save()
            aws = FakeAWS(j, start_ambiguous=True)
            aws.state = 'stopped'
            group = {'IpPermissions': [{
                'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22,
                'IpRanges': [{'CidrIp': CIDR}],
            }]}
            with patch('compute_runtime.owned_group',return_value=group):
                with self.assertRaises(AWSFailure) as ctx:
                    resume_validation(aws, j, NETWORK, IMAGE, 'unused', CIDR, 10**12)
            self.assertEqual(ctx.exception.code,'Timeout')
            self.assertEqual((aws.start_count,aws.stop_count,aws.run_count,aws.state,j.data['state']),(1,1,0,'stopped','stopped'))

    def test_resume_validation_stop_failure_is_not_claimed_stopped(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = self.make_journal(tmp)
            j.data.update(state='stopped', group_id='sg-example', instance_id='i-example')
            j.save()
            aws = FakeAWS(j, stop_error=True)
            aws.state = 'stopped'
            group = {'IpPermissions': [{
                'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22,
                'IpRanges': [{'CidrIp': CIDR}],
            }]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.validate_running',side_effect=Blocked('validation ended')):
                with self.assertRaises(Blocked) as ctx:
                    resume_validation(aws, j, NETWORK, IMAGE, 'unused', CIDR, 10**12)
            self.assertIn('STOP UNVERIFIED',str(ctx.exception))
            self.assertEqual((aws.run_count,aws.state,j.data['state']),(0,'running','STOP_UNVERIFIED'))

    def test_resume_validation_starts_only_existing_and_stops_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='stopped',group_id='sg-example',instance_id='i-example');j.save();aws=FakeAWS(j);aws.state='stopped'
            group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.validate_running',side_effect=Blocked('host unavailable')):
                with self.assertRaises(Blocked):resume_validation(aws,j,NETWORK,IMAGE,'unused',CIDR,10**12)
            self.assertEqual((aws.start_count,aws.stop_count,aws.run_count,j.data['state']),(1,1,0,'stopped'))

if __name__=='__main__':unittest.main()
