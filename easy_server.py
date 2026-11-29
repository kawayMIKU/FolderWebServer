# easy_server 0.0
import socket
import threading
import time, datetime
import typing
import collections
import traceback

def analyze_addr(addr): #addr，"127.0.0.1:1145"和("")
    if type(addr) == str:
        if ']' in addr:
            split = addr.find(']:')
            if split == -1:
                split = addr.find(']')
                host = addr[:split+1]
                port = 80
            else:
                host = addr[:split+1]
                port = int(addr[split+2:])
        elif addr.count(':') == 1:
            split = addr.rfind(':')
            host = addr[:split]
            port = int(addr[split+1:])
        else:
            host = addr
            port = 80
        if host[:1] == '[':
            host = host[1:]
        if host[-1:] == ']':
            host = host[:-1]
        if ':' in host:
            af = socket.AF_INET6
        else:
            af = socket.AF_INET
        return af, host, port
    elif len(addr) == 2:
        if addr[0].count(':') == 0:
            return (socket.AF_INET,) + addr
        else:
            return (socket.AF_INET6,) + addr
    else:
        return addr
class handler:
    func: typing.Callable  #function
    type = None
    name = None
    def __init__(self,func = None):
        if func != None:
            self.func = func
    def register(self,func):
        self.func = func
    

class server: #管理端口、存储各类规则、处理事件

    ports: typing.List[port]

    event_handlers: typing.List

    conn_creators: typing.List[handler]
    conn_handlers: typing.List[handler]

    name = None

    printlog: typing.Callable

    def __init__(self, name = None ):
        self. ports: typing.List[port]  = []

        self. event_handlers = []

        self. conn_creators = []
        self. conn_handlers = []
        self. name = name

        self.printlog = printlog
    def __str__(self):
        return self.name if self.name != None else super().__str__()
    def bind(self, addr = "127.0.0.1:1145", listen = 10):
        newport = port(self)
        newport.bind(addr,listen)
        self.ports.append(newport)
    def start(self, addr = None, listen = 10):
        event = server_event(server=self)
        event.type = 'server_start'
        event.info = {'time':time.time(),'addr':addr,'listen':listen}
        self.emit(event)
        if addr != None:
            self.bind(addr,listen)
        for i in self.ports:
            threading.Thread(target = i.run).start()
    def emit(self,event):
        for i in self.event_handlers:
            i.append(event)
    def proc_conn(self,port: port,conn_event: conn_accepted_event):
        self.emit(conn_event)
        for i in self.conn_handlers:
            try:
                i.func(conn_event)
            except Exception as error:
                self.emit(server_runtime_exception_event(self, error, {'handler':i.func,'conn_event':conn_event}))

        conn_event.conn.close()
        port.conns.remove(conn_event)
    def stop(self):
        for i in self.ports:
            i.stop()
        self.emit(server_event(type='server_stop', server=self, info={'time':time.time()}))
Server = server

class server_event:
    type = None
    server = Server
    info = None
    def __init__(self, type = None, server = None, info = None): #easy_server 0.0 标准中，一个消息一般具备"type"、"server"属性，如果用户自定义消息没有符合标准，服务器核心可以运行，但是一些自带函数可能无法适应。
        self.type = type
        self.server = server
        self.info = info
# class events:
#     

class server_runtime_exception_event:
    type = "server_runtime_exception"
    server: Server
    exception: Exception
    info = None
    def __init__(self, server, exception, info = None):
        self.server = server
        self.exception = exception
        self.info = info

class port: #管理活跃端口，是旧版中的child_server的简化版
    server: Server

    addr = ''
    listen = 10
    port_opening = False

    port: socket.socket
    conns: typing.List[conn_accepted_event]
    
    state = 'class_define'

    def __init__(self, server):
        self.server = server
        self.state = 'created'
        self.conns: typing.List[conn_accepted_event] = []
        self.port_opening = False
    def __str__(self):
        return self.addr
    def bind(self, addr = "127.0.0.1:1145", listen = 10, open_port = True):
        self.addr = addr
        self.listen = listen
        if open_port:
            af, host, port = analyze_addr(addr)
            newsocket = socket.socket(af)
            newsocket.bind((host,port))
            newsocket.listen(listen)
            self.port = newsocket
            self.port_opening = True
        self.state = 'idle'
    def run(self):
        if not self.port_opening:
            self.bind()
        self.state = 'running'
        event = server_event()
        event.type = 'conn_run'
        event.info = {'port':self,'time':time.time()}
        returns: typing.List[handler_returned_event] = []

        while self.state != 'stopping':
            returns.clear()
            for i in self.server.conn_creators:
                try:
                    returns.append(handler_returned_event(self.server, i.func, i.type, i.func(self), None))
                except Exception as error:
                    returns.append(handler_returned_event(self.server, i.func, i.type, None, error))
            i = len(returns)-1
            conn_event = None
            for i in range(len(returns)-1,-1,-1):
                returned = returns[i].returned
                if isinstance(returned, conn_accepted_event):
                    self.conns.append(returned)
                    threading.Thread(target=self.server.proc_conn, args=(self, returned)).start()

    def stop(self, close_port = True):
        if close_port:
            self.port.close()
            self.port_opening = False
        self.state = 'stopping'
        if close_port:
            for i in self.conns:
                i.conn.close()
        
        

        
