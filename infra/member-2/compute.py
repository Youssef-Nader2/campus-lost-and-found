"""Guarded Phase 03 compute: read-only by default, explicit apply or recovery."""
import argparse
from decimal import Decimal, InvalidOperation
import ipaddress
import json
from pathlib import Path
import subprocess
import sys
import uuid
import time
from compute_aws import AWS, AWSFailure
from compute_security import SecurityFailure, key_acl_restrictive, match_key_pair, current_approved_source
from compute_runtime import Blocked, Journal, apply, fresh_plan, network_ids, stop_owned, resume_validation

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
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--apply',action='store_true')
    modes.add_argument('--resume',action='store_true')
    modes.add_argument('--resume-validation',action='store_true')
    modes.add_argument('--recover-stop',action='store_true')
    parser.add_argument('--confirm-authorized-scope',action='store_true')
    parser.add_argument('--available-credit',help='current confirmed USD balance')
    parser.add_argument('--remaining-minutes',help='conservative current remaining session minutes')
    parser.add_argument('--key-file',default=str(Path.home()/'.ssh/campus-lab/lab-key.pem'))
    parser.add_argument('--source-file',default=str(Path.home()/'.ssh/campus-lab/ssh-cidr.txt'))
    parser.add_argument('--journal',default=str(Path.home()/'.ssh/campus-lab/phase03-journal.json'))
    args=parser.parse_args()
    started=time.monotonic()
    try:
        aws=AWS();aws.require_history_disabled();aws.identity()
        if args.recover_stop:
            if not args.confirm_authorized_scope:raise Blocked('Recovery stop requires explicit authorized scope')
            j=Journal.load(args.journal); stopped=stop_owned(aws,j,network_ids())
            if not stopped:raise Blocked('No uniquely owned instance located; inspect the EC2 console')
            print('PASS: owned instance stopped and independently verified');return 0
        # Each plan performs fresh reads; the output contains no account or personal IDs.
        expect_sg=1 if args.resume or args.resume_validation else 0
        expect_instances=1 if args.resume_validation else 0
        image=fresh_plan(ROOT/'evidence/member-2/phase-03/recovery/preflight-live.json',expected_security_groups=expect_sg,expected_instances=expect_instances)
        if not args.apply and not args.resume and not args.resume_validation:
            print(json.dumps({'read_only_plan':'PASS','key_budget_ssh':'NOT_CHECKED','apply':'NOT_RUN'}));return 0
        if not args.confirm_authorized_scope:raise Blocked('Apply requires explicit authorized scope')
        try:
            credit=Decimal(args.available_credit);minutes=Decimal(args.remaining_minutes)
            if not credit.is_finite() or not minutes.is_finite() or minutes<25:raise ValueError('insufficient or invalid session')
            # 30 days retained root, 15 minutes compute, and an explicit unknown-charge buffer.
            estimate=known_cost_usd(Decimal('0.25'),Decimal('30'))+Decimal('0.15')
            if estimate>min(credit,Decimal('1')):raise ValueError('insufficient cost headroom')
        except (InvalidOperation,ValueError,TypeError):raise Blocked('Current credit/session or conservative cost gate failed')
        key=Path(args.key_file);source=Path(args.source_file)
        if not key.is_file() or not source.is_file():raise Blocked('Approved local key or source file is missing')
        if not key_acl_restrictive(key):raise Blocked('Private-key ACL is not confirmed restrictive')
        key_name=match_key_pair(aws,key);cidr=current_approved_source(source)
        # Run a second fresh inventory immediately before creating the exclusive intent.
        image=fresh_plan(ROOT/'evidence/member-2/phase-03/recovery/preflight-before-apply.json',expected_security_groups=expect_sg,expected_instances=expect_instances)
        if current_approved_source(source)!=cidr:raise Blocked('Approved source changed before apply')
        if not key_acl_restrictive(key):raise Blocked('Private-key ACL changed before apply')
        network=network_ids()
        # Reserve ten minutes of the confirmed session for stopping/recovery.
        remaining=float(minutes*60)-(time.monotonic()-started)
        if remaining<1500:raise Blocked('Session buffer is no longer sufficient')
        deadline=time.monotonic()+min(900,remaining-600)
        if not Path(args.journal).parent.is_dir() or not key_acl_restrictive(Path(args.journal).parent):raise Blocked('Private journal directory ACL is not confirmed restrictive')
        j=Journal.load(args.journal) if args.resume or args.resume_validation else Journal(args.journal)
        if not key_acl_restrictive(j.path):raise Blocked('Private journal ACL is not confirmed restrictive; no AWS write attempted')
        if args.resume_validation:resume_validation(aws,j,network,image,key,cidr,deadline)
        else:apply(aws,j,network,image,key_name,key,cidr,deadline,resume=args.resume)
        if j.data.get('state')!='stopped':raise Blocked('Instance stopped state was not verified')
        print('PASS: bootstrap verified; owned instance stopped and verified')
        return 0
    except (Blocked,AWSFailure,SecurityFailure) as exc:
        print('BLOCKED: '+str(exc),file=sys.stderr);return 2
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print('BLOCKED: local operation failed ('+type(exc).__name__+'); details withheld',file=sys.stderr);return 2

if __name__=='__main__': raise SystemExit(main())
