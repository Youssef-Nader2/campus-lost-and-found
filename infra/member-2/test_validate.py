"""Synthetic tests for the independent, non-destructive network validator."""
import copy
import unittest
import network
from validate import evaluate

IDS={'vpc':'vpc-synthetic','public':'subnet-public','private':'subnet-private','igw':'igw-synthetic',
     'public_rt':'rtb-public','private_rt':'rtb-private','public_association':'rtbassoc-public','private_association':'rtbassoc-private'}
MANIFEST={'ids':IDS,'run_id':'m2p02-synthetic'}
def tags(label):
    return [{'Key':k,'Value':v} for k,v in {'Name':network.SPECS[label][1],**network.FIXED,'RunId':MANIFEST['run_id']}.items()]
def subnet(label,cidr):
    return {'SubnetId':IDS[label],'VpcId':IDS['vpc'],'CidrBlock':cidr,'AvailabilityZone':'us-east-1a','State':'available','MapPublicIpOnLaunch':False,'Tags':tags(label)}
def route(dest,gateway): return {'DestinationCidrBlock':dest,'GatewayId':gateway,'State':'active'}
def fixture():
    return {'vpc':{'VpcId':IDS['vpc'],'CidrBlock':'10.0.0.0/16','State':'available','Tags':tags('vpc')},
    'dns_support':True,'dns_hostnames':True,'subnets':[subnet('public','10.0.1.0/24'),subnet('private','10.0.2.0/24')],
    'igw':{'InternetGatewayId':IDS['igw'],'Tags':tags('igw'),'Attachments':[{'VpcId':IDS['vpc'],'State':'available'}]},
    'route_tables':[{'RouteTableId':IDS['public_rt'],'VpcId':IDS['vpc'],'Tags':tags('public_rt'),'Routes':[route('10.0.0.0/16','local'),route('0.0.0.0/0',IDS['igw'])],'Associations':[{'SubnetId':IDS['public'],'RouteTableAssociationId':IDS['public_association'],'AssociationState':{'State':'associated'}}]},
    {'RouteTableId':IDS['private_rt'],'VpcId':IDS['vpc'],'Tags':tags('private_rt'),'Routes':[route('10.0.0.0/16','local')],'Associations':[{'SubnetId':IDS['private'],'RouteTableAssociationId':IDS['private_association'],'AssociationState':{'State':'associated'}}]},
    {'RouteTableId':'rtb-main','Routes':[route('10.0.0.0/16','local')],'Associations':[{'Main':True}]}],
    'instance_count':0,'nat_count':0,'tagged_eip_count':0,'groups':[{'GroupName':'default'}],'acls':[{'IsDefault':True}]}

class Checks(unittest.TestCase):
    def test_valid_fixture(self): self.assertTrue(all(evaluate(fixture(),MANIFEST).values()))
    def test_private_default_route_is_rejected(self):
        s=fixture(); s['route_tables'][1]['Routes'].append(route('0.0.0.0/0',IDS['igw'])); self.assertFalse(evaluate(s,MANIFEST)['private_local_only_and_association'])
    def test_wrong_association_is_rejected(self):
        s=fixture(); s['route_tables'][0]['Associations'][0]['SubnetId']=IDS['private']; self.assertFalse(evaluate(s,MANIFEST)['public_route_and_association'])
    def test_public_ip_mapping_is_rejected(self):
        s=fixture(); s['subnets'][1]['MapPublicIpOnLaunch']=True; self.assertFalse(evaluate(s,MANIFEST)['private_subnet'])
    def test_missing_owner_tag_is_rejected(self):
        s=fixture(); s['vpc']['Tags']=[]; self.assertFalse(evaluate(s,MANIFEST)['vpc_identity_cidr_state_tags'])
    def test_extra_nat_is_rejected(self):
        s=fixture(); s['nat_count']=1; self.assertFalse(evaluate(s,MANIFEST)['no_project_nat_gateways'])

if __name__=='__main__': unittest.main()
