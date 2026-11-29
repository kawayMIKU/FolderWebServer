import os
import json
import time
import urllib.parse

plugin_cwd = os.path.dirname(os.path.abspath(__file__))
conf = json.load(open(os.path.join(plugin_cwd, '配置.json'), 'r', encoding='utf-8'))

DEFAULT_MIME = 'application/octet-stream'

MAX_PATH_LEN = 4096       # 整个请求路径最大长度
MAX_SEGMENT_LEN = 255     # 单段文件名最大长度
MAX_DEPTH = 64            # 路径最大层数


def _resolve(p):
    p = os.path.realpath(p)
    if os.name == 'nt':
        p = os.path.normcase(p)
    return p


def is_under(child, parent, include_self=True):
    child = _resolve(child)
    parent = _resolve(parent)
    try:
        common = os.path.commonpath([child, parent])
    except ValueError:
        return False
    if include_self:
        return common == parent
    return common == parent and child != parent


def safe_resolve(root, raw_path, allow_symlink=True):
    if not isinstance(raw_path, str):
        return None

    raw_path = raw_path.split('?', 1)[0].split('#', 1)[0]
    if not raw_path:
        raw_path = '/'

    if len(raw_path) > MAX_PATH_LEN:
        return None

    try:
        decoded = urllib.parse.unquote(raw_path, errors='strict')
    except Exception:
        return None

    if '\x00' in decoded:
        return None
    if any(ord(c) < 0x20 for c in decoded):
        return None

    decoded = decoded.replace('\\', '/')

    if ':' in decoded:
        return None

    decoded = decoded.lstrip('/')

    parts = []
    for seg in decoded.split('/'):
        if seg == '' or seg == '.':
            continue
        if seg == '..':
            return None
        if len(seg) > MAX_SEGMENT_LEN:
            return None
        parts.append(seg)

    if len(parts) > MAX_DEPTH:
        return None

    joined = root
    for seg in parts:
        joined = os.path.join(joined, seg)

    joined_abs = os.path.abspath(joined)
    root_abs = os.path.abspath(root)
    if not is_under(joined_abs, root_abs, include_self=True):
        return None

    real = os.path.realpath(joined_abs)
    root_real = os.path.realpath(root_abs)
    if not is_under(real, root_real, include_self=True):
        return None

    if not allow_symlink:
        cur = root_abs
        for seg in parts:
            cur = os.path.join(cur, seg)
            if os.path.islink(cur):
                return None

    return real


# ---------- MIME 映射 ----------

def _normalize_ext(ext):
    return ext.lstrip('.').lower()


_MIME_MAP = {}
for _k, _v in (conf.get('类型') or {}).items():
    if isinstance(_k, str) and isinstance(_v, str):
        _MIME_MAP[_normalize_ext(_k)] = _v


def guess_mime(path_or_name):
    ext = os.path.splitext(path_or_name)[1]
    return _MIME_MAP.get(_normalize_ext(ext), DEFAULT_MIME)


# ---------- HTTP 头 ----------

def _get_header(event, name):
    headers = getattr(event, 'headers', None)
    if headers is None:
        headers = getattr(event, 'request_headers', None)
    if headers is None:
        return None

    lname = name.lower()
    getter = getattr(headers, 'get', None)
    if getter is not None:
        v = getter(name)
        if v is None:
            v = getter(lname)
        if v is not None:
            return v

    try:
        for k, v in headers.items():
            if isinstance(k, str) and k.lower() == lname:
                return v
    except Exception:
        pass
    return None


def _parse_range(header, file_size):
    if not header or not isinstance(header, str):
        return None
    if not header.startswith('bytes='):
        return None

    spec = header[6:].strip()
    if ',' in spec or '-' not in spec:
        return None

    a, b = spec.split('-', 1)
    a, b = a.strip(), b.strip()

    try:
        if a == '':
            if b == '':
                return None
            n = int(b)
            if n <= 0:
                return None
            if n >= file_size:
                return 0, file_size - 1
            return file_size - n, file_size - 1

        start = int(a)
        end = file_size - 1 if b == '' else int(b)

        if start < 0 or end < start or start >= file_size:
            return None
        return start, min(end, file_size - 1)
    except ValueError:
        return None


