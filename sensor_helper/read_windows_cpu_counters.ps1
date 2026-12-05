# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

$counterPaths = @(
    '\Processor Information(*)\Processor Frequency',
    '\Processor Information(*)\% Processor Performance',
    '\Processor Information(*)\% Processor Utility',
    '\Processor Information(*)\% Processor Time'
)

try {
    $sampleSets = @(Get-Counter -Counter $counterPaths -SampleInterval 1 -MaxSamples 2 -ErrorAction Stop)
    $samples = @($sampleSets[-1].CounterSamples)

    function Read-TotalCounter([string]$counterName) {
        $match = @($samples | Where-Object {
            $_.InstanceName -eq '_total' -and
            $_.Path.EndsWith(('\' + $counterName), [System.StringComparison]::OrdinalIgnoreCase)
        })
        if ($match.Count -ne 1) {
            throw "Expected one _total sample for $counterName, found $($match.Count)"
        }
        return [double]$match[0].CookedValue
    }

    $nominalMHz = Read-TotalCounter 'Processor Frequency'
    $performancePercent = Read-TotalCounter '% Processor Performance'
    $utilityPercent = Read-TotalCounter '% Processor Utility'
    $processorTimePercent = Read-TotalCounter '% Processor Time'

    [pscustomobject]@{
        timestamp = [DateTimeOffset]::Now.ToString('o')
        nominal_frequency_mhz = $nominalMHz
        processor_performance_percent = $performancePercent
        processor_utility_percent = $utilityPercent
        processor_time_percent = $processorTimePercent
        active_frequency_estimate_mhz = $nominalMHz * $performancePercent / 100.0
        throughput_equivalent_mhz = $nominalMHz * $utilityPercent / 100.0
        source = 'Windows Processor Information _Total counters'
    } | ConvertTo-Json -Compress
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
