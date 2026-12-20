# QLbits 1.6.0

A resident Motorola 68000 SuperBASIC toolkit for the Sinclair QL. Load the raw
binary once per boot. `CAT`, `LS`, `CP`, and `RM` run synchronously and
can be called directly from BASIC. The only file needed at startup is
`qlbits_rext`.

## Load and try it

With Toolkit II, place this line in your startup program:

```basic
LRESPR win1_qlbits_rext
```

On stock QDOS, use the byte count of the binary you are loading. Use the same
device where you copied the binary, such as `mdv1_` on an unexpanded QL.

```basic
a = RESPR(7800)
LBYTES mdv1_qlbits_rext,a
CALL a
```

After registration, QLbits prints its version, the installed commands, and
the copyright and license on channel #0.

Use a text file of your choice in place of `win1_notes_txt`. Substitute
`mdv1_` for `win1_` if testing from microdrive.

```basic
CAT win1_notes_txt
CAT win1_notes_txt,"-n"
LS win1
LS win1_,"-tr"
LS win1_notes,"-C3"
LS win1_,"-trp"
LS win1_,"-C3p15"
OPEN_NEW #3,win1_listing_txt
LS win1_,"-sr1","#3"
CLOSE #3
OPEN_NEW #3,win1_catout_txt
CAT win1_notes_txt,"-n","#3"
CLOSE #3
PRINT "Back in BASIC"
```

`CAT` and `LS` default to BASIC channel #1. Pass a string such as `"#3"`
to select another open BASIC channel. The caller opens and closes that
channel. `CAT` normalizes line endings and optionally numbers lines with
`-n`. `LS` accepts a device, a directory, or a filename prefix. It sorts by name
(`-n`), size (`-s`), or date (`-t`), with `-r` for reverse order.
Use `-1` for names only, `-C` for columns, or `-C3` for wide columns.
With no path, `LS` uses the configured data directory, falling back to
`MDV1_` when none is set.

## Wildcards

Use `LS` to preview the files that `CP` or `RM` will select. Quote the
pattern so SuperBASIC passes it as text.

```basic
LS "*_asm","-1"
CP "*_asm",win2_
RM "*_asm"
```

All three commands use the same case-insensitive search in one directory.
`*` matches zero or more characters and `?` matches exactly one. The
pattern must match the entire filename. Wildcard searches skip directories
and do not search inside them. Without wildcards, `LS` still accepts a
filename prefix, and `CP` and `RM` use literal filenames.

```basic
LS "qlbits*"
LS "win1_qlbits*_asm"
LS "win1_part??_asm"
CP "win1_source_*_asm",win2_
```

Bare patterns use the same default directory as `LS`. For a particular
directory, give the device and directory before the pattern. For example,
if `win1_source_` is a directory, the last command copies its matching
files to `win2_` using their filenames without the parent path.

Wildcard `CP` requires a destination ending in `_` with no wildcards.
Existing files still prompt individually unless you use `-f`. Wildcard
`RM` shows the match count and asks once on channel #0. Press Y to delete
the entire selection, or N or Enter to cancel.

Both commands collect the full list before changing any files. With no
matches they return silently. A file error stops the operation and leaves
earlier changes in place.

## Pagination

Use `-p` with `CAT` or `LS` to reserve one window row for the `-- More --`
prompt. Use `-p15` for a fixed page of 15 rows. The `LS` heading counts
toward the first page. Wrapped lines count by screen row, and names on
the same row in column mode count only once.

Press Space or Enter to continue, or Q, Esc or Ctrl-Space to stop.
File output skips pagination. Without `-p`, both commands run continuously.

## Command history

QLbits adds Up and Down command recall to the SuperBASIC prompt on these ROMs:

- Sinclair QDOS JS
- Sinclair QDOS JSU
- Minerva 1.98a1 (English and German)

The feature requires the ROM's original console driver on channel #0.
Look for `Command history enabled` at startup. On SMSQ/E, use SBASIC's
built-in command history.

QLbits keeps up to 20 nonblank commands in RAM and stores consecutive
identical commands once. Up stops at the oldest command. Down past the
newest command restores your draft and its cursor position. You can edit
a recalled command before pressing Enter. `EDIT`, `AUTO`, program
`INPUT`, and syntax-error correction retain their usual behavior.

## Copy files with CP

```basic
CP win1_boot,win2_
CP "win1_boot win2_"
CP "-f win1_boot win2_"
CP win1_boot,win2_fred
```

Pass two BASIC arguments or one string containing the command line. A
destination ending in `_` uses the source filename without its device or
parent directories. For example, `CP snl8_qlbits_qlbits_rext,snl6_` copies
to `snl6_qlbits_rext` when `snl8_qlbits_` is a directory. Use two BASIC
arguments for filenames containing spaces.

If the destination exists, CP asks on BASIC channel #0, for example
`win1_qlvi already exists. Overwrite (Y/N)?`. Enter `Y` or `y` to
replace it immediately. Press `N`, `n`, or ENTER to keep it. Use `-f` for
unattended overwrites in BOOT files and other programs.

CP preserves the executable type and data space in the QDOS header. It
also copies dates and the file version on drivers that support setting
them. CP works without Toolkit II.

For an overwrite, CP makes a complete temporary copy on the destination
device first. On rename-capable drivers it keeps the old file as a backup
until the replacement is in place. If restoring the old name also fails,
the original remains under a `bp000`–`bp009` name on that device. On
drivers without rename, including stock microdrive hardware, CP has to write
the final copy in place after staging it. A failure during that final write
can lose the old destination.

## Delete files

```basic
RM win1_missing_file
```

Bare names use `DATA_USE` when set. After `DATA_USE win1_`, you can use
`RM missing_file`. Quote paths that contain spaces.

`RM` returns silently after deleting the file. If the file is missing, it
prints `win1_missing_file: not found` on BASIC channel #0 and returns to BASIC.
Other file errors still come back as BASIC errors.

## Related Projects

Interested in more software for the Sinclair QL? Visit my [GitHub profile](https://github.com/steve-at-oblique) for a collection of my other QL projects.


## Copyright

Copyright 2026 Steve Jennen. See [LICENSE](LICENSE) for the BSD 2-Clause license.