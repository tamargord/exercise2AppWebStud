"""Import a private class roster from JSON or CSV; never sends emails."""
import argparse
import csv
import json
from pathlib import Path

from exer2WebAppStud import create_app


def read_roster(path):
    if path.suffix.lower() == '.json':
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        records = data['students'] if isinstance(data, dict) else data
        return [(row['email'], row.get('name', '')) for row in records]
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        fields = {key.strip().casefold(): key for key in (reader.fieldnames or [])}
        email_column = fields.get('email') or fields.get('email address')
        name_column = fields.get('name') or fields.get('full name')
        if not email_column:
            raise ValueError('CSV needs an Email or Email Address column. Name/Full name is optional.')
        return [(row[email_column], row.get(name_column, '') if name_column else '')
                for row in reader if row.get(email_column, '').strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='Private CSV/JSON roster, preferably under instance/')
    args = parser.parse_args()
    entries = read_roster(args.file)
    app = create_app()
    count = app.extensions['email_verification'].import_roster(entries)
    print(f'Imported {count} active email addresses. Other previously imported addresses are now inactive. No emails sent.')


if __name__ == '__main__':
    main()
