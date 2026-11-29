"""Mock-only lifecycle, identity and trust tests. No AWS writes are made."""
import base64
import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from compute_aws import AWS, AWSFailure
from compute_security import SecurityFailure, host_fingerprint_matches, match_key_pair
from compute_runtime import Blocked, Journal, apply, exact_ssh_ingress, stop_owned, wait_until, ssh_bootstrap, launch_args, resume_validation, fresh_plan

NETWORK={'vpc':'vpc-example','public':'subnet-example'}
IMAGE={'ImageId':'ami-example','RootDeviceName':'/dev/xvda'}
CIDR='1.1.1.1/32'  # synthetic, never an actual student address

def obj_tags(run,name):
    values={'Name':name,'Project':'CampusLostAndFound','ManagedBy':'Member2','Phase':'03','Environment':'learner-lab','RunId':run}
    return [{'Key':k,'Value':v} for k,v in values.items()]

class FakeAWS:
    def __init__(self,j,ambiguous=False,stop_error=False):
        self.j=j;self.ambiguous=ambiguous;self.stop_error=stop_error;self.run_count=0;self.stop_count=0;self.start_count=0;self.sg_count=0;self.state='running'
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
        if op=='describe-instance-status':return [{'InstanceStatus':{'Status':'ok'},'SystemStatus':{'Status':'ok'}}]
        if op=='start-instances':self.start_count+=1;self.state='running';return {}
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
    def test_host_key_requires_matching_console_fingerprint(self):
        raw=b'synthetic host key';payload=base64.b64encode(raw).decode();line='host ssh-ed25519 '+payload
        digest=base64.b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')
        console='-----BEGIN SSH HOST KEY FINGERPRINTS-----\nSHA256:'+digest+'\n-----END SSH HOST KEY FINGERPRINTS-----'
        self.assertTrue(host_fingerprint_matches(console,line))
        self.assertFalse(host_fingerprint_matches(console,line+'bad'))
        self.assertFalse(host_fingerprint_matches('SHA256:'+digest,line))
        self.assertTrue(host_fingerprint_matches('-----BEGIN SSH HOST KEY KEYS-----\nssh-ed25519 '+payload+'\n-----END SSH HOST KEY KEYS-----',line))
    def test_ingress_rejects_extra_or_broad_rules(self):
        group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
        self.assertTrue(exact_ssh_ingress(group,CIDR))
        group['IpPermissions'][0]['IpRanges'].append({'CidrIp':'0.0.0.0/0'})
        self.assertFalse(exact_ssh_ingress(group,CIDR))
    def test_deadline_does_not_wait_forever(self):
        with self.assertRaises(Blocked):wait_until(lambda:False,0,clock=lambda:1,sleep=lambda _:None)
    def test_bootstrap_output_must_be_complete_and_allowlisted(self):
        ok='CPU=2\nMEM_KIB=1800000\nROOT_KIB=7000000\nDOCKER=27.0.1\nOS=al2023\nARCH=x86_64\nCLOUD_INIT=done\nDOCKER_ACTIVE=yes\n'
        result=ssh_bootstrap('unused','203.0.113.10','unused',30,runner=lambda *a,**k:subprocess.CompletedProcess([],0,ok,''))
        self.assertEqual(result['CPU'],'2')
        with self.assertRaises(Blocked):ssh_bootstrap('unused','203.0.113.10','unused',30,runner=lambda *a,**k:subprocess.CompletedProcess([],0,ok+'UNEXPECTED=x\n',''))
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
    def test_resume_validation_starts_only_existing_and_stops_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=self.make_journal(tmp);j.data.update(state='stopped',group_id='sg-example',instance_id='i-example');j.save();aws=FakeAWS(j);aws.state='stopped'
            group={'IpPermissions':[{'IpProtocol':'tcp','FromPort':22,'ToPort':22,'IpRanges':[{'CidrIp':CIDR}]}]}
            with patch('compute_runtime.owned_group',return_value=group),patch('compute_runtime.validate_running',side_effect=Blocked('host unavailable')):
                with self.assertRaises(Blocked):resume_validation(aws,j,NETWORK,IMAGE,'unused',CIDR,10**12)
            self.assertEqual((aws.start_count,aws.stop_count,aws.run_count,j.data['state']),(1,1,0,'stopped'))

if __name__=='__main__':unittest.main()
