"""Independently describe owned compute; save only project IDs and safe facts."""
import datetime
import json
from pathlib import Path
import sys
from compute_aws import AWS, AWSFailure
from compute_runtime import Blocked, Journal, describe_owned, exact_ssh_ingress, instance_rows, network_ids, owned_group, tagged

ROOT=Path(__file__).resolve().parents[2]
def main():
    aws=AWS();aws.require_history_disabled();aws.identity()
    j=Journal.load(Path.home()/'.ssh/campus-lab/phase03-journal.json');n=network_ids();row=describe_owned(aws,j,n)
    if row.get('State',{}).get('Name')!='stopped':raise Blocked('Expected owned instance is not stopped')
    image=row.get('ImageId');device=row.get('RootDeviceName');maps=row.get('BlockDeviceMappings',[])
    roots=[x for x in maps if x.get('DeviceName')==device]
    if len(roots)!=1:raise Blocked('Root volume mapping unavailable')
    vid=roots[0].get('Ebs',{}).get('VolumeId');vols=aws.call(['ec2','describe-volumes','--volume-ids',vid,'--query','Volumes'])
    if len(vols)!=1:raise Blocked('Expected root volume unavailable')
    vol=vols[0];credit=aws.call(['ec2','describe-instance-credit-specifications','--instance-ids',j.data['instance_id'],'--query','InstanceCreditSpecifications'])
    group=owned_group(aws,j,n);cidr=(Path.home()/'.ssh/campus-lab/ssh-cidr.txt').read_text(encoding='utf-8').strip()
    outbound=group.get('IpPermissionsEgress') or []
    default_egress=len(outbound)==1 and outbound[0].get('IpProtocol')=='-1' and [x.get('CidrIp') for x in outbound[0].get('IpRanges',[])]==['0.0.0.0/0'] and not outbound[0].get('Ipv6Ranges') and not outbound[0].get('UserIdGroupPairs') and not outbound[0].get('PrefixListIds')
    instance_set=instance_rows(aws,['--filters','Name=vpc-id,Values='+n['vpc']]);live=[x for x in instance_set if x.get('State',{}).get('Name')!='terminated']
    nat=aws.call(['ec2','describe-nat-gateways','--filter','Name=vpc-id,Values='+n['vpc'],'--query','NatGateways[].State'])
    eips=aws.call(['ec2','describe-addresses','--filters','Name=tag:Project,Values=CampusLostAndFound','--query','length(Addresses[])'])
    checks={'stopped':True,'instance_owned':tagged(row,j.data['run_id'],'campus-lf-ec2'),
        'one_project_vpc_instance':len(live)==1 and live[0].get('InstanceId')==j.data['instance_id'],
        'instance_type_t3_small':row.get('InstanceType')=='t3.small','az_us_east_1a':row.get('Placement',{}).get('AvailabilityZone')=='us-east-1a',
        'public_subnet':row.get('VpcId')==n['vpc'] and row.get('SubnetId')==n['public'],
        'imdsv2_required':row.get('MetadataOptions',{}).get('HttpTokens')=='required',
        'single_project_security_group':[x.get('GroupId') for x in row.get('SecurityGroups',[])]==[j.data['group_id']],
        'ssh_only_approved_source':exact_ssh_ingress(group,cidr),'default_ipv4_outbound_only':default_egress,'no_attached_profile':not bool(row.get('IamInstanceProfile')),
        'one_root_volume':len(maps)==1,'root_delete_on_termination':roots[0].get('Ebs',{}).get('DeleteOnTermination') is True,
        'root_encrypted_gp3_8gib':vol.get('Encrypted') is True and vol.get('VolumeType')=='gp3' and vol.get('Size')==8,
        'root_project_tags':tagged(vol,j.data['run_id'],'campus-lf-root'),
        'standard_t3_credits':len(credit)==1 and credit[0].get('CpuCredits')=='standard',
        'no_project_nat_gateways':not any(x!='deleted' for x in nat),'no_project_tagged_eip':eips==0}
    report={'collected_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,
        'project_only_ids':{'instance':j.data['instance_id'],'security_group':j.data['group_id'],'root_volume':vid,'vpc':n['vpc'],'public_subnet':n['public']},
        'observed':{'state':'stopped','image':image,'instance_type':row.get('InstanceType'),'az':row.get('Placement',{}).get('AvailabilityZone'),
            'private_address_present':bool(row.get('PrivateIpAddress')),'public_address_present':bool(row.get('PublicIpAddress')),
            'root_gib':vol.get('Size'),'root_type':vol.get('VolumeType'),'root_encrypted':vol.get('Encrypted'),
            'security_group_outbound':'all protocols to IPv4 internet' if default_egress else 'different or additional rules',
            'instance_profile_attached':bool(row.get('IamInstanceProfile')),'cpu_credits':credit[0].get('CpuCredits') if len(credit)==1 else 'unknown'},
        'events':j.data.get('events',[]),'aws_call_results':j.data.get('aws_calls',[]),
        'privacy_note':'No account ID, address, key, raw identity or console output is stored.'}
    dest=ROOT/'evidence/member-2/phase-03/recovery/final-inventory.json';dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'state':'stopped','checks':checks}))
    return 0 if report['status']=='PASS' else 2

if __name__=='__main__':
    try:raise SystemExit(main())
    except (AWSFailure,Blocked,OSError,KeyError,ValueError) as exc:
        print('BLOCKED: final independent evidence unavailable ('+type(exc).__name__+')',file=sys.stderr);raise SystemExit(2)
