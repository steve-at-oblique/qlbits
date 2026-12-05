"""Run QLbits under sQLux with a user-supplied QDOS ROM."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def run(binary, rom, toolkit=None):
    with TemporaryDirectory(prefix="qlbits-") as temp:
        root = Path(temp)
        drive = root / "mdv1"
        drive.mkdir()
        drive2 = root / "mdv2"
        drive2.mkdir()
        shutil.copyfile(rom, root / "qdos.rom")
        (drive / "qlbits_rext").write_bytes(binary)
        (drive / "notes_txt").write_bytes(b"first\r\nsecond\rthird\n")
        (drive / "item_aa").write_bytes(b"a")
        (drive / "item_bb").write_bytes(b"bbbb")
        (drive / "remove me").write_bytes(b"disposable")

        # Q-emuLator short header and a 68000 job that removes itself
        # with status 0. The padding forces several block transfers.
        job = bytes.fromhex("600a 0000 4afb 0004 54455354 72ff 7600 7005 4e41")
        header = b"]!QDOS File Header" + bytes.fromhex("000f 0001 00000400 00000000")
        executable = header + job + bytes(700)
        (drive2 / "sample_job").write_bytes(executable)

        config = [
            f"ROMDIR={root}/",
            "SYSROM=qdos.rom",
            "SKIP_BOOT=1",
            "FAST_STARTUP=1",
            f"DEVICE=MDV1,{drive}/,qdos-like",
            f"DEVICE=MDV2,{drive2}/,qdos-like",
        ]
        if toolkit:
            shutil.copyfile(toolkit, root / "toolkit.rom")
            config.append("ROMIM=toolkit.rom")
            boot = ["LRESPR mdv1_qlbits_rext"]
        else:
            boot = [
                f"a=RESPR({len(binary)})",
                "LBYTES mdv1_qlbits_rext,a",
                "CALL a",
            ]
        boot.extend([
            'p$="mdv1_notes_txt"',
            "OPEN_NEW #3,mdv1_cat_out",
            'CAT p$,"-n","#3"',
            "CLOSE #3",
            "OPEN_NEW #3,mdv1_ls_out",
            'LS mdv1_item,"-sr1","#3"',
            "CLOSE #3",
            "CP mdv1_notes_txt,mdv1_copy",
            'CP "mdv1_notes_txt mdv1_copy2"',
            'CP "-f mdv1_item_bb mdv1_copy"',
            "CP mdv1_notes_txt,mdv2_",
            "CP mdv2_sample_job,mdv1_",
            "EXEC_W mdv1_sample_job",
            "CP mdv1_sample_job,mdv2_roundtrip",
            "RN mdv2_roundtrip,MDV2_renamed_job",
            "EXEC_W mdv2_renamed_job",
        ])
        if toolkit:
            boot.extend(["DATA_USE mdv1_", "RN item_aa,item_cc"])
        rm_path = '"remove me"' if toolkit else '"mdv1_remove me"'
        boot.extend([
            "CLOSE #0",
            "OPEN_NEW #0,mdv1_rm_out",
            f"RM {rm_path}",
            f"RM {rm_path}",
            "CLOSE #0",
            "OPEN_NEW #3,mdv1_done",
            'PRINT #3,"done"',
            "CLOSE #3",
        ])
        (root / "sqlux.ini").write_text("\n".join(config) + "\n")
        (drive / "BOOT").write_text(
            "".join(f"{line * 10} {code}\n" for line, code in enumerate(boot, 1))
        )

        command = [
            os.environ.get("SQLUX", "sqlux"), "-f", str(root / "sqlux.ini"),
            "-r", "256", "-b", "LRUN mdv1_BOOT",
        ]
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        try:
            result = subprocess.run(command, env=env, capture_output=True, timeout=4)
            log = result.stdout + result.stderr
        except subprocess.TimeoutExpired as result:
            # sQLux remains at the BASIC prompt after BOOT completes.
            log = (result.stdout or b"") + (result.stderr or b"")

        expected = {
            "cat_out": b"\n    1 first\n    2 second\n    3 third\n",
            "ls_out": b"\nmdv1_item:\nitem_bb\nitem_aa\n",
            "done": b"done\n",
            "copy": b"bbbb",
            "copy2": b"first\r\nsecond\rthird\n",
            "rm_out": b"mdv1_remove me: not found\n",
        }
        for name, wanted in expected.items():
            output = drive / name
            actual = output.read_bytes() if output.exists() else None
            if actual != wanted:
                raise SystemExit(f"{name}: expected {wanted!r}, got {actual!r}\n"
                                 + log.decode(errors="replace"))
        assert (drive2 / "notes_txt").read_bytes() == expected["copy2"]
        assert (drive / "sample_job").read_bytes() == executable
        assert (drive2 / "renamed_job").read_bytes() == executable
        assert not (drive2 / "roundtrip").exists()
        assert not (drive / "remove me").exists()
        if toolkit:
            assert (drive / "item_cc").read_bytes() == b"a"
            assert not (drive / "item_aa").exists()
        assert not list(drive.glob("?p00?"))
        print("Toolkit II LRESPR passed" if toolkit else "Stock QDOS RESPR/LBYTES/CALL passed")


if __name__ == "__main__":
    rom = os.environ.get("QDOS_ROM")
    if not rom:
        raise SystemExit("Set QDOS_ROM to a JS QDOS ROM image.")
    binary = (Path(__file__).resolve().parents[1] / "qlbits_rext").read_bytes()
    run(binary, rom)
    toolkit = os.environ.get("TK2_ROM")
    if toolkit:
        run(binary, rom, toolkit)
