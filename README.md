# Tuya Electrical

A read-only Home Assistant custom integration for Tuya smart meters (`zndb`) and circuit breakers (`dlq`). This preview uses the `tuya_electrical` domain. It neither replaces the built-in Tuya integration nor migrates its history.

## Scope

- Discover supported devices and read the energy specifications advertised by each device.
- Create sensors for numeric, enum and text values, plus binary sensors for boolean states. Unknown formats, ambiguous codes and write-only fields are skipped.
- Read an initial snapshot, receive cloud updates and request another snapshot after ten minutes without coordinator updates. Reload the entry to discover changed models.
- No switching, protection changes, or other device commands. An alarm entity is for observation only.

## Local installation

Use an isolated test instance with Home Assistant 2026.12.3 and a test account that owns a supported device. Cloud access is required. This preview has been tested with simulated cloud responses. Real account authorization, access to energy data, measurement scaling and message delivery still need device testing.

1. Copy `custom_components/tuya_electrical` into the Home Assistant configuration folder under `custom_components/`. Restart Home Assistant.
2. Open **Settings → Devices & services → Add integration → Tuya Electrical**.
3. In Smart Life or Tuya Smart, find the user code under **Me → Settings → Account and Security**. Enter it in the Home Assistant dialog.
4. Scan the displayed QR code with the same app and approve access. Return to Home Assistant and submit. Reopen setup if the code expires.
5. Check each entity against the app, including the unit and decimal position. Verify that changes show up on the correct device.

If setup retries, verify the account has a supported device and that the cloud returns a readable energy model. Keep QR codes, user codes, authentication data and device identifiers out of bug reports.

## Distribution

This repository follows the [Home Assistant Marketplace custom integration layout](https://contributors.home-assistant.io/marketplace/guides/integrations/). Once a public release is available, test installing its repository URL from the Marketplace on a separate instance. Keep development copies separate from Marketplace-managed installations.

## Development

Use Python 3.14 in a fresh virtual environment.

```sh
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m unittest discover -s tests -v
```

Before publishing, confirm the repository links, ownership, license and authorization to use the cloud client. Verify the release tag matches the manifest version. Run hassfest and the HACS action, then complete a real-device test.
