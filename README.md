# Telegram Userbot

A Python script to automate Telegram account creation, group joining, and message reactions using `Telethon`.

## Features
- **Account Creation**: Automates registration using SMS-Activate (extendable to other providers).
- **Proxy Support**: specific proxies for each account from a list.
- **Session Management**: Stores sessions in an SQLite database.
- **Actions**: Auto-join groups and react to messages.
- **Safety**: Random delays to mimic human behavior.

## Installation

1. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
   (Note: `python-socks` is required for proxy support)

2. Configure `config.yaml`:
   - **Telegram API Credentials** (`api_id`, `api_hash`):
     1. Log in to [my.telegram.org](https://my.telegram.org) with your phone number.
     2. Go to **API development tools**.
     3. Create a new application (enter any title/short name).
     4. Copy the `App api_id` and `App api_hash`.
   - **SMS Provider Key** (`sms_api_key`):
     1. Create an account on [SMS-Activate](https://sms-activate.org).
     2. Top up your balance (required to rent numbers).
     3. Go to your **Profile** -> **API key** to copy your key.
   - **Target Info**:
     - `target_group`: The public link (e.g., `https://t.me/example`) or private invite link of the group to join.
     - `video_message_link`: The link to the specific message you want to react to (e.g., `https://t.me/example/123`).

3. Add Proxies (Optional):
   Create `proxies.txt` with one proxy per line:
   ```
   http://user:pass@1.2.3.4:8080
   socks5://1.2.3.4:1080
   ```

## Usage

### Create Accounts
To create 5 new accounts:
```bash
python main.py --create 5
```

### Run Actions
To run the join/react loop for all active accounts:
```bash
python main.py --run
```

## Disclaimer
This tool is for educational purposes only. Automating Telegram accounts is against their Terms of Service and may result in account bans. Use at your own risk.
