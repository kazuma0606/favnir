"""候補を見せる前に単独で実行する、標準ライブラリだけの Linux の環境検査。"""

import ctypes
import os
import platform
import socket
import sys
from pathlib import Path


def ring() -> int:
    # 対応する Linux ABI での __NR_io_uring_setup。ゼロ初期化した io_uring_params に 1 エントリ。
    if sys.platform != "linux" or platform.machine().lower() not in {"x86_64", "aarch64", "riscv64"}:
        return -1
    return int(ctypes.CDLL(None).syscall(425, 1, ctypes.create_string_buffer(256)))


def probe() -> str:
    status = Path("/proc/self/status").read_text(encoding="ascii")
    if any(int(line.split()[1], 16) for line in status.splitlines() if line.startswith(("CapEff:", "CapPrm:"))):
        return "capabilities"
    if str(os.stat("/proc/self/ns/user").st_ino) == sys.argv[1]:
        return "user"
    if {name for _, name in socket.if_nameindex()} != {"lo"}:
        return "network"
    with socket.socket() as local:
        local.bind(("127.0.0.1", 0))
    fd = ring()
    if fd < 0:
        return "io_uring"
    os.close(fd)
    return "ready"


if __name__ == "__main__":
    print(probe())
