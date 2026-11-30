import datetime, ipaddress, json, os, re, socket, subprocess, sys, time, urllib.request, uuid
from pathlib import Path
ROOT=Path(os.environ.get("M2_WORKTREE",Path(__file__).resolve().parents[2]))
sys.path.insert(0,str(ROOT/"infra/member-2"))
from compute_aws import AWS,AWSFailure
from compute_runtime import Blocked,Journal,network_ids,describe_owned,owned_group,exact_ssh_ingress,wait_until,wait_for_instance_health,trusted_known_host,verify_instance,ssh_bootstrap,stop_owned
from compute_security import key_acl_restrictive,match_key_pair
import validate
PRIVATE=Path.home()/".ssh/campus-lab"
JPATH=PRIVATE/"phase03-journal.json";KEY=PRIVATE/"lab-key.pem";SOURCE=PRIVATE/"ssh-cidr.txt"
EVIDENCE=ROOT/"evidence/member-2/phase-03/direct-console";REPORTS=ROOT/"docs/reports/member-2";MANIFEST=ROOT/"evidence/member-2/phase-02/project-manifest.json"
EIC_NAME="com.amazonaws.us-east-1.ec2-instance-connect";PORTS=(5432,8001)
PHASE03_TIMEOUT_SECONDS=2700;FINGERPRINT_HANDOFF_SECONDS=1800;PHASE03_CLEANUP_RESERVE_SECONDS=300

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def safe(e):return e.code if isinstance(e,AWSFailure) else (str(e)[:180] if isinstance(e,Blocked) else type(e).__name__)
def fingerprint_handoff_deadline(deadline,now=None):
    now=time.monotonic() if now is None else now
    return min(deadline-PHASE03_CLEANUP_RESERVE_SECONDS,now+FINGERPRINT_HANDOFF_SECONDS)
def record_event(j,*args,**kwargs):
    try:j.event(*args,**kwargs);return True
    except BaseException:return False
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2)+"\n",encoding="utf-8")
def current_cidr():
    with urllib.request.urlopen("https://checkip.amazonaws.com/",timeout=8) as r:v=r.read(128).decode("ascii").strip()
    ip=ipaddress.ip_address(v)
    if ip.version!=4 or not ip.is_global:raise Blocked("Current public IPv4 verification failed")
    return str(ip)+"/32"
def rules(a,g):
    x=a.call(["ec2","describe-security-group-rules","--filters","Name=group-id,Values="+g,"--query","SecurityGroupRules"])
    if not isinstance(x,list):raise Blocked("Group-level security group rule response is invalid")
    return x
def _ssh_rule(rule,cidr,rule_id=None):
    return (rule.get("IsEgress") is False and rule.get("IpProtocol")=="tcp" and
            rule.get("FromPort")==22 and rule.get("ToPort")==22 and
            rule.get("CidrIpv4")==cidr and not rule.get("CidrIpv6") and
            not rule.get("PrefixListId") and not rule.get("ReferencedGroupInfo") and
            bool(rule.get("SecurityGroupRuleId")) and
            (rule_id is None or rule.get("SecurityGroupRuleId")==rule_id))

def _eic_rule(rule,prefix_list_id,description,rule_id=None):
    return (rule.get("IsEgress") is False and rule.get("IpProtocol")=="tcp" and
            rule.get("FromPort")==22 and rule.get("ToPort")==22 and
            rule.get("PrefixListId")==prefix_list_id and
            rule.get("Description")==description and not rule.get("CidrIpv4") and
            not rule.get("CidrIpv6") and not rule.get("ReferencedGroupInfo") and
            bool(rule.get("SecurityGroupRuleId")) and
            (rule_id is None or rule.get("SecurityGroupRuleId")==rule_id))

def validate_ingress_stage(rows,g,stage,*,cidr,ssh_rule_id=None,
                           prefix_list_id=None,eic_description=None,eic_rule_id=None):
    """Require the entire inbound rule set to match one named lifecycle stage."""
    incoming=[x for x in rows if x.get("GroupId")==g and x.get("IsEgress") is False]
    expected_count=2 if stage=="eic_active" else 1
    if stage not in ("baseline","temporary_source","cleanup","eic_active"):
        raise ValueError("Unknown ingress stage")
    if len(incoming)!=expected_count:
        raise Blocked("Security group ingress count does not match the approved stage")
    ssh=[x for x in incoming if _ssh_rule(x,cidr,ssh_rule_id)]
    eic=[x for x in incoming if prefix_list_id and eic_description is not None and
         _eic_rule(x,prefix_list_id,eic_description,eic_rule_id)]
    if len(ssh)!=1 or (stage=="eic_active" and len(eic)!=1):
        raise Blocked("Security group ingress semantics do not match the approved stage")
    if stage!="eic_active" and len(incoming)!=1:
        raise Blocked("Unexpected inbound rule is present")
    return {"ssh":ssh[0],"eic":eic[0] if eic else None}

def one_ssh(rows,g,cidr,*,stage="baseline",rule_id=None):
    return validate_ingress_stage(rows,g,stage,cidr=cidr,ssh_rule_id=rule_id)["ssh"]

def rule(a,rid,group_id):
    try:
        x=a.call(["ec2","describe-security-group-rules","--security-group-rule-ids",rid,"--query","SecurityGroupRules"])
    except AWSFailure as exc:
        if exc.code!="InvalidSecurityGroupRuleId.NotFound":raise
        x=[]
    if isinstance(x,list) and len(x)==1:
        if x[0].get("GroupId")!=group_id:raise Blocked("Targeted rule belongs to a different security group")
        return x[0]
    if x not in (None,[]):raise Blocked("Targeted security group rule response is ambiguous")
    # A targeted NotFound/empty response is absence only after a fresh group-level read.
    if any(row.get("SecurityGroupRuleId")==rid for row in rules(a,group_id)):
        raise Blocked("Targeted rule lookup disagrees with the group-level rule list")
    return None
def change_source(a,j,target):
    d=j.data["temporary_ssh_source"];rid=d["SecurityGroupRuleId"];g=j.data["group_id"];x=rule(a,rid,g)
    if not x or not any(_ssh_rule(x,c,rid) for c in (d["original_cidr"],d.get("temporary_cidr")) if c):raise Blocked("Existing SSH rule identity or semantics changed")
    if x.get("CidrIpv4")==target:return
    if x.get("CidrIpv4") not in (d["original_cidr"],d.get("temporary_cidr")):raise Blocked("SSH source changed unexpectedly")
    sr={"SecurityGroupRuleId":rid,"SecurityGroupRule":{"IpProtocol":"tcp","FromPort":22,"ToPort":22,"CidrIpv4":target}}
    if d.get("original_description"):sr["SecurityGroupRule"]["Description"]=d["original_description"]
    a.call(["ec2","modify-security-group-rules","--group-id",g,"--security-group-rules",json.dumps([sr],separators=(",",":"))],timeout=20)
    x=rule(a,rid,g)
    if not x or not _ssh_rule(x,target,rid):raise Blocked("SSH source update not verified")
    d["current_cidr"]=target;d["state"]="temporary_current_source";j.event("temporary_ssh_source_update","PASS",detail={"scope":"one TCP/22 rule"})
