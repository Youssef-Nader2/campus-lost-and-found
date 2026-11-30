"""Read-only, profile-pinned Phase 03 preflight with sanitized outputs."""
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(os.environ.get('M2_PREFLIGHT_OUTPUT',str(Path(__file__).with_name('preflight.json'))))
ENV={k:v for k,v in os.environ.items() if not k.upper().startswith('AWS_')}
ENV.update(AWS_EC2_METADATA_DISABLED='true',AWS_IGNORE_CONFIGURED_ENDPOINT_URLS='true',AWS_PAGER='')
COMMON=['--profile','campus-lab','--region','us-east-1','--no-cli-pager','--output','json']
AWS=shutil.which('aws'); results=[]

def save():
    OUT.write_text(json.dumps({'collected_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'profile':'campus-lab','region':'us-east-1','checks':results},indent=2)+'\n',encoding='utf-8')
def invoke(label,args,transform):
    try:
        p=subprocess.run([AWS,*args,*COMMON],capture_output=True,text=True,encoding='utf-8',errors='replace',env=ENV,timeout=60)
        if p.returncode:
            m=re.search(r'An error occurred \(([^)]+)\)',p.stderr)
            error=m.group(1) if m and re.fullmatch(r'[A-Za-z0-9._-]+',m.group(1)) else 'unclassified; raw output withheld'
            rec={'check':label,'status':'FAIL','exit_code':p.returncode,'error':error}
        else: rec={'check':label,'status':'PASS','exit_code':0,'result':transform(json.loads(p.stdout))}
    except Exception as ex: rec={'check':label,'status':'FAIL','error':type(ex).__name__}
    results.append(rec);save();print(json.dumps(rec),flush=True)
    if label=='identity' and (rec['status']!='PASS' or rec.get('result')!='voclabs'):raise SystemExit(2)
    if rec.get('error') in {'ExpiredToken','ExpiredTokenException','InvalidClientTokenId','UnrecognizedClientException'}:raise SystemExit(2)
    return rec
def role(data):
    m=re.search(r':assumed-role/([^/]+)/',data.get('Arn',''))
    return 'voclabs' if m and m.group(1)=='voclabs' else 'unexpected role; withheld'
def tagmap(x):return {t['Key']:t['Value'] for t in (x.get('Tags') or [])}

if not AWS:raise SystemExit('AWS CLI unavailable')
committed=json.loads((ROOT/'evidence/member-2/phase-02/project-manifest.json').read_text(encoding='utf-8'))
local=json.loads((ROOT.parent/'member2-phase02-local/manifest.json').read_text(encoding='utf-8'))
if committed['ids']!=local['ids'] or committed['run_id']!=local['run_id']:
    results.append({'check':'local_manifest_consistency','status':'FAIL'});save();raise SystemExit(2)
ids=local['ids']; run=local['run_id']; results.append({'check':'local_manifest_consistency','status':'PASS'});save()
invoke('identity',['sts','get-caller-identity'],role)

def owner(x,name):
    expected={'Name':name,'Project':'CampusLostAndFound','ManagedBy':'Member2','Phase':'02','Environment':'learner-lab','RunId':run}
    return all(tagmap(x).get(k)==v for k,v in expected.items())
def vpc(rows):return len(rows)==1 and rows[0].get('VpcId')==ids['vpc'] and rows[0].get('CidrBlock')=='10.0.0.0/16' and rows[0].get('State')=='available' and owner(rows[0],'campus-lf-vpc')
def subnets(rows):
    desired=[('public','10.0.1.0/24','campus-lf-public'),('private','10.0.2.0/24','campus-lf-private')]
    return len(rows)==2 and all(any(x.get('SubnetId')==ids[label] and x.get('VpcId')==ids['vpc'] and x.get('CidrBlock')==cidr and x.get('AvailabilityZone')=='us-east-1a' and x.get('State')=='available' and x.get('MapPublicIpOnLaunch') is False and owner(x,name) for x in rows) for label,cidr,name in desired)
def igw(rows):return len(rows)==1 and owner(rows[0],'campus-lf-igw') and len(rows[0].get('Attachments',[]))==1 and rows[0]['Attachments'][0].get('VpcId')==ids['vpc'] and rows[0]['Attachments'][0].get('State')=='available'
def routes(rows):
    if len(rows)!=3:return False
    def table(label,name,sub):
        selected=[r for r in rows if r.get('RouteTableId')==ids[label]]
        if len(selected)!=1:return False
        r=selected[0]; routes=r.get('Routes',[]); local=[x for x in routes if x.get('DestinationCidrBlock')=='10.0.0.0/16' and x.get('GatewayId')=='local' and x.get('State')=='active']; default=[x for x in routes if x.get('DestinationCidrBlock')=='0.0.0.0/0' and x.get('GatewayId')==ids['igw'] and x.get('State')=='active']
        associated=any(a.get('SubnetId')==ids[sub] and a.get('RouteTableAssociationId')==ids[sub+'_association'] and a.get('AssociationState',{}).get('State')=='associated' for a in r.get('Associations',[]))
        return owner(r,name) and r.get('VpcId')==ids['vpc'] and bool(local) and associated and (len(routes)==2 and bool(default) if sub=='public' else len(routes)==1)
    return table('public_rt','campus-lf-public-rt','public') and table('private_rt','campus-lf-private-rt','private')

invoke('project_vpc',['ec2','describe-vpcs','--vpc-ids',ids['vpc'],'--query','Vpcs'],vpc)
def other_vpcs(rows):
    target=ipaddress.ip_network('10.0.0.0/16')
    others=[x for x in rows if x.get('VpcId')!=ids['vpc']]
    return {'overlapping_other_vpcs':sum(any(ipaddress.ip_network(c,strict=False).overlaps(target) for c in (x.get('CIDRs') or [])) for x in others),
            'other_project_marked_vpcs':sum(tagmap(x).get('Name')=='campus-lf-vpc' or tagmap(x).get('Project')=='CampusLostAndFound' for x in others)}
invoke('other_vpc_conflicts',['ec2','describe-vpcs','--query','Vpcs[].{VpcId:VpcId,CIDRs:CidrBlockAssociationSet[].CidrBlock,Tags:Tags}'],other_vpcs)
for attr,key in [('enableDnsSupport','dns_support'),('enableDnsHostnames','dns_hostnames')]:
    invoke(key,['ec2','describe-vpc-attribute','--vpc-id',ids['vpc'],'--attribute',attr],lambda x,key=key:x.get('EnableDnsSupport' if key=='dns_support' else 'EnableDnsHostnames',{}).get('Value') is True)
f='Name=vpc-id,Values='+ids['vpc']
invoke('project_subnets',['ec2','describe-subnets','--filters',f,'--query','Subnets'],subnets)
invoke('project_gateway',['ec2','describe-internet-gateways','--internet-gateway-ids',ids['igw'],'--query','InternetGateways'],igw)
invoke('project_routes',['ec2','describe-route-tables','--filters',f,'--query','RouteTables'],routes)
def instance_counts(rows):
    return {'in_project_vpc':sum(x.get('VpcId')==ids['vpc'] and x.get('State')!='terminated' for x in rows),
       'phase03_tagged':sum(tagmap(x).get('Project')=='CampusLostAndFound' and tagmap(x).get('Phase')=='03' and x.get('State')!='terminated' for x in rows)}
invoke('instances',['ec2','describe-instances','--query','Reservations[].Instances[].{VpcId:VpcId,State:State.Name,Tags:Tags}'],instance_counts)
def groups(rows):
    return {'phase03_or_compute_name':sum(tagmap(x).get('Name')=='campus-lf-ec2-sg' or (tagmap(x).get('Project')=='CampusLostAndFound' and tagmap(x).get('Phase')=='03') for x in rows)}
invoke('security_groups',['ec2','describe-security-groups','--query','SecurityGroups[].{Tags:Tags}'],groups)
invoke('key_pair_metadata',['ec2','describe-key-pairs','--query','KeyPairs[].{Type:KeyType}'],lambda x:{'count':len(x),'types':sorted(set(y.get('Type') for y in x if y.get('Type') in ['rsa','ed25519']))})
invoke('t3_small_az_offering',['ec2','describe-instance-type-offerings','--location-type','availability-zone','--filters','Name=instance-type,Values=t3.small','Name=location,Values=us-east-1a','--query','InstanceTypeOfferings[].InstanceType'],lambda x:'t3.small' in x)
invoke('instance_type',['ec2','describe-instance-types','--instance-types','t3.small','--query','InstanceTypes[].{Type:InstanceType,CPU:VCpuInfo.DefaultVCpus,MemoryMiB:MemoryInfo.SizeInMiB,Architectures:ProcessorInfo.SupportedArchitectures}'],lambda x:x)
invoke('candidate_amazon_linux_2023',['ec2','describe-images','--owners','amazon','--filters','Name=name,Values=al2023-ami-2023*-kernel-*-x86_64','Name=state,Values=available','Name=is-public,Values=true','--query','reverse(sort_by(Images, &CreationDate))[0].{ImageId:ImageId,Name:Name,Created:CreationDate,Architecture:Architecture,RootDeviceName:RootDeviceName,RootDeviceType:RootDeviceType,BlockDevices:BlockDeviceMappings[].{DeviceName:DeviceName,Size:Ebs.VolumeSize}}'],lambda x:x)
invoke('standard_instance_vcpu_quota',['service-quotas','get-service-quota','--service-code','ec2','--quota-code','L-1216C47A','--query','Quota.Value'],lambda x:x)
