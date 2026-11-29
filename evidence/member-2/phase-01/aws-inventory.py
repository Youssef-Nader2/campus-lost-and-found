"""Read-only, profile-pinned AWS inventory; never persist raw AWS responses."""
import ipaddress, json, os, pathlib, re, shutil, subprocess, sys

out=pathlib.Path(sys.argv[1]);out.parent.mkdir(parents=True,exist_ok=True)
env=os.environ.copy()
for key in ['AWS_ACCESS_KEY_ID','AWS_SECRET_ACCESS_KEY','AWS_SESSION_TOKEN','AWS_SECURITY_TOKEN','AWS_PROFILE','AWS_DEFAULT_PROFILE','AWS_WEB_IDENTITY_TOKEN_FILE','AWS_ROLE_ARN','AWS_CONTAINER_CREDENTIALS_FULL_URI','AWS_CONTAINER_CREDENTIALS_RELATIVE_URI']:
    env.pop(key,None)
env.update(AWS_PROFILE='campus-lab',AWS_REGION='us-east-1',AWS_DEFAULT_REGION='us-east-1',AWS_EC2_METADATA_DISABLED='true',AWS_PAGER='')
aws=shutil.which('aws'); planned=ipaddress.ip_network('10.0.0.0/16');results=[]
def error(stderr):
    m=re.search(r'An error occurred \(([^)]+)\)',stderr)
    if m and re.fullmatch(r'[A-Za-z0-9._-]+',m.group(1)):return m.group(1)
    for key,value in [('expired','ExpiredCredentials'),('could not be found','ProfileNotFound'),('Unable to locate credentials','NoCredentials'),('Could not connect','ConnectionError')]:
        if key.lower() in stderr.lower():return value
    return 'UnclassifiedError; raw response withheld'
def call(label,args,transform):
    cmd=[aws,*args,'--profile','campus-lab','--region','us-east-1','--no-cli-pager','--output','json']
    try:
        p=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace',env=env,timeout=60)
        if p.returncode:
            record={'check':label,'status':'FAIL','exit_code':p.returncode,'error':error(p.stderr)}
        else:
            record={'check':label,'status':'PASS','exit_code':0,'result':transform(json.loads(p.stdout))}
    except subprocess.TimeoutExpired:record={'check':label,'status':'FAIL','error':'Timeout'}
    except Exception as exc:record={'check':label,'status':'FAIL','error':type(exc).__name__}
    results.append(record); print(json.dumps(record),flush=True)
    out.write_text(json.dumps({'profile':'campus-lab','region':'us-east-1','checks':results},indent=2)+'\n',encoding='utf-8')
    if record.get('error') in ['ExpiredToken','ExpiredTokenException','ExpiredCredentials','InvalidClientTokenId','UnrecognizedClientException','NoCredentials','ProfileNotFound']:
        print('Authentication problem; stopping further AWS calls.',flush=True);sys.exit(2)
    return record
def identity(d):
    a=d.get('Arn',''); m=re.search(r':assumed-role/([^/]+)/',a) or re.search(r':role/(.+)$',a)
    role=m.group(1).split('/')[-1] if m else 'not a role'
    return {'role':role if re.fullmatch(r'[A-Za-z0-9+=,._-]{1,64}',role) and not re.search(r'\d{12}',role) else '[redacted]'}
def overlap(c):
    try:return ipaddress.ip_network(c,strict=False).overlaps(planned)
    except ValueError:return False
def vpcs(rows):
    return {'count':len(rows),'default':sum(x.get('IsDefault') is True for x in rows),'non_default':sum(x.get('IsDefault') is False for x in rows),'overlap_with_10_0_0_0_16':sum(any(overlap(c) for c in (x.get('Cidrs') or [])) for x in rows)}
