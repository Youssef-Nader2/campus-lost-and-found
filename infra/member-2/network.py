"""Campus lab network: read-only plan by default; apply only after approvals.

Run with Python 3 and AWS CLI v2. All native exit codes are checked. The
state directory is outside this worktree, stores project-only identifiers,
and is never auto-deleted. Any partial or ambiguous apply requires manual
reconciliation; this script deliberately refuses blind retries and deletion.
"""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
ENV = {k:v for k,v in os.environ.items() if not k.upper().startswith('AWS_')}
ENV.update(AWS_EC2_METADATA_DISABLED='true', AWS_IGNORE_CONFIGURED_ENDPOINT_URLS='true', AWS_PAGER='')
COMMON = ['--profile','campus-lab','--region','us-east-1','--no-cli-pager','--output','json']
AWS = shutil.which('aws')
SPECS = {'vpc':('vpc','campus-lf-vpc'),'public':('subnet','campus-lf-public'),
         'private':('subnet','campus-lf-private'),'igw':('internet-gateway','campus-lf-igw'),
         'public_rt':('route-table','campus-lf-public-rt'),'private_rt':('route-table','campus-lf-private-rt')}
FIXED = {'Project':'CampusLostAndFound','ManagedBy':'Member2','Phase':'02','Environment':'learner-lab'}

class Stop(RuntimeError): pass

def clean_error(stderr):
    m = re.search(r'An error occurred \(([^)]+)\)',stderr)
    return m.group(1) if m and re.fullmatch(r'[A-Za-z0-9._-]+',m.group(1)) else 'UnclassifiedError (raw output withheld)'