def _content_disposition(filename):
    fallback = ''.join(
        c if 0x20 <= ord(c) < 0x7f and c not in '"\\' else '_'
        for c in filename
    )
    quoted = urllib.parse.quote(filename, safe='')
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quoted}"


def _stream_file(path, start, end, chunk_size, bytes_per_sec):
    """
    从 [start, end] 闭区间分块读取并 yield bytes。
    bytes_per_sec 为 None 表示不限速。
    """
    remaining = end - start + 1
    with open(path, 'rb') as f:
        f.seek(start)
        start_time = time.monotonic()
        sent = 0
        while remaining > 0:
            data = f.read(min(chunk_size, remaining))
            if not data:
                break
            remaining -= len(data)
            sent += len(data)

            if bytes_per_sec:
                expected = sent / bytes_per_sec
                elapsed = time.monotonic() - start_time
                if expected > elapsed:
                    time.sleep(expected - elapsed)

            yield data


class plugin:
    @staticmethod
    def load(server):
        serv_cwd = os.path.abspath(server.main_module.servmain_cwd)

        web_conf = conf['网站文件夹']
        if os.path.isabs(web_conf):
            web_path = os.path.abspath(web_conf)
        else:
            web_path = os.path.abspath(os.path.join(serv_cwd, web_conf))
        web_path = os.path.realpath(web_path)

        if not os.path.isdir(web_path):
            raise RuntimeError(f'网站文件夹不存在或不是目录: {web_path}')

        try:
            buffer_size = int(conf.get('缓冲区大小', 4096))
        except (TypeError, ValueError):
            buffer_size = 4096
        if buffer_size <= 0:
            buffer_size = 4096

        raw_speed = conf.get('下载速度')
        if raw_speed is None or raw_speed is False:
            download_speed = None
        else:
            try:
                download_speed = float(raw_speed)
                if download_speed <= 0:
                    download_speed = None
            except (TypeError, ValueError):
                download_speed = None

        support_resume = bool(conf.get('是否支持断点续传', False))

        @server.server.rules.append
        def main(event):
            get = event.get
            if not get:
                return None

            fulpath = safe_resolve(web_path, get[0], allow_symlink=True)
            if fulpath is None:
                return None

            # 目录交给索引插件
            if not os.path.isfile(fulpath):
                return None

            try:
                file_size = os.path.getsize(fulpath)
            except OSError:
                return None

            mime = guess_mime(fulpath)
            filename = os.path.basename(fulpath)
            conn = event.conn

            status = 200
            start, end = 0, file_size - 1
            extra = {}

            if support_resume:
                range_header = _get_header(event, 'Range')
                if range_header:
                    parsed = _parse_range(range_header, file_size)
                    if parsed is None:
                        head = (
                            'HTTP/1.1 416 Range Not Satisfiable\r\n'
                            f'Content-Range: bytes */{file_size}\r\n'
                            'Content-Length: 0\r\n'
                            'Connection: close\r\n'
                            '\r\n'
                        )
                        try:
                            conn.sendall(head.encode('utf-8'))
                        except OSError:
                            pass
                        return (b'', b'')
                    start, end = parsed
                    status = 206
                    extra['Content-Range'] = f'bytes {start}-{end}/{file_size}'

            reason = 'Partial Content' if status == 206 else 'OK'
            head = (
                f'HTTP/1.1 {status} {reason}\r\n'
                f'Content-Type: {mime}\r\n'
                f'Content-Length: {end - start + 1}\r\n'
                f'Accept-Ranges: {"bytes" if support_resume else "none"}\r\n'
                f'Content-Disposition: {_content_disposition(filename)}\r\n'
                'Connection: close\r\n'
            )
            for k, v in extra.items():
                head += f'{k}: {v}\r\n'
            head += '\r\n'

            try:
                conn.sendall(head.encode('utf-8'))
                for chunk in _stream_file(
                    fulpath, start, end,
                    chunk_size=buffer_size,
                    bytes_per_sec=download_speed,
                ):
                    conn.sendall(chunk)
            except OSError:
                # 客户端提前断开、socket 出错等，直接放弃
                pass

            # 关键：已经直接发送完毕，返回空字节元组，
            # 让 server.py 的 sendall(b'') 变成 no-op，不再重复发送。
            return (b'', b'')