#!/usr/bin/env python3
"""Tests for spice.lang.

They highlight short netlists with GtkSourceView, without opening a window. In each test, the line below
a netlist line has a letter for the expected style of every character:

    A  attribute name (W=)        F  file name           P  other command (.param)
    C  comment                    K  command (.tran)     S  string or expression
    E  function (SIN) or escape   N  number              T  element (R1)

A blank means no style. Blanks in the netlist are not checked, because styles are not visible there.

Run this file to test every installed version of GtkSourceView, or select one version:

    python3 tests/test_highlighting.py
    GTKSOURCEVIEW=4 python3 tests/test_highlighting.py -v
"""

import itertools
import os
import string
import subprocess
import sys
import tempfile
import textwrap
import unittest

import gi

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSIONS = sorted(gi.Repository.get_default().enumerate_versions("GtkSource"), key=float)
if not VERSIONS:
    sys.exit("GtkSourceView was not found. On Ubuntu, install gir1.2-gtksource-4.")
VERSION = os.environ.get("GTKSOURCEVIEW", VERSIONS[0])

gi.require_version("Gtk", "4.0" if VERSION == "5" else "3.0")
gi.require_version("GtkSource", VERSION)
from gi.repository import GtkSource  # noqa: E402

if VERSION == "5":
    GtkSource.init()

STYLES = {
    "attribute-name": "A",
    "comment": "C",
    "constant": "N",
    "escaped-character": "E",
    "included-file": "F",
    "keyword": "K",
    "preprocessor": "P",
    "string": "S",
    "type": "T",
}


def load_language():
    manager = GtkSource.LanguageManager()
    manager.set_search_path([PROJECT] + manager.get_search_path())
    return manager, manager.get_language("spice")


def load_scheme():
    """A style scheme with a different color for each style, so that the color tells which style it is."""
    with tempfile.TemporaryDirectory() as directory:
        with open(os.path.join(directory, "test.xml"), "w", encoding="utf-8") as file:
            file.write('<style-scheme id="test" name="test" version="1.0">\n')
            for number, style in enumerate(STYLES, 1):
                file.write(f'<style name="spice:{style}" foreground="#{number:02x}0000"/>\n')
            file.write("</style-scheme>\n")
        manager = GtkSource.StyleSchemeManager()
        manager.set_search_path([directory])
        return manager, manager.get_scheme("test")


# The managers must stay in memory as long as the language and the scheme are used
LANGUAGE_MANAGER, LANGUAGE = load_language()
SCHEME_MANAGER, SCHEME = load_scheme()


def highlight(netlist):
    """Return the lines of the netlist with the letter of its style in the place of every character."""
    buffer = GtkSource.Buffer(language=LANGUAGE, style_scheme=SCHEME, highlight_matching_brackets=False)
    buffer.set_text(netlist)
    buffer.ensure_highlight(buffer.get_start_iter(), buffer.get_end_iter())
    letters, position = [], buffer.get_start_iter()
    while not position.is_end():
        letter = " "
        for tag in sorted(position.get_tags(), key=lambda tag: tag.get_priority()):
            if tag.get_property("foreground-set"):
                number = round(tag.get_property("foreground-rgba").red * 255)
                letter = list(STYLES.values())[number - 1]
        character = position.get_char()
        letters.append("\n" if character == "\n" else " " if character.isspace() else letter)
        position.forward_char()
    return "".join(letters).split("\n")


class HighlightingTest(unittest.TestCase):
    def check(self, text, title="Title"):
        """Compare the styles of a netlist. Without a title, the first line of the text is the first line of the file."""
        lines = textwrap.dedent(text).strip("\n").split("\n")
        netlist, expected = lines[::2], lines[1::2] + [""]
        styles = highlight("\n".join(netlist if title is None else [title] + netlist))
        for line, wanted, actual in zip(netlist, expected, styles if title is None else styles[1:]):
            pairs = itertools.zip_longest(line, wanted.ljust(len(line)), fillvalue="")
            wanted = "".join(" " if character.isspace() else letter for character, letter in pairs)
            if actual != wanted:
                self.fail(f"wrong styles\n    netlist:  {line}\n    expected: {wanted}\n    actual:   {actual}")


