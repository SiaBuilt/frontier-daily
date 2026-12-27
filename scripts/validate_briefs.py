#!/usr/bin/env python3
"""Validate brief/index consistency; source accuracy still requires editorial checks."""
import argparse
import json
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]

def validate_attachment(data):
    def text(value):
        return isinstance(value, str) and value.strip()

    assert isinstance(data, dict) and text(data.get('headline')), 'missing attachment headline'
    assert isinstance(data.get('sections'), list), 'invalid attachment sections'
    for section in data['sections']:
        assert isinstance(section, dict) and text(section.get('title')), 'missing attachment title'
        lines = section.get('lines')
        assert isinstance(lines, list) and lines and all(map(text, lines)), 'invalid attachment lines'
    assert isinstance(data.get('links'), list) and data['links'], 'attachment needs sources'
    for link in data['links']:
        assert isinstance(link, dict) and text(link.get('label')) and text(link.get('url')), 'invalid attachment link'
        url = urlparse(link['url'])
        assert url.scheme == 'https' and url.netloc, 'invalid attachment source'
    if 'image' in data:
        assert text(data['image']) and data['image'].startswith('https://pbs.twimg.com/media/'), 'invalid original photo'
        assert text(data.get('alt')), 'missing photo description'
    if 'figure' in data:
        figure = data['figure']
        assert 'image' in data and isinstance(figure, dict), 'translated figure needs a photo'
        assert text(figure.get('title')) and text(figure.get('credit')), 'missing figure title or credit'
        indices = figure.get('sections')
        assert isinstance(indices, list) and indices, 'missing figure sections'
        assert all(type(n) is int and 0 <= n < len(data['sections']) for n in indices), 'invalid figure section'
        assert len(indices) == len(set(indices)), 'duplicate figure section'


def validate(day):
    date.fromisoformat(day)
    data = json.loads((ROOT / 'briefs' / f'{day}.json').read_text())
    index = json.loads((ROOT / 'briefs/index.json').read_text())
    assert data['date'] == day, 'date differs from filename'
    stamp = datetime.fromisoformat(data['generatedAt'])
    assert stamp.utcoffset() and stamp.utcoffset().total_seconds() == 28800, 'generatedAt must use +08:00'
    backfilled = "补录" in data.get("stats", "")
    if backfilled:
        assert stamp.date().isoformat() >= day, 'backfilled brief must not predate its date'
    else:
        assert stamp.date().isoformat() == day, 'generatedAt date mismatch (mark 补录 in stats when backfilling)'
    for key in ('headline', 'stats', 'question'):
        assert isinstance(data.get(key), str) and data[key].strip(), f'missing {key}'
    assert isinstance(data['themes'], list) and all(isinstance(t, str) and t.strip() for t in data['themes']), 'invalid themes'
    assert [s['id'] for s in data['sections']] == ['x', 'pod', 'industry'], 'invalid sections'
    items = [i for s in data['sections'] for i in s['items']]
    voice_ids = {i['id'] for i in data['sections'][0]['items'] if i.get('kind', 'voice') == 'voice'}
    assert items, 'empty brief'
    assert len({i['id'] for i in items}) == len(items), 'duplicate item id'
    assert len({i['url'] for i in items}) == len(items), 'duplicate URL'
    assert sum(i['weight'] == 3 for i in items) <= 2, 'too many top stories'
    for item in items:
        voice = item['id'] in voice_ids
        for key in ('id', 'who', 'tag', 'url', 'sourceLabel', 'title', 'summary'):
            assert isinstance(item.get(key), str) and item[key].strip(), f"{item.get('id')}: missing {key}"
        if not voice or 'ctx' in item:
            assert isinstance(item.get('ctx'), str) and item['ctx'].strip(), f"{item['id']}: missing ctx"
        url = urlparse(item['url'])
        assert url.scheme in ('https', 'http') and url.netloc, 'invalid source URL'
        assert type(item['weight']) is int and item['weight'] in (1, 2, 3), 'invalid weight'
        if item.get('quote'):
            assert isinstance(item.get('quoteZh'), str) and item['quoteZh'].strip(), 'quote needs translation'
            if not voice:
                assert item.get('gist'), 'non-voice quote needs gist'
        if voice and ('lead' in item or 'leadUrl' in item):
            assert isinstance(item.get('lead'), str) and item['lead'].strip(), f"{item['id']}: missing lead"
            if 'leadUrl' in item:
                ref = urlparse(item['leadUrl'] if isinstance(item['leadUrl'], str) else '')
                assert ref.scheme == 'https' and ref.hostname, f"{item['id']}: invalid leadUrl"
        if voice and 'focus' in item:
            focus = item['focus']
            assert isinstance(focus, dict), f"{item['id']}: invalid focus"
            for lang, field in (('zh', 'quoteZh'), ('en', 'quote')):
                key = focus.get(lang)
                assert isinstance(key, str) and key.strip() and item.get(field, '').count(key) == 1, (
                    f"{item['id']}: focus.{lang} must appear exactly once in {field}")
        if voice and 'attachment' in item:
            validate_attachment(item['attachment'])
        if item['weight'] == 1:
            assert not item.get('soWhat'), 'weight 1 must not have soWhat'
    dates = [r['date'] for r in index]
    assert dates == sorted(set(dates), reverse=True), 'index must be unique and descending'
    entries = [r for r in index if r['date'] == day]
    assert len(entries) == 1, 'missing index entry'
    assert entries[0]['headline'] == data['headline'], 'headline mismatch'
    assert entries[0]['count'] == len(items), 'count mismatch'
    for filename in ('pulse.json', 'revenue.json'):
        json.loads((ROOT / filename).read_text())
    print(f'OK {day}: {len(items)} items; index consistent (source facts not checked)')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', required=True)
    args = parser.parse_args()
    try:
        validate(args.date)
    except (AssertionError, ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, f'Validation failed: {exc}\n')
