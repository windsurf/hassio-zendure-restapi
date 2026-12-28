# Zendure RestAPI – Security

## Reporting a vulnerability

Please do not report a security problem in a public issue. Use GitHub's private reporting instead: **Security → Report a vulnerability** on this repository. You will get an answer there.

## Scope

- The integration talks to the battery and the meters over plain HTTP on the local network, as the zenSDK API of the device offers it. Anyone on the same network can reach that API as well; keep the battery on a network you trust.
- It opens no ports of its own and accepts no connections from outside Home Assistant.
- It stores no passwords or tokens.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
