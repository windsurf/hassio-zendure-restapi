# Zendure RestAPI – Privacy

This integration runs entirely in your own Home Assistant.

- **No cloud.** It talks to the battery and to the P1 meters over your local network only (the zenSDK HTTP API of the device, and the local API of an external meter). It needs no Zendure account, no MQTT broker and no internet connection.
- **No telemetry.** It sends nothing anywhere: no usage statistics, no crash reports, no identifiers.
- **Prices** come from other integrations in your Home Assistant (a price sensor you choose); this integration does not fetch them itself.

## What it keeps on disk

| What | Where | How to remove it |
|---|---|---|
| Measured diagnostics per battery (efficiency, capacity, profiles, control cost) | `.storage/zendure_restapi.measure_<entry>` in the Home Assistant configuration directory | delete the file while Home Assistant is stopped; it is not removed with the entry |
| Keys the device reported that have no entity yet | `.storage/zendure_restapi.unknown_keys` | delete the file while Home Assistant is stopped |
| Traces, only while *Trace recording* is on | the folder `zendure_restapi` in the configuration directory, CSV files | delete the files; recording is off after every restart |
| The dashboards the integration builds | Home Assistant's own dashboard storage | delete the dashboard in Home Assistant |

Energy totals and the other entity states are kept by Home Assistant's recorder, as for any integration.

## When you share a file

A diagnostics download and a trace hold measurements of your battery and grid (power, state of charge, limits, timestamps). Serial numbers, device keys and passwords are removed from the diagnostics; the file name of a trace carries the last four characters of the battery's serial. Look through a file before you attach it to a public issue.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