class FirstLine(HighlightingTest):
    def test_title(self):
        self.check("""
            R1 is the load, W=1u
            CCCCCCCCCCCCCCCCCCCC
            R1 in out 1k
            TT        NN
            """, title=None)

    def test_title_command(self):
        self.check("""
            .TITLE Amplifier
            CCCCCCCCCCCCCCCC
            """, title=None)

    def test_command_is_not_a_title(self):
        self.check("""
            .MODEL D1N4148 D(IS=1n)
            KKKKKK          SAAANNS
            """, title=None)

    def test_blank_first_line(self):
        self.assertEqual(highlight("\nR1 in out 1k"), ["", "TT        NN"])

    def test_spectre_statement_is_not_a_title(self):
        self.check("""
            simulator lang=spectre
            KKKKKKKKK AAAAA
            """, title=None)
        self.check("""
            include "models.scs"
            PPPPPPP FFFFFFFFFFFF
            """, title=None)
        self.check("""
            library corners
            PPPPPPP
            """, title=None)


class Comments(HighlightingTest):
    def test_whole_line(self):
        self.check("""
            * R1 1k
            CCCCCCC
              * R1 1k
              CCCCCCC
            ; R1 1k
            CCCCCCC
            $ R1 1k
            CCCCCCC
            // R1 1k
            CCCCCCCC
            """)

    def test_after_a_statement(self):
        self.check("""
            R1 1 2 1k ; R2 1k
            TT N N NN CCCCCCC
            R1 1 2 1k;R2 1k
            TT N N NNCCCCCC
            R1 1 2 1k $ R2 1k
            TT N N NN CCCCCCC
            R1 1 2 1k // R2 1k
            TT N N NN CCCCCCCC
            """)

    def test_dollar_after_a_number(self):
        for number in ("1", "1k", "10k", "100k", "1000k", "10000k", "100000k"):
            with self.subTest(number):
                self.check(f"""
                    .param a={number}$HSPICE
                    PPPPPP AA{"N" * len(number)}CCCCCCC
                    """)

    def test_multiplication(self):
        self.check("""
            B1 out 0 V=V(in)*2
            TT     N AASSSSS N
            .param a=0.9*vdd b=1
            PPPPPP AANNN     AAN
            """)

    def test_dollar_in_a_name(self):
        self.check("""
            R1 N$1 N1$2 10k
            TT          NNN
            """)


class Numbers(HighlightingTest):
    def test_forms(self):
        self.check("""
            .temp 1 1.5 .5 5. 1e3 1.5E-3 2D+6
            KKKKK N NNN NN NN NNN NNNNNN NNNN
            .temp 1k 1.5V 1Meg 1MegHz 10mil 10kOhm 1e-3V
            KKKKK NN NNNN NNNN NNNNNN NNNNN NNNNNN NNNNN
            .temp 10u 10µ 10μ 10µF
            KKKKK NNN NNN NNN NNNN
            """)

    def test_letter_as_the_decimal_point(self):
        self.check("""
            .temp 4K7 2Meg2 10u5 10µ5 10μ5 1n5
            KKKKK NNN NNNNN NNNN NNNN NNNN NNN
            """)

    def test_names_that_start_with_a_digit(self):
        self.check("""
            D1 3V3 5V_in 1N4148
            TT
            Q1 1a2b 10u_b 2N2222
            TT
            """)

    def test_names_with_a_sign(self):
        self.check("""
            R1 net-1 N1-2 1k
            TT            NN
            R2 in+ in- -5V +5V
            TT         NNN NNN
            """)

    def test_after_a_bracket_or_a_comma(self):
        self.check("""
            V1 1 0 SIN(500mV 1V)
            TT N N EEESNNNNN NNS
            R1 1 2 1k TC=1e-3,2e-6
            TT N N NN AAANNNN NNNN
            """)

    def test_operators(self):
        self.check("""
            .param a=2*3 b=1/2 c=2-0.1 d=-1 e=+1
            PPPPPP AAN N AAN N AANNNNN AANN AANN
            B1 a 0 V=V(b)+1
            TT   N AASSSS N
            """)

    def test_columns_of_data(self):
        self.check("""
            -40 1k
            NNN NN
            25 -1
            NN NN
            + 1 -2
              N NN
            +1 -2
             N NN
            """)


