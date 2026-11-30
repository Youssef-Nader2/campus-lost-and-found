"""Local key, source and SSH host verification; secrets never leave memory."""
import base64
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request

class SecurityFailure(RuntimeError): pass

def valid_source(value):
    try:
        n=ipaddress.ip_network(value.strip(),strict=True)
        return n.version==4 and n.prefixlen==32 and n.network_address.is_global
    except (ValueError,AttributeError):return False

def key_acl_restrictive(path, runner=subprocess.run):
    if os.name!='nt':raise SecurityFailure('Windows key ACL check unavailable')
    command=r"""$ErrorActionPreference='Stop'; try {
      $acl=Get-Acl -LiteralPath $env:M2_KEY_PATH
      $me=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
      $owner=$acl.Owner; $ownerSid=([Security.Principal.NTAccount]$owner).Translate([Security.Principal.SecurityIdentifier]).Value
      if ($ownerSid -ne $me) { exit 3 }
      $allow=@($me,'S-1-5-18','S-1-5-32-544')
      foreach ($a in $acl.Access) {
        if ($a.AccessControlType -ne 'Allow') { continue }
        $sid=$a.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($sid -notin $allow) { exit 4 }
      }
      exit 0
    } catch { exit 5 }"""
    env=os.environ.copy();env['M2_KEY_PATH']=str(path)
    shell=shutil.which('pwsh') or shutil.which('powershell.exe')
    if not shell:raise SecurityFailure('PowerShell ACL inspection unavailable')
    p=runner([shell,'-NoProfile','-NonInteractive','-Command',command],env=env,capture_output=True,timeout=20)
    return p.returncode==0

def local_public_and_fingerprints(path, runner=subprocess.run):
    ssh=shutil.which('ssh-keygen')
    openssl=shutil.which('openssl') or (r'C:\Program Files\Git\usr\bin\openssl.exe' if Path(r'C:\Program Files\Git\usr\bin\openssl.exe').is_file() else None)
    if not ssh:raise SecurityFailure('ssh-keygen unavailable')
    p=runner([ssh,'-y','-P','','-f',str(path)],capture_output=True,timeout=20)
    if p.returncode:raise SecurityFailure('Local private key cannot be read noninteractively')
    parts=p.stdout.decode('utf-8','replace').strip().split()
    if len(parts)<2:raise SecurityFailure('Public-key derivation failed')
    public=' '.join(parts[:2]); fingerprints=set()
    if openssl and parts[0]=='ssh-rsa':
        # Private DER remains in process memory and is reduced to an AWS-comparable digest.
        a=runner([openssl,'pkcs8','-in',str(path),'-inform','PEM','-outform','DER','-topk8','-nocrypt'],capture_output=True,timeout=20)
        if a.returncode==0:fingerprints.add(hashlib.sha1(a.stdout).hexdigest())
        b=runner([openssl,'rsa','-in',str(path),'-pubout','-outform','DER'],capture_output=True,timeout=20)
        if b.returncode==0:fingerprints.add(hashlib.md5(b.stdout).hexdigest())
    return public,fingerprints

def match_key_pair(aws,path):
    public,fingerprints=local_public_and_fingerprints(path)
    rows=aws.call(['ec2','describe-key-pairs','--include-public-key','--query','KeyPairs[].{Name:KeyName,Public:PublicKey,Fingerprint:KeyFingerprint}'])
    matches=[]
    for row in rows:
        p=' '.join((row.get('Public') or '').strip().split()[:2])
        fp=(row.get('Fingerprint') or '').lower().replace(':','')
        if (p and p==public) or (fp and fp in fingerprints):matches.append(row.get('Name'))
    if len(matches)!=1 or not matches[0]:raise SecurityFailure('Key does not uniquely match an existing lab key pair')
    return matches[0]

def current_approved_source(path, opener=urllib.request.urlopen):
    value=Path(path).read_text(encoding='utf-8').strip()
    if not valid_source(value):raise SecurityFailure('Source file does not contain a global IPv4 /32')
    try:
        with opener('https://checkip.amazonaws.com/',timeout=10) as response:
            observed=response.read(128).decode('ascii').strip()
        if ipaddress.ip_address(observed)!=ipaddress.ip_network(value).network_address:raise SecurityFailure('Approved source does not match current public IPv4')
    except (OSError,ValueError,UnicodeError) as exc:raise SecurityFailure('Current public IPv4 verification unavailable') from exc
    return value

def console_output_text(response):
    """Normalize AWS CLI console output. The CLI already decodes the API blob."""
    if isinstance(response, dict):
        response = response.get('Output')
    if isinstance(response, bytes):
        try:
            return response.decode('utf-8')
        except UnicodeDecodeError:
            return ''
    return response if isinstance(response, str) else ''

def _ssh_blob_algorithm(raw):
    if len(raw) < 4:
        return None
    size = int.from_bytes(raw[:4], 'big')
    if size < 1 or size > len(raw) - 4:
        return None
    try:
        return raw[4:4 + size].decode('ascii')
    except UnicodeDecodeError:
        return None

def host_fingerprint_matches(console, scan_line):
    """Trust a scanned key only when its wire type and exact digest occur in AWS output."""
    console = console_output_text(console)
    marker = re.search(
        r'BEGIN SSH HOST KEY FINGERPRINTS-+(.+?)END SSH HOST KEY FINGERPRINTS',
        console,
        re.S,
    )
    fields = scan_line.strip().split()
    if len(fields) < 3 or not fields[1].startswith(('ssh-', 'ecdsa-')):
        return False
    try:
        raw = base64.b64decode(fields[2], validate=True)
    except (ValueError, TypeError):
        return False
    if _ssh_blob_algorithm(raw) != fields[1]:
        return False
    keyblock = re.search(
        r'BEGIN SSH HOST KEY KEYS-+(.+?)END SSH HOST KEY KEYS',
        console,
        re.S,
    )
    if keyblock:
        pairs = re.findall(
            r'\b(ssh-[A-Za-z0-9-]+|ecdsa-[A-Za-z0-9-]+)\s+([A-Za-z0-9+/=]+)',
            keyblock.group(1),
        )
        if (fields[1], fields[2]) in pairs:
            return True
    if not marker:
        return False
    body = marker.group(1)
    sha = 'SHA256:' + base64.b64encode(hashlib.sha256(raw).digest()).decode('ascii').rstrip('=')
    md5 = ':'.join(f'{value:02x}' for value in hashlib.md5(raw).digest())
    sha_match = re.search(
        r'(?<![A-Za-z0-9+/=])' + re.escape(sha) + r'(?![A-Za-z0-9+/=])',
        body,
    )
    md5_match = re.search(
        r'(?<![0-9a-fA-F])' + re.escape(md5) + r'(?![0-9a-fA-F])',
        body,
        re.I,
    )
    return bool(sha_match or md5_match)
