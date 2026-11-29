"""Guarded one-instance lifecycle. No automatic deletion or launch retries."""
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from compute_aws import AWSFailure
from compute_security import host_fingerprint_matches

ROOT=Path(__file__).resolve().parents[2]
PREFLIGHT=ROOT/'evidence/member-2/phase-03/preflight.py'
FIXED={'Project':'CampusLostAndFound','ManagedBy':'Member2','Phase':'03','Environment':'learner-lab'}

class Blocked(RuntimeError):pass

def tagged(item,run,name):
    actual={t.get('Key'):t.get('Value') for t in (item.get('Tags') or [])}
    return all(actual.get(k)==v for k,v in {'Name':name,**FIXED,'RunId':run}.items())

def tag_spec(kind,name,run):
    tags={'Name':name,**FIXED,'RunId':run}
    return 'ResourceType='+kind+',Tags=['+','.join('{Key='+k+',Value='+v+'}' for k,v in tags.items())+']'

class Journal:
    """An exclusive journal blocks concurrent/repeated intents in this directory."""
    def __init__(self,path):
        self.path=Path(path).resolve()
        if self.path==ROOT or ROOT in self.path.parents:raise Blocked('Journal must be outside the Git worktree')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.data={'run_id':'m2p03-'+uuid.uuid4().hex[:12],'client_token':uuid.uuid4().hex,'state':'intent_recorded','events':[]}
        try:
            fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                json.dump(self.data,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        except FileExistsError as exc:raise Blocked('Existing journal: reconcile; never blindly relaunch') from exc
    @classmethod
    def load(cls,path):
        o=cls.__new__(cls);o.path=Path(path).resolve()
        if o.path==ROOT or ROOT in o.path.parents:raise Blocked('Journal must be outside the Git worktree')
        o.data=json.loads(o.path.read_text(encoding='utf-8'));return o
    def save(self):
        temp=self.path.with_name(self.path.name+'.'+uuid.uuid4().hex+'.tmp')
        with temp.open('x',encoding='utf-8') as f:
            json.dump(self.data,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        temp.replace(self.path)
    def event(self,name,status,detail=None):
        self.data['events'].append({'time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'step':name,'status':status,'detail':detail})
        self.save()

def fresh_plan(output_path,runner=subprocess.run,expected_security_groups=0,expected_instances=0):
    output_path=Path(output_path);output_path.parent.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy();env['M2_PREFLIGHT_OUTPUT']=str(output_path)
    try:p=runner([os.sys.executable,'-B',str(PREFLIGHT)],env=env,capture_output=True,timeout=180)
    except (OSError,subprocess.TimeoutExpired) as exc:raise Blocked('Fresh read-only preflight unavailable') from exc
    if p.returncode:raise Blocked('Fresh read-only preflight failed; see sanitized evidence')
    data=json.loads(output_path.read_text(encoding='utf-8'));rows={x['check']:x for x in data['checks']}
    for k in ('local_manifest_consistency','identity','project_vpc','dns_support','dns_hostnames','project_subnets','project_gateway','project_routes','t3_small_az_offering','candidate_amazon_linux_2023'):
        if rows.get(k,{}).get('status')!='PASS':raise Blocked('Preflight failed: '+k)
    for k in ('project_vpc','dns_support','dns_hostnames','project_subnets','project_gateway','project_routes','t3_small_az_offering'):
        if rows[k].get('result') is not True:raise Blocked('Preflight mismatch: '+k)
    conflicts=rows.get('other_vpc_conflicts',{})
    if conflicts.get('status')!='PASS' or any(v!=0 for v in conflicts.get('result',{}).values()):raise Blocked('Duplicate or unverified VPC')
    instances=rows.get('instances',{})
    if instances.get('status')!='PASS' or instances.get('result')!={'in_project_vpc':expected_instances,'phase03_tagged':expected_instances}:raise Blocked('Duplicate or unverified instances')
    sg=rows.get('security_groups',{})
    if sg.get('status')!='PASS' or sg.get('result',{}).get('phase03_or_compute_name')!=expected_security_groups:raise Blocked('Duplicate or unverified security groups')
    image=rows['candidate_amazon_linux_2023'].get('result') or {}
    roots=[x for x in image.get('BlockDevices',[]) if x.get('DeviceName')==image.get('RootDeviceName')]
    if not re.fullmatch(r'ami-[0-9a-f]+',image.get('ImageId','')) or not re.fullmatch(r'al2023-ami-2023.*-x86_64',image.get('Name','')) or image.get('Architecture')!='x86_64' or image.get('RootDeviceType')!='ebs' or len(roots)!=1 or roots[0].get('Size')!=8:raise Blocked('Candidate AMI or root mapping not approved')
    return image

def instance_rows(aws,args):
    result=aws.call(['ec2','describe-instances',*args,'--query','Reservations[].Instances[]'])
    return result if isinstance(result,list) else []

def owned_instance(row,j,network):
    return tagged(row,j.data['run_id'],'campus-lf-ec2') and row.get('VpcId')==network['vpc'] and row.get('SubnetId')==network['public']

def reconcile(aws,j,network):
    rows=instance_rows(aws,['--filters','Name=client-token,Values='+j.data['client_token']])
    if not rows:return None
    if len(rows)!=1 or not owned_instance(rows[0],j,network):raise Blocked('Ambiguous launch ownership; manual reconciliation required')
    iid=rows[0].get('InstanceId')
    if not iid:raise Blocked('Reconciled instance ID missing')
    j.data['instance_id']=iid;j.data['state']='reconciled';j.save();return iid

def describe_owned(aws,j,network):
    rows=instance_rows(aws,['--instance-ids',j.data['instance_id']])
    if len(rows)!=1 or not owned_instance(rows[0],j,network):raise Blocked('Instance ownership check failed')
    return rows[0]

def wait_until(fn,deadline,interval=8,clock=time.monotonic,sleep=time.sleep):
    while clock()<deadline:
        value=fn()
        if value:return value
        sleep(min(interval,max(0,deadline-clock())))
    raise Blocked('Bounded deadline reached')

def stop_owned(aws,j,network,*,clock=time.monotonic,sleep=time.sleep):
    iid=j.data.get('instance_id') or reconcile(aws,j,network)
    if not iid:
        j.event('reconcile','NO_INSTANCE_OBSERVED');return False
    row=describe_owned(aws,j,network);state=row.get('State',{}).get('Name')
    if state=='terminated':raise Blocked('Instance was already terminated; cannot claim stopped')
    if state not in ('stopping','stopped'):
        aws.call(['ec2','stop-instances','--instance-ids',iid]);j.event('stop_instances','PASS')
    deadline=clock()+180
    wait_until(lambda:describe_owned(aws,j,network).get('State',{}).get('Name')=='stopped',deadline,interval=8,clock=clock,sleep=sleep)
    j.data['state']='stopped';j.event('stopped_verification','PASS');return True

def network_ids():
    committed=json.loads((ROOT/'evidence/member-2/phase-02/project-manifest.json').read_text(encoding='utf-8'))
    local=json.loads((ROOT.parent/'member2-phase02-local/manifest.json').read_text(encoding='utf-8'))
    if committed['ids']!=local['ids'] or committed['run_id']!=local['run_id']:raise Blocked('Phase 02 manifest mismatch')
    return local['ids']

def owned_group(aws,j,network):
    rows=aws.call(['ec2','describe-security-groups','--group-ids',j.data['group_id'],'--query','SecurityGroups'])
    if len(rows)!=1 or rows[0].get('VpcId')!=network['vpc'] or not tagged(rows[0],j.data['run_id'],'campus-lf-ec2-sg'):raise Blocked('Security-group ownership check failed')
    return rows[0]

def exact_ssh_ingress(group,cidr):
    rules=group.get('IpPermissions') or []
    if len(rules)!=1:return False
    r=rules[0]
    return r.get('IpProtocol')=='tcp' and r.get('FromPort')==22 and r.get('ToPort')==22 and [x.get('CidrIp') for x in r.get('IpRanges',[])]==[cidr] and not r.get('Ipv6Ranges') and not r.get('UserIdGroupPairs') and not r.get('PrefixListIds')

def verify_instance(aws,j,network,image,cidr):
    row=describe_owned(aws,j,network)
    if row.get('ImageId')!=image['ImageId'] or row.get('InstanceType')!='t3.small' or row.get('Placement',{}).get('AvailabilityZone')!='us-east-1a':raise Blocked('Instance launch parameters differ')
    metadata=row.get('MetadataOptions',{})
    if metadata.get('HttpTokens')!='required' or metadata.get('HttpEndpoint')!='enabled' or metadata.get('HttpPutResponseHopLimit')!=1 or not row.get('PublicIpAddress') or not row.get('PrivateIpAddress'):raise Blocked('Instance metadata or addressing mismatch')
    if len(row.get('NetworkInterfaces',[]))!=1:raise Blocked('Unexpected network interfaces')
    if [g.get('GroupId') for g in row.get('SecurityGroups',[])]!=[j.data['group_id']]:raise Blocked('Instance security-group mismatch')
    if row.get('IamInstanceProfile'):raise Blocked('Unexpected instance profile')
    mappings=[x for x in row.get('BlockDeviceMappings',[]) if x.get('DeviceName')==image['RootDeviceName']]
    if len(row.get('BlockDeviceMappings',[]))!=1 or len(mappings)!=1 or mappings[0].get('Ebs',{}).get('DeleteOnTermination') is not True:raise Blocked('Root mapping mismatch')
    vid=mappings[0]['Ebs']['VolumeId'];vols=aws.call(['ec2','describe-volumes','--volume-ids',vid,'--query','Volumes'])
    if len(vols)!=1 or vols[0].get('VolumeType')!='gp3' or vols[0].get('Size')!=8 or vols[0].get('Encrypted') is not True or not tagged(vols[0],j.data['run_id'],'campus-lf-root'):raise Blocked('Root volume mismatch')
    credit=aws.call(['ec2','describe-instance-credit-specifications','--instance-ids',j.data['instance_id'],'--query','InstanceCreditSpecifications'])
    if len(credit)!=1 or credit[0].get('CpuCredits')!='standard':raise Blocked('Standard CPU-credit mode not verified')
    group=owned_group(aws,j,network)
    if not exact_ssh_ingress(group,cidr):raise Blocked('Unexpected security-group ingress')
    egress=group.get('IpPermissionsEgress') or []
    if not any(r.get('IpProtocol')=='-1' and any(x.get('CidrIp')=='0.0.0.0/0' for x in r.get('IpRanges',[])) for r in egress):raise Blocked('Expected bootstrap egress unavailable')
    if aws.call(['ec2','describe-addresses','--filters','Name=instance-id,Values='+j.data['instance_id'],'--query','Addresses']):raise Blocked('Unexpected Elastic IP association')
    j.data['root_volume_id']=vid;j.data['egress']='default IPv4 outbound permitted for package repositories';j.event('independent_instance_configuration','PASS')
    return row['PublicIpAddress']

def trusted_known_host(aws,iid,public_ip,known_hosts,deadline,*,runner=subprocess.run,clock=time.monotonic,sleep=time.sleep):
    def probe():
        remaining = deadline - clock()
        if remaining < 1:
            return False
        try:
            console = aws.call(
                ['ec2', 'get-console-output', '--instance-id', iid, '--latest', '--query', 'Output'],
                timeout=min(15, remaining),
            ) or ''
        except AWSFailure as exc:
            if exc.code in ('Timeout', 'UnclassifiedError'):
                return False
            raise
        if not console:
            return False
        remaining = deadline - clock()
        if remaining < 1:
            return False
        scan_timeout = max(1, int(min(5, remaining)))
        try:
            p = runner(
                ['ssh-keyscan', '-T', str(scan_timeout), '-t', 'ed25519,ecdsa,rsa', public_ip],
                capture_output=True,
                text=True,
                timeout=min(12, remaining),
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        for line in p.stdout.splitlines():
            if line.startswith('#') or not host_fingerprint_matches(console, line):
                continue
            fields = line.split()
            entry = 'campus-phase03 ' + fields[1] + ' ' + fields[2] + '\n'
            target = Path(known_hosts)
            if target.exists():
                if target.read_text(encoding='ascii') != entry:
                    raise Blocked('Trusted host key changed')
            else:
                with target.open('x', encoding='ascii') as f:
                    f.write(entry)
            return True
        return False
    return wait_until(probe, deadline, interval=10, clock=clock, sleep=sleep)

def ssh_bootstrap(key,public_ip,known_hosts,remaining,runner=subprocess.run):
    # The accepted output contains only allowlisted OS, version and capacity fields.
    remote="set -eu; timeout 120 cloud-init status --wait >/dev/null; . /etc/os-release; [ \"$ID\" = amzn ]; [ \"${VERSION_ID%%.*}\" = 2023 ]; [ \"$(uname -m)\" = x86_64 ]; systemctl is-active --quiet docker; printf 'CPU=%s\\n' \"$(getconf _NPROCESSORS_ONLN)\"; awk '/^MemTotal:/ {print \"MEM_KIB=\" $2}' /proc/meminfo; df -Pk / | awk 'NR==2 {print \"ROOT_KIB=\" $2}'; printf 'DOCKER=%s\\n' \"$(sudo docker version --format '{{.Server.Version}}')\"; echo OS=al2023; echo ARCH=x86_64; echo CLOUD_INIT=done; echo DOCKER_ACTIVE=yes"
    cmd=['ssh','-i',str(key),'-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlias=campus-phase03','-o','UserKnownHostsFile='+str(known_hosts),'-o','ConnectTimeout=8','ec2-user@'+public_ip,remote]
    try:p=runner(cmd,capture_output=True,text=True,timeout=max(1,min(150,remaining)))
    except (OSError,subprocess.TimeoutExpired) as exc:raise Blocked('SSH/bootstrap verification unavailable or timed out') from exc
    lines=p.stdout.strip().splitlines(); result={}
    for line in lines:
        if not re.fullmatch(r'(CPU|MEM_KIB|ROOT_KIB)=[0-9]+|DOCKER=[0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9.-]+)?|OS=al2023|ARCH=x86_64|CLOUD_INIT=done|DOCKER_ACTIVE=yes',line):raise Blocked('Unexpected bootstrap output; raw output withheld')
        k,v=line.split('=',1)
        if k in result:raise Blocked('Duplicate bootstrap output field')
        result[k]=v
    if p.returncode or set(result)!={'CPU','MEM_KIB','ROOT_KIB','DOCKER','OS','ARCH','CLOUD_INIT','DOCKER_ACTIVE'} or int(result['CPU'])!=2 or int(result['MEM_KIB'])<1400000 or int(result['ROOT_KIB'])<6000000:raise Blocked('SSH/bootstrap validation failed; raw output withheld')
    return result

def launch_args(j,network,image,key_name):
    run=j.data['run_id']
    nic='DeviceIndex=0,SubnetId='+network['public']+',Groups=['+j.data['group_id']+'],AssociatePublicIpAddress=true'
    root='DeviceName='+image['RootDeviceName']+',Ebs={VolumeSize=8,VolumeType=gp3,Encrypted=true,DeleteOnTermination=true}'
    return ['ec2','run-instances','--image-id',image['ImageId'],'--instance-type','t3.small','--count','1:1','--key-name',key_name,'--network-interfaces',nic,'--block-device-mappings',root,'--metadata-options','HttpEndpoint=enabled,HttpTokens=required,HttpPutResponseHopLimit=1','--credit-specification','CpuCredits=standard','--client-token',j.data['client_token'],'--user-data','fileb://'+str(ROOT/'infra/member-2/bootstrap-al2023.sh'),'--tag-specifications',tag_spec('instance','campus-lf-ec2',run),tag_spec('volume','campus-lf-root',run)]

def validate_running(aws,j,network,image,key_path,cidr,deadline,clock=time.monotonic):
    def healthy():
        row=describe_owned(aws,j,network);state=row.get('State',{}).get('Name')
        if state in ('stopping','stopped','shutting-down','terminated'):raise Blocked('Instance left the running lifecycle during validation')
        if state!='running':return False
        checks=aws.call(['ec2','describe-instance-status','--instance-ids',j.data['instance_id'],'--include-all-instances','--query','InstanceStatuses'])
        return len(checks)==1 and checks[0].get('InstanceStatus',{}).get('Status')=='ok' and checks[0].get('SystemStatus',{}).get('Status')=='ok'
    wait_until(healthy,deadline);j.event('instance_system_checks','PASS')
    public_ip=verify_instance(aws,j,network,image,cidr)
    known_hosts=j.path.with_name(j.path.stem+'-known-hosts')
    trusted_known_host(aws,j.data['instance_id'],public_ip,known_hosts,min(deadline,clock()+180));j.event('host_key_verified_against_console','PASS')
    j.data['bootstrap']=ssh_bootstrap(key_path,public_ip,known_hosts,max(1,deadline-clock()));j.event('ssh_bootstrap','PASS')
    j.data['state']='validation_complete';j.save()

def apply(aws,j,network,image,key_name,key_path,cidr,deadline,*,clock=time.monotonic,resume=False):
    run=j.data['run_id']; launched=False
    try:
        if resume:
            if j.data.get('state')!='partial_before_launch' or not j.data.get('group_id') or any(x.get('operation')=='ec2 run-instances' and not x.get('dry_run') for x in j.data.get('aws_calls',[])) or any(x.get('step')=='run_instances' for x in j.data.get('events',[])):
                raise Blocked('Journal does not prove a safe pre-launch recovery')
            if instance_rows(aws,['--filters','Name=client-token,Values='+j.data['client_token']]):raise Blocked('Existing instance for token; reconcile manually')
            if not exact_ssh_ingress(owned_group(aws,j,network),cidr):raise Blocked('Existing project security group or ingress mismatch')
            j.event('existing_group_reconciled','PASS')
        else:
            sg=['ec2','create-security-group','--group-name','campus-lf-ec2-sg','--description','Campus Phase 03 SSH only','--vpc-id',network['vpc'],'--tag-specifications',tag_spec('security-group','campus-lf-ec2-sg',run)]
            aws.call([*sg,'--dry-run'],dry=True);j.event('security_group_dry_run','PASS')
            result=aws.call(sg);j.data['group_id']=result['GroupId'];j.data['state']='security_group_created';j.event('security_group_create','PASS')
            owned_group(aws,j,network)
            ingress=['ec2','authorize-security-group-ingress','--group-id',j.data['group_id'],'--ip-permissions','IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp='+cidr+'}]']
            aws.call([*ingress,'--dry-run'],dry=True);aws.call(ingress);j.data['state']='ingress_configured';j.event('ssh_ingress','PASS')
        if not exact_ssh_ingress(owned_group(aws,j,network),cidr):raise Blocked('Security group ingress mismatch')
        if clock()>=deadline:raise Blocked('Deadline reached before instance launch')
        args=launch_args(j,network,image,key_name)
        aws.call([*args,'--dry-run'],dry=True);j.event('run_instances_dry_run','PASS')
        j.data['state']='launch_attempted';j.save();launched=True
        result=aws.call(args,timeout=45);rows=result.get('Instances',[])
        if len(rows)!=1 or not rows[0].get('InstanceId'):raise Blocked('Ambiguous launch response; reconcile')
        j.data['instance_id']=rows[0]['InstanceId'];j.event('run_instances','PASS')
        validate_running(aws,j,network,image,key_path,cidr,deadline,clock)
    except BaseException as exc:
        if not launched and not resume:j.data['state']='partial_before_launch'
        j.event('apply','FAIL',getattr(exc,'code',type(exc).__name__));raise
    finally:
        if launched:
            try:
                if not j.data.get('instance_id'):
                    wait_until(lambda:reconcile(aws,j,network),clock()+45,interval=5,clock=clock)
                if not stop_owned(aws,j,network):raise Blocked('No uniquely reconciled instance observed')
            except BaseException as exc:
                j.data['state']='STOP_UNVERIFIED';j.event('stop','BLOCKED',getattr(exc,'code',type(exc).__name__))
                raise Blocked('STOP UNVERIFIED: inspect the EC2 console and stop the exact project instance immediately') from exc
        if hasattr(aws,'events'):
            j.data.setdefault('aws_calls',[]).extend(aws.events);j.save()

def resume_validation(aws,j,network,image,key_path,cidr,deadline,clock=time.monotonic):
    """Start only the exact stopped instance for validation; always stop again."""
    row=describe_owned(aws,j,network)
    if j.data.get('state')!='stopped' or row.get('State',{}).get('Name')!='stopped':raise Blocked('Recovery requires the exact owned instance to be stopped')
    if row.get('ImageId')!=image['ImageId'] or not exact_ssh_ingress(owned_group(aws,j,network),cidr):raise Blocked('Existing instance or SSH rule mismatch')
    if clock() >= deadline:
        raise Blocked('Validation deadline reached before start')
    attempted=False;observed_started=False
    try:
        args=['ec2','start-instances','--instance-ids',j.data['instance_id']]
        aws.call([*args,'--dry-run'],dry=True);j.event('start_existing_dry_run','PASS')
        j.data['state']='start_attempted';j.save();attempted=True
        aws.call(args);j.event('start_existing','PASS')
        wait_until(lambda:describe_owned(aws,j,network).get('State',{}).get('Name') in ('pending','running'),min(deadline,clock()+90));observed_started=True
        validate_running(aws,j,network,image,key_path,cidr,deadline,clock)
    except BaseException as exc:
        j.event('resume_validation','FAIL',getattr(exc,'code',type(exc).__name__));raise
    finally:
        if attempted:
            try:
                if not observed_started:
                    wait_until(lambda:describe_owned(aws,j,network).get('State',{}).get('Name') in ('pending','running','stopping'),clock()+60,interval=5,clock=clock)
                if not stop_owned(aws,j,network):raise Blocked('Owned instance not found for stop')
            except BaseException as exc:
                j.data['state']='STOP_UNVERIFIED';j.event('stop','BLOCKED',getattr(exc,'code',type(exc).__name__))
                raise Blocked('STOP UNVERIFIED: inspect the EC2 console and stop the exact project instance immediately') from exc
        if hasattr(aws,'events'):
            j.data.setdefault('aws_calls',[]).extend(aws.events);j.save()
