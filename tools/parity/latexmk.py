#!/usr/bin/env python3
"""Runs the official latexmk and its Blood replacement on small projects, each through a sequence of runs with changes between them, and
compares after each step exit status, output and all files left (the times in `.fdb_latexmk` aside).

usage: latexmk.py [-k SUBSTRING] [-v] [--keep DIR] [--bin DIR] [--list]

Each case runs twice: with both outputs going to one place, which shows their order, and apart. The programs that latexmk starts are the
official ones for both sides. The new program gets no way to find the original one, so that a hand-over shows as a failure,
except in cases that ask for it.
"""
import argparse, difflib, gzip, os, re, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, 'texlive-release/bin')
OFFICIAL = os.path.join(BIN, 'universal-darwin')
SCRIPT = os.path.join(ROOT, 'texlive-release/texmf-dist/scripts/latexmk/latexmk.pl')

DOC = '\\documentclass{article}\n%s\\begin{document}\n%s\n\\end{document}\n'


def doc(body, preamble=''):
    return DOC % (preamble + '\n' if preamble else '', body)


BIB = '''@book{knuth, author={Donald Knuth}, title={The TeXbook}, year=1984, publisher={Addison-Wesley}}
@article{lamport, author={Leslie Lamport}, title={Time and Clocks}, journal={CACM}, year=1978}
'''
CITING = doc('Text \\cite{knuth}.\n\\bibliographystyle{plain}\n\\bibliography{refs}')
INDEXED = doc('One\\index{one} two\\index{two}.\\printindex', '\\usepackage{makeidx}\\makeindex')
SECTIONS = doc('\\tableofcontents\n\\section{A}\\label{a}\nSee \\ref{b}.\n\\section{B}\\label{b}\nSee \\ref{a}.')
BIBLATEX = doc('Text \\autocite{knuth}.\\printbibliography', '\\usepackage[backend=%s]{biblatex}\\addbibresource{refs.bib}')
EPS = '%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 20 20\n%%EndComments\n0 0 moveto 20 20 lineto stroke\nshowpage\n%%EOF\n'
MP = 'beginfig(1); draw (0,0)--(%d,20); endfig; end\n'
MP_RULE = r"""add_cus_dep('mp', '1', 0, 'mpost');
sub mpost { return system("mpost -interaction=nonstopmode \"$_[0].mp\""); }
"""
GLOSSARY_RC = r"""
add_cus_dep('glo', 'gls', 0, 'run_makeglossaries');
add_cus_dep('acn', 'acr', 0, 'run_makeglossaries');

sub run_makeglossaries {
    my ($base_name, $path) = fileparse( $_[0] ); #handle -outdir param by splitting path and file, ...
    pushd $path; # ... cd-ing into folder first, then running makeglossaries ...
    my $return = 0;
    if ( $silent ) {
        $return = system("makeglossaries", "-q", $base_name);
    }
    else {
        $return = system("makeglossaries", $base_name);
    }
    popd; # ... and cd-ing back again
    return $return;
}

push @generated_exts, 'glo', 'gls', 'glg';
push @generated_exts, 'acn', 'acr', 'alg';
$clean_ext .= ' %R.ist %R.xdy';
"""

