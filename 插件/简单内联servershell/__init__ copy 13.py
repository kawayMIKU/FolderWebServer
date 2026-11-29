#简单内联servershell, e服一代后期就有的祖传代码
import sys

class plugin:
    name = 'simple_inline_server_shell'
    @staticmethod
    def load(event_):
        if sys.platform != 'win32':
            print('内联shell不支持非windows平台, 已自动跳过加载')
            return
        #print(event_.server.plugins)
        for i in event_.server.plugins:
            if not hasattr(i,'name'):
                continue
            if i.name == plugin.name:
                print('内联shell已加载, 已自动跳过加载')
                return
        import ctypes
        import traceback
        import time
        import threading
        global STD_INPUT_HANDLE, exiting, cmd, history
        global event, server, cmd, pointer
        def is_admin():
            try:
                return ctypes.windll.shell32.IsUserAnAdmin()
            except:
                return False
        import ctypes
        from ctypes import wintypes, byref, Structure, POINTER, Union
        class COORD(Structure): _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]
        class SMALL_RECT(Structure): _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT), ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]
        class CONSOLE_SCREEN_BUFFER_INFO(Structure): _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD), ("wAttributes", wintypes.WORD), ("srWindow", SMALL_RECT), ("dwMaximumWindowSize", COORD)]
        STD_INPUT_HANDLE = -10
        ENABLE_PROCESSED_INPUT = 0x0001
        KEY_EVENT = 0x0001# 事件成员包含 KEY_EVENT_RECORD 结构，以及有关键盘事件的信息。
        LEFT_CTRL_PRESSED = 0x0008 # 按下左 CTRL 键。
        RIGHT_CTRL_PRESSED = 0x0004 # 按下右 CTRL 键。
        class uChar(Union):_fields_ = [("UnicodeChar", wintypes.WCHAR),("AsciiChar", wintypes.CHAR)]
        class KEY_EVENT_RECORD(Structure):_fields_ = [("bKeyDown", wintypes.BOOL  ),("wRepeatCount", wintypes.WORD  ),("wVirtualKeyCode", wintypes.WORD  ),("wVirtualScanCode", wintypes.WORD  ),("uChar", uChar),("dwControlKeyState", wintypes.DWORD),]#_KEY_EVENT_RECORD
        class MOUSE_EVENT_RECORD(Structure):_fields_ = [("dwMousePosition", COORD),("dwButtonState", wintypes.DWORD),("dwEventFlags", wintypes.DWORD),("dwControlKeyState", wintypes.DWORD),]#_MOUSE_EVENT_RECORD
        class MENU_EVENT_RECORD(Structure):_fields_ = [("dwCommandId", wintypes.UINT),]#_MENU_EVENT_RECORD
        class FOCUS_EVENT_RECORD(Structure):_fields_ = [("bSetFocus",wintypes.BOOL),]#_FOCUS_EVENT_RECORD
        class WINDOW_BUFFER_SIZE_RECORD(Structure):_fields_ = [("dwSize",COORD),]#_WINDOW_BUFFER_SIZE_RECORD
        class Event(Union):_fields_ = [("KeyEvent",KEY_EVENT_RECORD),("MouseEvent",MOUSE_EVENT_RECORD),("WindowBufferSizeEvent",WINDOW_BUFFER_SIZE_RECORD),("MenuEvent",MENU_EVENT_RECORD),("FocusEvent",FOCUS_EVENT_RECORD)]
        class INPUT_RECORD(Structure):_fields_ = [("EventType", wintypes.WORD),("Event", Event),]
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True);ReadConsoleInput = kernel32.ReadConsoleInputW;ReadConsoleInput.argtypes = [wintypes.HANDLE, POINTER(INPUT_RECORD), wintypes.DWORD, POINTER(wintypes.DWORD)];ReadConsoleInput.restype = wintypes.BOOL
        # 函数原型
        GetStdHandle = kernel32.GetStdHandle;GetStdHandle.argtypes = [wintypes.DWORD];GetStdHandle.restype = wintypes.HANDLE
        STD_INPUT_HANDLE = GetStdHandle(STD_INPUT_HANDLE)
        SetConsoleMode = kernel32.SetConsoleMode
        SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        SetConsoleMode.restype = wintypes.BOOL
        if not STD_INPUT_HANDLE:
            raise ctypes.WinError(ctypes.get_last_error())

        if not SetConsoleMode(STD_INPUT_HANDLE, 0x0000):
            raise ctypes.WinError(ctypes.get_last_error())
        def input_record(nEvents=1):
            global STD_INPUT_HANDLE

            events = (INPUT_RECORD * nEvents)()
            num_records = wintypes.DWORD()
            
            if not ReadConsoleInput(STD_INPUT_HANDLE, events, nEvents, byref(num_records)):
                raise ctypes.WinError(ctypes.get_last_error())
            '''if num_records.value > 0 and event.EventType == MOUSE_EVENT:
                mouse_event = event.Event
                print('dwMousePosition',mouse_event.dwMousePosition.X,mouse_event.dwMousePosition.Y)
                print('dwButtonState',mouse_event.dwButtonState)  # MOUSE_MOVED
                print('dwControlKeyState',mouse_event.dwControlKeyState)  # MOUSE_MOVED
                print('dwEventFlags',mouse_event.dwEventFlags)  # MOUSE_MOVED'''
            if num_records.value > 0:
                return events
            else:
                return None
        def printlog(str = 'None', subject=None, type = 'i'):
            time_ = time.strftime('%Y/%m/%d %H:%M:%S')
            tp = type.lower()
            if tp == 's':
                    print_('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[32mSECCESS\033[0m | {}'.format(time_, subject, str))
            elif tp == 'i':
                    print_('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[38mINFO   \033[0m | {}'.format(time_, subject, str))
            elif tp == 'w':
                    print_('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[33mWARING \033[0m | {}'.format(time_, subject, str))
            elif tp == 'e':
                    print_('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[31mERROR  \033[0m | {}'.format(time_, subject, str))
            else:
                    print_('\033[36m{}\033[0m | \033[35m@{}\033[0m \033[38m{}\033[0m | {}'.format(time_, subject, type+' '*(7-len(type)), str))
            #print_()
        exiting = False
        cmd = ''
        pointer = 0
        history = []
        def print_(string):
            global cmd, exiting
            if exiting:
                print('\033[2K\r'+string+'\033[7;32;5m \033[0m\r')
            else:
                print('\033[2K\r'+string+'\n'+'server@python.exec:~{} '.format(is_admin() and '#' or '$')+cmd+'\033[7;32;5m \033[0m\r',end='')
        
        event = event_
        #cmd = ''
        def thread():
            global event, server, cmd, exiting, pointer, history, his_index
            server = event.server
            import atexit

            @atexit.register
            def on_exit():
                print("\x1b]9;4;0;0\x07", end="", flush=True)
            cmd = ''
            pointer = 0
            his_index = -1
            while not exiting: #True:
                time.sleep(0.1)
                if server.server.ports[0].state == 'running':
                    break
            print('\033[?25l',end='')
            print('\033[2K\rserver@python.exec:~{} '.format(is_admin() and '#' or '$')+cmd+'\033[7;32;5m \033[0m\r',end='')
            server.server.printlog = printlog
            
            while not exiting:
                event = input_record()
                if not event:
                    continue
                event = event[0]
                if event.EventType == KEY_EVENT:
                    char = ord(event.Event.KeyEvent.uChar.UnicodeChar)
                    key = event.Event.KeyEvent.wVirtualKeyCode
                    #print(key)
                    if event.Event.KeyEvent.bKeyDown:
                        changed = False
                        if not ((char < 32) or (char > 126 and char < 160)):
                            #cmd += chr(char)
                            cmd = cmd[:pointer] + chr(char) + cmd[pointer:]
                            pointer += 1
                            changed = True
                            his_index = -1
                        elif char == 8:  # Backspace
                            cmd = cmd[:max(pointer-1,0)] + cmd[pointer:]
                            pointer = max(pointer-1,0)
                            changed = True
                            his_index = -1
                        elif char == 13:  # Enter
                            cmd_ = cmd
                            print('\033[2K\r[{}server] '.format(is_admin() and '#' or '$')+cmd+'\n\033[2K\r',end='',flush=False)
                            cmd = ''
                            pointer = 0
                            changed = True
                            history.append(cmd_)
                            if cmd_ == '/exit':
                                exiting = True
                                print('\033[?25h',end='')
                            try:
                                print("\x1b]9;4;3\x07",end='',flush=True)
                                exec(cmd_)
                                print("\x1b]9;4;0\x07",end='',flush=True)
                            except Exception as err:
                                print('\x1b]9;4;0\x07\a',end='',flush=True)
                                traceback.print_exc()
                        elif key == 39: #right
                            pointer = min(pointer+1,len(cmd))
                            changed = True
                        elif key == 37: #left
                            pointer = max(pointer-1,0)
                            changed = True
                        elif key == 38: #up
                            his_index = min(his_index+1,len(history)-1)
                            if his_index >= 0 and his_index < len(history):
                                cmd = history[len(history)-1-his_index]
                                pointer = len(cmd)
                                changed = True
                        elif key == 40: #down
                            his_index_ = his_index
                            his_index = max(his_index-1,-1)
                            if his_index >= 0 and his_index < len(history):
                                cmd = history[len(history)-1-his_index]
                                pointer = len(cmd)
                                changed = True
                            else:
                                if his_index_ != -1:
                                    cmd = ''
                                    pointer = 0
                                    changed = True
                        #elif key in (67,) and event.Event.KeyEvent.dwControlKeyState in (LEFT_CTRL_PRESSED, RIGHT_CTRL_PRESSED):
                        #    cmd = ''
                        #    print('\033[2K\r',end='')
                        #    break
                        if changed:
                            #print('\033[2K\rserver@python.exec:~{} '.format(is_admin() and '#' or '$')+cmd+'\033[7;32;5m \033[0m\r',end='')
                            print('\033[2K\rserver@python.exec:~{} '.format(is_admin() and '#' or '$')+cmd[:pointer]+'\033[7;32;47;5m'+(' 'if cmd[pointer:pointer+1] == '' else cmd[pointer:pointer+1])+'\033[0m'+cmd[pointer+1:],end='')
                #inp = input()
            print('\033[?25h',end='')
        threading.Thread(target=thread).start()
    @staticmethod
    def unload(event_):
        global exiting

        #exiting = True
        #print('\033[?25h',end='')
        print('unload')
        return 'stay'
