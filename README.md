# Gregular Ledger

Track spending and see what’s left to save. Import bank or card CSVs and review them on your device, without AI or a bank connection. SimpleFIN sync is optional.

## Install and run

1. Install [Python 3.9 or newer](https://www.python.org/downloads/).
2. On GitHub, choose **Code → Download ZIP** and extract it.
3. In the folder containing `server.py`, run `python3 -B server.py` on macOS or Linux, or `python -B server.py` on Windows. On macOS you can also double-click **Start Gregular Ledger.command**.
4. Keep the terminal open and visit [127.0.0.1:8765](http://127.0.0.1:8765).

## Get started

Click **Try sample data** on the empty Overview to explore, then **Use my data** to switch back.

1. Open **Import CSV** and add an account for your bank or card.
2. Choose a USD CSV, click **Preview import**, and check the columns and amounts. Click **Confirm import** to save it.
3. Check **Review**, then open **Overview** for the month you imported.

Your records live in the local `data/` folder. Download a backup from **Settings**.

[Guide](docs/guide.md) · [CSV formats](docs/guide.md#csv-formats) · [Changelog](CHANGELOG.md)

![Gregular Ledger’s Overview with fictional transactions, monthly totals, and a chart of what’s left for savings](docs/screenshots/overview.png)
