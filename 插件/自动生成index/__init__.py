import os
import json
import urllib.parse
import html

plugin_cwd = os.path.dirname(os.path.abspath(__file__))
conf = json.load(open(os.path.join(plugin_cwd, '配置.json'), 'r', encoding='utf-8'))

MAX_PATH_LEN = 4096       # 整个请求路径最大长度
MAX_SEGMENT_LEN = 255     # 单段文件名最大长度
MAX_DEPTH = 64            # 路径最大层数


def _resolve(p):
    p = os.path.realpath(p)
    if os.name == 'nt':
        p = os.path.normcase(p)
    return p


def is_under(child, parent, include_self=True):
    """判断 child 是否位于 parent 之下，解析软链接，Windows 大小写不敏感。"""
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
    """
    把请求路径安全地解析为 root 下的绝对路径。
    任何可疑/越权输入返回 None。
    """
    if not isinstance(raw_path, str):
        return None

    # 1. 去查询串和 fragment
    raw_path = raw_path.split('?', 1)[0].split('#', 1)[0]
    if not raw_path:
        raw_path = '/'

    # 2. 长度限制
    if len(raw_path) > MAX_PATH_LEN:
        return None

    # 3. URL 解码（只解一次，严格模式）
    try:
        decoded = urllib.parse.unquote(raw_path, errors='strict')
    except Exception:
        return None

    # 4. 空字节 / 控制字符
    if '\x00' in decoded:
        return None
    if any(ord(c) < 0x20 for c in decoded):
        return None

    # 5. 统一分隔符
    decoded = decoded.replace('\\', '/')

    # 6. 拒绝盘符、ADS、UNC 之类
    if ':' in decoded:
        return None

    # 7. 去前导 /
    decoded = decoded.lstrip('/')

    # 8. 逐段检查，拒绝 ".." 和空段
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

    # 9. 逐段拼接到 root 下（不依赖 os.path.join 的绝对路径覆盖行为）
    joined = root
    for seg in parts:
        joined = os.path.join(joined, seg)

    # 10. 字符串层面：abspath 后必须仍在 root 下
    joined_abs = os.path.abspath(joined)
    root_abs = os.path.abspath(root)
    if not is_under(joined_abs, root_abs, include_self=True):
        return None

    # 11. realpath 层面：解析软链接后必须仍在 root 下
    real = os.path.realpath(joined_abs)
    root_real = os.path.realpath(root_abs)
    if not is_under(real, root_real, include_self=True):
        return None

    # 12. 可选：完全禁止符号链接（包含内部的软链接）
    if not allow_symlink:
        cur = root_abs
        for seg in parts:
            cur = os.path.join(cur, seg)
            if os.path.islink(cur):
                return None

    return real


class plugin:
    @staticmethod
    def load(server):
        #server = server.main_module
        serv_cwd = os.path.abspath(server.main_module.servmain_cwd)

        # 网站文件夹基准
        web_conf = conf['网站文件夹']
        if os.path.isabs(web_conf):
            web_path = os.path.abspath(web_conf)
        else:
            web_path = os.path.abspath(os.path.join(serv_cwd, web_conf))
        # 解析一次软链接，作为后续比较的基准
        web_path = os.path.realpath(web_path)

        if not os.path.isdir(web_path):
            raise RuntimeError(f'网站文件夹不存在或不是目录: {web_path}')
        
        @server.server.rules.append
        def main(event):
            get = event.get
            if not get:
                return None

            fulpath = safe_resolve(web_path, get[0], allow_symlink=True)
            if fulpath is None:
                return None

            # 文件：原逻辑不处理
            if os.path.isfile(fulpath):
                return None

            # 目录：生成列表
            if not os.path.isdir(fulpath):
                return None

            try:
                items = ''
                for i in sorted(os.listdir(fulpath)):
                    name = i
                    path = os.path.join(fulpath, i)
                    if os.path.isfile(path):
                        items += eval(conf['模板']['项目']['文件'])
                    else:
                        items += eval(conf['模板']['项目']['文件夹'])
                return eval(conf['模板']['网页'])
            except Exception:
                return None

        