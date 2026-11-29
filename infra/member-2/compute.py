"""Fail-closed Phase 03 planning scaffold; AWS mutation is not implemented.

Default mode runs the sanitized AWS preflight. Never store credentials, source
addresses, public endpoints or private-key contents in the repository.
"""
import argparse
from decimal import Decimal, InvalidOperation
import ipaddress
import json
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[2]
PREFLIGHT=ROOT/'evidence/member-2/phase-03/preflight.py'

def source_is_public_32(value):
    if not isinstance(value,str): return False
    try:
        n=ipaddress.ip_network(value.strip(),strict=True)
        return n.version==4 and n.prefixlen==32 and n.network_address.is_global
    except ValueError: return False

def known_cost_usd(hours, retained_days):
    """Illustrative known costs; transfer, tax and other charges are unknown."""
    hours=Decimal(str(hours)); days=Decimal(str(retained_days))
    if hours < 0 or days < 0: raise ValueError('negative duration')
    return hours*(Decimal('0.0209')+Decimal('0.005')) + Decimal(8)*Decimal('0.08')*days/Decimal(30)

def check_inputs(c):
    errors=[]
    if not all(c.get(k) is True for k in ('student_approved','instructor_team_approved','approved_account','stop_after_validation')): errors.append('approvals_or_stop_plan')
    if c.get('instance_type')!='t3.small' or c.get('az')!='us-east-1a' or c.get('root_gib')!=8 or c.get('root_type')!='gp3' or c.get('encrypted') is not True: errors.append('launch_parameters')
    if not all(c.get(k) is True for k in ('verified_vpc','verified_subnet','verified_official_ami','no_duplicates','no_ambiguous_journal')): errors.append('topology_or_reconciliation')
    if not source_is_public_32(c.get('ssh_source','')): errors.append('ssh_source')
    if c.get('matching_local_key_verified') is not True or c.get('key_permissions_verified') is not True: errors.append('key_verification')
    try:
        credit=Decimal(str(c['available_credit_usd'])); ceiling=Decimal(str(c['max_spend_usd'])); minutes=Decimal(str(c['session_minutes'])); hours=Decimal(str(c['max_running_hours'])); retained=Decimal(str(c['retained_days']))
        if not all(x.is_finite() for x in (credit,ceiling,minutes,hours,retained)) or min(credit,ceiling,minutes,hours)<=0 or retained<0: raise ValueError('invalid amount')
        if ceiling>Decimal('1') or hours*60>minutes or known_cost_usd(hours,retained)>min(ceiling,credit): errors.append('budget_or_time')
    except (KeyError,ValueError,InvalidOperation,TypeError): errors.append('budget_or_time')
    return errors

def new_intent():
    """Generate once and persist privately before any eventual launch attempt."""
    return {'client_token':uuid.uuid4().hex,'state':'not_started'}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true',help='fail closed: launch workflow not yet implemented')
    args=parser.parse_args()
    if args.apply:
        print('BLOCKED: launch, secure SSH verification and automatic stop are not implemented in this scaffold.',file=sys.stderr)
        return 2
    p=subprocess.run([sys.executable,'-B',str(PREFLIGHT)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
    if p.returncode:
        print('BLOCKED: read-only preflight did not complete; inspect sanitized evidence.',file=sys.stderr)
        return p.returncode
    data=json.loads(PREFLIGHT.with_name('preflight.json').read_text(encoding='utf-8'))
    checks={x['check']:x for x in data['checks']}
    required=['project_vpc','dns_support','dns_hostnames','project_subnets','project_gateway','project_routes','t3_small_az_offering']
    clear=all(checks.get(k,{}).get('status')=='PASS' and checks[k].get('result') is True for k in required)
    for label in ('instances','security_groups','other_vpc_conflicts'):
        row=checks.get(label,{})
        clear=clear and row.get('status')=='PASS' and all(v==0 for v in row.get('result',{}).values())
    print(json.dumps({'read_only_plan':'PASS' if clear else 'BLOCKED','authorization_key_budget_and_ssh':'NOT_CHECKED','apply':'NOT_IMPLEMENTED'}))
    return 0 if clear else 2

if __name__=='__main__': raise SystemExit(main())