class Expressions(HighlightingTest):
    def test_brackets_and_quotes(self):
        self.check("""
            .param a='2*x' b="2*x" c={2*x} d=[2*x] e=(2*x) f=1
            PPPPPP AASNSSS AASNSSS AASNSSS AASNSSS AASNSSS AAN
            """)

    def test_every_kind_of_bracket(self):
        for start, end in ("''", '""', "{}", "[]", "()"):
            with self.subTest(start + end):
                self.check(fr"""
                    .param a={start}bl<3>*-2\n+ \\
                    PPPPPP AASSSSSSSNNEES PP
                    b
                    S
                    * note {end}
                    CCCCCCCC
                    // note {end}
                    CCCCCCCCC
                    + .5{end} c=1
                    P NNS AAN
                    """)

    def test_attribute_names_in_brackets(self):
        self.check("""
            .model D1 D(IS=1n) E[IS=1n] F{IS=1n}
            KKKKKK     SAAANNS  SAAANNS  SAAANNS
            """)

    def test_nested_brackets(self):
        self.check("""
            .param a=((1+x)*(y+2)) b=1
            PPPPPP AASSNSSSSSSSNSS AAN
            .param a={{1+x}*{y+2}} b=1
            PPPPPP AASSNSSSSSSSNSS AAN
            .param a={x*{y
            PPPPPP AASSSSS
            + *2}*3} b=1
            P SNSSNS AAN
            """)

    def test_comparisons(self):
        self.check("""
            B1 a 0 V=V(b)<2 ? 1k : V(c)>=2
            TT   N AASSSS N   NN   SSSS  N
            .if (a==1)
            PPP SSSSNS
            """)

    def test_bus_index(self):
        self.check("""
            X1 bl<3> d[7:0] buffer W=1
            TT   SSS  SSSSS        AAN
            .ic q<3>=1 q[3]=0
            PPP AAAAAN AAAAAN
            """)

    def test_continued_with_plus(self):
        self.check("""
            V1 in 0 PWL(0 0
            TT    N EEESN N
            * note )
            CCCCCCCC


            + 1u 5) AC 1
            P NN NS EE N
            .param a='x
            PPPPPP AASS
            + *2' b=1
            P SNS AAN
            .param c={x
            PPPPPP AASS
            + *2} d=1
            P SNS AAN
            """)

    def test_continued_with_a_backslash(self):
        self.check(r"""
            .param a='x+ \\
            PPPPPP AASSS PP
            2*y' b=1
            NSSS AAN
            M1 d g s b nch \
            TT             P
            W=1u \
            AANN P
              L=2u
              AANN
            R1 in out 1k
            TT        NN
            """)

    def test_first_word_after_a_backslash(self):
        self.check(r"""
            V1 a 0 \
            TT   N P
            AC 1 \
            EE N P
            V(b) \
            SSSS P
            @a \
               P
            &b \
               P
            .5 \
            NN P
            x

            R1 in out 1k
            TT        NN
            .param a='x \
            PPPPPP AASS P
            && y' b=1
            SS SS AAN
            """)

    def test_missing_end(self):
        for start in ("a=(1", "a='1", 'a="1', "a={1", "a=[1", "a=((1", "a={{1"):
            with self.subTest(start):
                self.check(f"""
                    .param {start}
                    PPPPPP AA{"S" * (len(start) - 3)}N
                    R1 in out 1k
                    TT        NN
                    """)


