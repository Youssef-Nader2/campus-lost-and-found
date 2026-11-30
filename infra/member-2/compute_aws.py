"""Profile-pinned AWS CLI adapter. Never print raw AWS data or identity."""
import json
import os
import re
import shutil
import subprocess

COMMON=['--profile','campus-lab','--region','us-east-1','--no-cli-pager','--output','json']

class AWSFailure(RuntimeError):
    def __init__(self, code, exit_code=None):
        self.code=code; self.exit_code=exit_code
        super().__init__('AWS operation failed: '+code)

class AWS:
    def __init__(self, runner=subprocess.run):
        self.runner=runner
        self.events=[]
        self.executable=shutil.which('aws')
        self.env={k:v for k,v in os.environ.items() if not k.upper().startswith('AWS_')}
        self.env.update(AWS_EC2_METADATA_DISABLED='true',AWS_IGNORE_CONFIGURED_ENDPOINT_URLS='true',AWS_PAGER='',PYTHONIOENCODING='utf-8',PYTHONUTF8='1')
    def call(self, args, *, dry=False, timeout=30):
        if not self.executable: raise AWSFailure('CLIUnavailable')
        try:
            p=self.runner([self.executable,*args,*COMMON],env=self.env,capture_output=True,timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            self.events.append({'operation':' '.join(args[:2]),'exit_code':None,'error':'Timeout'});raise AWSFailure('Timeout') from exc
        except OSError as exc:
            self.events.append({'operation':' '.join(args[:2]),'exit_code':None,'error':'LocalProcessError'});raise AWSFailure('LocalProcessError') from exc
        err=p.stderr.decode('utf-8','replace') if isinstance(p.stderr,bytes) else p.stderr
        m=re.search(r'An error occurred \(([^)]+)\)',err or '')
        code=m.group(1) if m and re.fullmatch(r'[A-Za-z0-9._-]+',m.group(1)) else 'UnclassifiedError'
        self.events.append({'operation':' '.join(args[:2]),'exit_code':p.returncode,'error':code if p.returncode else None,'dry_run':dry})
        if dry:
            if p.returncode and code=='DryRunOperation':return None
            raise AWSFailure(code,p.returncode)
        if p.returncode: raise AWSFailure(code,p.returncode)
        out=p.stdout.decode('utf-8','replace') if isinstance(p.stdout,bytes) else p.stdout
        if not out or not out.strip():return None
        try:return json.loads(out)
        except ValueError as exc:raise AWSFailure('InvalidJSON') from exc
    def identity(self):
        value=self.call(['sts','get-caller-identity'])
        m=re.search(r':assumed-role/([^/]+)/',value.get('Arn',''))
        if not m or m.group(1)!='voclabs': raise AWSFailure('UnexpectedIdentity')
    def require_history_disabled(self):
        if not self.executable:raise AWSFailure('CLIUnavailable')
        try:p=self.runner([self.executable,'configure','get','cli_history','--profile','campus-lab'],env=self.env,capture_output=True,timeout=10)
        except (OSError,subprocess.TimeoutExpired) as exc:raise AWSFailure('HistoryConfigurationUnknown') from exc
        out=p.stdout.decode('utf-8','replace') if isinstance(p.stdout,bytes) else p.stdout
        if p.returncode not in (0,1) or (out or '').strip().lower() not in ('','disabled'):raise AWSFailure('HistoryConfigurationUnsafe')
