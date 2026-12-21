"""Discover the channel's public playlists and retain its full-length videos."""
import json
from io import BytesIO
from PIL import Image
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from urllib.request import Request,urlopen
CHANNEL='UCsUUWL3nc0TKsbOLNKGYf5w'
VIDEOS='UULF'+CHANNEL[2:]

CHANNEL_LISTS = 'https://www.youtube.com/channel/'+CHANNEL+'/playlists'
LIST_ID = re.compile(r'PL[A-Za-z0-9_-]{10,64}')
SHORTS = re.compile(r'(?<![a-z0-9])(?:youtube\s*)?shorts(?![a-z0-9])',re.I)
DATA = Path('content/playlists.json')
TITLES = Path('content/playlist-titles.json')
STATUS = Path('content/playlist-status.json')
ID = re.compile(r'[\w-]{11}',re.ASCII)
TIME = re.compile(r'(?:\d+:)?\d+:\d{2}')


def fields(obj, key):
    if isinstance(obj,dict):
        for k,value in obj.items():
            if k == key:
                yield value
            else:
                yield from fields(value,key)
    elif isinstance(obj,list):
        for value in obj:
            yield from fields(value,key)


def text(obj):
    return obj.get('simpleText') or ''.join(x['text'] for x in obj.get('runs',[]))


def listing(data, key):
    info = data['microformat']['microformatDataRenderer']
    canonical = urlsplit(info['urlCanonical'])
    if parse_qs(canonical.query).get('list') != [key]:
        raise ValueError('Wrong playlist')
    # The generated Videos tab is used only as a membership check.
    if key != VIDEOS and info.get('unlisted') is True:
        return []
    if key != VIDEOS and info.get('unlisted') is not False:
        raise ValueError('Playlist visibility unknown')
    if key != VIDEOS:
        if CHANNEL not in fields(data.get('sidebar',{}),'browseId'):
            raise ValueError('Unverified playlist owner')
        if SHORTS.search(info.get('title','')):
            return []
    header = data['header']
    count = next((s for s in fields(header,'content') if isinstance(s,str) and re.fullmatch(r'[0-9,]+ videos?',s)),None)
    if not count:
        count = text(next(fields(header,'numVideosText'),{}))
    if not count:
        count = text(next(fields(data['sidebar'],'stats'))[0])
    total = int(count.split()[0].replace(',',''))
    hidden = re.search(r'([0-9,]+) unavailable videos? (?:is|are) hidden',str(data.get('alerts',[])))
    if hidden:
        total -= int(hidden[1].replace(',',''))
    contents = data['contents']
    rows = []
    for v in fields(contents,'lockupViewModel'):
        if v.get('contentType') != 'LOCKUP_CONTENT_TYPE_VIDEO':
            continue
        key_id = v['contentId']
        title = v['metadata']['lockupMetadataViewModel']['title']['content']
        duration = next((b['text'] for b in fields(v['contentImage'],'thumbnailBadgeViewModel')
                         if TIME.fullmatch(b.get('text',''))),'')
        rows.append(dict(id=key_id,title=title,duration=duration))
    if not rows:
        for v in fields(contents,'playlistVideoRenderer'):
            rows.append(dict(id=v['videoId'],title=text(v['title']),duration=text(v.get('lengthText',{}))))
    if len(rows)!=total or next(fields(contents,'continuationItemRenderer'),None):
        rows = paginated(key,total)
    if not rows or any(not ID.fullmatch(r['id']) or not r['title'] for r in rows):
        raise ValueError('Incomplete list')
    return rows