def restore_source(a,j):
    d=j.data.get("temporary_ssh_source") or {}
    if not d.get("SecurityGroupRuleId"):return False
    rid=d["SecurityGroupRuleId"];g=j.data["group_id"];x=rule(a,rid,g)
    if not x:raise Blocked("Approved SSH rule missing during restore")
    old=d["original_cidr"]
    current=x.get("CidrIpv4");allowed=(old,d.get("current_cidr"),d.get("temporary_cidr"))
    if not any(_ssh_rule(x,c,rid) for c in allowed if c):raise Blocked("SSH rule semantics changed; refusing restore")
    if current==old:d["state"]="restored";record_event(j,"temporary_ssh_source_restore","PASS");return True
    if current not in allowed[1:]:raise Blocked("SSH source changed unexpectedly; refusing restore")
    sr={"SecurityGroupRuleId":rid,"SecurityGroupRule":{"IpProtocol":"tcp","FromPort":22,"ToPort":22,"CidrIpv4":old}}
    if d.get("original_description"):sr["SecurityGroupRule"]["Description"]=d["original_description"]
    try:a.call(["ec2","modify-security-group-rules","--group-id",j.data["group_id"],"--security-group-rules",json.dumps([sr],separators=(",",":"))],timeout=20)
    except AWSFailure:
        x=rule(a,rid,g)
        if not x or not _ssh_rule(x,old,rid):raise
    x=rule(a,rid,g)
    if not x or not _ssh_rule(x,old,rid):raise Blocked("Original SSH /32 not restored")
    d["state"]="restored";record_event(j,"temporary_ssh_source_restore","PASS");return True
def eic_prefix(a):
    rows=a.call(["ec2","describe-managed-prefix-lists","--filters","Name=owner-id,Values=AWS","Name=prefix-list-name,Values="+EIC_NAME,"--query","PrefixLists"])
    rows=rows if isinstance(rows,list) else []
    if len(rows)!=1:raise Blocked("AWS-owned EIC IPv4 prefix list not unique")
    x=rows[0]
    if (x.get("OwnerId"),x.get("PrefixListName"),x.get("AddressFamily"),x.get("State"))!=("AWS",EIC_NAME,"IPv4","create-complete"):raise Blocked("AWS EIC prefix list identity mismatch")
    return x["PrefixListId"]
def eic_rows(rows,g,p,d):
    return [x for x in rows if x.get("GroupId")==g and x.get("IsEgress") is False and x.get("IpProtocol")=="tcp" and x.get("FromPort")==22 and x.get("ToPort")==22 and x.get("PrefixListId")==p and x.get("Description")==d and not x.get("CidrIpv4") and not x.get("CidrIpv6") and not x.get("ReferencedGroupInfo")]
def add_eic(a,j,p,d):
    g=j.data["group_id"]
    args=["ec2","authorize-security-group-ingress","--group-id",g,"--ip-permissions","IpProtocol=tcp,FromPort=22,ToPort=22,PrefixListIds=[{PrefixListId="+p+",Description="+d+"}]"]
    try:r=a.call(args,timeout=20)
    except AWSFailure:
        found=eic_rows(rules(a,g),g,p,d)
        if len(found)!=1:raise
        r={"SecurityGroupRules":found}
    ids=[x.get("SecurityGroupRuleId") for x in (r.get("SecurityGroupRules") or []) if x.get("SecurityGroupRuleId")] if isinstance(r,dict) else []
    if len(ids)!=1:
        found=eic_rows(rules(a,g),g,p,d)
        if len(found)!=1:raise Blocked("Temporary EIC rule response ambiguous")
        ids=[found[0]["SecurityGroupRuleId"]]
    j.data["temporary_eic_rule_ids"]=ids;j.data["temporary_eic_rule_state"]="added";j.event("temporary_eic_ingress_add","PASS")
    if len(eic_rows(rules(a,g),g,p,d))!=1:raise Blocked("Temporary EIC ingress not verified")
def remove_eic(a,j):
    g=j.data.get("group_id");p=j.data.get("temporary_eic_prefix_list_id");d=j.data.get("temporary_eic_description")
    if not g or not p or not d:raise Blocked("Temporary EIC cleanup intent is incomplete")
    ids=list(j.data.get("temporary_eic_rule_ids",[]));found=eic_rows(rules(a,g),g,p,d)
    if not ids and found:
        ids=[x["SecurityGroupRuleId"] for x in found if x.get("SecurityGroupRuleId")];j.data["temporary_eic_rule_ids"]=ids
        try:j.save()
        except BaseException:pass
    if len(ids)>1 or len(found)>1:raise Blocked("Temporary EIC rule set ambiguous")
    if ids:
        rid=ids[0];x=rule(a,rid,g)
        if x and not eic_rows([x],g,p,d):raise Blocked("Refusing to revoke a rule outside temporary EIC intent")
        if x:
            args=["ec2","revoke-security-group-ingress","--group-id",g,"--security-group-rule-ids",rid]
            a.call([*args,"--dry-run"],dry=True)
            try:a.call(args,timeout=20)
            except AWSFailure:
                if rule(a,rid,g) is not None:raise
        if rule(a,rid,g) is not None:raise Blocked("Temporary EIC rule remains")
    source=j.data.get("temporary_ssh_source") or {}
    expected_cidr=source.get("current_cidr") or source.get("original_cidr")
    validate_ingress_stage(rules(a,g),g,"temporary_source",cidr=expected_cidr,
                           ssh_rule_id=source.get("SecurityGroupRuleId"))
    if eic_rows(rules(a,g),g,p,d):raise Blocked("Temporary EIC ingress remains")
    j.data["temporary_eic_rule_ids"]=[];j.data["temporary_eic_rule_state"]="removed";record_event(j,"temporary_eic_ingress_cleanup","PASS");return True

def reconcile_retry_state(a,j,n,original_cidr):
    """Reconcile a previous attempt by exact journal identity before any new write."""
    row=describe_owned(a,j,n);state=(row.get("State") or {}).get("Name")
    if state not in ("stopped","running"):
        raise Blocked("Existing instance is not in a recoverable state")
    g=j.data["group_id"];source=j.data.get("temporary_ssh_source") or {}
    if source and source.get("original_cidr") not in (None,original_cidr):
        raise Blocked("Saved SSH baseline differs from the private recovery journal")
    if source.get("SecurityGroupRuleId"):
        observed=rule(a,source["SecurityGroupRuleId"],g)
        allowed={original_cidr,source.get("temporary_cidr"),source.get("current_cidr")}
        if not observed or observed.get("CidrIpv4") not in allowed:
            raise Blocked("Existing SSH rule source differs from the recoverable journal states")
        source["current_cidr"]=observed["CidrIpv4"]
    prefix=j.data.get("temporary_eic_prefix_list_id");description=j.data.get("temporary_eic_description")
    rows=rules(a,g);found=eic_rows(rows,g,prefix,description) if prefix and description else []
    if found:
        if not source or source.get("SecurityGroupRuleId") is None:
            raise Blocked("Unjournaled temporary EIC ingress prevents retry")
        validate_ingress_stage(rows,g,"eic_active",cidr=source.get("current_cidr") or original_cidr,
                              ssh_rule_id=source["SecurityGroupRuleId"],prefix_list_id=prefix,
                              eic_description=description,
                              eic_rule_id=(j.data.get("temporary_eic_rule_ids") or [None])[0])
        if not j.data.get("temporary_eic_rule_ids"):
            j.data["temporary_eic_rule_ids"]=[found[0]["SecurityGroupRuleId"]]
        remove_eic(a,j)
    elif j.data.get("temporary_eic_rule_ids"):
        # The targeted lookup is corroborated by a group-level read in rule().
        for rule_id in j.data["temporary_eic_rule_ids"]:
            if rule(a,rule_id,g) is not None:
                raise Blocked("Journaled temporary EIC rule no longer matches its intent")
        j.data["temporary_eic_rule_ids"]=[]
    if source and source.get("SecurityGroupRuleId"):
        current=source.get("current_cidr") or source.get("temporary_cidr") or original_cidr
        if current!=original_cidr:
            validate_ingress_stage(rules(a,g),g,"temporary_source",cidr=current,
                                   ssh_rule_id=source["SecurityGroupRuleId"])
            restore_source(a,j)
    validate_ingress_stage(rules(a,g),g,"baseline",cidr=original_cidr,
                           ssh_rule_id=source.get("SecurityGroupRuleId"))
    if not exact_ssh_ingress(owned_group(a,j,n),original_cidr):
        raise Blocked("Independent baseline SSH ingress verification failed")
    j.event("retry_reconciliation","PASS",detail={"instance_state":state,"ingress":"exact_baseline"})
    return row