# pieces of Perl that configuration files are made of; each prints what it comes to
PERL = {
'more': r'''
my $pdf = '$pdf'; print "a $pdf_mode b\n", 'x' x 3, "\n";
$pdflatex = 'pdflatex ' . ($ENV{'NOPE'} // 'dflt') . ' %O %S'; print "$pdflatex\n";
my $h = $ENV{HOME} ne '' ? 'home' : 'none'; print "$h\n";
$x = $y = 3; print $x + $y, "\n";
my ($a1, $b1) = (1, 2); ($a1, $b1) = ($b1, $a1); print "$a1$b1\n";
printf("%s and %s\n", 'one', 'two'); printf "%-10s|\n", 'left';
print "unless\n" unless 0; print 'end', "\n";
print "a" lt "b" ? 1 : 0, "a" . 1 + 1 if 0; print "\n";
print "long " . "concatenation " .
   "over lines\n";
''',
'each item': r'''
my @l2 = ('b', 'a', 'cc'); my @n = (10, 9, 2, 33);
print join(',', sort { $a <=> $b } @n), "\n", join(',', sort { $b cmp $a } @l2), "\n";
print join(',', map { $_ * 2 } @n), ' ', join(' ', map { "<$_>" } grep { $_ > 5 } @n), "\n";
my @big = grep { $_ > 9 } @n; print "@big\n"; my $many = grep { /c/ } @l2; print "$many\n";
print "found\n" if grep(/^a$/, @l2); print "none\n" unless grep { $_ eq 'z' } @l2;
my %seen = map { $_ => 1 } @l2; print join(',', sort keys %seen), "\n";
my @m = map(uc($_), @l2); print "@m\n"; @m = map { ($_, $_ . '!') } @m; print scalar(@m), "$m[1]\n";
s/a/x/ for @l2; print "@l2\n"; map { s/x/y/ } @l2; print "@l2\n";
@l2 = grep { my $k = $_; $k ne 'y' } @l2; print "@l2\n"; my $a = 4; my $b = 5; print $a + $b, "\n";
push @generated_exts, grep { !/aux/ } ('aux', 'zzz'); print "$generated_exts[-1]\n";
''',
'strings': r'''
print "a\tb\\c\"d\$e\@f\x41\101\e[0m\n", 'a\tb\'c\\d$e@f', "\n";
my $x = 'val'; my @l = (1, 2, 3); my %h = (one => 1, 'two', 2);
print "[$x] [${x}s] [@l] [$l[0]] [$l[-1]] [$l[$#l]] [$h{one}] [$h{'two'}] $#l\n";
print q(a(b)c), qq{x{$x}y}, q/a\/b/, qq<$x>, "\n";
print "$x-$x.$x:$x/$x\n";
print "email\@x.org 50% %O %S 100%\n";
print <<"EOT", <<'RAW';
here $x
EOT
raw $x \n
RAW
print "a" . "b" x 3 . "c", "\n";
print 'multi
line', "\n";
print "cat: ", join(',', map2()), "\n";
sub map2 { return (3, 2, 1); }
print length("hello"), uc("abc"), lc("ABC"), ucfirst("abc"), lcfirst("ABC"), "\n";
print substr("hello", 1, 3), substr("hello", -3), substr("hello", 1), substr("hello", 0, -1), "\n";
print index("hello", "l"), rindex("hello", "l"), index("hello", "z"), index("hello", "l", 3), "\n";
print "repeat ", "-" x 10, "\n";
print reverse("abc"), scalar reverse("abc"), "\n";
print sprintf("%05.2f|%-5s|%5s|%d|%x|%%|%03d", 3.14159, 'ab', 'cd', 42.9, 255, 7), "\n";
print ucfirst(lc("HELLO")), "\n";
print "undefined: [", (defined $nothing ? 1 : 0), "]\n";
print 'a' . 'b' eq 'ab' ? "yes\n" : "no\n";
print chr(65), ord("A"), "\n";
print "a,b,,c,," =~ tr/,//, "\n";
''',
'numbers': r'''
print 1/3, " ", 10/2, " ", 7 % 3, " ", 0.1 + 0.2, " ", 3.0, " ", 1.50, "\n";
print 5 + 3 * 2 - 1, " ", (5 + 3) * 2, " ", -3 + 1, "\n";
print 256 >> 8, " ", 1 << 4, " ", 6 & 3, " ", 6 | 3, "\n";
my $n = 5; $n += 2; $n -= 1; $n *= 3; $n /= 2; print "$n\n";
$n++; ++$n; $n--; print $n, "\n";
print 3 == 3.0 ? "eq" : "ne", " ", 3 <=> 4, " ", 'a' cmp 'b', " ", 10 > 9 ? 1 : 0, "\n";
print int(3.7), int(-3.7), abs(-5), "\n";
print 10 == 10 && 5 < 3 || 'last', "\n";
print 0 // 'x', undef // 'y', 0 || 'z', "\n";
print 1000000 * 1000000, " ", 12345678 * 1000, " ", 1 / 7, "\n";
print 0777, "\n";
print !1, "|", !0, "|", !!5, "\n";
''',
'lists': r'''
my @a = (3, 1, 2);
push @a, 5, 6; unshift @a, 0; push(@a, (7, 8));
print "@a ", scalar(@a), " $#a\n";
print join('-', sort @a), " ", join('-', reverse @a), "\n";
my $first = shift @a; my $last = pop @a; print "$first $last @a\n";
my ($p, $q, @rest) = @a; print "$p $q @rest\n";
my ($one) = @a; my $count = @a; print "$one $count\n";
for my $i (@a) { next if $i == 1; last if $i == 6; print $i; } print "\n";
foreach (@a) { $_ .= 'x'; } print "@a\n";
print "$_;" for (1 .. 4); print "\n";
my %h = ('b' => 2, 'a' => 1); $h{c} = 3; delete $h{b};
foreach my $k (sort keys %h) { print "$k=$h{$k} "; } print "\n";
print exists $h{a} ? 1 : 0, exists $h{zz} ? 1 : 0, defined $h{c} ? 1 : 0, scalar(keys %h), "\n";
my @w = qw(x y z); print $w[1], "$w[2]", "\n";
@w = (@w, 'q'); print "@w\n";
my @e = (); print @e ? "full" : "empty", "\n";
if (!@e) { print "none\n"; } unless (@e) { print "none\n"; }
my $i = 0; while ($i < 3) { print $i; $i++; } print "\n";
until ($i == 0) { $i--; print $i; } print "\n";
for (my $j = 0; $j < 3; $j++) { print $j; } print "\n";
print join(',', split(/,/, 'a,b,,c,,')), "|", join(',', split(' ', '  a b  c ')), "|", join(',', split(//, 'abc')), "|", join(',', split(/,/, 'a,b,c', 2)), "\n";
print join('|', split /\s*;\s*/, 'a ; b;c'), "\n";
my @s = ("b", "a"); my @t = sort(@s); print "@t @s\n";
print "last: ", (1, 2, 3)[1], " ", (split /-/, 'x-y-z')[-1], "\n";
$w[5] = 'far'; print scalar(@w), "\n";
my @copy = @w; $copy[0] = 'new'; print "$w[0]\n";
''',
'patterns': r'''
my $s = "file.name.tex";
print "1\n" if $s =~ /\.tex$/; print "2\n" unless $s =~ /pdf/; print "3\n" if $s !~ /^x/;
if ($s =~ /^(.*)\.(\w+)$/) { print "$1 $2\n"; }
(my $t = $s) =~ s/\.tex$/.pdf/; print "$t $s\n";
$s =~ s/\./-/g; print "$s\n";
my $u = $s =~ s/-/+/r; print "$u $s\n";
my ($base, $ext) = "a/b/c.txt" =~ m{([^/]+)\.(\w+)$}; print "$base $ext\n";
$_ = "topic x"; print "topic\n" if /topic/; s/x/y/; print "$_\n";
my $str = "a1b22c333"; my @nums = $str =~ /(\d+)/g; print "@nums\n";
$str =~ s/(\d)/<$1>/g; print "$str\n";
print "ci\n" if "HeLLo" =~ /hello/i;
my $v = "x.y"; print "quoted\n" if "x.y" =~ /^\Q$v\E$/ ;
$str = "path/to/file"; $str =~ s!/!\\!g; print "$str\n";
$str =~ tr/a-z/A-Z/; print "$str\n";
print join('|', "k=v; k2=v2" =~ /(\w+)=(\w+)/g), "\n";
print "alt\n" if "foobar" =~ /^(?:foo|bar)+$/;
print "neg\n" if "foobaz" =~ /foo(?!bar)/;
my $c = ($str =~ s/P/Q/g); print "$c\n";
my $r = "2024-01-02"; if (my ($y, $m, $d) = $r =~ /^(\d+)-(\d+)-(\d+)$/) { print "$d.$m.$y\n"; }
print "greedy: $1\n" if "aabbb" =~ /(a+?b*)/;
''',
'functions': r'''
sub add { my ($x, $y) = @_; return $x + $y; }
sub noret { my $z = shift; $z * 2 }
sub early { my $v = shift; return 'neg' if $v < 0; if ($v == 0) { return 'zero'; } else { return 'pos'; } }
sub lst { return (1, 2, 3); }
sub defaults { my ($a1, $b1) = @_; $b1 = 'dflt' unless defined $b1; $a1 ||= 'none'; return "$a1/$b1"; }
print add(2, 3), " ", noret(4), " ", early(-1), early(0), early(1), " ", &add(1, 1), "\n";
my @r = lst(); my $r = (lst())[0]; print "@r $r ", scalar(@r), "\n";
print defaults(), " ", defaults('q'), " ", defaults('q', 'w'), "\n";
our $global = 'g'; sub show { return $global; } sub hide { local $global = 'l'; return show(); } print hide(), show(), "\n";
my $f = sub { return "anon"; };
sub rec { my $n = shift; return $n <= 1 ? 1 : $n * rec($n - 1); } print rec(5), "\n";
sub many { my $sum = 0; $sum += $_ foreach @_; return $sum; } print many(1, 2, 3), "\n";
{ my $inner = 'scoped'; print "$inner\n"; }
my $inner = 'outer'; { my $inner = 'in'; } print "$inner\n";
do { print "do block\n"; };
print "tern: ", (1 ? 'a' : 'b'), (0 ? 'a' : 1 ? 'c' : 'd'), "\n";
print "ok\n" if not 0 and 1; print "or\n" if 0 or 1;
my $w = 0; $w = 1 if $w == 0; $w ||= 9; $w &&= 7; print "$w\n"; my $un; $un //= 'set'; print "$un\n";
''',
'files': r'''
use File::Basename; use Cwd;
print basename('/a/b/c.tex'), " ", dirname('/a/b/c.tex'), " ", basename('/a/b/c.tex', '.tex'), " ", dirname('c.tex'), " ", dirname('/c'), " ", basename('/a/b/'), " ", dirname('/a/b/'), "\n";
my ($n, $p, $s) = fileparse('/a/b/c.tex', '.tex'); print "$n $p $s\n";
($n, $p, $s) = fileparse('x/y.tar.gz', '\.[^\.]*'); print "$n $p $s\n";
($n, $p) = fileparse('plain'); print "$n $p\n";
print -e 'a.tex' ? 'there' : 'not', -e 'zz' ? 'there' : 'not', -d '.' ? 'dir' : 'not', -f 'a.tex' ? 'file' : 'not', -s 'a.tex', "\n";
open(my $fh, '>', 'out.txt') or die "no: $!"; print $fh "one\ntwo\n"; print {$fh} "three\n"; printf $fh "%03d\n", 4; close($fh);
open($fh, '<', 'out.txt'); while (my $l = <$fh>) { chomp $l; print "[$l]"; } close $fh; print "\n";
open(FH, "out.txt"); my @lines = <FH>; close(FH); print scalar(@lines), $lines[1];
open(FH, ">>out.txt"); print FH "more\n"; close FH;
{ local $/; open($fh, '<', 'out.txt'); my $all = <$fh>; close $fh; print length($all), "\n"; }
if (open(my $g, '<', 'missing.txt')) { print "opened\n"; } else { print "failed: $!\n"; }
print join(',', glob('*.tex')), " ", join(',', glob("{a,zz}.tex nope")), "\n";
mkdir 'd1'; print -d 'd1' ? 1 : 0; rename('out.txt', 'd1/out.txt'); print -e 'd1/out.txt' ? 1 : 0; unlink 'd1/out.txt'; rmdir 'd1'; print -e 'd1' ? 1 : 0, "\n";
my $out = `echo hi`; print $out; my @o = `printf 'a\nb\n'`; print scalar(@o), "\n";
my $st = system("exit 3"); print $st, " ", $? >> 8, "\n"; print system('true'), "\n"; system('echo', 'direct', '$HOME', '*'); system("echo shell; echo two");
print basename(getcwd()), "\n";
$ENV{FOO} = 'bar'; system('echo $FOO'); delete $ENV{FOO}; print exists $ENV{FOO} ? 1 : 0, "\n";
{ local $ENV{BAR} = 'x'; system('echo $BAR'); } system('echo "[$BAR]"');
print "$^O\n"; print STDERR "to err\n"; warn "warned\n";
''',
'latexmk': r'''
$pdflatex = "pdflatex -shell-escape %O %S"; $pdflatex =~ s/pdflatex/pdflatex -x/; print "$pdflatex\n";
set_tex_cmds('-synctex=1 %O %S'); print "$pdflatex | $lualatex | $xelatex\n"; set_tex_cmds('%C-dev %O %S'); print "$latex\n";
add_cus_dep('a', 'b', 0, 'f'); add_cus_dep('c', 'd', 1, 'g'); remove_cus_dep('a', 'b'); print "@cus_dep_list\n"; show_cus_dep();
push @generated_exts, 'x', 'y'; print "@generated_exts\n"; $clean_ext .= " z %R-blx.bib"; print "$clean_ext\n";
print "$silent|$pdf_mode|$max_repeat|$bibtex_use|$out_dir|$aux_dir|$view|$go_mode|$recorder\n";
ensure_path('TEXINPUTS', 'one'); ensure_path('TEXINPUTS', 'two', 'one'); print "$ENV{TEXINPUTS}\n";
print "$my_name $My_name $version_num\n"; print "@default_files|@ARGV|$ARGV[-1]\n";
print "$dvips|$ps2pdf|$dvipdf|$makeindex|$bibtex|$biber|$xdvipdfmx\n"; print "$pdf_previewer|$dvi_previewer\n";
@default_files = ('q.tex'); $default_files[1] = 'r.tex'; print "@default_files\n";
add_hook('compile_begin', 'hh'); sub hh { return 0; }
print "$cleanup_mode $landscape_mode $always_view_file_via_temporary $pdf_update_method $dvi_update_signal\n";
@file_not_found = (@file_not_found, 'x (.*)'); print scalar(@file_not_found), "\n";
END { print "the end $?\n"; }
END { print "before\n"; }
''',
}


