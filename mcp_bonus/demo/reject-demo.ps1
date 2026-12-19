# Demo scene 4: the MCP server rejects requests without a valid token (HTTP 401).
param([string]$Url = 'https://44-211-52-27.sslip.io/mcp')
foreach ($case in @(@{ Name = 'No token'; Headers = @{} },
                    @{ Name = 'Wrong token'; Headers = @{ Authorization = 'Bearer wrong-token-000000000000000000000000' } })) {
    Write-Host "`n=== $($case.Name): POST $Url" -ForegroundColor Cyan
    try {
        Invoke-WebRequest -Uri $Url -Method Post -Headers $case.Headers -UseBasicParsing | Out-Null
        Write-Host 'Unexpected success' -ForegroundColor Red
    } catch {
        $r = $_.Exception.Response
        Write-Host ("HTTP {0} {1}" -f [int]$r.StatusCode, $r.StatusDescription) -ForegroundColor Yellow
        Write-Host ("WWW-Authenticate: {0}" -f $r.Headers['WWW-Authenticate'])
        Write-Host "Body: $($_.ErrorDetails.Message)"
    }
}