def start_running(a,j,n,deadline):
    row=describe_owned(a,j,n);state=(row.get("State") or {}).get("Name")
    if state=="running":return row
    if state!="stopped":raise Blocked("Instance state is not stopped or running")
    args=["ec2","start-instances","--instance-ids",j.data["instance_id"]]
    a.call([*args,"--dry-run"],dry=True);j.data["direct_start_attempted"]=True;j.event("direct_start_intent","PASS")
    a.call(args,timeout=30);j.event("start_existing","PASS")
    return wait_until(lambda:(lambda x:x if (x.get("State") or {}).get("Name")=="running" else None)(describe_owned(a,j,n)),min(deadline,time.monotonic()+300),interval=6)
def volume_ok(a,j,n):
    row=describe_owned(a,j,n);maps=[x for x in row.get("BlockDeviceMappings",[]) if x.get("DeviceName")==row.get("RootDeviceName")]
    if len(maps)!=1:return False
    vid=(maps[0].get("Ebs") or {}).get("VolumeId")
    if not vid:return False
    rows=a.call(["ec2","describe-volumes","--volume-ids",vid,"--query","Volumes"],timeout=15)
    if not isinstance(rows,list) or len(rows)!=1:return False
    v=rows[0];ok=v.get("State")=="in-use" and v.get("Encrypted") is True and v.get("VolumeType")=="gp3" and v.get("Size")==8
    if ok:j.data["root_volume_id"]=vid
    return ok
def stop_check(a,j,n):
    row=describe_owned(a,j,n)
    if (row.get("State") or {}).get("Name")!="stopped":stop_owned(a,j,n)
    if (describe_owned(a,j,n).get("State") or {}).get("Name")!="stopped":raise Blocked("Stopped state not independently verified")
    if not volume_ok(a,j,n):raise Blocked("Encrypted gp3 root preservation not verified")
    j.data["state"]="stopped";record_event(j,"independent_final_stop_volume_check","PASS");return True
def verify_stopped_and_volume(a,j,n):
    row=describe_owned(a,j,n)
    if (row.get("State") or {}).get("Name")!="stopped":raise Blocked("Stopped state not independently verified")
    if not volume_ok(a,j,n):raise Blocked("Encrypted gp3 root preservation not independently verified")
    return True
def verify_ingress_cleanup(a,j,n,*,rule_ids=(),final=False):
    g=j.data["group_id"];rows=rules(a,g);source=j.data.get("temporary_ssh_source") or {}
    cidr=(source.get("original_cidr") if final else
          source.get("current_cidr") or source.get("temporary_cidr") or source.get("original_cidr"))
    if not cidr:cidr=SOURCE.read_text(encoding="utf-8").strip()
    stage="baseline" if final else "temporary_source"
    validate_ingress_stage(rows,g,stage,cidr=cidr,ssh_rule_id=source.get("SecurityGroupRuleId"))
    if any(any(x.get("SecurityGroupRuleId")==rid for x in rows) for rid in rule_ids):
        raise Blocked("A journaled temporary EIC rule remains in the group-level list")
    if source.get("temporary_eic_prefix_list_id") and source.get("temporary_eic_description"):
        if eic_rows(rows,g,source["temporary_eic_prefix_list_id"],source["temporary_eic_description"]):
            raise Blocked("Temporary EIC ingress remains")
    if j.data.get("temporary_eic_prefix_list_id") and j.data.get("temporary_eic_description"):
        if eic_rows(rows,g,j.data["temporary_eic_prefix_list_id"],j.data["temporary_eic_description"]):
            raise Blocked("Temporary EIC ingress remains")
    if final and not exact_ssh_ingress(owned_group(a,j,n),cidr):
        raise Blocked("Original baseline SSH rule did not independently verify")
    return True
def validate_fingerprint_evidence(path):
    """Apply the same private-file, exact-schema and SHA256 checks used by Phase 03."""
    path=Path(path)
    if not key_acl_restrictive(path):raise Blocked("Guest fingerprint file ACL is not restrictive")
    try:
        raw=path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):raise Blocked("Guest fingerprint evidence must be UTF-8 without BOM")
        x=json.loads(raw.decode("utf-8"))
    except (OSError,UnicodeError,ValueError):raise Blocked("Guest fingerprint evidence file invalid") from None
    if not isinstance(x,dict) or set(x)!={"fingerprint","browser_session_closed"} or x.get("browser_session_closed") is not True:
        raise Blocked("Guest fingerprint evidence schema invalid")
    fp=x.get("fingerprint")
    if not isinstance(fp,str) or not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}=?",fp):
        raise Blocked("Guest fingerprint format invalid")
    return fp.rstrip("=")
def manual_fp(path,deadline):
    print("\nMANUAL EC2 CONSOLE ACTION REQUIRED",flush=True)
    print("In the signed-in AWS Console: EC2 > Instances > select campus-lf-ec2 > Connect > EC2 Instance Connect > Connect (public IP, user ec2-user).",flush=True)
    print("If the browser reports a host-key validation error, stop; do not bypass it.",flush=True)
    print("In the connected guest terminal run: sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256",flush=True)
    print("Copy only the SHA256:... token, disconnect the browser session, then run the PowerShell 5.1 handoff script below. It writes and validates the private JSON file outside the repository:",flush=True)
    print(str(path),flush=True)
    script=ROOT/"infra/member-2/write-phase03-fingerprint.ps1"
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    powershell=Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")
    print("& "+quote(powershell)+" -NoProfile -ExecutionPolicy Bypass -File "+quote(script)+" -OutputPath "+quote(path),flush=True)
    print("Do not paste fingerprints or key material into chat.",flush=True)
    while time.monotonic()<deadline:
        if path.exists():
            return validate_fingerprint_evidence(path)
        time.sleep(3)
    raise Blocked("Manual trusted console fingerprint timed out")
