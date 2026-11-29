import easy_server
import typing
from io import BytesIO
import socket
import urllib.parse
import os
import sys
import pathlib
import importlib.util
import threading
import traceback
import inspect
#os.chdir(os.path.dirname(os.path.abspath(__file__)))
servmain_cwd = os.path.dirname(os.path.abspath(__file__))
os.chdir(servmain_cwd)

class http_request:
    method: str
    get: typing.Tuple[str, typing.Dict[str,str], typing.Union[str,None]]
    headers: typing.Dict[str,str]
    ori_data: bytes
    conn_event: easy_server.conn_accepted_event
    conn: socket.socket
    def __init__(self):
        self.get = ('',{},None)
        self.headers = {}
#header_max = 16*1024*1024
#buffer_size = 4*1024


class fsw2_plugin_error_event:
    type = "fsw2_plugin_error"
    server: easy_server.server
    rule: typing.Any
    info = None
    def __init__(self, server, rule, info):
        self.server = server
        self.rule = rule
        self.info = info
easy_server.server_events_reporter_formats['fsw2_plugin_error_event'] = {'fsw2_plugin_error':{'type':'w','str':'\033[35m插件规则 {event.rule}\033[0m 发生错误: \033[31m{event.info}\033[0m\n{"".join(traceback.format_exception(event.info["exception"]))}'}}
def can_call_without_args(func):
    sig = inspect.signature(func)
    for p in sig.parameters.values():
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        if p.default is inspect.Parameter.empty:
            return False
    return True
class http_server:
    server: easy_server.server
    rules: typing.List[typing.Callable]
    http_handler: easy_server.handler
    header_max = 16*1024*1024
    buffer_size = 4*1024
    default_head:typing.Union[str,bytes] = 'HTTP/1.1 200 OK\r\nContent-Type:text/html; charset=utf-8\r\n\r\n'
    default_head_bytes: typing.Union[str,bytes] = 'HTTP/1.1 200 OK\r\nContent-Type:application/octet-stream\r\n\r\n'
    default_body: typing.Union[str,bytes] = '找不到'
    plugins: typing.List[typing.Any]
    def __init__(self):
        self.server = easy_server.server()
        #self.http_handler = easy_server.handler()
        #self.server.conn_handlers.append(self.http_handler)
        handler_conn = easy_server.handler(self.conn_creator)
        handler_http = easy_server.handler(self.http)
        self.server.conn_creators.append(handler_conn)
        self.server.conn_handlers.append(handler_http)
        self.rules = []
        self.plugins = []
    def start(self,addr):
        
        '''handler_conn = easy_server.handler(self.conn_creator)
        handler_http = easy_server.handler(self.http)
        self.server.conn_creators.append(handler_conn)
        self.server.conn_handlers.append(handler_http)
        print(handler_http.func)
        print(self.server.conn_handlers)'''
        

        process_main_event = event()
        process_main_event.main_module = sys.modules["__main__"]
        process_main_event.server = self
        dirlist = [d for d in pathlib.Path("插件").iterdir() if d.is_dir() and (d / "__init__.py").is_file()]
        print('\x1b]9;4;1;0\x07',end='',flush=True)
        for count, i in enumerate(dirlist):
            print(f"\033[33m + 加载插件 {i.name}\033[0m")
            try:
                plugin = load_module_from_path(f"插件.{i.name}", str(i / "__init__.py"))
                try:
                    plugin.plugin.load(process_main_event)
                    self.plugins.append(plugin.plugin)
                    print('\033[32m √ 完成\033[0m\n\x1b]9;4;1;{}\x07'.format(round(100*(count+1)/len(dirlist))),flush=True)
                except Exception as err:
                    print('\033[33m × 未找到插件 {} 程序入口或运行失败\n'.format(i.name)+traceback.format_exc()+'\n\x1b]9;4;1;{}\x07'.format(round(100*(count+1)/len(dirlist))),flush=True)

            except Exception as err:
                print("\033[31m × 插件 {} 编译期失败\033[0m\n".format(i.name)+traceback.format_exc()+'\n\x1b]9;4;1;{}\x07'.format(round(100*(count+1)/len(dirlist))),flush=True)
                

            os.chdir(servmain_cwd)
            
            
        print("\x1b]9;4;3\x07",end='',flush=True);
        event_list = []
        self.server.event_handlers.append(event_list)



        threading.Thread(target = easy_server._easy_server_samples.simple_listener, args=(event_list,[easy_server.handler(easy_server.server_events_reporter)])).start()
        
        self.server.start(addr)
        print("\x1b]9;4;0\x07",end='',flush=True);
    #@http_handler.register
    def conn_creator(self, portmgr: easy_server.port):
        conn, addr = portmgr.port.accept()
        conn_event = easy_server.conn_accepted_event(conn=conn,port=portmgr)
        return conn_event
    def http(self, conn_event:easy_server.conn_accepted_event):
        conn = conn_event.conn
        data = BytesIO()
        while data.tell() < self.header_max:
            chunk = conn.recv(self.buffer_size,socket.MSG_PEEK)
            if not chunk:
                break
            
            index = chunk.find(b'\r\n\r\n')
            index2 = chunk.find(b'\n\n')
            if index+index2 > -2:
                index += 4
                index2 += 2
                cut = max(index,index2)
                data.write(conn.recv(cut))
                break
            else:
                data.write(conn.recv(self.buffer_size))
            #data.write(chunk)

        #conn.recv(8192)

        request = http_request()
        request.ori_data = data.getvalue()
        
        ori_str = request.ori_data.decode('utf-8',errors='ignore')
        lines = ori_str.split('\n')
        for i in range(len(lines)):
            lines[i] = lines[i].strip('\r\n ')
        request_line_split = lines[0].split(' ')

        request.method = request_line_split[0]

        get_str = request_line_split[1]
        fragment_pos = get_str.find('#')
        if fragment_pos != -1:
            fragment = get_str[fragment_pos+1:]
            get_str = get_str[:fragment_pos]
        else:
            fragment = None
        question_mark_pos = get_str.find('?')
        get_dict = {}
        if question_mark_pos != -1:
            path, get_str = get_str[:question_mark_pos], get_str[question_mark_pos+1:]
            for i in get_str.split('&'):
                if '=' in i:
                    equal_sign_pos = i.find('=')
                    key,value = i[:equal_sign_pos], i[equal_sign_pos+1:]
                    get_dict[urllib.parse.unquote_plus(key, encoding='utf-8', errors='replace')] = urllib.parse.unquote_plus(value, encoding='utf-8', errors='replace')
                else:
                    get_dict[urllib.parse.unquote_plus(i)] = ''
        else:
            path = get_str
        request.get = (path, get_dict, fragment)


        lines = lines[1:]
        for i in lines:
            if ':' in i:
                key,value = i.split(':',1)
                request.headers[key.strip()] = value.strip()
            else:
                request.headers[i.strip()] = ''
        request.conn_event = conn_event
        request.conn = conn
        returns = []
        for rule in self.rules:
            try:
                returning = rule(request)
                if returning != None:
                    returns.append(returning)
            except Exception as error:
                self.server.emit(fsw2_plugin_error_event(self.server, rule, {'exception':error}))
        head: typing.Union[str,bytes] = self.default_head
        body: typing.Union[str,bytes] = self.default_body
        if not conn._closed:
            for returning in returns:
                if isinstance(returning, tuple):
                    head,body = returning
                else:
                    if isinstance(returning, str):
                        head = self.default_head
                    else:
                        head = self.default_head_bytes
                    body = returning
            if type(head) == str:
                conn.sendall(head.encode('utf-8',errors='ignore'))
            elif type(head) == bytes:
                conn.sendall(head)
            else:
                conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Type:text/html; charset=utf-8\r\n\r\n')
            if type(body) == str:
                conn.sendall(body.encode('utf-8',errors='ignore'))
            elif type(body) == bytes:
                conn.sendall(body)
            else:
                #conn.sendall(b'')
                pass

    def stop(self):
        self.server.stop()
        process_main_event = event()
        process_main_event.main_module = sys.modules["__main__"]
        process_main_event.server = self
        new = []
        for plugin in self.plugins:
            #print(plugin)
            if hasattr(plugin, 'unload'):
                try:
                    if can_call_without_args(plugin.unload):
                        ret = plugin.unload()
                    else:
                        ret = plugin.unload(process_main_event)
                except Exception as error:
                    #self.server.emit(fsw2_plugin_error_event(self.server, {'exception':error}))
                    ret = None
                    traceback.print_exception(error)
                if ret == 'stay':
                    new.append(plugin)
        del self.plugins
        self.plugins = new
        #print(self.plugins)