def paginated(key, total, metadata=None):
    # Follow additional pages for long playlists. Request metadata only.
    from yt_dlp import YoutubeDL
    options = dict(extract_flat=True,skip_download=True,quiet=True,ignoreconfig=True,
                   extractor_args={'youtubetab':{'skip':['unavailable_videos']}},
                   socket_timeout=12,extractor_retries=1)
    with YoutubeDL(options) as client:
        result = client.extract_info('https://www.youtube.com/playlist?list='+key,download=False)
        entries = list(result['entries'])
    if result.get('id')!=key or result.get('channel_id')!=CHANNEL:
        raise ValueError('Wrong channel or playlist')
    if key!=VIDEOS:
        if result.get('availability') in ('unlisted','private') or SHORTS.search(result.get('title','')):
            return []
        if result.get('availability')!='public':
            raise ValueError('Not a public playlist')
        if metadata is not None:
            metadata.update(title=result.get('title'),pictures=result.get('thumbnails') or [])
    if not entries or total is not None and len(entries)!=total:
        raise ValueError('Incomplete playlist pagination')
    rows=[]
    for entry in entries:
        if (not ID.fullmatch(entry.get('id','')) or not entry.get('title')
                or entry.get('availability') in ('private','unlisted','subscriber_only')
                or entry['title'] in ('[Private video]','[Deleted video]')):
            continue
        seconds=int(entry.get('duration') or 0)
        hours,minutes=divmod(seconds//60,60)
        duration=(f'{hours}:{minutes:02}' if hours else str(minutes))+f':{seconds%60:02}' if seconds else ''
        rows.append(dict(id=entry['id'],title=entry['title'],duration=duration))
    return rows


def youtube_page(url):
    request=Request(url,headers={'Accept-Language':'en-US,en;q=0.9'})
    with urlopen(request,timeout=15) as response:
        page=response.read(12_000_000).decode()
    match=re.search(r'ytInitialData\s*=\s*',page)
    if not match:
        raise ValueError('Missing public listing')
    return json.JSONDecoder().raw_decode(page[match.end():])[0]


def channel_entries():
    data=youtube_page(CHANNEL_LISTS)
    if data['metadata']['channelMetadataRenderer']['externalId']!=CHANNEL:
        raise ValueError('Unexpected channel')
    tab=next(t for t in fields(data['contents'],'tabRenderer') if t.get('selected'))
    path=tab['endpoint']['commandMetadata']['webCommandMetadata']['url']
    if not path.rstrip('/').endswith('/playlists'):
        raise ValueError('Public playlists tab unavailable')
    content=tab['content']
    items=[(v['contentId'],v['metadata']['lockupMetadataViewModel']['title']['content'])
           for v in fields(content,'lockupViewModel')
           if v.get('contentType')=='LOCKUP_CONTENT_TYPE_PLAYLIST']
    if not items or next(fields(content,'continuationItemRenderer'),None):
        raise ValueError('Use full channel reader')
    return items


def discover():
    try:
        entries=channel_entries()
    except Exception:
        # Follow all continuation pages. Never download videos or sign in.
        from yt_dlp import YoutubeDL
        with YoutubeDL(dict(extract_flat=True,skip_download=True,quiet=True,
                            socket_timeout=12,extractor_retries=1)) as client:
            result=client.extract_info(CHANNEL_LISTS,download=False)
            if result.get('channel_id')!=CHANNEL or not result.get('title','').endswith(' - Playlists'):
                raise ValueError('Channel playlists not confirmed')
            entries=[(v['id'],v['title']) for v in result['entries']
                     if v.get('channel_id') in (None,CHANNEL)
                     and v.get('availability') in (None,'public')]
    if not entries:
        raise ValueError('Empty response, keeping previous catalogue')
    return {key:title.strip() for key,title in entries
            if LIST_ID.fullmatch(key) and title.strip() and not SHORTS.search(title)}


def read_page(key, metadata=None):
    data=youtube_page('https://www.youtube.com/playlist?list='+key)
    if key==VIDEOS and CHANNEL not in str(data.get('header')):
        raise ValueError('Wrong channel')
    rows=listing(data,key)
    if metadata is not None and rows:
        info=data['microformat']['microformatDataRenderer']
        metadata.update(title=info.get('title'),pictures=info.get('thumbnail',{}).get('thumbnails',[]))
    return rows


def read(key, metadata=None):
    try:
        return read_page(key,metadata)
    except Exception as error:
        print('Retrying public listing',key,type(error).__name__)
        return paginated(key,None,metadata)


def playlist_cover(key,pictures):
    # Re-fetch even when YouTube reuses a thumbnail URL. Keep the previous
    # WebP on a failed download, and never expose remote image URLs to visitors.
    if not LIST_ID.fullmatch(key):
        raise ValueError('Invalid playlist ID')
    for picture in sorted(pictures,key=lambda p:p.get('width') or 0,reverse=True):
        url=picture.get('url','')
        parsed=urlsplit(url)
        if parsed.scheme!='https' or not re.fullmatch(r'(?:[a-z0-9-]+\.)*(?:ytimg\.com|ggpht\.com|googleusercontent\.com)',parsed.netloc):
            continue
        try:
            with urlopen(Request(url,headers={'Cache-Control':'no-cache'}),timeout=10) as response:
                raw=response.read(5000001)
            if len(raw)>5000000:
                continue
            with Image.open(BytesIO(raw)) as source:
                if source.width*source.height>16000000 or min(source.size)<90:
                    continue
                source.thumbnail((640,640))
                output=BytesIO()
                source.convert('RGB').save(output,format='WEBP',quality=86)
            Path('art','playlist-'+key+'.webp').write_bytes(output.getvalue())
            return True
        except (OSError,ValueError,Image.DecompressionBombError):
            continue
    return False


def cover(key):
    path=Path('art','watch-'+key+'.webp')
    if path.exists():
        return
    for size in ('maxresdefault','hq720','mqdefault'):
        try:
            with urlopen(f'https://i.ytimg.com/vi_webp/{key}/{size}.webp',timeout=10) as response:
                data=response.read(5000001)
            if len(data)>5000000:
                continue
            with Image.open(BytesIO(data)) as img:
                if img.width<300 or img.width*img.height>16000000:
                    continue
                img.thumbnail((980,980))
                img.convert('RGB').save(path,'WEBP',quality=87)
                return
        except (OSError,ValueError,Image.DecompressionBombError):
            continue
    raise ValueError('Picture unavailable for '+key)


def refresh(report):
    discovered=discover()
    report['channelPlaylists']=len(discovered)
    videos=read(VIDEOS)
    public={v['id'] for v in videos}
    if not public:
        raise ValueError('No public channel videos')
    report['publicVideos']=len(public)
    previous=json.loads(DATA.read_bytes()) if DATA.exists() else {}
    lists={}
    titles={}
    report['coversChecked']=0
    # Keep the familiar display order, then append new playlists.
    for key in discovered:
        if key not in discovered:
            continue
        metadata={}
        try:
            entries=read(key,metadata)
            report[key]='checked'
        except Exception as error:
            report[key]='retry '+type(error).__name__
            if key not in previous:
                print('::warning::Will retry a new playlist next run')
                continue
            print('::warning::Playlist check incomplete',key,type(error).__name__)
            entries=previous[key]
        eligible=[v for v in entries if v['id'] in public]
        if not eligible:
            report[key]='no public full-length videos'
            continue
        lists[key]=eligible
        titles[key]=(metadata.get('title') or discovered[key]).strip()
        if not playlist_cover(key,metadata.get('pictures',[])):
            report[key]='retry cover'
        else:
            report['coversChecked']+=1
        print(key,len(lists[key]),'public videos')
    used=public
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(cover,sorted(used)))
    Path('content/videos.json').write_bytes((json.dumps(videos,ensure_ascii=False,indent=2)+'\n').encode())
    DATA.write_bytes((json.dumps(lists,ensure_ascii=False,indent=2)+'\n').encode())
    TITLES.write_bytes((json.dumps(titles,ensure_ascii=False,indent=2)+'\n').encode())
    print(len(used),'distinct videos')


if __name__=='__main__':
    report={}
    try:
        refresh(report)
    except Exception as error:
        report['retry']=type(error).__name__
        raise
    finally:
        STATUS.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')