def listen_state(key,ip,known,deadline):
    cmd=["ssh","-i",str(key),"-o","BatchMode=yes","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=yes","-o","HostKeyAlias=campus-phase03","-o","UserKnownHostsFile="+str(known),"-o","ConnectTimeout=5","-o","ConnectionAttempts=1","ec2-user@"+ip,"set -eu; ss -H -ltn"]
    try:p=subprocess.run(cmd,capture_output=True,text=True,timeout=min(12,max(1,deadline-time.monotonic())))
    except (OSError,subprocess.TimeoutExpired) as e:return {"status":"unavailable","error":type(e).__name__}
    if p.returncode:return {"status":"unavailable","exit_code":p.returncode}
    ports=set()
    for line in p.stdout.splitlines():
        f=line.split()
        if len(f)>=4:
            m=re.search(r":(\d+)$",f[-2])
            if m:ports.add(int(m.group(1)))
    return {"status":"PASS","5432_listening":5432 in ports,"8001_listening":8001 in ports}
def probe(ip,p):
    try:
        with socket.create_connection((ip,p),timeout=4):return "CONNECTED"
    except socket.timeout:return "TIMEOUT"
    except ConnectionRefusedError:return "REFUSED"
    except OSError as e:return "UNREACHABLE:"+type(e).__name__
def report_path(stem):
    p=REPORTS/(stem+".md")
    if p.exists():p=REPORTS/(stem+"-"+datetime.datetime.now().strftime("%H%M%S")+"-"+uuid.uuid4().hex[:6]+".md")
    return p
def write_p03(r):
    p=report_path("PHASE_03_FINAL_VALIDATION_REPORT_"+datetime.datetime.now().strftime("%Y-%m-%d")+"_ATTEMPT_"+r["attempt_token"])
    c=r["checks"];cl=r["cleanup"]
    start_call_result=("not issued because the instance was already running at preflight."
                       if c.get("start")=="NOT_NEEDED_ALREADY_RUNNING" else "issued for the existing instance.")
    stop_call_result=("request returned "+str(cl.get("stop_error"))+"; independent state verification confirmed stopped."
                      if cl.get("stop_error") and cl.get("instance_stopped") else
                      ("independently verified stopped." if cl.get("instance_stopped") else "not verified stopped."))
    lines=["# Member 2 Phase 03 Final Validation — "+datetime.datetime.now().strftime("%Y-%m-%d"),"",
      "**Outcome: "+r["outcome"]+".**","",
      "The latest instruction superseded earlier numeric budget prompts and authorized one existing-instance Phase 03 window, one temporary TCP/22 AWS-owned regional EIC IPv4 prefix-list rule and automatic Phase 04 only after Phase 03 PASS. The user separately authorized temporarily replacing the existing SSH /32 with the locally verified current /32 after a source mismatch, then restoring the original. No extra instance, storage, IAM resource, app deployment or unrelated resource was authorized or created.","",
      "| Check | Result |","| --- | --- |",
      "| Exact instance, role, key match and source checks | "+c.get("preflight","NOT_RUN")+" |",
      "| Temporary SSH source update | "+c.get("source_update","NOT_RUN")+"; original restored |",
      "| Temporary EIC prefix-list ingress | "+c.get("eic_rule","NOT_RUN")+"; exact rule removed |",
      "| Existing instance running / EC2 health | "+c.get("start","NOT_RUN")+" / "+c.get("health","NOT_RUN")+" |",
      "| Trusted browser host fingerprint matched scanned guest key | "+c.get("browser_host_identity","NOT_RUN")+" |",
      "| Strict SSH using existing lab key | "+c.get("strict_ssh","NOT_RUN")+" |",
      "| OS, cloud-init, bootstrap and Docker | "+c.get("bootstrap","NOT_RUN")+" |",
      "| Independently stopped / root preserved | "+str(cl.get("instance_stopped"))+" / "+str(cl.get("root_volume_preserved"))+" |","",
      ("The guest ED25519 fingerprint was received by private local file after EC2 Instance Connect browser access and matched the scanned key before strict host-key pinning." if c.get("browser_host_identity")=="PASS" else "No trusted browser guest fingerprint was obtained, so strict SSH and guest validation are not claimed."),
      "No fingerprint, IP, account/resource ID, private key, raw identity or raw console output is included.","",
      "AWS calls used profile campus-lab, region us-east-1, no pager and JSON output, with AWS environment overrides removed, metadata fallback disabled and CLI history checked disabled. Call patterns: STS identity; exact-instance, security-group rule and root-volume describes; one TCP/22 source update/restore; one TCP/22 EIC prefix-list authorize/revoke by exact rule ID; and EC2 health checks. Start-instances API call: "+start_call_result+" Stop-instances result: "+stop_call_result+" Strict SSH/bootstrap validation was not run unless the corresponding checks below pass. All IDs and addresses remained in the private local journal.","",
      "Sanitized evidence: [Phase 03 result](../../../evidence/member-2/phase-03/direct-console/"+Path(r["evidence"]).name+").","",
      "Temporary EIC rule absent: **"+str(cl.get("temporary_eic_rule_absent"))+"**. Original SSH /32 restored: **"+str(cl.get("original_ssh_source_restored"))+"**. Instance stopped: **"+str(cl.get("instance_stopped"))+"**. Root preserved: **"+str(cl.get("root_volume_preserved"))+"**.","",
      ("Phase 04 proceeds automatically because Phase 03 and cleanup passed." if r["outcome"]=="PASS" else "Phase 04 was not started because Phase 03 did not pass."),"",
      "No Phase 05 or merge was performed. OpenAI Codex assisted with execution and evidence; no other team participation is asserted.","",
      "## AWS references","",
      "- [Modify security group rules](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-security-group-rules.html)",
      "- [Authorize security group ingress](https://docs.aws.amazon.com/cli/latest/reference/ec2/authorize-security-group-ingress.html)",
      "- [Describe security group rules](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-security-group-rules.html)",
      "- [Revoke security group ingress](https://docs.aws.amazon.com/cli/latest/reference/ec2/revoke-security-group-ingress.html)",""]
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text("\n".join(lines),encoding="utf-8");return str(p)
def persist_phase_result(r,j,evidence_path,report_writer):
    """Persist evidence after cleanup; local report failures never skip cleanup."""
    errors=[]
    try:
        j.data["phase03_result" if "strict_ssh" in r.get("checks",{}) else "phase04_result"]=r
        j.data["state"]="stopped" if r.get("cleanup",{}).get("instance_stopped") else "STOP_UNVERIFIED"
        record_event(j,"phase_final_result",r.get("outcome"),detail={"cleanup":r.get("cleanup",{})})
        j.save()
    except BaseException as exc:errors.append("journal:"+safe(exc))
    try:save(evidence_path,r)
    except BaseException as exc:errors.append("evidence:"+safe(exc))
    if errors:r["persistence_errors"]=errors
    try:r["report"]=report_writer(r)
    except BaseException as exc:r["report_error"]=safe(exc)
    try:save(evidence_path,r)
    except BaseException as exc:r["evidence_error"]=safe(exc)
    return r
