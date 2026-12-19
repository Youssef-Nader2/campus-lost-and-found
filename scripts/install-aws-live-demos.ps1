[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')
. (Join-Path $PSScriptRoot 'ops\demo-session.ps1')
$session = Get-CampusDemoSession
$config = $session.Config
$selectors = @{
    instance = $config.instanceId
    volume = $config.dataVolumeId
    bucket = $config.bucketName
    revision = '72a371c3220e7bacfdc9aca03954f7ebbc84bc1b'
    fixture = '0cefd9ac-51e0-4544-8e82-ffa261bfe699'
    photo_sha256 = '47a6c523e1301905f32ba3c04ac811dc3c16b5860d85947e24367560dfc4168f'
} | ConvertTo-Json -Compress
$guestSource = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'deploy\campus-lf-live-demo'))
$probeSource = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'deploy\demo_probe.py'))
$install = @'
set -Eeuo pipefail
umask 077
dir=/etc/campus-lf-live-demo
[[ ! -L "$dir" ]]
if [[ -e "$dir" ]]; then
    [[ -d "$dir" && $(stat -c '%u:%g:%a' "$dir") == 0:0:700 ]]
else
    install -d -m 0700 -o root -g root "$dir"
fi
for file in selectors.json demo_probe.py; do
    [[ ! -L "$dir/$file" ]]
    if [[ -e "$dir/$file" ]]; then
        [[ -f "$dir/$file" && $(stat -c '%u:%g:%a' "$dir/$file") == 0:0:600 ]]
    fi
done
names=(campus-lf-deployment-demo campus-lf-storage-demo campus-lf-recovery-demo)
for name in "${names[@]}"; do
    [[ ! -L "/usr/bin/$name" ]]
    if [[ -e "/usr/bin/$name" ]]; then
        [[ -f "/usr/bin/$name" && $(stat -c '%u:%g:%a' "/usr/bin/$name") == 0:0:755 ]]
        grep -Fq 'campus-lf-live-demo' "/usr/bin/$name"
    fi
done
stage=$(mktemp -d "$dir/.install.XXXXXXXX")
temporary=''
finish() {
    if [[ -n $temporary ]]; then rm -f -- "$temporary"; fi
    rm -f -- "$stage/guest" "$stage/selectors.json" "$stage/demo_probe.py"
    rmdir -- "$stage"
}
trap finish EXIT
printf '%s' '__CONFIG__' | base64 -d >"$stage/selectors.json"
printf '%s' '__PROBE__' | base64 -d >"$stage/demo_probe.py"
printf '%s' '__GUEST__' | base64 -d >"$stage/guest"
bash -n "$stage/guest"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$stage/demo_probe.py"
mv -fT "$stage/selectors.json" "$dir/selectors.json"
mv -fT "$stage/demo_probe.py" "$dir/demo_probe.py"
for name in "${names[@]}"; do
    temporary=$(mktemp /usr/bin/.campus-lf-demo.XXXXXXXX)
    install -m 0755 -o root -g root "$stage/guest" "$temporary"
    mv -fT "$temporary" "/usr/bin/$name"
    temporary=''
    test "$(stat -c '%u:%g:%a' "/usr/bin/$name")" = 0:0:755
done
echo 'Installed: root-owned deployment, storage, and recovery commands; selectors remain private.'
'@
$install = $install.Replace('__CONFIG__',(ConvertTo-CampusDemoBase64 $selectors)).
    Replace('__PROBE__',(ConvertTo-CampusDemoBase64 $probeSource)).
    Replace('__GUEST__',(ConvertTo-CampusDemoBase64 $guestSource))
$result = @(Invoke-CampusDemoGuest $session $install)
if ($result -cnotcontains 'Installed: root-owned deployment, storage, and recovery commands; selectors remain private.') {
    throw 'The guest did not confirm installation.'
}
$result | Where-Object { $_ -like 'Installed:*' }
