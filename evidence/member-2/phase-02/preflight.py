"""Read-only, profile-pinned inventory; persist only allowlisted aggregates."""
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

OUT = Path(__file__).with_name('preflight.json')
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith('AWS_')}
ENV.update(AWS_PROFILE='campus-lab', AWS_REGION='us-east-1', AWS_DEFAULT_REGION='us-east-1',
           AWS_EC2_METADATA_DISABLED='true', AWS_IGNORE_CONFIGURED_ENDPOINT_URLS='true', AWS_PAGER='')
AWS = shutil.which('aws')
COMMON = ['--profile', 'campus-lab', '--region', 'us-east-1', '--no-cli-pager', '--output', 'json']
records = []
names = {'campus-lf-vpc', 'campus-lf-public', 'campus-lf-private', 'campus-lf-igw',
         'campus-lf-public-rt', 'campus-lf-private-rt'}

def save():
    OUT.write_text(json.dumps({'collected_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'profile':'campus-lab', 'region':'us-east-1', 'checks':records}, indent=2)+'\n', encoding='utf-8')

def run(label, args, reduce):
    cmd = [AWS, *args, *COMMON]
    try:
        p = subprocess.run(cmd, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=45)
        if p.returncode:
            m = re.search(r'An error occurred \(([^)]+)\)', p.stderr)
            err = m.group(1) if m and re.fullmatch(r'[A-Za-z0-9._-]+', m.group(1)) else 'UnclassifiedError (raw output withheld)'
            r = {'check':label,'status':'FAIL','exit_code':p.returncode,'error':err,'arguments':args}
        else:
            r = {'check':label,'status':'PASS','exit_code':0,'result':reduce(json.loads(p.stdout)),'arguments':args}
    except Exception as ex:
        r = {'check':label,'status':'FAIL','error':type(ex).__name__,'arguments':args}
    records.append(r); save(); print(json.dumps(r), flush=True)
    if label == 'identity' and (r['status'] != 'PASS' or r.get('result',{}).get('role') != 'voclabs'):
        sys.exit(2)
    if r.get('error') in {'ExpiredToken','ExpiredTokenException','InvalidClientTokenId','UnrecognizedClientException'}:
        sys.exit(2)
    return r

def role(x):
    m = re.search(r':assumed-role/([^/]+)/', x.get('Arn',''))
    return {'role':'voclabs' if m and m.group(1) == 'voclabs' else 'unexpected role (withheld)'}

def marked(tags):
    t = {v.get('Key'):v.get('Value') for v in (tags or [])}
    return t.get('Name') in names or t.get('Project') == 'CampusLostAndFound' or t.get('ManagedBy') == 'Member2'

def network(rows, typ):
    result = {'count':len(rows), 'project_or_name_matches':sum(marked(r.get('Tags')) for r in rows)}
    if typ == 'vpcs':
        result.update(default=sum(r.get('Default') is True for r in rows), non_default=sum(r.get('Default') is False for r in rows),
                      cidr_overlap=sum(any(ipaddress.ip_network(c,strict=False).overlaps(ipaddress.ip_network('10.0.0.0/16')) for c in (r.get('CIDRs') or [])) for r in rows))
    if typ == 'subnets':
        result.update(cidr_overlap=sum(ipaddress.ip_network(r['CIDR'],strict=False).overlaps(ipaddress.ip_network('10.0.0.0/16')) for r in rows if r.get('CIDR')),
                      auto_public_ipv4=sum(r.get('Public') is True for r in rows))
    if typ == 'routes':
        result['ipv4_default_to_igw'] = sum(any(x.get('Destination') == '0.0.0.0/0' and (x.get('Gateway') or '').startswith('igw-') for x in (r.get('Routes') or [])) for r in rows)
    if typ == 'igws': result['attached'] = sum((r.get('AttachmentCount') or 0)>0 for r in rows)
    if typ == 'groups':
        counts = {str(p):0 for p in (22,80,5432,8001)}
        for r in rows:
            for rule in r.get('Ingress') or []:
                if '0.0.0.0/0' not in (rule.get('IPv4') or []) and '::/0' not in (rule.get('IPv6') or []): continue
                for p in (22,80,5432,8001):
                    if rule.get('Protocol') == '-1' or (rule.get('Protocol') in ('tcp','6') and (rule.get('From') or 0) <= p <= (rule.get('To') or 0)): counts[str(p)] += 1
        result['world_open_ingress_rules_by_port'] = counts
    return result

if not AWS: raise SystemExit('AWS CLI unavailable')
run('identity',['sts','get-caller-identity'],role)
run('availability_zones',['ec2','describe-availability-zones','--filters','Name=state,Values=available','--query','AvailabilityZones[].{Zone:ZoneName,State:State}'],lambda x:sorted(a['Zone'] for a in x if re.fullmatch(r'us-east-1[a-f]',a['Zone'])))
checks = [
 ('vpcs',['ec2','describe-vpcs','--query','Vpcs[].{Default:IsDefault,CIDRs:CidrBlockAssociationSet[].CidrBlock,Tags:Tags}'],'vpcs'),
 ('subnets',['ec2','describe-subnets','--query','Subnets[].{CIDR:CidrBlock,Public:MapPublicIpOnLaunch,Tags:Tags}'],'subnets'),
 ('route_tables',['ec2','describe-route-tables','--query','RouteTables[].{Tags:Tags,Routes:Routes[].{Destination:DestinationCidrBlock,Gateway:GatewayId}}'],'routes'),
 ('internet_gateways',['ec2','describe-internet-gateways','--query','InternetGateways[].{Tags:Tags,AttachmentCount:length(Attachments[])}'],'igws'),
 ('security_groups',['ec2','describe-security-groups','--query','SecurityGroups[].{Tags:Tags,Ingress:IpPermissions[].{From:FromPort,To:ToPort,Protocol:IpProtocol,IPv4:IpRanges[].CidrIp,IPv6:Ipv6Ranges[].CidrIpv6}}'],'groups')]
for label,args,typ in checks: run(label,args,lambda x,typ=typ:network(x,typ))
run('vpc_quota',['service-quotas','get-service-quota','--service-code','vpc','--quota-code','L-F678F1CE','--query','Quota.Value'],lambda x:{'vpcs_per_region':x})