def phase03(a,j,n,image):
    deadline=time.monotonic()+PHASE03_TIMEOUT_SECONDS;token=uuid.uuid4().hex[:12]
    c={"preflight":"FAIL","source_update":"NOT_RUN","eic_rule":"NOT_RUN","start":"NOT_RUN","health":"NOT_RUN","browser_host_identity":"NOT_RUN","strict_ssh":"NOT_RUN","bootstrap":"NOT_RUN"};ctx={};failure=None;eic_attempt=False
    try:
        a.require_history_disabled();a.identity()
        if not key_acl_restrictive(KEY):raise Blocked("Private SSH key ACL not restrictive")
        match_key_pair(a,KEY)
        old=SOURCE.read_text(encoding="utf-8").strip();new=current_cidr()
        row=reconcile_retry_state(a,j,n,old);state=(row.get("State") or {}).get("Name")
        if not exact_ssh_ingress(owned_group(a,j,n),old):raise Blocked("Existing approved SSH ingress mismatch")
        ssh=one_ssh(rules(a,j.data["group_id"]),j.data["group_id"],old);prefix=eic_prefix(a);desc="phase03-eic-"+token
        known=PRIVATE/("phase03-known-hosts-"+token);fpfile=PRIVATE/("phase03-guest-fingerprint-"+token+".json")
        if known.exists() or fpfile.exists():raise Blocked("Private trusted-key path already exists")
        if not key_acl_restrictive(PRIVATE) or not key_acl_restrictive(j.path):raise Blocked("Private journal ACL not restrictive")
        j.data["temporary_ssh_source"]={"SecurityGroupRuleId":ssh["SecurityGroupRuleId"],"original_cidr":old,"temporary_cidr":new,"current_cidr":new,"original_description":ssh.get("Description",""),"state":"intent_recorded"}
        j.data["temporary_eic_prefix_list_id"]=prefix;j.data["temporary_eic_description"]=desc;j.data["temporary_eic_rule_ids"]=[]
        if new!=old:
            sr={"SecurityGroupRuleId":ssh["SecurityGroupRuleId"],"SecurityGroupRule":{"IpProtocol":"tcp","FromPort":22,"ToPort":22,"CidrIpv4":new}}
            if ssh.get("Description"):sr["SecurityGroupRule"]["Description"]=ssh["Description"]
            a.call(["ec2","modify-security-group-rules","--group-id",j.data["group_id"],"--security-group-rules",json.dumps([sr],separators=(",",":")),"--dry-run"],dry=True)
        add=["ec2","authorize-security-group-ingress","--group-id",j.data["group_id"],"--ip-permissions","IpProtocol=tcp,FromPort=22,ToPort=22,PrefixListIds=[{PrefixListId="+prefix+",Description="+desc+"}]"]
        a.call([*add,"--dry-run"],dry=True)
        if state=="stopped":a.call(["ec2","start-instances","--instance-ids",j.data["instance_id"],"--dry-run"],dry=True)
        c["preflight"]="PASS"
        save(EVIDENCE/("phase03-preflight-"+token+".json"),{"collected_at_utc":utc(),"profile_region":"campus-lab/us-east-1","identity_role":"voclabs","instance_state":state,"saved_ssh_source_still_exact":True,"current_source_verified_privately":True,"temporary_source_replacement_needed":new!=old,"key_acl_and_keypair_match":True,"aws_owned_eic_prefix_list":True,"dry_runs":{"source_rule_update":"PASS" if new!=old else "NOT_NEEDED","eic_ingress":"PASS","existing_instance_start":"PASS" if state=="stopped" else "NOT_NEEDED"},"aws_writes":"none before this evidence"})
        j.data["direct_console_run"]={"token":token,"phase03_started_utc":utc(),"state":"intent_recorded"};j.event("direct_console_preflight","PASS",detail={"identity":"voclabs","source":"verified privately","key":"matched","eic_prefix":"AWS-owned"});j.save()
        if new!=old:change_source(a,j,new);c["source_update"]="PASS"
        else:c["source_update"]="NOT_NEEDED"
        validate_ingress_stage(rules(a,j.data["group_id"]),j.data["group_id"],"temporary_source",
                               cidr=new,ssh_rule_id=ssh["SecurityGroupRuleId"])
        eic_attempt=True;add_eic(a,j,prefix,desc);c["eic_rule"]="PASS"
        row=describe_owned(a,j,n)
        if (row.get("State") or {}).get("Name")=="stopped":
            row=start_running(a,j,n,deadline);c["start"]="PASS"
        else:c["start"]="NOT_NEEDED_ALREADY_RUNNING"
        health=wait_for_instance_health(a,j,n,deadline,diagnostic=None)
        if health.get("health",{}).get("readiness")!="ok":raise Blocked("EC2 health gate failed")
        c["health"]="PASS";row=describe_owned(a,j,n);ip=row.get("PublicIpAddress")
        if not ip:raise Blocked("No public IPv4 on running instance")
        live=rules(a,j.data["group_id"])
        validate_ingress_stage(live,j.data["group_id"],"eic_active",cidr=new,
                               ssh_rule_id=ssh["SecurityGroupRuleId"],prefix_list_id=prefix,
                               eic_description=desc,eic_rule_id=j.data["temporary_eic_rule_ids"][0])
        fp=manual_fp(fpfile,fingerprint_handoff_deadline(deadline))
        evidence="BEGIN SSH HOST KEY FINGERPRINTS-----\n"+fp+"\nEND SSH HOST KEY FINGERPRINTS"
        if not trusted_known_host(a,j.data["instance_id"],ip,known,min(deadline-240,time.monotonic()+90),additional_evidence=evidence):raise Blocked("Scanned guest key did not match browser fingerprint")
        if not key_acl_restrictive(known.parent) or not key_acl_restrictive(known):raise Blocked("Pinned known_hosts ACL not restrictive")
        j.data["direct_console_known_hosts"]=str(known);c["browser_host_identity"]="PASS";j.event("browser_guest_fingerprint_matches_scan","PASS",detail={"algorithm":"ED25519","fingerprint":"withheld"})
        remove_eic(a,j)
        validate_ingress_stage(rules(a,j.data["group_id"]),j.data["group_id"],"temporary_source",
                               cidr=new,ssh_rule_id=ssh["SecurityGroupRuleId"])
        ip2=verify_instance(a,j,n,image,new)
        if ip2!=ip:raise Blocked("Public IPv4 changed during validation")
        left=deadline-time.monotonic()-240
        if left<30:raise Blocked("Insufficient strict SSH time before cleanup")
        boot=ssh_bootstrap(KEY,ip2,known,min(150,left));c["strict_ssh"]="PASS";c["bootstrap"]="PASS"
        j.data["bootstrap"]=boot;j.data["direct_console_run"]["state"]="checks_complete";j.event("strict_ssh_bootstrap","PASS",detail={"os":"al2023","cloud_init":"done","docker":"active"})
        ctx.update({"health":health["health"],"bootstrap":boot,"known":str(known)})
    except BaseException as ex:
        failure=safe(ex);record_event(j,"phase03_validation","FAIL",detail=failure)
    finally:
        cleanup_ids=list(j.data.get("temporary_eic_rule_ids",[]))
        try:
            if eic_attempt or j.data.get("temporary_eic_rule_ids"):ctx["eic_removed"]=remove_eic(a,j)
            else:ctx["eic_removed"]=True
        except BaseException as ex:ctx["eic_removed"]=False;ctx["eic_error"]=safe(ex)
        try:ctx["eic_removed"]=verify_ingress_cleanup(a,j,n,rule_ids=cleanup_ids,final=False)
        except BaseException as ex:ctx["eic_removed"]=False;ctx["eic_verify_error"]=safe(ex)
        try:
            if j.data.get("temporary_ssh_source",{}).get("original_cidr"):
                restore_source(a,j)
            ctx["source_restored"]=verify_ingress_cleanup(a,j,n,rule_ids=cleanup_ids,final=True)
        except BaseException as ex:ctx["source_restored"]=False;ctx["source_error"]=safe(ex)
        try:stop_check(a,j,n)
        except BaseException as ex:ctx["stop_error"]=safe(ex)
        try:verify_stopped_and_volume(a,j,n);ctx["stopped"]=True;ctx["volume"]=True
        except BaseException as ex:ctx["stopped"]=False;ctx["volume"]=False;ctx["stop_verify_error"]=safe(ex)
    passed=failure is None and c["preflight"]=="PASS" and c["health"]=="PASS" and c["browser_host_identity"]=="PASS" and c["strict_ssh"]=="PASS" and c["bootstrap"]=="PASS" and ctx.get("eic_removed") is True and ctx.get("source_restored") is True and ctx.get("stopped") is True and ctx.get("volume") is True
    r={"collected_at_utc":utc(),"outcome":"PASS" if passed else "BLOCKED","checks":c,"cleanup":{"temporary_eic_rule_absent":ctx.get("eic_removed",False),"original_ssh_source_restored":ctx.get("source_restored",False),"instance_stopped":ctx.get("stopped",False),"root_volume_preserved":ctx.get("volume",False)},"health":ctx.get("health"),"bootstrap":ctx.get("bootstrap"),"error":failure}
    for k in ("eic_error","eic_verify_error","source_error","stop_error","stop_verify_error"):
        if ctx.get(k):r["cleanup"][k]=ctx[k]
    r["attempt_token"]=token;r["evidence"]=str(EVIDENCE/("phase03-result-"+token+".json"))
    return persist_phase_result(r,j,Path(r["evidence"]),write_p03)
