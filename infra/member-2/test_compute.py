"""Synthetic, offline tests for Phase 03 planning safeguards."""
import copy
import unittest
from compute import check_inputs, known_cost_usd, new_intent, source_is_public_32

def valid():
    return {'student_approved':True,'instructor_team_approved':True,'approved_account':True,'stop_after_validation':True,
      'instance_type':'t3.small','az':'us-east-1a','root_gib':8,'root_type':'gp3','encrypted':True,
      'verified_vpc':True,'verified_subnet':True,'verified_official_ami':True,'no_duplicates':True,'no_ambiguous_journal':True,
      'ssh_source':'1.1.1.1/32','matching_local_key_verified':True,'key_permissions_verified':True,
      'available_credit_usd':'5','max_spend_usd':'1','session_minutes':'60','max_running_hours':'0.5','retained_days':'30'}

class Checks(unittest.TestCase):
    def test_valid_assumptions(self): self.assertEqual(check_inputs(valid()),[])
    def test_broad_ssh_rejected(self): self.assertFalse(source_is_public_32('0.0.0.0/0'))
    def test_ipv6_ssh_rejected(self): self.assertFalse(source_is_public_32('::/0'))
    def test_wrong_az_rejected(self):
        c=valid();c['az']='us-east-1b';self.assertIn('launch_parameters',check_inputs(c))
    def test_wrong_vpc_or_subnet_rejected(self):
        for field in ('verified_vpc','verified_subnet'):
            c=valid();c[field]=False;self.assertIn('topology_or_reconciliation',check_inputs(c))
    def test_unverified_ami_rejected(self):
        c=valid();c['verified_official_ami']=False;self.assertIn('topology_or_reconciliation',check_inputs(c))
    def test_duplicate_or_ambiguous_intent_rejected(self):
        for field in ('no_duplicates','no_ambiguous_journal'):
            c=valid();c[field]=False;self.assertIn('topology_or_reconciliation',check_inputs(c))
    def test_unverified_key_rejected(self):
        c=valid();c['matching_local_key_verified']=False;self.assertIn('key_verification',check_inputs(c))
    def test_unknown_credit_rejected(self):
        c=valid();c['available_credit_usd']='[CURRENT CREDIT]';self.assertIn('budget_or_time',check_inputs(c))
    def test_excess_spend_rejected(self):
        c=valid();c['retained_days']='100';self.assertIn('budget_or_time',check_inputs(c))
    def test_running_after_session_rejected(self):
        c=valid();c['max_running_hours']='2';self.assertIn('budget_or_time',check_inputs(c))
    def test_known_cost_and_token(self):
        self.assertEqual(str(known_cost_usd('1','30')),'0.6659')
        self.assertNotEqual(new_intent()['client_token'],new_intent()['client_token'])

if __name__=='__main__': unittest.main()