def call(args, journal=None, dry=False, empty=False):
    if not AWS: raise Stop('AWS CLI unavailable')
    cmd = [AWS,*args,*COMMON]
    try: p = subprocess.run(cmd,env=ENV,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
    except (OSError,subprocess.TimeoutExpired) as ex:
        if journal: journal.event(args,None,type(ex).__name__)
        raise Stop('Command failed or timed out; state may be ambiguous; reconcile manually') from ex
    error = clean_error(p.stderr) if p.returncode else None
    if journal: journal.event(args,p.returncode,error)
    if dry:
        if error == 'DryRunOperation': return None
        raise Stop('Permission probe did not return DryRunOperation: '+str(error)+'; exit '+str(p.returncode))
    if p.returncode: raise Stop('AWS command failed: '+str(error)+'; exit '+str(p.returncode))
    if empty or not p.stdout.strip(): return None
    try: return json.loads(p.stdout)
    except json.JSONDecodeError as ex: raise Stop('Unexpected AWS response; reconcile manually') from ex

def identity():
    d=call(['sts','get-caller-identity'])
    m=re.search(r':assumed-role/([^/]+)/',d.get('Arn',''))
    if not m or m.group(1) != 'voclabs': raise Stop('Expected voclabs role was not verified')

def tags(items): return {x.get('Key'):x.get('Value') for x in (items or [])}
def is_match(item):
    t=tags(item.get('Tags'))
    return t.get('Name') in {s[1] for s in SPECS.values()} or t.get('Project') == FIXED['Project'] or t.get('ManagedBy') == FIXED['ManagedBy']

def plan():
    identity()
    operations=[('vpcs','describe-vpcs','Vpcs[].{Default:IsDefault,CIDRs:CidrBlockAssociationSet[].CidrBlock,Tags:Tags}'),
        ('subnets','describe-subnets','Subnets[].{CIDR:CidrBlock,Tags:Tags}'),
        ('routes','describe-route-tables','RouteTables[].{Tags:Tags}'),
        ('gateways','describe-internet-gateways','InternetGateways[].{Tags:Tags}'),
        ('groups','describe-security-groups','SecurityGroups[].{Tags:Tags}')]
    values={}
    net=ipaddress.ip_network('10.0.0.0/16')
    for name,op,query in operations:
        rows=call(['ec2',op,'--query',query]); matches=sum(is_match(x) for x in rows)
        conflicts=0
        if name=='vpcs': conflicts=sum(any(ipaddress.ip_network(c,strict=False).overlaps(net) for c in x.get('CIDRs') or []) for x in rows)
        if name=='subnets': conflicts=sum(ipaddress.ip_network(x['CIDR'],strict=False).overlaps(net) for x in rows if x.get('CIDR'))
        values[name]={'count':len(rows),'project_or_name_matches':matches,'overlap':conflicts}
    zones=call(['ec2','describe-availability-zones','--filters','Name=state,Values=available','--query','AvailabilityZones[].ZoneName'])
    values['selected_zone_available']='us-east-1a' in zones
    values['clear_for_new_network'] = values['selected_zone_available'] and all(not x['project_or_name_matches'] and not x['overlap'] for x in values.values() if isinstance(x,dict))
    return values

class Journal:
    def __init__(self, directory):
        self.dir=Path(directory).resolve(); self.path=self.dir/'manifest.json'
        if self.dir == ROOT or ROOT in self.dir.parents: raise Stop('State directory must be outside the worktree')
        if self.path.exists(): raise Stop('Prior state exists; reconcile manually rather than retry')
        self.dir.mkdir(parents=True,exist_ok=True)
        self.data={'run_id':'m2p02-'+uuid.uuid4().hex[:12], 'status':'in_progress','ids':{},'events':[]}
        self.save()
    def save(self):
        temp=self.path.with_suffix('.tmp'); temp.write_text(json.dumps(self.data,indent=2)+'\n',encoding='utf-8'); temp.replace(self.path)
    def event(self,args,code,error):
        self.data['events'].append({'arguments':args,'exit_code':code,'error':error}); self.save()
    def remember(self,key,value): self.data['ids'][key]=value; self.save()

def tag_arg(kind,name,run):
    items={'Name':name,**FIXED,'RunId':run}
    return 'ResourceType='+kind+',Tags=['+','.join('{Key='+k+',Value='+v+'}' for k,v in items.items())+']'

def describe_one(op, key, resource_id, query):
    rows=call(['ec2',op,key,resource_id,'--query',query])
    if not isinstance(rows,list) or len(rows)!=1: raise Stop('Expected exactly one project resource; reconcile manually')
    return rows[0]

def owned(j, label):
    rid=j.data['ids'][label]
    ops={'vpc':('describe-vpcs','--vpc-ids','Vpcs'), 'public':('describe-subnets','--subnet-ids','Subnets'),
         'private':('describe-subnets','--subnet-ids','Subnets'),'igw':('describe-internet-gateways','--internet-gateway-ids','InternetGateways'),
         'public_rt':('describe-route-tables','--route-table-ids','RouteTables'),'private_rt':('describe-route-tables','--route-table-ids','RouteTables')}
    op,key,query=ops[label]; obj=describe_one(op,key,rid,query); t=tags(obj.get('Tags'))
    expected={'Name':SPECS[label][1],**FIXED,'RunId':j.data['run_id']}
    if any(t.get(k)!=v for k,v in expected.items()): raise Stop('Ownership tags do not match '+label)
    if label not in ('vpc','igw') and obj.get('VpcId')!=j.data['ids']['vpc']: raise Stop('Resource VPC mismatch for '+label)
    return obj

def apply(directory):
    result=plan()
    if not result['clear_for_new_network']: raise Stop('Existing project markers or CIDR overlap; stop for manual reconciliation')
    # Both are permission probes only; later permissions are not guaranteed.
    call(['ec2','create-vpc','--cidr-block','10.0.0.0/16','--dry-run'],dry=True)
    call(['ec2','create-internet-gateway','--dry-run'],dry=True)
    j=Journal(directory); ids=j.data['ids']; run=j.data['run_id']
    def create(label,args,query):
        obj=call(['ec2',*args,'--tag-specifications',tag_arg(*SPECS[label],run),'--query',query],j)
        if not isinstance(obj,str): raise Stop('Creation response missing expected ID; reconcile manually')
        j.remember(label,obj); print(label+': created and saved locally',flush=True)
    try:
        create('vpc',['create-vpc','--cidr-block','10.0.0.0/16'],'Vpc.VpcId')
        call(['ec2','wait','vpc-available','--vpc-ids',ids['vpc']],j,empty=True); owned(j,'vpc')
        call(['ec2','modify-vpc-attribute','--vpc-id',ids['vpc'],'--enable-dns-support','Value=true'],j,empty=True)
        owned(j,'vpc'); call(['ec2','modify-vpc-attribute','--vpc-id',ids['vpc'],'--enable-dns-hostnames','Value=true'],j,empty=True)
        for label,cidr in [('public','10.0.1.0/24'),('private','10.0.2.0/24')]:
            owned(j,'vpc'); create(label,['create-subnet','--vpc-id',ids['vpc'],'--cidr-block',cidr,'--availability-zone','us-east-1a'],'Subnet.SubnetId')
            call(['ec2','wait','subnet-available','--subnet-ids',ids[label]],j,empty=True); owned(j,label)
            call(['ec2','modify-subnet-attribute','--subnet-id',ids[label],'--no-map-public-ip-on-launch'],j,empty=True)
        create('igw',['create-internet-gateway'],'InternetGateway.InternetGatewayId'); owned(j,'igw'); owned(j,'vpc')
        call(['ec2','attach-internet-gateway','--internet-gateway-id',ids['igw'],'--vpc-id',ids['vpc']],j,empty=True)
        for label in ('public_rt','private_rt'):
            owned(j,'vpc'); create(label,['create-route-table','--vpc-id',ids['vpc']],'RouteTable.RouteTableId')
        owned(j,'public_rt'); owned(j,'igw')
        route=call(['ec2','create-route','--route-table-id',ids['public_rt'],'--destination-cidr-block','0.0.0.0/0','--gateway-id',ids['igw']],j)
        if not isinstance(route,dict) or route.get('Return') is not True: raise Stop('Route creation did not confirm success; reconcile manually')
        for table,subnet in [('public_rt','public'),('private_rt','private')]:
            owned(j,table); owned(j,subnet)
            assoc=call(['ec2','associate-route-table','--route-table-id',ids[table],'--subnet-id',ids[subnet],'--query','AssociationId'],j)
            if not isinstance(assoc,str): raise Stop('Association response missing ID; reconcile manually')
            j.remember(subnet+'_association',assoc)
        j.data['status']='created_validation_pending'; j.save(); print('Creation complete; independent validation required.',flush=True)
    except BaseException:
        j.data['status']='partial_or_ambiguous'; j.save(); raise

def main():
    p=argparse.ArgumentParser(); p.add_argument('--apply',action='store_true'); p.add_argument('--confirm-network-only',action='store_true')
    p.add_argument('--state-dir',default=str(ROOT.parent/'member2-phase02-local'))
    args=p.parse_args()
    if args.apply:
        if not args.confirm_network_only: raise Stop('Apply requires --confirm-network-only after course and team approval')
        apply(args.state_dir)
    else: print(json.dumps(plan(),indent=2))

if __name__=='__main__':
    try: main()
    except Stop as e: print('BLOCKED: '+str(e),file=sys.stderr); sys.exit(1)
