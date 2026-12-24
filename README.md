# Gedit SPICE Syntax Highlighting

SPICE (Simulation Program with Integrated Circuit Emphasis) syntax highlighting for Gedit (GtkSourceView).

![Screenshot](https://i.imgur.com/57BizGY.png)


## Installation

Download `spice.lang`, run these commands in the folder where it is, and restart your editor:

```bash
for dir in gtksourceview-2.0 gtksourceview-3.0 gtksourceview-4 gtksourceview-5 libgedit-gtksourceview-300; do
  mkdir -p ~/.local/share/$dir/language-specs
  cp spice.lang ~/.local/share/$dir/language-specs/
done
```

Supported files then open with SPICE highlighting. The commands cover all of these editors. If you prefer to copy the file yourself, one directory is enough:

| Editor | Directory |
| --- | --- |
| Gedit 45 and newer | `~/.local/share/libgedit-gtksourceview-300/language-specs/` |
| Gedit 3.32 to 44, Pluma 1.26 and newer, Xed 2.8 and newer | `~/.local/share/gtksourceview-4/language-specs/` |
| Gedit 3.0 to 3.30, Pluma 1.18 to 1.24, Xed before 2.8 | `~/.local/share/gtksourceview-3.0/language-specs/` |
| Gedit 2, Pluma built with GTK+ 2 (before 1.18) | `~/.local/share/gtksourceview-2.0/language-specs/` |
| GNOME Text Editor | `~/.local/share/gtksourceview-5/language-specs/` |

To install it for all users, copy it to the same directory under `/usr/local/share/` instead of `~/.local/share/`. Do not copy it to `/usr/share/`: some versions of GtkSourceView have their own `spice.lang` there, and updates would overwrite yours.


## Compatibility

This language definition file uses version 2.0 of the format specification, so it should be compatible with GtkSourceView 2 and newer. It was tested with GtkSourceView 2, 3, 4 and 5 and libgedit-gtksourceview 300, and in Gedit 46, Pluma 1.26 and GNOME Text Editor 46.


## Supported Extensions

The following extensions are supported by this syntax definition file, which includes definitions for SPICE, HSpice, LTspice, Spectre, SpiceOpus, ngspice, gnucap and others.

  * Models: `mdl`, `mod`
  * Libraries and includes: `lib`, `inc`
  * Circuits: `sp`, `net`, `cir`, `ckt`, `cdl`, `scs`, `spi`, `spice`
  * Sub-circuits: `sub`

They are also recognized in uppercase.

Support for the Spectre language is basic. It covers comments, common statements, continued lines and file names, but not the types of analyses and components.


## Testing

The tests highlight short netlists with GtkSourceView and check the style of every character. They run on every installed version of GtkSourceView (3 and newer). For example, on Ubuntu:

```bash
sudo apt install python3-gi gir1.2-gtksource-4
python3 tests/test_highlighting.py
```

`test.cir` is a sample file to look at in your editor.


## Known Issue

For gedit 2.28.4, remove `class="no-spell-check"` in `id="attribute-name"`
change
```xml
<context id="attribute-name" style-ref="attribute-name" class="no-spell-check">
```
to
```xml
<context id="attribute-name" style-ref="attribute-name">
```
