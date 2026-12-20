"""Exercise CP across SNL and WIN using sQLux and the SNL serial driver."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import pty
import select
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import tty


def fixtures(left, right, left_device, right_device):
    """Create distinct input files and return BASIC steps and expected outputs."""
    commands, expected = [], {}
    for origin, target, source_device, target_device in (
        (left, right, left_device, right_device),
        (right, left, right_device, left_device),
    ):
        for directory, filename, output in (
            ("", f"{source_device}_root__file", ""),
            ("parent/inner_dir", f"{source_device}_nested__file", ""),
            ("parent", f"{source_device}_explicit__file", f"renamed_{source_device}"),
        ):
            source = origin / directory / filename
            source.parent.mkdir(parents=True, exist_ok=True)
            data = (f"{source_device}/{directory}/{filename}\n".encode()) * 40
            source.write_bytes(data)
            ql_source = source.relative_to(origin).as_posix().replace("/", "_")
            commands.append(f"CP {source_device}_{ql_source},{target_device}_{output}")
            expected[target / (output or filename)] = data
        for suffix in ("one", "two"):
            name = f"{source_device}_{suffix}_asm"
            data = name.encode()
            (origin / "parent/inner_dir" / name).write_bytes(data)
            expected[target / name] = data
        commands.append(f'CP "{source_device}_parent_inner_dir_*_asm",{target_device}_')
    return commands, expected


def run(rom, binary, snl, host, reject_root=False):
    with TemporaryDirectory(prefix="qlbits-cp-") as temp:
        root = Path(temp)
        win, remote, boot = (root / name for name in ("win", "snl", "boot"))
        for folder in (win, remote, boot):
            folder.mkdir()
        steps, expected = fixtures(win, remote, "win1", "snl8")
        (boot / "qlbits").write_bytes(binary)
        shutil.copyfile(snl, boot / "driver")
        shutil.copyfile(rom, root / "qdos.rom")
        steps = [
            "BAUD 9600",
            f"a=RESPR({snl.stat().st_size})", "LBYTES mdv1_driver,a", "CALL a",
            f"a=RESPR({len(binary)})", "LBYTES mdv1_qlbits,a", "CALL a",
            *steps, "SAVE mdv1_done",
        ]
        (boot / "BOOT").write_text("".join(f"{10*i} {line}\n" for i, line in enumerate(steps, 1)))

        master, slave = pty.openpty()
        stopped = Event()

        class Port:
            def read(self, count):
                while not stopped.is_set():
                    if select.select([master], [], [], 0.1)[0]:
                        return os.read(master, count)
                return b""

            def write(self, data):
                return os.write(master, data)

        class Pool(host.SessionPool):
            def open(self, drive, mode, name):
                if reject_root and int(drive) == 8 and mode == 4 and not name:
                    raise host.QDOSError(host.BN)
                return super().open(drive, mode, name)

        def serve():
            pool = Pool({"8": remote}, False)
            try:
                while not stopped.is_set():
                    host.serve_one(Port(), pool)
            except EOFError:
                pass
            finally:
                pool.close_all()

        tty.setraw(slave)
        config = root / "sqlux.ini"
        config.write_text(
            f"ROMDIR={root}/\nSYSROM=qdos.rom\nSKIP_BOOT=1\nFAST_STARTUP=1\n"
            f"DEVICE=MDV1,{boot}/,qdos-like\nDEVICE=WIN1,{win}/,qdos-like\n"
            f"SER2={os.ttyname(slave)}\n"
        )
        worker = Thread(target=serve, daemon=True)
        worker.start()
        try:
            with (root / "log").open("wb") as log:
                command = [os.environ.get("SQLUX", "sqlux"), "-f", str(config),
                           "-r", "256", "-b", "LRUN mdv1_BOOT"]
                env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
                with subprocess.Popen(command, env=env, stdout=log, stderr=log) as process:
                    try:
                        deadline = monotonic() + 15
                        while not (boot / "done").exists() and process.poll() is None:
                            if monotonic() >= deadline:
                                break
                            sleep(0.05)
                    finally:
                        if process.poll() is None:
                            process.terminate()
            assert (boot / "done").exists(), (root / "log").read_text(errors="replace")
            for path, data in expected.items():
                assert path.is_file() and path.read_bytes() == data, path
        finally:
            stopped.set()
            worker.join(timeout=1)
            os.close(master)
            os.close(slave)


if __name__ == "__main__":
    checkout = Path(os.environ["SNLDRIVER"])
    driver = checkout / "bin/snldriver241_bin"
    loader = importlib.machinery.SourceFileLoader("snlhost", str(checkout / "snl_serial"))
    host = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(host)
    binary = (Path(__file__).resolve().parents[1] / "qlbits_rext").read_bytes()
    roms = {label: os.environ[key] for label, key in (
        ("JS", "JS_ROM"), ("JSU", "JSU_ROM"), ("Minerva 1.98a1", "MINERVA_ROM")
    ) if key in os.environ}
    if not roms:
        raise SystemExit("Set JS_ROM, JSU_ROM, or MINERVA_ROM.")
    for label, rom in roms.items():
        run(rom, binary, driver, host)
        run(rom, binary, driver, host, reject_root=True)
        print(f"{label}: SNL/WIN matrix passed, including SNL root listing rejection")
