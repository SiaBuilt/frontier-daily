#!/usr/bin/env python3
"""Cache public X post metadata and original photos for editorial review, outside the site."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import urllib.request

POST = re.compile(r'https://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]+)/status/([0-9]+)(?:[/?#].*)?')
PHOTO = re.compile(r'https://pbs\.twimg\.com/media/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)(?:\?name=orig)?')

def collect(url, output):
    result = dict(url=url, photos=[], errors=[])
    match = POST.fullmatch(url)
    if not match:
        result['errors'].append('Unsupported post address')
        return result
    user, status = match.groups()
    try:
        # The mirror is a discovery aid. Verify the author, ID and original images.
        with urllib.request.urlopen(f'https://api.fxtwitter.com/{user}/status/{status}', timeout=15) as r:
            post = json.load(r)['tweet']
        if str(post['id']) != status or post['author']['screen_name'].lower() != user.lower():
            raise ValueError('Author or status mismatch')
        (output / f'{status}.json').write_text(json.dumps(post, ensure_ascii=False, indent=2))
        result['quoted'] = (post.get('quote') or {}).get('url')
        result['parent'] = post.get('replying_to_status')
        for source in (post, post.get('quote')):
            if not source:
                continue
            media = source.get('media') or {}
            for index, photo in enumerate(media.get('photos', [])):
                src = photo['url']
                if not PHOTO.fullmatch(src):
                    result['errors'].append('Check unsupported photo URL in saved metadata')
                    continue
                name = f'{status}-{"post" if source is post else "quote"}-{index+1}.' + src.split('?')[0].rsplit('.', 1)[1]
                for candidate in dict.fromkeys([src, src.split('?')[0]]):
                    file = subprocess.run(['curl','--fail','--silent','--show-error','--max-time','18',
                                           '--max-filesize','16000000',candidate], capture_output=True)
                    if file.returncode == 0 and file.stdout.startswith((b'\xff\xd8',b'\x89PNG',b'RIFF')):
                        (output / name).write_bytes(file.stdout)
                        result['photos'].append(dict(file=name, url=candidate, post=source['url']))
                        break
                else:
                    result['errors'].append('Image unavailable: '+src)
            if media.get('videos') or media.get('external'):
                result.setdefault('videoPosts', []).append(source['url'])
    except (OSError, KeyError, ValueError, TypeError) as exc:
        result['errors'].append(str(exc))
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('brief', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    brief = json.loads(args.brief.read_text())
    urls = [i['url'] for s in brief['sections'] if s['id']=='x' for i in s['items']]
    args.output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        report = list(pool.map(lambda u: collect(u, args.output), urls))
    (args.output/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    missing = sum(bool(post['errors']) for post in report)
    print(f"{len(report)} posts, {sum(len(p['photos']) for p in report)} photos, {missing} errors. Check quotes, links and media manually.")
    return int(bool(missing))

if __name__ == '__main__':
    raise SystemExit(main())