class Statements(HighlightingTest):
    def test_elements(self):
        for letter in string.ascii_letters:
            with self.subTest(letter):
                self.check(f"""
                    {letter}1 in out x
                    TT
                      {letter}abc in out x
                      TTTT
                    """)

    def test_element_names_with_symbols(self):
        self.check(r"""
            R#1 in out 1k
            TTT        NN
            X§U1 in out amp
            TTTT
              XI0/M1<3> d g s b nch
              TTTTTTTTT
            I0\<3\> (in out) buffer
            TTTTTTT SSS SSSS
            C1;note
            TTCCCCC
            M#1\
            TTTP
              (d g s b) nch
              SS S S SS
            """)

    def test_attribute_is_not_an_element(self):
        self.check("""
            W=1u
            AANN
              W=1u
              AANN
              W = 1u
              A A NN
            """)

    def test_function_is_not_an_element(self):
        self.check("""
            + PULSE(0 1)
              EEEEESN NS
            PULSE(0 1)
            EEEEESN NS
            """)

    def test_commands(self):
        self.check("""
            .tran 1u 1m
            KKKKK NN NN
              .OPTIONS POST=1
              KKKKKKKK AAAAAN
            .param a=1
            PPPPPP AAN
            .END
            PPPP
            """)

    def test_names_that_look_like_commands(self):
        self.check("""
            C1 mic vend IC=0
            TT          AAAN
            .tranx .params
            """)

    def test_file_names(self):
        self.check(r"""
            .include models/2N2222.mod
            PPPPPPPP FFFFFFFFFFFFFFFFF
            .INC "C:\my models\a.lib" ; note
            PPPP FFFFFFFFFFFFFFFFFFFF CCCCCC
            .lib 'a.lib' 7nm
            PPPP FFFFFFF
            .lib tt
            PPPP
            """)
        for command in (".hdl", ".vec", ".del lib", "include", "ahdl_include", "dspf_include"):
            with self.subTest(command):
                self.check(f"""
                    {command} "a/b.c" d
                    {"P" * len(command)} FFFFFFF
                    """)


class LTspice(HighlightingTest):
    def test_special_functions(self):
        for name in ("AND BUF COUNTER DFLOP INV MODULATE MODULATOR OR OTA PHASEDET SAMPLEHOLD SCHMITT SCHMTBUF SCHMTINV "
                     "SRFLOP VARISTOR XOR").split():
            with self.subTest(name):
                self.check(f"""
                    A1 in 0 0 0 0 0 out 0 {name} Td=1n
                    TT    N N N N N     N {"E" * len(name)} AAANN
                      a§x in 0 0 0 0 0 out 0 {name.lower()};note
                      TTT    N N N N N     N {"E" * len(name)}CCCCC
                    """)

    def test_special_function_comes_after_eight_nodes(self):
        self.check("""
            A1 in out AND
            TT
            A1 1 2 3 4 5 6 7 AND
            TT N N N N N N N
            A1 1 2 3 4 5 6 7 8 9 AND
            TT N N N N N N N N N
            X1 1 2 3 4 5 6 7 8 AND W=1u
            TT N N N N N N N N     AANN
            A1 1 2 3 4 5 6 7 8 AND2
            TT N N N N N N N N
            A1 1 2 3 4 5 6 ; 8 AND
            TT N N N N N N CCCCCCC
            """)

    def test_nodes_with_the_name_of_a_special_function(self):
        self.check("""
            A1 AND OR 0 0 0 0 XOR 0 AND ; OR
            TT        N N N N     N EEE CCCC
            """)

    def test_nodes_of_a_special_function(self):
        self.check("""
            A1 {2*a} { b + {c} } bl<3> 4 5 6 7 8 OTA linear g=1u
            TT SNSSS S S S SSS S   SSS N N N N N EEE        AANN
            A1 {a ; } 2 3 4 5 6 7 8 AND
            TT SS CCCCCCCCCCCCCCCCCCCCC
            R1 in out 1k
            TT        NN
            """)

    def test_controlled_sources(self):
        self.check("""
            E1 out 0 LAPLACE {V(in)} = {1/(1+s)}
            TT     N EEEEEEE SSSSSSS   SNSSNSSSS
            E1 out 0 TABLE {V(in)} = (0,1) (2,3)
            TT     N EEEEE SSSSSSS   SNSNS SNSNS
            E1 out 0 FREQ {V(in)} = (1k,0,0)
            TT     N EEEE SSSSSSS   SNNSNSNS
            E1 out 0 VALUE {V(in)}
            TT     N EEEEE SSSSSSS
            E1 out 0 VALUE={V(in)}
            TT     N AAAAAASSSSSSS
            G1 out 0 POLY(1) in 0 0 1
            TT     N EEEESNS    N N N
            G1 out 0 in 0 table(0 1 2 3)
            TT     N    N EEEEESN N N NS
            R1 freq poly 1k table value
            TT           NN
            """)

    def test_sine(self):
        self.check("""
            V1 in 0 SINE(0 1 1k) AC 1
            TT    N EEEESN N NNS EE N
            """)

    def test_parameters_of_a_subcircuit(self):
        self.check("""
            .subckt amp in out params: gain=10
            KKKKKKK            PPPPPPP AAAAANN
            X1 in out amp PARAMS:gain=5
            TT            PPPPPPPAAAAAN
            X1 in myparams: out amp
            TT
            """)

    def test_commands(self):
        commands = {
            "K": "endmach endmachine fra mach machine net opt opts wave",
            "P": "backanno ferret funcs loadbias loadstate nodealias output params parma rule savebias savestate state text",
        }
        for letter, names in commands.items():
            for name in names.split():
                with self.subTest(name):
                    self.check(f"""
                        .{name} x
                        {letter * (len(name) + 1)}
                        """)

    def test_state_machine(self):
        self.check("""
            .machine
            KKKKKKKK
            .state low 0
            PPPPPP     N
            .rule * low V(in)<.5
            PPPPP       SSSSS NN
            .output (out) state
            PPPPPPP SSSSS
            .endmachine
            KKKKKKKKKKK
            """)

    def test_frequency_response_analysis(self):
        self.check("""
            V1 in 0 SIN(0 1 1k
            TT    N EEESN N NN
            @1 out fb fstart=1k
            TT        AAAAAAANN
            &1 out 0 fb 0 fra=@1
            TT     N    N AAAA
            .fra tstop=2m
            KKKK AAAAAANN
            """)


