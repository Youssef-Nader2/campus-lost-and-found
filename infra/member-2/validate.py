"""Read-only validation of the project network; raw responses remain in memory."""
import argparse
import datetime
import json
from pathlib import Path
import sys
import network

def evaluate(s, manifest):
    ids=manifest['ids']; run=manifest['run_id']; checks={}
    expected={'Name':'',**network.FIXED,'RunId':run}
    def owned(obj,label):
        want={**expected,'Name':network.SPECS[label][1]}; t=network.tags(obj.get('Tags'))
        return all(t.get(k)==v for k,v in want.items())
    def route(r,dest,gateway):
        return r.get('DestinationCidrBlock')==dest and r.get('GatewayId')==gateway and r.get('State')=='active'
    def assoc(rt,subnet,association):
        return any(a.get('SubnetId')==subnet and a.get('RouteTableAssociationId')==association and a.get('AssociationState',{}).get('State')=='associated' for a in rt.get('Associations',[]))
    v=s['vpc']; checks['vpc_identity_cidr_state_tags']=v.get('VpcId')==ids['vpc'] and v.get('CidrBlock')=='10.0.0.0/16' and v.get('State')=='available' and owned(v,'vpc') and not v.get('Ipv6CidrBlockAssociationSet')
    checks['dns_support_and_hostnames']=s['dns_support'] is True and s['dns_hostnames'] is True
    subnets=s['subnets']; checks['exactly_two_subnets']=len(subnets)==2
    for label,cidr in [('public','10.0.1.0/24'),('private','10.0.2.0/24')]:
        rows=[x for x in subnets if x.get('SubnetId')==ids[label]]
        checks[label+'_subnet']=len(rows)==1 and rows[0].get('VpcId')==ids['vpc'] and rows[0].get('CidrBlock')==cidr and rows[0].get('AvailabilityZone')=='us-east-1a' and rows[0].get('State')=='available' and rows[0].get('MapPublicIpOnLaunch') is False and not rows[0].get('Ipv6CidrBlockAssociationSet') and owned(rows[0],label)
    igw=s['igw']; attachments=igw.get('Attachments',[])
    checks['gateway_owned_and_attached']=igw.get('InternetGatewayId')==ids['igw'] and owned(igw,'igw') and len(attachments)==1 and attachments[0].get('VpcId')==ids['vpc'] and attachments[0].get('State')=='available'
    rts=s['route_tables']; checks['three_project_route_tables']=len(rts)==3
    def rt(id): return next((x for x in rts if x.get('RouteTableId')==id),{})
    public=rt(ids['public_rt']); private=rt(ids['private_rt']); mains=[x for x in rts if any(a.get('Main') is True for a in x.get('Associations',[]))]
    pr=public.get('Routes',[]); qr=private.get('Routes',[])
    checks['public_route_and_association']=public.get('VpcId')==ids['vpc'] and owned(public,'public_rt') and len(pr)==2 and any(route(r,'10.0.0.0/16','local') for r in pr) and any(route(r,'0.0.0.0/0',ids['igw']) for r in pr) and assoc(public,ids['public'],ids['public_association'])
    checks['private_local_only_and_association']=private.get('VpcId')==ids['vpc'] and owned(private,'private_rt') and len(qr)==1 and route(qr[0],'10.0.0.0/16','local') and assoc(private,ids['private'],ids['private_association'])
    checks['main_route_local_only']=len(mains)==1 and len(mains[0].get('Routes',[]))==1 and route(mains[0]['Routes'][0],'10.0.0.0/16','local')
    checks['no_project_instances']=s['instance_count']==0
    checks['no_project_nat_gateways']=s['nat_count']==0
    checks['no_project_tagged_eips']=s['tagged_eip_count']==0
    checks['only_inherent_default_security_group']=len(s['groups'])==1 and s['groups'][0].get('GroupName')=='default'
    checks['only_inherent_default_network_acl']=len(s['acls'])==1 and s['acls'][0].get('IsDefault') is True
    return checks

