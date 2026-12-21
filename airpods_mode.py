import argparse
import ctypes
from ctypes import wintypes
import sys
import time

class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", wintypes.BYTE * 8),
    ]

# GUID интерфейса драйвера L2CAP Bridge: {9eec98bb-3c54-45d4-a843-7900c4635e08}
AAP_GUID = GUID(
    0x9EEC98BB, 0x3C54, 0x45D4,
    (wintypes.BYTE * 8)(0xA8, 0x43, 0x79, 0x00, 0xC4, 0x63, 0x5E, 0x08)
)

DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
ERROR_IO_PENDING = 997

class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.POINTER(wintypes.ULONG)),
    ]

class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.POINTER(wintypes.ULONG)),
        ("InternalHigh", ctypes.POINTER(wintypes.ULONG)),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]

setupapi = ctypes.windll.setupapi
kernel32 = ctypes.windll.kernel32

setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID),
    wintypes.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE
]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(OVERLAPPED)]
kernel32.WriteFile.restype = wintypes.BOOL
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.GetOverlappedResult.argtypes = [wintypes.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wintypes.DWORD), wintypes.BOOL]
kernel32.GetOverlappedResult.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

COMMANDS_DUMB = [
    ("04 00 04 00 09 00 28 02 00 00 00", "Отключение распознавания разговора (голосовой акселерометр)"),
    ("04 00 04 00 09 00 32 00 00 00 00", "Отключение жестов головой (гироскоп/акселерометр)"),
    ("04 00 04 00 09 00 0D 01 00 00 00", "Фиксированный режим звука Off (без адаптивного ANC)"),
    ("04 00 04 00 09 00 1A 00 00 00 00", "Отключение переключения режимов при удержании ножки"),
    ("04 00 04 00 09 00 27 02 00 00 00", "Отключение сенсорного свайпа громкости"),
]

COMMANDS_RESTORE = [
    ("04 00 04 00 09 00 28 01 00 00 00", "Включение распознавания разговора"),
    ("04 00 04 00 09 00 32 01 00 00 00", "Включение жестов головой"),
    ("04 00 04 00 09 00 0D 02 00 00 00", "Включение шумоподавления (ANC)"),
    ("04 00 04 00 09 00 1A 01 00 00 00", "Возврат переключения режимов на ножке"),
    ("04 00 04 00 09 00 27 01 00 00 00", "Включение сенсорного свайпа громкости"),
]

def find_aap_device_path():
    h_dev_info = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(AAP_GUID), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if h_dev_info == INVALID_HANDLE_VALUE:
        return None
    try:
        ifd = SP_DEVICE_INTERFACE_DATA()
        ifd.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
        if not setupapi.SetupDiEnumDeviceInterfaces(h_dev_info, None, ctypes.byref(AAP_GUID), 0, ctypes.byref(ifd)):
            return None
        req_size = wintypes.DWORD(0)
        setupapi.SetupDiGetDeviceInterfaceDetailW(h_dev_info, ctypes.byref(ifd), None, 0, ctypes.byref(req_size), None)
        if req_size.value == 0:
            return None
        buf = ctypes.create_string_buffer(req_size.value)
        ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0] = 8
        if setupapi.SetupDiGetDeviceInterfaceDetailW(h_dev_info, ctypes.byref(ifd), buf, req_size.value, None, None):
            return ctypes.cast(ctypes.byref(buf, 4), wintypes.LPCWSTR).value
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(h_dev_info)
    return None

def write_overlapped(handle, hex_str, label):
    data = bytes.fromhex(hex_str)
    ov = OVERLAPPED()
    ov.hEvent = kernel32.CreateEventW(None, True, False, None)
    written = wintypes.DWORD(0)
    try:
        ok = kernel32.WriteFile(handle, data, len(data), ctypes.byref(written), ctypes.byref(ov))
        if not ok:
            err = kernel32.GetLastError()
            if err == ERROR_IO_PENDING:
                kernel32.WaitForSingleObject(ov.hEvent, 2000)
                ok = kernel32.GetOverlappedResult(handle, ctypes.byref(ov), ctypes.byref(written), False)
            else:
                print(f"[ОШИБКА] {label}: Win32 Error = {err}")
                return False
        print(f"[OK] {label} ({written.value} байт)")
        return True
    finally:
        kernel32.CloseHandle(ov.hEvent)

def main():
    parser = argparse.ArgumentParser(description="Переключение умных датчиков AirPods Pro через L2CAP на Windows.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dumb", action="store_true", help="Отключить датчики и сделать наушники 'простыми'")
    group.add_argument("--restore", action="store_true", help="Вернуть заводские умные функции")
    args = parser.parse_args()

    path = find_aap_device_path()
    if not path:
        print("Ошибка: интерфейс AirPods L2CAP не найден. Убедитесь, что наушники подключены и драйвер установлен.")
        sys.exit(1)

    h = kernel32.CreateFileW(
        path, GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE, None,
        OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None
    )
    if h == INVALID_HANDLE_VALUE:
        print(f"Ошибка открытия драйвера (код {kernel32.GetLastError()}). Закройте LibrePods/MagicPods в трее!")
        sys.exit(1)

    try:
        write_overlapped(h, "00 00 04 00 01 00 02 00 00 00 00 00 00 00 00 00", "Handshake")
        time.sleep(0.2)
        write_overlapped(h, "04 00 04 00 0F 00 FF FF FF FF", "Enable Notifications")
        time.sleep(0.2)

        commands = COMMANDS_DUMB if args.dumb else COMMANDS_RESTORE
        for hex_cmd, desc in commands:
            write_overlapped(h, hex_cmd, desc)
            time.sleep(0.1)
    finally:
        kernel32.CloseHandle(h)

if __name__ == "__main__":
    main()
