# QLbits 1.1.0

A resident Motorola 68000 SuperBASIC toolkit for the Sinclair QL. Load the raw
binary once per boot. `CAT` and `LS` run synchronously and can be called
directly from BASIC. The only file needed at startup is `qlbits_rext`.

## Load and try it

With Toolkit II, place this line in your startup program:

```basic
LRESPR win1_qlbits_rext
```

On stock QDOS, use the byte count of the binary you are loading. Use the same
device where you copied the binary, such as `mdv1_` on an unexpanded QL.

```basic
a = RESPR(3544)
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
OPEN_NEW #3,win1_listing_txt
LS win1_,"-sr1","#3"
CLOSE #3
OPEN_NEW #3,win1_catout_txt
CAT win1_notes_txt,"-n","#3"
CLOSE #3
PRINT "Back in BASIC"
```

Both commands default to BASIC channel #1. Pass a string such as `"#3"`
to select another open BASIC channel. The caller opens and closes that
channel. `CAT` normalizes line endings, optionally numbers lines with
`-n`, and supports pagination with `-p` or `-p15` on a window. `LS`
accepts a device, a directory, or a filename prefix. It sorts by name
(`-n`), size (`-s`), or date (`-t`), with `-r` for reverse order.
Use `-1` for names only, `-C` for columns, or `-C3` for wide columns.
With no path, `LS` uses `DATA_USE` when set and `MDV1_` on stock QDOS.