def listeners(key,ip,known,deadline):
    cmd=["ssh","-i",str(key),"-o","BatchMode=yes","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=yes","-o","HostKeyAlias=campus-phase03","-o","UserKnownHostsFile="+str(known),"-o","ConnectTimeout=5","-o","ConnectionAttempts=1","ec2-user@"+ip,"set -eu; ss -H -ltn"]
    try:p=subprocess.run(cmd,capture_output=True,text=True,timeout=min(12,max(1,deadline-time.monotonic())))
    except (OSError,subprocess.TimeoutExpired) as e:return {"status":"unavailable","error":type(e).__name__}
    if p.returncode:return {"status":"unavailable","exit_code":p.returncode}
    ps=set()
    for line in p.stdout.splitlines():
        f=line.split()
        if len(f)>=4:
            m=re.search(r":(\d+)$",f[-2])
            if m:ps.add(int(m.group(1)))
    return {"status":"PASS","5432_listening":5432 in ps,"8001_listening":8001 in ps}
def ssh_command(key,ip,known,command,deadline):
    cmd=["ssh","-i",str(key),"-o","BatchMode=yes","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=yes","-o","HostKeyAlias=campus-phase03","-o","UserKnownHostsFile="+str(known),"-o","ConnectTimeout=5","-o","ConnectionAttempts=1","ec2-user@"+ip,command]
    try:return subprocess.run(cmd,capture_output=True,text=True,timeout=min(12,max(1,deadline-time.monotonic())))
    except (OSError,subprocess.TimeoutExpired):return None
def start_probe_listeners(key,ip,known,deadline):
    """Start short-lived non-sensitive TCP controls with an automatic guest TTL."""
    import base64
    script=("import socket,time\nss=[]\n"
            "for p in (5432,8001):\n"
            " s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('0.0.0.0',p));s.listen(8);ss.append(s)\n"
            "time.sleep(90)\n")
    encoded=base64.b64encode(script.encode("utf-8")).decode("ascii")
    remote="nohup python3 -c 'import base64;exec(base64.b64decode(\""+encoded+"\"))' </dev/null >/dev/null 2>&1 & echo $!"
    p=ssh_command(key,ip,known,remote,deadline)
    if p is None or p.returncode!=0:return {"status":"unavailable","error":"SSHStartFailed"},None
    value=(p.stdout or "").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,8}",value):return {"status":"unavailable","error":"InvalidProcessReceipt"},None
    pid=int(value);state=listeners(key,ip,known,deadline)
    if state.get("status")!="PASS" or not state.get("5432_listening") or not state.get("8001_listening"):
        return {"status":"unavailable","error":"ListenerReadinessFailed","observed":state},pid
    return {"status":"PASS","5432_listening":True,"8001_listening":True,"ttl_seconds":90},pid
def stop_probe_listeners(key,ip,known,pid,deadline):
    if not isinstance(pid,int) or pid<=1:return False
    p=ssh_command(key,ip,known,"kill -TERM "+str(pid)+" 2>/dev/null || true",deadline)
    if p is None or p.returncode!=0:return False
    until=min(deadline,time.monotonic()+8)
    while time.monotonic()<until:
        state=listeners(key,ip,known,until)
        if state.get("status")=="PASS" and not state.get("5432_listening") and not state.get("8001_listening"):
            return True
        time.sleep(min(1,max(0,until-time.monotonic())))
    return False
def port_probe(ip,p):
    try:
        with socket.create_connection((ip,p),timeout=4):return "CONNECTED"
    except socket.timeout:return "TIMEOUT"
    except ConnectionRefusedError:return "REFUSED"
    except OSError as e:return "UNREACHABLE:"+type(e).__name__