#rules: typing.List[typing.Callable] = []
import importlib.util
import sys
import os

def load_module_from_path(package_name: str, package_init_path: str):
    """
    加载以__init__.py为主入口的插件包，支持内部 from . import xxx 相对导入
    :param package_name: 顶层包名，例如 "myplugin"
    :param package_init_path: __init__.py 文件路径，如 "./plugins/myplugin/__init__.py"
    :return: 包module对象（对应__init__.py）
    """
    abs_init = os.path.abspath(package_init_path)
    package_folder = os.path.dirname(abs_init)
    # plugins目录：包的父搜索目录，临时加入sys.path
    parent_dir = os.path.dirname(package_folder)

    spec = importlib.util.spec_from_file_location(
        name=package_name,          # ✅完整包名，自动推导spec.parent，禁止手动spec.parent=xxx
        location=abs_init,
        submodule_search_locations=[package_folder]  # ✅关键：标记这是一个包，支持子模块/相对导入
    )

    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载插件包 {package_name} from {abs_init}")

    module = importlib.util.module_from_spec(spec)

    need_pop = False
    if parent_dir not in sys.path:
        sys.path.insert(0, parent_dir)
        need_pop = True

    sys.modules[package_name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        if need_pop:
            sys.path.pop(0)
    return module

class event:
    main_module: typing.Any
    server: http_server
    def __init__(self):
        pass





addr = '127.0.0.1:1145'
if len(sys.argv) % 2 == 0 and len(sys.argv) > 1:
    addr = sys.argv[-1]
for i in range(1,len(sys.argv)-1) if len(sys.argv) % 2 == 0 else range(1,len(sys.argv)):
    #item = i.replace('/','-').replace('--','-')
    if sys.argv[i][0] in '-/':
        arg_key = sys.argv[i].lstrip('-/')
        if arg_key in ('addr', 'host'):
            addr = sys.argv[i+1]
        elif arg_key == 'help':
            print('''文件夹建站2
server.py [-addr/-host <address>] [-help] [addr]
-addr: 指定服务器地址
-help: 显示帮助信息
''')

server = http_server()
server.start(addr)