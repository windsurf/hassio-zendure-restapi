# Zendure RestAPI – Contributing

Thank you for helping. Reports from other models and other houses are what this integration improves on most.

## Reporting a problem

1. Check the [FAQ & Troubleshooting](docs/faq.md) first: many status texts and notifications are explained there.
2. Download the diagnostics from the device page (*Download diagnostics*).
3. Turn on debug logging and *Trace recording* on the battery, and reproduce the problem. The trace is written to the folder `zendure_restapi` in the Home Assistant configuration directory. See [Debug logging](README2.md#debug-logging).
4. Open an [issue](https://github.com/windsurf/hassio-zendure-restapi/issues) with the version (*Controller status*, attribute `integration_version`), what you saw, what you expected, the diagnostics and the trace.

Remove anything you do not want to share before you attach a file: a trace holds power, state of charge and limits per second, no addresses or account data.

## A model or a property that is not supported yet

- **Another model:** open an issue with the [model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) template and attach the diagnostics.
- **A new property:** after a firmware upgrade the integration raises a notification for keys it has no entity for. Attach the diagnostics to an issue. See [Reporting an unsupported property](README2.md#reporting-an-unsupported-property).

## Translations

The texts are in `custom_components/zendure_restapi/translations/`, one file per language, all with the same keys. Corrections are welcome as a pull request or as text in an issue.

## Code and tests

- The tests run without a device. How to run them, and what each group covers: [tests/README.md](tests/README.md).
- A change to the control is replayed on recorded days before it ships, and the changelog says what changed and what stayed the same.
- Keep a pull request to one change, with a test for it.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