def main():
    p=argparse.ArgumentParser(); p.add_argument('--state-dir',default=str(network.ROOT.parent/'member2-phase02-local')); args=p.parse_args()
    manifest=json.loads((Path(args.state_dir)/'manifest.json').read_text(encoding='utf-8')); ids=manifest['ids']
    if manifest['status'] not in ('created_validation_pending','validated'): raise network.Stop('Incomplete manifest; reconcile before validation')
    network.identity(); calls=[{'check':'identity','arguments':['sts','get-caller-identity',*network.COMMON],'exit_code':0}]
    def get(label, args):
        try: result=network.call(args); calls.append({'check':label,'arguments':[*args,*network.COMMON],'exit_code':0}); return result
        except network.Stop as e: calls.append({'check':label,'arguments':[*args,*network.COMMON],'status':'FAIL','error':str(e)}); raise
    def one(rows):
        if len(rows)!=1: raise network.Stop('Expected exactly one resource in independent query')
        return rows[0]
    f='Name=vpc-id,Values='+ids['vpc']
    s={}
    s['vpc']=one(get('vpc',['ec2','describe-vpcs','--vpc-ids',ids['vpc'],'--query','Vpcs']))
    for attr,key in [('enableDnsSupport','dns_support'),('enableDnsHostnames','dns_hostnames')]:
        obj=get(key,['ec2','describe-vpc-attribute','--vpc-id',ids['vpc'],'--attribute',attr]); s[key]=obj.get('EnableDnsSupport' if key=='dns_support' else 'EnableDnsHostnames',{}).get('Value')
    s['subnets']=get('subnets',['ec2','describe-subnets','--filters',f,'--query','Subnets'])
    s['igw']=one(get('igw',['ec2','describe-internet-gateways','--internet-gateway-ids',ids['igw'],'--query','InternetGateways']))
    s['route_tables']=get('route_tables',['ec2','describe-route-tables','--filters',f,'--query','RouteTables'])
    s['groups']=get('groups',['ec2','describe-security-groups','--filters',f,'--query','SecurityGroups[].{GroupId:GroupId,GroupName:GroupName}'])
    s['acls']=get('acls',['ec2','describe-network-acls','--filters',f,'--query','NetworkAcls[].{NetworkAclId:NetworkAclId,IsDefault:IsDefault}'])
    s['instance_count']=get('instances',['ec2','describe-instances','--filters',f,'--query','length(Reservations[].Instances[])'])
    nats=get('nat_gateways',['ec2','describe-nat-gateways','--filter',f,'--query','NatGateways[].State']); s['nat_count']=sum(x!='deleted' for x in nats)
    eips=get('tagged_eips',['ec2','describe-addresses','--filters','Name=tag:Project,Values=CampusLostAndFound','--query','length(Addresses[])']); s['tagged_eip_count']=eips
    checks=evaluate(s,manifest)
    report={'collected_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,'calls':calls,'note':'Command arguments contain only project IDs. No connectivity or unrelated-resource content comparison was performed.'}
    dest=network.ROOT/'evidence/member-2/phase-02/post-validation.json'; dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    def pick(obj,fields): return {k:obj.get(k) for k in fields}
    main=next((x for x in s['route_tables'] if any(a.get('Main') is True for a in x.get('Associations',[]))),{})
    inventory={'project_ids':ids,'run_id':manifest['run_id'],'vpc':pick(s['vpc'],['VpcId','CidrBlock','State']),
        'dns_support':s['dns_support'],'dns_hostnames':s['dns_hostnames'],
        'subnets':[pick(x,['SubnetId','VpcId','CidrBlock','AvailabilityZone','State','MapPublicIpOnLaunch']) for x in s['subnets']],
        'gateway':{'InternetGatewayId':s['igw'].get('InternetGatewayId'),'Attachments':[pick(x,['VpcId','State']) for x in s['igw'].get('Attachments',[])]},
        'route_tables':[{'RouteTableId':x.get('RouteTableId'),'VpcId':x.get('VpcId'),
            'Routes':[pick(r,['DestinationCidrBlock','GatewayId','State']) for r in x.get('Routes',[])],
            'Associations':[pick(a,['RouteTableAssociationId','SubnetId','Main','AssociationState']) for a in x.get('Associations',[])]} for x in s['route_tables']],
        'inherent':{'main_route_table_id':main.get('RouteTableId'),'default_security_groups':s['groups'],'default_network_acls':s['acls']},
        'project_instance_count':s['instance_count'],'project_nat_gateway_count':s['nat_count'],'project_tagged_eip_count':s['tagged_eip_count']}
    (dest.parent/'post-inventory.json').write_text(json.dumps(inventory,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'checks':checks},indent=2));
    if report['status']!='PASS': raise SystemExit(1)
    manifest['status']='validated'; (Path(args.state_dir)/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    try: main()
    except (network.Stop, OSError,KeyError,ValueError) as ex: print('BLOCKED: '+str(ex),file=sys.stderr); sys.exit(1)
