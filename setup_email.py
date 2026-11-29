"""Configure Gmail privately on the server computer. Never paste passwords into chat."""
import argparse
from getpass import getpass
import json
from pathlib import Path
import smtplib
import ssl

from email_verification import normalize_email


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--username', help='Optional sending Gmail address; password is always prompted privately')
    args = parser.parse_args()
    address = normalize_email(args.username or input('Sending Gmail address: '))
    print('Use a Google app password, not your normal account password.')
    print('Create one at https://myaccount.google.com/apppasswords (2-Step Verification required).')
    password = getpass('Gmail app password (hidden): ').replace(' ', '')
    if len(password) != 16 or not password.isascii() or not password.isalnum():
        raise SystemExit('Expected a 16-character Google app password. Nothing was saved.')
    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=15, context=ssl.create_default_context()) as smtp:
            smtp.login(address, password)
    except (OSError, smtplib.SMTPException):
        raise SystemExit('Gmail login failed. Check the address, app password, and network. Nothing was saved.') from None
    target = Path(__file__).resolve().parent / 'instance' / 'mail-settings.json'
    target.parent.mkdir(exist_ok=True)
    settings = dict(SMTP_HOST='smtp.gmail.com', SMTP_PORT=465, SMTP_USERNAME=address,
                    SMTP_PASSWORD=password, SMTP_FROM=address)
    temporary = target.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8') as output:
        json.dump(settings, output)
    temporary.replace(target)
    print('Gmail login verified and settings saved locally in the ignored instance folder.')
    print('Restart the running app to load the sender. No student emails were sent during setup.')


if __name__ == '__main__':
    main()