class Run:
    """A run of latexmk, with these variables in its environment."""
    def __init__(self, *args, **env):
        self.args, self.env = args, env


class Watch:
    """A run with -pvc, during which these files are written one after the other."""
    def __init__(self, args, changes):
        self.args, self.changes = args, changes


class Write:
    def __init__(self, name, text):
        self.name, self.text = name, text


class Remove:
    def __init__(self, *names):
        self.names = names


def cases():
    """name, files, steps, and options for the comparison"""
    R, W, D = Run, Write, Remove
    plain = {'a.tex': doc('Hello.')}
    yield 'plain dvi', plain, [R('a'), R('a'), R('a.tex'), R('-g', 'a'), R('-c', 'a'), R('a'), R('-C', 'a')]
    yield 'plain pdf', plain, [R('-pdf', 'a'), R('-pdf', 'a'), W('a.tex', doc('Changed.')), R('-pdf', 'a'), R('-c'), R('-pdf'), R('-C')]
    for way in ('-xelatex', '-pdfxe', '-lualatex', '-pdflua', '-pdfdvi', '-ps', '-dvilua', '-xdv', '-latex', '-hnt'):
        yield 'way ' + way, plain, [R(way, 'a'), R(way, 'a'), R('-c', way, 'a'), R('-C', way, 'a')]
    yield 'two ways', plain, [R('-dvi', '-pdfdvi', 'a'), R('-ps', '-pdf-', 'a'), R('-ps', '-pdfdvi', 'a'), R('-pdf', '-ps', 'a')]
    yield 'silent', plain, [R('-silent', '-pdf', 'a'), R('-silent', '-pdf', 'a'), R('-quiet', '-g', '-pdf', 'a'), R('-silent', '-C')]
    yield 'sections', {'a.tex': SECTIONS}, [R('-pdf', 'a'), R('-pdf', 'a'), W('a.tex', SECTIONS.replace('{A}', '{Aa}')), R('-pdf', 'a'), R('-pdf', '-gt', 'a'), R('-pdf', '-gg', 'a')]
    yield 'bibtex', {'a.tex': CITING, 'refs.bib': BIB}, [
        R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985') + '\n'), R('-pdf', 'a'),
        W('a.tex', CITING.replace('Text', 'More \\cite{lamport}')), R('-pdf', 'a'), W('a.tex', CITING.replace('knuth', 'nobody')), R('-pdf', 'a'), R('-pdf', 'a'),
        R('-bibtex', '-c', 'a'), R('-pdf', 'a'), R('-C', '-bibtex', 'a')]
    yield 'bibtex missing bib', {'a.tex': CITING}, [R('-pdf', 'a'), R('-pdf', 'a'), R('-bibtex', '-pdf', 'a'), W('refs.bib', BIB), R('-pdf', 'a'), D('refs.bib'), R('-pdf', 'a'), R('-bibtex-cond1', '-C', 'a')]
    yield 'bibtex off', {'a.tex': CITING, 'refs.bib': BIB}, [R('-bibtex-', '-pdf', 'a'), R('-pdf', 'a'), R('-nobibtex', '-g', '-pdf', 'a')]
    yield 'bibtex error', {'a.tex': CITING, 'refs.bib': BIB.replace('title={The', 'title={{The')}, [R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB), R('-pdf', 'a')]
    yield 'bibtex style', {'a.tex': CITING.replace('{plain}', '{nostyle}'), 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'biber', {'a.tex': BIBLATEX % 'biber', 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', 'a'), R('-pdf', '-silent', '-g', 'a'), D('refs.bib'), R('-pdf', 'a'), R('-C', 'a')]
    yield 'biber missing entry', {'a.tex': (BIBLATEX % 'biber').replace('knuth', 'nobody'), 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'biblatex bibtex', {'a.tex': BIBLATEX % 'bibtex', 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', 'a'), R('-c', 'a')]
    yield 'index', {'a.tex': INDEXED}, [R('-pdf', 'a'), R('-pdf', 'a'), W('a.tex', INDEXED.replace('{one}', '{none}')), R('-pdf', 'a'), R('-silent', '-g', '-pdf', 'a'), R('-c', 'a')]
    yield 'index error', {'a.tex': INDEXED.replace('{one}', '{a!b!c!d!e}')}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'index outdir', {'a.tex': INDEXED}, [R('-pdf', '-outdir=out', 'a'), R('-pdf', '-outdir=out', 'a'), R('-C', '-outdir=out', 'a')]
    yield 'error', {'a.tex': doc('\\undefined')}, [
        R('-pdf', '-interaction=nonstopmode', 'a'), R('-pdf', 'a'), R('-pdf', '-f', '-interaction=nonstopmode', 'a'), R('-f', '-pdf', 'a'), W('a.tex', doc('Good.')), R('-pdf', 'a')]
    yield 'error halt', {'a.tex': doc('\\undefined')}, [R('-pdf', '-halt-on-error', '-file-line-error', 'a'), R('-pdf', '-halt-on-error', 'a'), R('-pdf', '-silent', 'a')]
    yield 'error later', {'a.tex': SECTIONS}, [R('-pdf', 'a'), W('a.tex', SECTIONS.replace('See', '\\oops See')), R('-pdf', '-interaction=nonstopmode', 'a'), W('a.tex', SECTIONS), R('-pdf', 'a')]
    yield 'include', {'a.tex': doc('\\include{one}\\include{sub/two}\\input{three}'), 'one.tex': 'One\n', 'sub/two.tex': 'Two\n', 'three.tex': 'Three\n'}, [
        R('-pdf', 'a'), R('-pdf', 'a'), W('sub/two.tex', 'Other\n'), R('-pdf', 'a'), D('three.tex'), R('-pdf', '-interaction=nonstopmode', 'a'), R('-C')]
    yield 'include outdir', {'a.tex': doc('\\include{one}\\include{sub/two}'), 'one.tex': 'One\n', 'sub/two.tex': 'Two\n'}, [
        R('-pdf', '-outdir=out', '-interaction=nonstopmode', 'a'), R('-pdf', '-outdir=out', 'a'), R('-c', '-outdir=out', 'a'), R('-C', '-outdir=out', 'a')]
    yield 'missing input', {'a.tex': doc('\\input{lost}')}, [R('-pdf', '-interaction=nonstopmode', 'a'), W('lost.tex', 'Found.'), R('-pdf', 'a')]
    yield 'missing package', {'a.tex': doc('Hi', '\\usepackage{lost}')}, [R('-pdf', '-interaction=nonstopmode', 'a'), W('lost.sty', '\\relax'), R('-pdf', 'a'), W('lost.sty', '\\relax\\relax'), R('-pdf', 'a')]
    yield 'missing figure', {'a.tex': doc('\\includegraphics{pic}', '\\usepackage{graphicx}')}, [R('-pdf', '-interaction=nonstopmode', 'a'), R('-pdf', '-interaction=nonstopmode', 'a')]
    yield 'eps figure', {'a.tex': doc('\\includegraphics{pic}', '\\usepackage{graphicx}'), 'pic.eps': EPS}, [R('-dvi', 'a'), R('-ps', 'a'), W('pic.eps', EPS.replace('20 20 l', '10 20 l')), R('-ps', 'a')]
    yield 'make', {'a.tex': doc('\\input{made}'), 'makefile': 'made.tex: src\n\tcp src made.tex\n', 'src': 'Made.\n'}, [
        R('-pdf', '-use-make', '-interaction=nonstopmode', 'a'), R('-pdf', '-use-make', 'a'), R('-pdf', '-use-make-', 'a')]
    yield 'mpost', {'a.tex': doc('\\includegraphics{fig.1}', '\\usepackage{graphicx}\\DeclareGraphicsRule{*}{mps}{*}{}'), 'fig.mp': MP % 10, '.latexmkrc': MP_RULE}, [
        R('-pdf', '-interaction=nonstopmode', 'a'), R('-pdf', 'a'), W('fig.mp', MP % 15), R('-pdf', 'a'), D('fig.mp'), R('-pdf', 'a'), R('-C')]
    yield 'glossaries', {'a.tex': doc('\\gls{tex} \\acrshort{ab}\\printglossaries', '\\usepackage[acronym]{glossaries}\\makeglossaries\\newglossaryentry{tex}{name=TeX,description=x}\\newacronym{ab}{AB}{A B}'), '.latexmkrc': GLOSSARY_RC}, [
        R('-pdf', 'a'), R('-pdf', 'a'), R('-pdf', '-outdir=out', 'a'), R('-silent', '-g', '-pdf', 'a'), R('-c', 'a')]
    yield 'nomencl', {'a.tex': doc('$x$\\nomenclature{$x$}{thing}\\printnomenclature', '\\usepackage{nomencl}\\makenomenclature'), 'latexmkrc': r"""
@cus_dep_list = (@cus_dep_list, "nlo nls 0 makenlo2nls");
sub makenlo2nls { system("makeindex -s nomencl.ist -o \"$_[0].nls\" \"$_[0].nlo\""); }
"""}, [R('-pdf', 'a'), R('-pdf', 'a')]
    for name, args in (('outdir', ['-outdir=out']), ('auxdir', ['-auxdir=aux']), ('both', ['-auxdir=aux', '-outdir=out']), ('out2', ['-out2dir=final']), ('deep', ['-outdir=x/y/z']),
                       ('no emulation', ['-emulate-aux-dir-', '-auxdir=aux', '-outdir=out'])):
        yield 'dirs ' + name, {'a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', *args, 'a'), R('-pdf', *args, 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', *args, 'a'), R('-c', *args, 'a'), R('-C', *args, 'a')]
    yield 'dirs blocked', {'a.tex': doc('x'), 'out': 'file'}, [R('-pdf', '-outdir=out', 'a')]
    yield 'dirs report', {'a.tex': doc('x')}, [R('-pdf', '-dir-report', '-auxdir=aux', 'a'), R('-dir-report-only', '-outdir=o', 'a')]
    yield 'cd', {'sub/a.tex': CITING, 'sub/refs.bib': BIB, 'sub/b.tex': doc('b')}, [R('-cd', '-pdf', 'sub/a'), R('-cd', '-pdf', 'sub/a.tex', 'sub/b.tex'), R('-cd', '-silent', '-pdf', '-outdir=o', 'sub/b'), R('-cd', '-C', 'sub/a')]
    yield 'no cd', {'sub/a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', 'sub/a'), R('-pdf', 'sub/a')]
    yield 'several', {'a.tex': doc('a'), 'b.tex': doc('\\undefined'), 'c.tex': doc('c')}, [R('-pdf', '-interaction=nonstopmode'), R('-pdf'), R('-pdf', '-f', '-interaction=nonstopmode', 'c', 'b'), R('-c'), R('-C')]
    yield 'jobname', {'a.tex': CITING, 'refs.bib': BIB, 'b.tex': doc('b')}, [R('-pdf', '-jobname=job', 'a'), R('-pdf', '-jobname=x-%A', 'a', 'b'), R('-pdf', '-jobname=x', 'a', 'b'), R('-jobname=%B', 'a'), R('-C', '-jobname=job', 'a')]
    yield 'spaces', {'my file.tex': CITING, 'refs.bib': BIB}, [R('-pdf', 'my file'), R('-pdf', 'my file.tex'), R('-c', 'my file')]
    yield 'bad names', {'a.tex': doc('a')}, [R('a$b'), R('nope'), R('-cd', 'nope'), R('-f', '-interaction=nonstopmode', 'nope'), R('"a"'), R('"a'), R('&a')]
    yield 'bad options', {'a.tex': doc('a')}, [R('-foo', 'a'), R('-pv', '-p', 'a'), R('-print=x', 'a'), R('-output-format=x', 'a'), R('-deps-escape=x', 'a'), R('-pvc', 'a', 'b'), R('-r', 'none', 'a'), R('-parallel=x', 'a')]
    yield 'nothing there', {}, [R(), R('-pdf'), R('-pvc'), R('-v'), R('-help'), R('--version')]
    yield 'undefined refs', {'a.tex': doc('\\ref{x} \\cite{y} \\ref{z}\\label{d}\\label{d}')}, [R('-pdf', 'a'), R('-pdf', 'a'), R('-Werror', '-g', '-pdf', 'a'), R('-logfilewarnings-', '-g', '-pdf', 'a')]
    yield 'many warnings', {'a.tex': doc(' '.join('\\ref{x%d}' % i for i in range(12)))}, [R('-pdf', 'a')]
    yield 'never settles', {'a.tex': doc('\\newwrite\\w\\immediate\\openin\\w=n.dat \\newcount\\n \\n=0 \\ifeof\\w\\else\\read\\w to\\x \\n=\\x\\fi\\closein\\w \\advance\\n by 1 '
                                         '\\immediate\\openout\\w=n.dat \\immediate\\write\\w{\\the\\n}\\immediate\\closeout\\w \\label{l\\the\\n}\\the\\n')}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'reports', {'a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', '-deps', 'a'), R('-pdf', '-deps', '-MP', 'a'), R('-pdf', '-deps-out=d.mk', 'a'), R('-M', '-MF', 'e.mk', '-pdf', 'a'), R('-pdf', '-rules', 'a'), R('-pdf', '-g', '-rules', 'a')]
    yield 'time', {'a.tex': doc('a'), 'b.tex': doc('b')}, [R('-pdf', '-time', 'a'), R('-pdf', '-time', 'a', 'b')]
    yield 'passed options', {'a.tex': doc('a')}, [R('-pdf', '-synctex=1', '-shell-escape', '-file-line-error', '-interaction=nonstopmode', 'a'), R('-C', 'a'), R('--pdf', '--synctex=-1', 'a'), R('-latexoption=-draftmode', '-pdf', 'a')]
    yield 'pretex', {'a.tex': doc('\\ifdefined\\zz yes\\fi')}, [R('-pdf', '-usepretex=\\def\\zz{}', 'a'), R('-pdf', '-pretex=\\def\\zz{}', '-usepretex', '-g', 'a')]
    yield 'commands', {'a.tex': doc('a')}, [R('-pdf', '-pdflatex=pdflatex -interaction=batchmode', 'a'), R('-pdf', '-g', '-pdflatex=nosuchprogram %O %S', 'a'), R('-pdf', '-g', '-pdflatex=false', 'a'), R('-pdf', '-g', '-pdflatex=echo hi; pdflatex %O %S', 'a')]
    yield 'pdflatex makes dvi', {'a.tex': doc('a', '\\pdfoutput=0')}, [R('-pdf', 'a'), R('-pdf', 'a'), R('-ps', 'a')]
    yield 'latex makes pdf', {'a.tex': doc('a', '\\pdfoutput=1')}, [R('-pdfdvi', 'a'), R('-dvi', 'a'), R('-pdf', 'a')]
    yield 'print and view', {'a.tex': doc('a'), 'latexmkrc': "$pdf_previewer = 'echo VIEW %O %S';\n$lpr_pdf='echo PRINT %S';\n"}, [R('-pdf', '-p', 'a'), R('-dvi', '-print=dvi', 'a'), R('-pdf', '-view=none', '-pv', 'a')]
    yield 'config', {'a.tex': doc('a'), 'latexmkrc': r"""# usual things
$pdf_mode = 1;        # tex -> pdf
$pdflatex = 'pdflatex -interaction=nonstopmode -synctex=1 %O %S';
@default_files = ('a.tex');
$out_dir = 'build';
$aux_dir = "$out_dir/aux";
$clean_ext = 'synctex.gz nav snm';
$ENV{'TZ'} = 'UTC';
ensure_path('TEXINPUTS', './tex//');
$bibtex_use = 2;
1;
"""}, [R(), R(), R('-c'), R('-e', '$out_dir="o"', '-g'), R('-e', '$pdflatex=~s/nonstop/batch/', '-g'), R('-norc', 'a'), R('-r', 'latexmkrc', '-C')]
    yield 'config hooks', {'a.tex': doc('a'), 'latexmkrc': r"""
$pdf_mode = 1;
$compiling_cmd = 'echo compiling %D';
$success_cmd = 'echo success';
$failure_cmd = 'echo failure %R';
$warning_cmd = "echo warning";
"""}, [R('a'), R('a'), W('a.tex', doc('\\ref{q}')), R('a'), W('a.tex', doc('\\undefined')), R('-interaction=nonstopmode', 'a')]
    yield 'config internal', {'a.tex': CITING, 'refs.bib': BIB, 'latexmkrc': r"""
$pdf_mode = 1;
$pdflatex = 'internal mylatex %R %O %S';
sub mylatex {
    my ($root, @args) = @_;
    print "ROOT $root\n";
    return system 'pdflatex', @args;
}
END { }
""".replace('END { }\n', '')}, [R('a'), R('a')]
    yield 'filters', {'a.tex': doc('a'), 'latexmkrc': "$ps_filter = 'cat';\n$dvi_filter='cat %S > %D';\n"}, [R('-ps', 'a'), R('-ps', 'a'), R('-C')]
    for name, text in PERL.items():
        yield 'perl ' + name, {'a.tex': doc('a'), 'latexmkrc': text}, [R('-pdf', 'a'), R('-v')]
    yield 'hand-over', {'a.tex': doc('a'), 'latexmkrc': 'my $r = { a => 1 }; my @x = map { $_ * 2 } ($r->{a}, 2); print "@x\\n"; $pdf_mode = 1;'}, [R('a'), R('-c', 'a')], True
    yield 'hand-over options', {'a.tex': doc('a')}, [R('-commands'), R('-showextraoptions'), R('-MF')], True
    yield 'not found', {'a.tex': doc('a'), 'latexmkrc': "$success_cmd = 'nosuchprogram x'; add_cus_dep('x', 'tex', 0, 'f'); sub f { system('nosuch', $_[0]); warn 'hm'; return 1; }\n$pdf_mode = 1;\n",
                         'b.tex': doc('\\input{c}'), 'c.x': 'c'}, [R('a'), R('-interaction=nonstopmode', 'b')]
    yield 'rc places', {'a.tex': doc('a'), '../home/.latexmkrc': "print \"home rc $rc_path\\n\"; $pdf_mode = 1;\n", '../home/.config/latexmk/latexmkrc': 'print "xdg\\n";', 'latexmkrc': 'print "first\\n";', '.latexmkrc': 'print "dot\\n";',
                        '../sys': 'print "system\\n";', 'x.rc': 'print "extra\\n"; $silent = 1;', 'dir/x': ''}, [
        R('a'), D('../home/.latexmkrc'), R('a'), D('.latexmkrc'), R('a'), R('-norc', '-g', 'a'), R('-r', 'x.rc', '-pdf', 'a'), R('-norc', '-r', 'x.rc', 'a'), R('-r', 'dir', 'a'), R('a', LATEXMKRCSYS='../sys'), R('a', XDG_CONFIG_HOME='.')]
    yield 'rc error', {'a.tex': doc('a'), 'latexmkrc': 'print "one\\n";\n$pdf_mode = ;\n'}, [R('a'), R('-c')], True
    yield 'rc dies', {'a.tex': doc('a'), 'latexmkrc': 'print "one\\n"; $pdf_mode = 1;\ndie "no such luck\\n" if $pdf_mode;\n'}, [R('a')], True
    yield 'rc false', {'a.tex': doc('a'), 'latexmkrc': '$pdf_mode = 1;\n0;\n'}, [R('a')]
    yield '-e', {'a.tex': doc('a'), 'latexmkrc': '$pdf_mode = 5;'}, [R('-e', '$pdf_mode = 1', '-e', 'print "$pdf_mode\\n"; $silent = 1;', 'a'), R('-e', '@default_files = ("a");$clean_ext="log"', '-pdf', '-c'), R('-e', '$pdf_mode=', 'a')], True
    yield 'placeholders', {'sub/a.tex': doc('a'), 'latexmkrc': r"""$pdf_mode = 1;
$pdflatex = "echo A=%A B=%B D=%D O=%O P=%P R=%R S=%S T=%T U=%U V=%V Y=%Y Z=%Z %%; pdflatex %O %P";
$pre_tex_code = '\def\zz{1}';
$out_dir = 'out'; $aux_dir = 'aux';
"""}, [R('sub/a'), R('-cd', 'sub/a'), R('-emulate-aux-dir', '-g', 'sub/a')]
    yield 'success', {'a.tex': doc('a \\ref{x}'), 'b.tex': doc('\\undefined'), 'latexmkrc': r"""$pdf_mode = 1; $pdflatex = 'pdflatex -interaction=nonstopmode %O %S';
$compiling_cmd = 'echo compiling %S'; $success_cmd = 'echo good %D'; $failure_cmd = 'echo bad %T'; $warning_cmd = 'internal warned %S'; $warnings_as_errors = 0;
sub warned { print "warned (@_)\n"; return 0; }
END { print "last words, $?\n"; }
"""}, [R('a'), R('b'), R('a'), Watch(('-view=none', 'a'), [W('a.tex', doc('better')), W('a.tex', doc('\\undefined')), W('a.tex', doc('good again'))])]
    yield 'watch', {'a.tex': CITING, 'refs.bib': BIB}, [Watch(('-pdf', '-view=none', '-interaction=nonstopmode', 'a'), [W('refs.bib', BIB.replace('1984', '1985')), W('a.tex', doc('\\input{gone}')), W('gone.tex', 'x')]), Watch(('-pdf', '-silent', '-pvc', '-view=none', 'a'), [])]
    yield 'watch previewer', {'a.tex': doc('a'), 'latexmkrc': "$pdf_previewer = 'echo VIEW %O %S';\n$pdf_update_method = 4; $pdf_update_command = 'echo UPDATE %S';\n"}, [Watch(('-pdf', 'a'), [W('a.tex', doc('b'))])]
    yield 'watch, stops alone', {'a.tex': doc('a')}, [R('-pdf', '-pvc', '-view=none', '-pvctimeout', '-pvctimeoutmins=0.03', 'a')]
    yield 'converted figures', {'a.tex': doc('\\includegraphics{pic}\\includegraphics{asy}\\includegraphics{q.pdf}', '\\usepackage{graphicx}'), 'pic.src': 'pic\\bye\n', 'asy.asy': 'x', 'q.eps': EPS, 'latexmkrc': r"""
$pdf_mode = 1;
add_cus_dep( 'src', 'pdf', 0, 'src2pdf' );
add_cus_dep("asy", "pdf", 1, "asy");
add_cus_dep('eps', 'pdf', 0, 'cus_dep_eps');
sub src2pdf { my $b = shift @_; rdb_add_generated("$b.tmp"); system("cp $b.src $b.tmp") and return 1; return system("pdftex -interaction=batchmode -jobname='$b' '$b.tmp'"); }
sub asy {
  my ($base) = @_;
  if (!-e "$base.asy") { warn "no $base"; return 1 }
  rdb_ensure_file($rule, 'pic.src');
  open(my $out, '>', "$base.log2") or die "cannot: $!";
  open(my $in, '<', 'pic.src');
  while (<$in>) { s/pic/asy/g; print $out $_; }
  close $in; close($out);
  return system("cp", "pic.pdf", "$base.pdf");
}
sub cus_dep_eps { return Run_subst("cp pic.pdf %D"); }
"""}, [R('-interaction=nonstopmode', 'a'), R('a'), W('pic.src', 'other pic\\bye\n'), R('a'), R('-c'), R('-C')]
    yield 'dependency fails', {'a.tex': doc('\\input{c}'), 'c.x': 'c', 'latexmkrc': "$pdf_mode = 1;\nadd_cus_dep('x', 'tex', 0, 'f'); sub f { my $r = system('false'); return $r >> 8; }\n"}, [
        R('-interaction=nonstopmode', 'a'), R('-f', '-interaction=nonstopmode', 'a'), R('a'), W('latexmkrc', "$pdf_mode = 1;\nadd_cus_dep('x', 'tex', 1, 'f'); sub f { return system(\"cp $_[0].x $_[0].tex\"); }\n"), R('a'), D('c.x'), R('a')]
    yield 'old files', {'a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', 'a'), D('a.fdb_latexmk'), R('-pdf', 'a'), D('a.aux'), R('-pdf', 'a'), W('a.fdb_latexmk', 'junk\n'), R('-pdf', 'a'), W('a.fdb_latexmk', '# Fdb version 3\n'), R('-pdf', 'a'), R('-CF', '-pdf', 'a')]
    yield 'deleted results', {'a.tex': SECTIONS}, [R('-pdf', 'a'), D('a.pdf'), R('-pdf', 'a'), D('a.toc'), R('-pdf', 'a'), D('a.log'), R('-pdf', 'a'), D('a.tex'), R('-pdf', 'a')]


def options():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('-k', default='', help='only cases with this in their name')
    p.add_argument('-v', action='store_true', help='show differences')
    p.add_argument('--keep', help='leave the projects in this directory')
    p.add_argument('--bin', default='latexmk', help='directory in texlive-release/bin with the new program')
    p.add_argument('--list', action='store_true')
    return p.parse_args()


def environment(side, where, home, scripts):
    first = {'old': OFFICIAL, 'new': os.path.join(BIN, where)}[side]
    env = {'PATH': ':'.join([first, OFFICIAL, '/usr/bin', '/bin', '/usr/sbin', '/sbin']), 'HOME': home, 'USER': os.environ.get('USER', 'me'), 'TMPDIR': home, 'LANG': 'en_US.UTF-8',
           'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'TEXMFVAR': os.path.join(home, 'var'), 'TEXMFHOME': os.path.join(home, 'texmf'), 'TEXMFCONFIG': os.path.join(home, 'conf'),
           'TEXMFCACHE': os.path.join(ROOT, 'build/instant/latexmk/cache')}
    if side == 'new' and not scripts:
        env['TEXMFSCRIPTS'] = '/nowhere'
    return env


def normal(data, top):
    """Without what differs between any two runs."""
    data = data.replace(b'/private' + top.encode(), b'TOP').replace(top.encode(), b'TOP')
    data = re.sub(BIN.encode() + rb'/[\w-]+/', b'BIN/', data)
    data = data.replace(SCRIPT.encode(), b'BIN/latexmk')
    data = re.sub(rb'(?<![\w.])1[6-9]\d{8}(\.\d+)?', b'TIME', data)
    data = re.sub(rb'/ID ?\[.*?\]', b'/ID', data, flags=re.S)
    data = re.sub(rb'(time|Processing time|invoked rules|other|clock time|processing time) = -?[\d.]+', rb'\1 = N', data)
    data = re.sub(rb'(#latexmk-\S*?-)\w{4}', rb'\1XXXX', data)
    data = re.sub(rb'(?m)^(DEBUG|INFO) - .*?(biber-darwin|This is Biber|Logfile)', rb'\2', data)
    data = re.sub(rb'(?m)(^|(?<=Biber warning: ))\[\d+\] (\w+\.(pm|pl|exe)|Biber|main|biber-darwin):\d+> ', rb'', data)
    data = re.sub(rb'=== \w{3} \w{3} \d\d?, \d{4}, [\d:]+', b'=== DATE', data)
    # Biber says these in any order
    data = re.sub(rb'(?m)(^INFO - Overriding locale .*\n){2,}', lambda m: b''.join(sorted(m[0].splitlines(True))), data)
    data = re.sub(rb'(?m)biber_tmp_\w+|/par-\w+/\S*', b'TMP', data)
    return re.sub(rb"(?m)^(===Rules:\n)((?:Rule '.*\n|  .*\n)*)", sorted_rules, data)


def sorted_rules(m):
    """The list for -rules, which the original gives in the order of Perl's hashes."""
    rules = []
    for block in re.split(rb"(?m)^(?=Rule ')", m[2])[1:]:
        head, made = block.split(b'  and generates:\n')
        rules.append(head + b'  and generates:\n' + b''.join(sorted(made.splitlines(True))))
    return m[1] + b''.join(sorted(rules))


def everything(d, top):
    files = {}
    for at, dirs, names in os.walk(d):
        for n in dirs:
            files[os.path.relpath(os.path.join(at, n), d) + '/'] = b''
        for n in names:
            p = os.path.join(at, n)
            with open(p, 'rb') as f:
                data = f.read()
                files[os.path.relpath(p, d)] = normal(gzip.decompress(data) if n.endswith('.gz') else data, top)
    return files


def watch(s, d, env, joined):
    """Runs with -pvc, makes each change when it waits, and ends it with ctrl/C."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen(['latexmk', '-pvc', *s.args], cwd=d, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out if joined else err, start_new_session=True, executable=os.path.join(env['PATH'].split(':')[0], 'latexmk'))
        text = lambda f: os.pread(f.fileno(), 1 << 24, 0)
        end = time.time() + 120
        for i in range(len(s.changes) + 1):
            while (text(out) + text(err)).count(b'=== Watching for updated files') <= i and p.poll() is None and time.time() < end:
                time.sleep(0.05)
            # a time of change of its own, also for programs that see whole seconds only
            time.sleep(1.2)
            if i < len(s.changes) and p.poll() is None:
                with open(os.path.join(d, s.changes[i].name), 'w') as f:
                    f.write(s.changes[i].text)
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGINT)
        try:
            p.wait(20)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        return p.returncode, text(out), text(err)


def play(side, top, files, steps, joined, where, scripts=False):
    """Goes through the steps; gives for each what came out."""
    base = os.path.join(top, side)
    d, home = os.path.join(base, 'w'), os.path.join(base, 'home')
    os.makedirs(home)
    os.mkdir(d)
    for name, text in files.items():
        p = os.path.join(d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(text)
    env = environment(side, where, home, scripts)
    results = []
    for s in steps:
        if isinstance(s, Write):
            with open(os.path.join(d, s.name), 'w') as f:
                f.write(s.text)
        elif isinstance(s, Remove):
            for n in s.names:
                if os.path.exists(os.path.join(d, n)):
                    os.remove(os.path.join(d, n))
        elif isinstance(s, Watch):
            code, out, err = watch(s, d, env, joined)
            # the previewer starts while latexmk goes on
            out, err = (re.sub(rb"(?m)^(DETACHING: |VIEW ).*\n", b'', x) for x in (out, err))
            results.append(('-pvc ' + ' '.join(s.args), code, normal(out, base), normal(err, base), everything(d, base)))
        else:
            try:
                p = subprocess.run(['latexmk', *s.args], cwd=d, env=dict(env, **s.env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if joined else subprocess.PIPE, timeout=240, executable=os.path.join(env['PATH'].split(':')[0], 'latexmk'))
                results.append((' '.join(s.args), p.returncode, normal(p.stdout, base), normal(p.stderr or b'', base), everything(d, base)))
            except subprocess.TimeoutExpired:
                results.append((' '.join(s.args), 'timeout', b'', b'', {}))
    return results


def differences(old, new, show):
    found = []
    for i, (a, b) in enumerate(zip(old, new)):
        bad = []
        if a[1] != b[1]:
            bad.append('exit status %s, not %s' % (b[1], a[1]))
        for what, x, y in [('stdout', a[2], b[2]), ('stderr', a[3], b[3])] + [(n, a[4].get(n), b[4].get(n)) for n in sorted(a[4].keys() | b[4].keys())]:
            if x == y:
                continue
            if x is None or y is None:
                bad.append('%s is %s' % (what, 'missing' if y is None else 'too much'))
                continue
            bad.append(what)
            if show:
                bad += ['    ' + l for l in list(difflib.unified_diff(x.decode('utf-8', 'replace').splitlines(), y.decode('utf-8', 'replace').splitlines(), 'old', 'new', lineterm='', n=2))[2:60]]
        if bad:
            found.append('  step %d: latexmk %s' % (i + 1, a[0]))
            found += ['    ' + x for x in bad]
    return found


def check(case, o):
    name, files, steps = case[:3]
    scripts = len(case) > 3 and case[3]
    found = []
    for joined in (True, False):
        top = os.path.realpath(tempfile.mkdtemp())
        try:
            old, new = (play(side, top, files, steps, joined, o.bin, scripts) for side in ('old', 'new'))
            found += differences(old, new, o.v)
        finally:
            if o.keep:
                to = os.path.join(o.keep, re.sub(r'\W+', '_', name) + ('_joined' if joined else ''))
                shutil.rmtree(to, ignore_errors=True)
                shutil.copytree(top, to, symlinks=True)
            shutil.rmtree(top)
        if found:
            break
    return name, sum(isinstance(s, (Run, Watch)) for s in steps), found


def main():
    o = options()
    todo = [c for c in cases() if o.k in c[0]]
    if o.list:
        return print('\n'.join(c[0] for c in todo))
    began = time.time()
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
        results = list(pool.map(lambda c: check(c, o), todo))
    for name, _, found in results:
        if found:
            print('%s\n%s' % (name, '\n'.join(found)))
    good = [r for r in results if not r[2]]
    print('latexmk: %d of %d cases are the same (%d runs in each of two ways), %.0f s' % (len(good), len(results), sum(r[1] for r in results), time.time() - began))
    return len(good) != len(results)


if __name__ == '__main__':
    sys.exit(main())