Port = port
class conn_accepted_event:
    type = "conn_accepted"
    server: Server
    conn: socket.socket
    port: Port
    info = None
    def __init__(self,conn,port,info=None):
        self.conn = conn
        self.port = port
        self.server = port.server
        if info == None:
            self.info = {
                'port':port,
                'addr':conn.getpeername(),
                'time':time.time()
                }
class conn_forced_closed_event:
    type = "conn_forced_closed"
    server: Server
    conn: socket.socket
    port: Port
    info = None
    def __init__(self,conn,port,info=None):
        self.conn = conn
        self.port = port
        self.server = port.server
        if info == None:
            self.info = {'port':port,'time':time.time()}
class handler_returned_event:
    type = "handler_returned"
    server: Server
    info: str = ''
    handler: typing.Callable
    handler_type = None
    returned = None
    exception = None
    def __init__(self, server, handler, handler_type, returned, exception):
        self.server = server
        self.handler = handler
        self.handler_type = handler_type
        self.returned = returned
        self.exception = exception

    
def printlog(str = 'None', subject=None, type = 'i'):
        time_ = time.strftime('%Y/%m/%d %H:%M:%S')
        tp = type.lower()
        if tp == 's':
                print('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[32mSECCESS\033[0m | {}'.format(time_, subject, str))
        elif tp == 'i':
                print('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[38mINFO   \033[0m | {}'.format(time_, subject, str))
        elif tp == 'w':
                print('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[33mWARING \033[0m | {}'.format(time_, subject, str))
        elif tp == 'e':
                print('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[31mERROR  \033[0m | {}'.format(time_, subject, str))
        else:
                print('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[38m{}\033[0m | {}'.format(time_, subject, type+' '*(7-len(type)), str))

server_events_reporter_formats = {
    'server_event': {
        'server_start': {'type':'s', 'str': '服务器 \033[35m{event.server}\033[0m 于 \033[34m{datetime.datetime.fromtimestamp(event.info["time"]).strftime("%Y/%m/%d %H:%M:%S.%f")}\033[0m 启动在 \033[35m地址 {event.info["addr"]}\033[0m 上'}, #time.strftime("%Y/%m/%d %H:%M:%S",time.localtime(event.info["time"]))
        'server_stop': {'type':'s', 'str': '服务器 \033[35m{event.server}\033[0m 于 \033[34m{datetime.datetime.fromtimestamp(event.info["time"]).strftime("%Y/%m/%d %H:%M:%S.%f")} \033[31m关闭\033[0m','stop_listener': True},
    },
    'server_runtime_exception_event': {
        'server_runtime_exception': {'type':'e','str':'服务器 \033[35m{event.server}\033[0m 发生运行时异常: \033[31m{event.exception}\033[0m\n{"".join(traceback.format_exception(event.exception))}'},
        'conn_handler_exception': {'type':'e','str':'服务器 \033[35m{event.server}\033[0m 上的 连接处理函数 \033[35m{event.info["handler"]}\033[0m 发生异常: \033[31m{event.exception}\033[0m\n{"".join(traceback.format_exception(event.exception))}'}
    },
    'conn_accepted_event': {
        'conn_accepted': {'type':'i','str':'端口 \033[33m{event.port}\033[0m 接受到来自 \033[33m{event.info["addr"]}\033[0m 的连接'}
    },
    'conn_forced_closed_event': {
        'conn_forced_closed': {'type':'w','str':'已强制关闭\033[35m连接 {event.conn}\033[0m'}
    }
}
def server_events_reporter(event):
    if type(event).__name__ in server_events_reporter_formats:
        if event.type in server_events_reporter_formats[type(event).__name__]:
            format_ = server_events_reporter_formats[type(event).__name__][event.type]
            event.server.printlog(eval("f'''" + format_['str'] + "'''"), event.server, format_['type'])


class _easy_server_samples:
    @staticmethod
    def simple_listener(handler_list:typing.List[handler],handlers:typing.List[handler]):
        
        while True:
            try:
                event = handler_list.pop(0)
                for i in handlers:
                    i.func(event)
                format_ = server_events_reporter_formats.get(type(event).__name__,{}).get(event.type,{})
                #print(format_)
                if 'stop_listener' in format_:
                    if format_['stop_listener'] == True:
                        break
            except IndexError:
                time.sleep(0.1)



if __name__ == '__main__':
    serv = server()
    serv.name = '测试服务器'
    event_list = []
    serv.event_handlers.append(event_list)
    threading.Thread(target = _easy_server_samples.simple_listener, args=(event_list,[handler(server_events_reporter)])).start()
    accepter = handler()
    #@serv.conn_creators.append
    @accepter.register
    def accept(portmgr: port):
        conn, addr = portmgr.port.accept()
        return conn_accepted_event(conn = conn, port = portmgr)
    #@serv.conn_handlers.append
    procer = handler()
    @procer.register
    def proc(event: conn_accepted_event):
        #print('conn')
        conn = event.conn
        conn.recv(4096)
        '''while True:
            temp = conn.recv(1024)
            if not temp:
                break
            if temp.endswith(b'\r\n\r\n'):
                break'''
        conn.sendall('''HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<title>easy_server #0.0</title>
<h1>easy_server #0.0</h1>
<h2>这是一个演示页</h2>'''.encode('utf-8'))
        conn.close()
    serv.conn_creators.append(accepter)
    serv.conn_handlers.append(procer)
    serv.start('127.0.0.1:1145')
    time.sleep(10)
    serv.stop()
    