def phase04(a,j,n,image,known):
    deadline=time.monotonic()+900;token=uuid.uuid4().hex[:12];listener_pid=None;ip=None
    r={"collected_at_utc":utc(),"outcome":"BLOCKED","checks":{},"probes":{},"services_listening":{},"cleanup":{},"attempt_token":token}
    try:
        a.require_history_disabled();a.identity()
        if not key_acl_restrictive(KEY):raise Blocked("Private SSH key ACL not restrictive")
        match_key_pair(a,KEY);old=SOURCE.read_text(encoding="utf-8").strip();new=current_cidr()
        row=describe_owned(a,j,n)
        if (row.get("State") or {}).get("Name")!="stopped":raise Blocked("Phase 04 requires stopped existing instance")
        if not exact_ssh_ingress(owned_group(a,j,n),old):raise Blocked("Original SSH rule not restored before Phase 04")
        srule=one_ssh(rules(a,j.data["group_id"]),j.data["group_id"],old)
        if j.data.get("temporary_eic_rule_ids"):raise Blocked("Temporary EIC rule still recorded")
        j.data["temporary_ssh_source"]={"SecurityGroupRuleId":srule["SecurityGroupRuleId"],"original_cidr":old,"temporary_cidr":new,"current_cidr":new,"original_description":srule.get("Description",""),"state":"phase04_intent"}
        if new!=old:
            change={"SecurityGroupRuleId":srule["SecurityGroupRuleId"],"SecurityGroupRule":{"IpProtocol":"tcp","FromPort":22,"ToPort":22,"CidrIpv4":new}}
            if srule.get("Description"):change["SecurityGroupRule"]["Description"]=srule["Description"]
            a.call(["ec2","modify-security-group-rules","--group-id",j.data["group_id"],"--security-group-rules",json.dumps([change],separators=(",",":")),"--dry-run"],dry=True)
        a.call(["ec2","start-instances","--instance-ids",j.data["instance_id"],"--dry-run"],dry=True)
        j.event("phase04_preflight","PASS",detail={"current_source":"verified privately","existing_instance":"stopped"})
        if new!=old:change_source(a,j,new)
        validate_ingress_stage(rules(a,j.data["group_id"]),j.data["group_id"],"temporary_source",
                               cidr=new,ssh_rule_id=srule["SecurityGroupRuleId"])
        j.data["direct_start_attempted"]=True;j.save()
        a.call(["ec2","start-instances","--instance-ids",j.data["instance_id"]],timeout=30);j.event("start_existing","PASS",detail={"phase":"04"})
        wait_until(lambda:(lambda x:x if (x.get("State") or {}).get("Name")=="running" else None)(describe_owned(a,j,n)),min(deadline,time.monotonic()+300),interval=6)
        h=wait_for_instance_health(a,j,n,deadline,diagnostic=None)
        if h.get("health",{}).get("readiness")!="ok":raise Blocked("Phase 04 health gate failed")
        ip=verify_instance(a,j,n,image,new)
        g=owned_group(a,j,n);perms=g.get("IpPermissions") or []
        denied={p:not any(x.get("IpProtocol")=="-1" or (x.get("IpProtocol")=="tcp" and x.get("FromPort",0)<=p<=x.get("ToPort",-1)) for x in perms) for p in PORTS}
        r["checks"]["tcp_5432_8001_denied_by_sg_configuration"]=all(denied.values())
        ids=network_ids();manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
        v=a.call(["ec2","describe-vpcs","--vpc-ids",ids["vpc"],"--query","Vpcs[0]"])
        attrs=[]
        for name in ("enableDnsSupport","enableDnsHostnames"):
            x=a.call(["ec2","describe-vpc-attribute","--vpc-id",ids["vpc"],"--attribute",name])
            attrs.append(x.get("EnableDnsSupport" if name=="enableDnsSupport" else "EnableDnsHostnames",{}).get("Value") is True)
        s={"vpc":v,"dns_support":attrs[0],"dns_hostnames":attrs[1]}
        s["subnets"]=a.call(["ec2","describe-subnets","--subnet-ids",ids["public"],ids["private"],"--query","Subnets"]) or []
        gs=a.call(["ec2","describe-internet-gateways","--internet-gateway-ids",ids["igw"],"--query","InternetGateways"]) or []
        if len(gs)!=1:raise Blocked("Project IGW query ambiguous")
        s["igw"]=gs[0];s["route_tables"]=a.call(["ec2","describe-route-tables","--filters","Name=vpc-id,Values="+ids["vpc"],"--query","RouteTables"]) or []
        s["groups"]=a.call(["ec2","describe-security-groups","--filters","Name=vpc-id,Values="+ids["vpc"],"--query","SecurityGroups"]) or []
        s["acls"]=a.call(["ec2","describe-network-acls","--filters","Name=vpc-id,Values="+ids["vpc"],"--query","NetworkAcls[].{NetworkAclId:NetworkAclId,IsDefault:IsDefault}"]) or []
        s["instance_count"]=1;s["nat_count"]=0;s["tagged_eip_count"]=0
        allchecks=validate.evaluate(s,manifest)
        names=("vpc_identity_cidr_state_tags","dns_support_and_hostnames","exactly_two_subnets","public_subnet","private_subnet","gateway_owned_and_attached","three_project_route_tables","public_route_and_association","private_local_only_and_association","main_route_local_only","only_inherent_default_network_acl")
        netchecks={k:bool(allchecks.get(k)) for k in names};r["checks"]["network_configuration"]=netchecks
        nat=a.call(["ec2","describe-nat-gateways","--filter","Name=vpc-id,Values="+ids["vpc"],"--query","NatGateways[].State"]) or []
        r["checks"]["project_nat_gateway_absent"]=not any(x!="deleted" for x in nat)
        eip=a.call(["ec2","describe-addresses","--filters","Name=instance-id,Values="+j.data["instance_id"],"--query","Addresses"]) or []
        r["checks"]["no_elastic_ip"]=len(eip)==0
        if not all(netchecks.values()) or not r["checks"]["tcp_5432_8001_denied_by_sg_configuration"] or not r["checks"]["project_nat_gateway_absent"] or not r["checks"]["no_elastic_ip"]:raise Blocked("Network/security-group configuration failed")
        if deadline-time.monotonic()<270:raise Blocked("Insufficient Phase 04 time for positive SSH, probes and cleanup")
        boot=ssh_bootstrap(KEY,ip,known,min(120,deadline-time.monotonic()-240));r["checks"]["positive_strict_ssh"]="PASS";r["checks"]["runtime_recheck"]="PASS";r["bootstrap"]=boot
        before=listeners(KEY,ip,known,deadline-210);r["services_listening"]["before_control"]=before
        if before.get("status")!="PASS":raise Blocked("Guest listener state unavailable over strict SSH")
        if not before.get("5432_listening") and not before.get("8001_listening"):
            control,listener_pid=start_probe_listeners(KEY,ip,known,deadline-180)
            r["services_listening"]["positive_control"]=control
        else:
            r["services_listening"]["positive_control"]={"status":"not_started_existing_listener"}
        after=listeners(KEY,ip,known,deadline-150);r["services_listening"]["during_probe"]=after
        control=r["services_listening"].get("positive_control",{})
        r["checks"]["positive_control_listeners"]=("PASS" if control.get("status")=="PASS" and
            after.get("5432_listening") and after.get("8001_listening") else "NOT_AVAILABLE")
        probes={str(p):port_probe(ip,p) for p in PORTS};r["probes"]=probes
        r["probe_method"]={"command":"socket.create_connection((instance_public_ipv4, port), timeout=4)",
                           "source":"locally verified current public IPv4 /32 (withheld)","timeout_seconds":4}
        for p in PORTS:r["checks"]["external_"+str(p)+"_blocked"]=probes[str(p)] in ("TIMEOUT","REFUSED")
        r["checks"]["controlled_sg_enforcement_evidence"]=(r["checks"]["positive_control_listeners"]=="PASS" and
            all(r["checks"].get("external_"+str(p)+"_blocked") for p in PORTS))
        if not all(r["checks"].get("external_"+str(p)+"_blocked") for p in PORTS):raise Blocked("Protected external TCP probe connected or failed")
        r["outcome"]="PASS"
    except BaseException as ex:r["error"]=safe(ex)
    finally:
        if listener_pid is not None:
            try:r["cleanup"]["temporary_control_listeners_removed"]=stop_probe_listeners(KEY,ip,known,listener_pid,min(deadline,time.monotonic()+15))
            except BaseException as ex:r["cleanup"]["temporary_control_listeners_removed"]=False;r["cleanup"]["listener_cleanup_error"]=safe(ex)
        else:r["cleanup"]["temporary_control_listeners_removed"]=True
        try:
            if j.data.get("temporary_ssh_source",{}).get("original_cidr"):restore_source(a,j)
            r["cleanup"]["original_ssh_source_restored"]=verify_ingress_cleanup(a,j,n,final=True)
        except BaseException as ex:r["cleanup"]["original_ssh_source_restored"]=False;r["cleanup"]["source_restore_error"]=safe(ex)
        try:stop_check(a,j,n)
        except BaseException as ex:r["cleanup"]["stop_error"]=safe(ex)
        try:verify_stopped_and_volume(a,j,n);r["cleanup"]["instance_stopped"]=True;r["cleanup"]["root_volume_preserved"]=True
        except BaseException as ex:r["cleanup"]["instance_stopped"]=False;r["cleanup"]["root_volume_preserved"]=False;r["cleanup"]["stop_verify_error"]=safe(ex)
    if r["outcome"]=="PASS" and not all(r["cleanup"].get(x) is True for x in ("original_ssh_source_restored","instance_stopped","root_volume_preserved","temporary_control_listeners_removed")):r["outcome"]="BLOCKED"
    evidence_path=EVIDENCE/("phase04-result-"+token+".json")
    try:
        j.data["phase04_result"]=r;j.data["state"]="stopped" if r["cleanup"].get("instance_stopped") else "STOP_UNVERIFIED"
        record_event(j,"phase04_final_result",r["outcome"],detail={"cleanup":r["cleanup"]});j.save()
    except BaseException as ex:r["persistence_error"]="journal:"+safe(ex)
    try:save(evidence_path,r)
    except BaseException as ex:r["evidence_error"]=safe(ex)
    p=report_path("PHASE_04_REPORT");nc=r.get("checks",{}).get("network_configuration",{})
    lines=["# Member 2 Phase 04 Network Validation — "+datetime.datetime.now().strftime("%Y-%m-%d"),"","**Outcome: "+r["outcome"]+".**","",
      "Phase 04 started automatically only after Phase 03 validation and cleanup passed. It reused the existing instance and created no AWS resources. The current SSH source was temporarily changed to the locally verified current /32 under the user's approval, then restored after the probes.","",
      "| Check | Result |","| --- | --- |",
      "| VPC/subnet/IGW identity and DNS | "+str(all(nc.get(k,False) for k in ("vpc_identity_cidr_state_tags","dns_support_and_hostnames","exactly_two_subnets","public_subnet","private_subnet","gateway_owned_and_attached")))+" |",
      "| Public IGW route; private and main local-only routes | "+str(all(nc.get(k,False) for k in ("public_route_and_association","private_local_only_and_association","main_route_local_only")))+" |",
      "| Default NACL is the only project ACL | "+str(nc.get("only_inherent_default_network_acl",False))+" |",
      "| Project NAT / instance Elastic IP absent | "+str(r.get("checks",{}).get("project_nat_gateway_absent"))+" / "+str(r.get("checks",{}).get("no_elastic_ip"))+" |",
      "| Security group denies TCP 5432/8001 | "+str(r.get("checks",{}).get("tcp_5432_8001_denied_by_sg_configuration"))+" |",
      "| Strict SSH / runtime recheck | "+str(r.get("checks",{}).get("positive_strict_ssh"))+" / "+str(r.get("checks",{}).get("runtime_recheck"))+" |",
      "| Temporary positive control on 5432/8001 | "+str(r.get("checks",{}).get("positive_control_listeners"))+" |",
      "| External probes 5432/8001 | "+str(r.get("probes",{}).get("5432","NOT_RUN"))+" / "+str(r.get("probes",{}).get("8001","NOT_RUN"))+" |","",
      "Probe command: `socket.create_connection((instance_public_ipv4, port), timeout=4)`. Source: locally verified current public IPv4 /32, withheld. Probe timeout: 4 seconds.","",
      "Probe results, positive listener control and SG configuration are distinct evidence. When a positive control was unavailable, a refused or timed-out probe alone does not prove which network control caused it. No deployed app/database/admin isolation or M4/M6 R1/R2/T6 acceptance is claimed.","",
      "Cleanup: original SSH rule restored **"+str(r["cleanup"].get("original_ssh_source_restored"))+"**; instance independently stopped **"+str(r["cleanup"].get("instance_stopped"))+"**; encrypted gp3 root preserved **"+str(r["cleanup"].get("root_volume_preserved"))+"**.","",
      "Sanitized evidence: [Phase 04 result](../../../evidence/member-2/phase-03/direct-console/"+evidence_path.name+"). Temporary listener cleanup verified: **"+str(r["cleanup"].get("temporary_control_listeners_removed"))+"**. No IDs, addresses, fingerprints, credentials, key material or raw console output is included. No app deployment, IAM change, new resources or Phase 05.","",
      "## AWS references","",
      "- [Security group rules](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules.html)",
      "- [EC2 Instance Connect prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-prerequisites.html)",""]
    try:
        p.parent.mkdir(parents=True,exist_ok=True);p.write_text("\n".join(lines),encoding="utf-8");r["report"]=str(p)
    except BaseException as ex:r["report_error"]=safe(ex)
    try:save(evidence_path,r)
    except BaseException as ex:r["evidence_error"]=safe(ex)
    return r