class Spectre(HighlightingTest):
    def test_statements(self):
        self.check(r"""
            include "models.scs" section=tt
            PPPPPPP FFFFFFFFFFFF AAAAAAAA
            include "models.scs" \
            PPPPPPP FFFFFFFFFFFF P
              section=tt
              AAAAAAAA
            parameters vdd=1.8
            PPPPPPPPPP AAAANNN
            inline subckt inv (in out)
            KKKKKKKKKKKKK     SSS SSSS
              M1 (out in 0) nch w=1u // NMOS
              TT SSSS SS NS     AANN CCCCCCC
            ends inv
            KKKK
            save out
            PPPP
            ic out=0
            PP AAAAN
            """)

    def test_structures(self):
        self.check("""
            library corners
            PPPPPPP
            section tt
            PPPPPPP
            if (vdd > 1) {
            PP SSSS S NS S
              R1 (a b) resistor r=1k
              TT SS SS          AANN
            } else {
              PPPP S
            }
            S
            endsection tt
            KKKKKKKKKK
            endlibrary
            KKKKKKKKKK
            """)

    def test_elements_with_the_same_name(self):
        self.check("""
            IC 1 0 1m
            TT N N NN
            IF 1 0 1m
            TT N N NN
            Include 1 0 1m
            TTTTTTT N N NN
            """)


class Files(HighlightingTest):
    def test_extensions(self):
        for extension in "cdl cir ckt inc lib mdl mod net scs sp spi spice sub".split():
            for name in (f"test.{extension}", f"TEST.{extension.upper()}"):
                with self.subTest(name):
                    language = LANGUAGE_MANAGER.guess_language(name, None)
                    self.assertEqual(language and language.get_id(), "spice")

    def test_sample(self):
        """In test.cir, the first word of every line has a style, except on lines that start with + or }."""
        with open(os.path.join(PROJECT, "test.cir"), encoding="utf-8") as file:
            netlist = file.read()
        for number, (line, styles) in enumerate(zip(netlist.split("\n"), highlight(netlist)), 1):
            if line.strip() and not line.startswith(("+", "}")):
                first = len(line) - len(line.lstrip())
                self.assertNotEqual(styles[first], " ", f"line {number}: {line}")


if __name__ == "__main__":
    if "GTKSOURCEVIEW" in os.environ:
        unittest.main()
    # A program can load only one version, so run this file again for each one
    failed = False
    for version in VERSIONS:
        print(f"GtkSourceView {version}", flush=True)
        failed |= subprocess.run([sys.executable, *sys.argv], env={**os.environ, "GTKSOURCEVIEW": version}).returncode != 0
    sys.exit(failed)
