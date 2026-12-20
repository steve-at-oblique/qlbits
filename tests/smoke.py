"""Run QLbits under sQLux with a user-supplied QDOS ROM."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def paging_checks():
    # On a fresh JS boot BASIC #1 is CON channel index 2. Feed its empty
    # keyboard queue and log the number of bytes consumed by each command.
    yield "WINDOW #1,120,40,32,30"
    yield "CSIZE #1,0,0"  # 20 columns, four rows including the prompt
    yield "OPEN_NEW #3,mdv1_prompts"
    yield "k=PEEK_L(PEEK_L(PEEK_L(163960)+8)+104)"
    for command, keys in [
        ('LS mdv1_item,"-1p"', "q"),       # header + two names fit exactly
        ('LS mdv1_item,"-p"', " q"),        # automatic break after three rows
        ('LS mdv1_item,"-p1"', "    q"),    # each detailed line wraps once
        ('LS mdv1_item,"-C3p1"', "\nq"),  # both names on one row
        ('LS mdv1_item,"-Cp1"', " q"),
        ('LS mdv1_item,"-1p1"', "Q "),     # quit at first prompt
        ('CAT mdv1_notes_txt,"-p1"', " \nq"),
        ('CAT mdv1_notes_txt,"-p1"', "\x1b "),
    ]:
        for offset, key in enumerate(keys, 16):
            yield f"POKE k+{offset},{ord(key)}"
        yield "POKE_L k+12,k+16"
        yield f"POKE_L k+8,k+{16 + len(keys)}"
        yield command
        yield "PRINT #3,PEEK_L(k+12)-k-16"
    yield "POKE_L k+12,PEEK_L(k+8)"
    yield "CLOSE #3"


def wildcard_checks(drive, drive2, toolkit):
    # Separate flat names and real subdirectories. Exercise multiple arena
    # blocks, spaces, zero-length star matches and case-insensitive matching.
    names = ["_asm", "one two_asm", "a_b_asm", "z_asm"]
    names += [f"source{i:02}_asm" for i in range(14)]
    keep = ["z_asm2", "x_as", "qlbits_one", "qlbits_two", "testab1"]
    for name in names + keep:
        (drive / name).write_text(name)
    subdir = drive / "nested"
    subdir.mkdir()
    (subdir / "nested_file_asm").write_bytes(b"subdirectory")
    (subdir / "other_txt").write_bytes(b"other")
    steps = []
    pattern = "*_ASM" if toolkit else "mdv1_*_ASM"
    expected = {}

    def listing(label, mask, matches):
        steps.extend([f"OPEN_NEW #3,mdv1_{label}", f'LS "{mask}","-1","#3"', "CLOSE #3"])
        expected[label] = ("\n" + mask + ":\n" + "".join(n + "\n" for n in sorted(matches))).encode()

    def respond(command, answer):
        # On JS, BASIC channel #0 uses CON index 1. Supply one key only.
        steps.extend(["k=PEEK_L(PEEK_L(PEEK_L(163960)+4)+104)",
                      f"POKE k+16,{ord(answer)}", "POKE_L k+12,k+16",
                      "POKE_L k+8,k+17", command])

    listing("matches", pattern, names)
    listing("prefix", "mdv1_qlbits*", ["qlbits_one", "qlbits_rext", "qlbits_two"])
    listing("flat", "mdv1_qlbits_*o", ["qlbits_two"])
    listing("multi", "mdv1_**u*e0?_asm", names[4:14])
    listing("folders", "mdv1_nest*", [])
    listing("child", "mdv1_nested_*_asm", ["nested_file_asm"])
    if toolkit:
        listing("digit", "*ab1", ["testab1"])
    steps.extend([f'CP "{pattern}",mdv2_', 'CP "mdv1_nested_*_asm",mdv2_',
                  'CP "mdv1_nomatch*",mdv2_', 'RM "mdv1_nomatch*"'])
    respond('CP "mdv1_nested_*_asm",mdv2_', "n")
    steps.append('CP "-f mdv1_nested_*_asm mdv2_"')
    respond(f'RM "{pattern}"', "n")
    listing("declined", pattern, names)
    respond(f'RM "{pattern}"', "Y")
    listing("remaining", pattern, [])
    respond('RM "mdv1_nested_*_asm"', "y")

    def verify():
        listed = (drive / "matches").read_text().splitlines()[2:]
        copied = {p.name for p in drive2.iterdir()} - {"sample_job", "notes_txt", "roundtrip", "nested_file_asm"}
        deleted = {n for n in names + keep if not (drive / n).exists()}
        assert set(listed) == copied == deleted, (listed, copied, deleted)
        for name in listed:
            assert (drive2 / name).read_text() == name
        assert (drive2 / "nested_file_asm").read_bytes() == b"subdirectory"
        assert not (subdir / "nested_file_asm").exists()
        assert (subdir / "other_txt").read_bytes() == b"other"

    return steps, expected, verify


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
        (drive / "mixed_txt").write_bytes(b"x" * 255 + b"\r\n\n\tend\x7f\x01\r")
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
            'CAT p$,"-np1","#3"',
            "CLOSE #3",
            "OPEN_NEW #3,mdv1_mixed_out",
            'CAT mdv1_mixed_txt,"-n","#3"',
            "CLOSE #3",
            "OPEN_NEW #3,mdv1_ls_out",
            'LS mdv1_item,"-sr1p1","#3"',
            "CLOSE #3",
            "CP mdv1_notes_txt,mdv1_copy",
            'CP "mdv1_notes_txt mdv1_copy2"',
            'CP "-f mdv1_item_bb mdv1_copy"',
            "CP mdv1_notes_txt,mdv2_",
            "CP mdv2_sample_job,mdv1_",
            "EXEC_W mdv1_sample_job",
            "CP mdv1_sample_job,mdv2_roundtrip",
            "EXEC_W mdv2_roundtrip",
        ])
        if toolkit:
            boot.append("DATA_USE mdv1_")
        else:
            boot.extend(paging_checks())
        steps, listings, verify_wildcards = wildcard_checks(drive, drive2, toolkit)
        boot.extend(steps)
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
            "mixed_out": b"\n    1 " + b"x" * 255 + b"\n    2 \n    3 \tend\n",
            "ls_out": b"\nmdv1_item:\nitem_bb\nitem_aa\n",
            **listings,
            "done": b"done\n",
            "copy": b"bbbb",
            "copy2": b"first\r\nsecond\rthird\n",
            "rm_out": b"mdv1_remove me: not found\n",
        }
        if not toolkit:
            expected["prompts"] = b"0\n1\n4\n1\n1\n1\n2\n1\n"
        for name, wanted in expected.items():
            output = drive / name
            actual = output.read_bytes() if output.exists() else None
            if actual != wanted:
                raise SystemExit(f"{name}: expected {wanted!r}, got {actual!r}\n"
                                 + log.decode(errors="replace"))
        verify_wildcards()
        assert (drive2 / "notes_txt").read_bytes() == expected["copy2"]
        assert (drive / "sample_job").read_bytes() == executable
        assert (drive2 / "roundtrip").read_bytes() == executable
        assert not (drive / "remove me").exists()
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
