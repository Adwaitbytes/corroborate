"""Record a real command in a pseudo-terminal as an asciinema v2 cast (timestamps + raw output bytes)."""

import json
import os
import pty
import select
import subprocess
import sys
import time

COLS, ROWS = 110, 30


def main() -> None:
    out_path, cwd, *cmd = sys.argv[1:]
    master, slave = pty.openpty()
    import fcntl
    import struct
    import termios

    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
    env = dict(os.environ, TERM="xterm-256color", COLUMNS=str(COLS), LINES=str(ROWS), FORCE_COLOR="1")
    start = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=cwd, stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True)
    os.close(slave)
    events = []
    while True:
        ready, _, _ = select.select([master], [], [], 0.1)
        if ready:
            try:
                data = os.read(master, 65536)
            except OSError:
                break
            if not data:
                break
            events.append([round(time.monotonic() - start, 4), "o", data.decode("utf-8", "replace")])
        elif proc.poll() is not None:
            break
    code = proc.wait()
    with open(out_path, "w") as f:
        f.write(json.dumps({"version": 2, "width": COLS, "height": ROWS, "exit_code": code}) + "\n")
        for e in events:
            f.write(json.dumps(e) + "\n")
    print(f"exit={code} events={len(events)} seconds={events[-1][0] if events else 0}")


if __name__ == "__main__":
    main()