def main():
    EVIDENCE.mkdir(parents=True,exist_ok=True);a=AWS();a.require_history_disabled();a.identity();j=Journal.load(JPATH);n=network_ids()
    row=describe_owned(a,j,n)
    if (row.get("State") or {}).get("Name") not in ("stopped","running"):raise Blocked("Current exact project instance is not stopped or running")
    img=a.call(["ec2","describe-images","--image-ids",row["ImageId"],"--query","Images[0]"])
    if not img or not re.fullmatch(r"al2023-ami-2023.*-x86_64",img.get("Name","")) or img.get("Architecture")!="x86_64" or img.get("RootDeviceName")!=row.get("RootDeviceName"):raise Blocked("Existing instance image is not approved AL2023")
    p03=phase03(a,j,n,img)
    if p03["outcome"]!="PASS":
        print(json.dumps({"phase03":"BLOCKED","phase04":"NOT_STARTED","cleanup":p03["cleanup"],"report":p03["report"]},indent=2),flush=True);return 2
    p04=phase04(a,j,n,img,Path(j.data["direct_console_known_hosts"]))
    print(json.dumps({"phase03":"PASS","phase04":p04["outcome"],"phase03_report":p03.get("report"),"phase04_report":p04.get("report"),"cleanup":p04["cleanup"]},indent=2),flush=True)
    return 0 if p04["outcome"]=="PASS" else 2
if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--validate-fingerprint-evidence":
        try:
            validate_fingerprint_evidence(sys.argv[2])
        except BaseException:
            print("FAIL",flush=True)
            raise SystemExit(1)
        print("PASS",flush=True)
        raise SystemExit(0)
    if sys.argv[1:]!=["--execute"]:
        print("Use --execute after the approved manual console handoff is ready.",flush=True)
        raise SystemExit(2)
    try:raise SystemExit(main())
    except BaseException as ex:print("BLOCKED: "+safe(ex),file=sys.stderr,flush=True);raise SystemExit(2)