def subnets(rows):return {'count':len(rows),'overlap_with_10_0_0_0_16':sum(overlap(x['Cidr']) for x in rows if x.get('Cidr')),'auto_public_ipv4_enabled':sum(x.get('PublicIp') is True for x in rows)}
def routes(rows):return {'count':len(rows),'tables_with_ipv4_default_to_igw':sum(any(r.get('Destination')=='0.0.0.0/0' and (r.get('Gateway') or '').startswith('igw-') for r in (x.get('Routes') or [])) for x in rows)}
def groups(rows):
    counts={str(port):0 for port in [22,80,5432,8001]}
    for group in rows:
        for rule in group.get('Ingress') or []:
            if not ('0.0.0.0/0' in (rule.get('IPv4') or []) or '::/0' in (rule.get('IPv6') or [])):continue
            for port in [22,80,5432,8001]:
                if rule.get('Protocol')=='-1' or (rule.get('Protocol') in ['tcp','6'] and (rule.get('From') or 0)<=port<=(rule.get('To') or 0)):counts[str(port)]+=1
    return {'count':len(rows),'world_open_ingress_rules_by_port':counts,'note':'Inventory only; groups may not be attached and no external probe was made'}

call('sts_identity',['sts','get-caller-identity'],identity)
call('availability_zones',['ec2','describe-availability-zones','--filters','Name=state,Values=available','--query','AvailabilityZones[].{Zone:ZoneName,State:State,OptIn:OptInStatus}'],lambda d:d)
call('vpcs',['ec2','describe-vpcs','--query','Vpcs[].{IsDefault:IsDefault,Cidrs:CidrBlockAssociationSet[].CidrBlock}'],vpcs)
call('subnets',['ec2','describe-subnets','--query','Subnets[].{Cidr:CidrBlock,State:State,PublicIp:MapPublicIpOnLaunch}'],subnets)
call('route_tables',['ec2','describe-route-tables','--query','RouteTables[].{Routes:Routes[].{Destination:DestinationCidrBlock,Gateway:GatewayId}}'],routes)
call('internet_gateways',['ec2','describe-internet-gateways','--query','InternetGateways[].{Attachments:length(Attachments[])}'],lambda d:{'count':len(d),'attached':sum(x.get('Attachments',0)>0 for x in d)})
call('security_groups',['ec2','describe-security-groups','--query','SecurityGroups[].{Ingress:IpPermissions[].{From:FromPort,To:ToPort,Protocol:IpProtocol,IPv4:IpRanges[].CidrIp,IPv6:Ipv6Ranges[].CidrIpv6}}'],groups)
call('instances',['ec2','describe-instances','--query','length(Reservations[].Instances[])'],lambda d:{'count':d})
call('key_pairs',['ec2','describe-key-pairs','--query','KeyPairs[].KeyType'],lambda d:{'count':len(d),'key_types':sorted(set(x for x in d if x in ['rsa','ed25519']))})
call('t3_small_offerings',['ec2','describe-instance-type-offerings','--location-type','availability-zone','--filters','Name=instance-type,Values=t3.small','--query','InstanceTypeOfferings[].Location'],lambda d:{'zones':sorted(x for x in d if re.fullmatch(r'us-east-1[a-f]',x))})
call('instance_types',['ec2','describe-instance-types','--instance-types','t3.micro','t3.small','t3.medium','--query','InstanceTypes[].{Type:InstanceType,CPUs:VCpuInfo.DefaultVCpus,MemoryMiB:MemoryInfo.SizeInMiB,Architectures:ProcessorInfo.SupportedArchitectures}'],lambda d:d)
call('latest_amazon_linux_2023',['ec2','describe-images','--owners','amazon','--filters','Name=name,Values=al2023-ami-2023*-kernel-*-x86_64','Name=state,Values=available','Name=is-public,Values=true','--query','reverse(sort_by(Images, &CreationDate))[0].{Name:Name,ImageId:ImageId,Created:CreationDate,Architecture:Architecture,RootDeviceType:RootDeviceType,Virtualization:VirtualizationType}'],lambda d:d if d and re.fullmatch(r'ami-[0-9a-f]+',d.get('ImageId','')) else {'status':'No matching official image returned'})
call('lab_instance_profile',['iam','get-instance-profile','--instance-profile-name','LabInstanceProfile','--query','InstanceProfile.{Profile:InstanceProfileName,Roles:Roles[].RoleName}'],lambda d:d)
