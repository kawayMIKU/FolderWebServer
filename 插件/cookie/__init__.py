# -*- coding: utf-8 -*-
"""
cookie 解析插件

从 HTTP 请求头中解析 Cookie，反向写回 request 对象。

使用标准库 http.cookies.SimpleCookie（Python 3 全版本可用，
是 Python 2 中 Cookie.SimpleCookie 的对应实现，多版本兼容性好）。

写回字段：
    request.cookies      -> http.cookies.SimpleCookie 对象
    request.cookie_dict  -> {name: value} 的普通字典，方便直接取值
"""

import http.cookies
import typing


def parse_cookies(request: typing.Any):
    """
    server.py 规则函数：解析 Cookie 头并写回 request。

    返回 None，因此不会影响 server.py 默认的响应头/响应体逻辑。
    """
    raw = ""
    # headers 的大小写不做保证，需要大小写不敏感地查找
    for key, value in request.headers.items():
        if key.lower() == "cookie":
            raw = value
            break

    cookies = http.cookies.SimpleCookie()
    if raw:
        try:
            cookies.load(raw)
        except http.cookies.CookieError:
            # 遇到畸形 Cookie 时保留已经成功解析的部分，不影响请求继续处理
            pass

    # 反向存回 request 对象
    request.cookies = cookies
    request.cookie_dict = {
        name: morsel.value for name, morsel in cookies.items()
    }

    return None


class plugin:
    @staticmethod
    def load(event) -> None:
        # event.server 是 server.py 中的 http_server 实例
        # 把规则追加到 rules 列表，server 在处理每个请求时会依次调用
        if parse_cookies not in event.server.rules:
            #event.server.rules.append(parse_cookies)
            event.server.rules.insert(0,parse_cookies)