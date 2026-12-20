# Charge Amps Luna for Home Assistant

Home Assistant integration for Charge Amps Luna with charger status and basic
control. Installable through Home Assistant Marketplace. No API key is required.

Tested on Home Assistant 2026.10.4.

<!-- ha-marketplace:exclude-start -->

## Installation

Home Assistant 2026.11 and newer include Marketplace.

1. Open **Settings > Marketplace > Add from link**.
2. Enter `https://github.com/jkavan/ha-chargeamps-luna` and select **Add**.
   Connect GitHub if prompted.
3. Open **Charge Amps Luna** and select **Install**.
4. Go to **Settings > Devices & services > Add integration > Charge Amps Luna**.

Follow any restart prompt when updating the integration.

On Home Assistant 2026.10, add the same repository under **HACS > three-dot menu >
Custom repositories**, choose **Integration**, then download it and restart HA.

<!-- ha-marketplace:exclude-end -->

## Configuration

| Setting | Value |
| --- | --- |
| Username | Your Charge Amps account email |
| Password | Your Charge Amps account password |
| Portal URL | `https://my.charge.space` by default |
| Refresh interval | 15 minutes by default |

Use the default refresh interval or a longer one where possible. Avoid short
intervals and frequent manual refreshes to reduce unnecessary load on Charge Amps' servers.

The refresh button and action share a 30-second cooldown per account. After a
failed status check, the polling interval doubles up to two hours. Longer
configured intervals stay unchanged. A successful check restores normal polling.
Portal rate limits also pause manual requests and mode changes until the
specified retry time, or for five minutes if none is provided.

To change these settings, open the integration entry's three-dot menu and select
**Reconfigure**. Leave the password blank to keep the current one.

## Entities and controls

For a charger named `Luna`, the default entities are:

| Entity | Purpose |
| --- | --- |
| `sensor.luna_status` | Charger status, such as Online or Offline |
| `sensor.luna_connector_status` | Connector status, such as Available or Charging |
| `sensor.luna_total_energy` | Lifetime energy charged, in kWh; suitable for the Energy dashboard |
| `sensor.luna_session_energy` | Reported current or last session energy, in kWh |
| `binary_sensor.luna_charging` | Whether the charger is charging |
| `select.luna_charging_mode` | Off / Schedule / Always on |
| `button.luna_refresh_status` | Refresh status immediately |

**Schedule** uses a schedule already configured in the Charge Amps portal.
**Always on** permits charging, subject to vehicle, RFID, and load-balancing
settings. Mode control is unavailable when the charger is offline or the account
has read-only access.

### Energy tracking

Add **Luna total energy** under **Settings > Dashboards > Energy > Individual
devices**. It uses the cloud's `lifetimeEnergyWh` meter, converted to kWh. Session energy is shown separately and resets between sessions.

It will be recorded when HA receives it, earlier hours are not backfilled.

**Last meter sample** shows when the cloud last recorded a reading. **Meter stale**
turns on at the first refresh after 30 minutes of observed charging without a
fresh reading. It clears when a recent sample arrives or charging stops.

If a charger has no known meter reading, the integration checks a longer time
range at startup and at most once a day afterward. Each refresh still checks
the latest two hours.

### Automation examples

Refresh status:

```yaml
action: chargeamps_luna.refresh
```

Set the charging mode:

```yaml
action: select.select_option
target:
  entity_id: select.luna_charging_mode
data:
  option: "Schedule"  # "Off", "Schedule", or "Always on"
```

Entity IDs may differ if renamed or already in use.

## Limitations

- Tested with a single Luna. Multiple chargers have not been tested as I only have one, but multiple chargers should work.
- Uses the Charge Amps website's undocumented interface. Portal changes may
  require an integration update.
- Status comes from the cloud, not directly from the charger.

## Development

This project is mostly vibecoded, but all AI-written code and changes have been
reviewed and checked.

Use Python 3.14.2 or newer in a virtual environment:

```sh
python -m pip install -r requirements-dev.txt
ruff check custom_components tests tools
pytest
```

On Windows, run `python tools/run_tests.py` instead of `pytest`.

### Release New Version

To release a version, update `version` in `manifest.json`, commit and push,
then push a matching tag:

```sh
git tag v1.3.0
git push origin v1.3.0
```

## Disclaimer

This project is not affiliated with, endorsed by, or supported by Charge Amps AB.
All trademarks belong to their respective owners.
