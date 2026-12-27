#!/bin/bash
# Makes the formats of the programs here, so that they can be used like any others:  export PATH=.../texlive-release/bin/new:$PATH
# The programs find them by a texmf.cnf in their own directory; the formats of the official programs stay as they are.
# (fmtutil does not do: it runs the official programs.)
# usage: formats.sh [DIR [FORMAT...]]   DIR is one in texlive-release/bin, `new` if none is given; all of fmtutil.cnf if no format is named
# TEXLIVE=... names another installation, with a folder DIR of its own in bin
cd "$(dirname "$0")/.." || exit; rel=${TEXLIVE:-$PWD/texlive-release}; dir=$rel/bin/${1:-new}; shift
cat > "$dir/texmf.cnf" <<'C'
% read before that of the installation: formats that were made by the programs here
TEXFORMATS = $TEXMFDOTDIR;$SELFAUTOLOC/formats{/$engine,};$TEXMF/web2c{/$engine,}
MFBASES = $TEXMFDOTDIR;$SELFAUTOLOC/formats{/$engine,};$TEXMF/web2c{/$engine,}
C
export PATH=$dir:$rel/bin/universal-darwin:/usr/bin:/bin
unset TEXFORMATS MFBASES TEXINPUTS
work=$(mktemp -d "$dir/formats.XXXXXX") || exit
make_one() {        # format, engine, file of hyphenation patterns, arguments
    f=$1 e=$2; shift 3
    d=$work/$e-$f; mkdir "$d" && cd "$d" || return
    if "$dir/$e" -ini -jobname="$f" -progname="$f" "$@" < /dev/null > out 2>&1; then
        [ "$e" = mf-nowin ] && e=metafont
        mkdir -p "$dir/formats/$e" && mv "$f".fmt "$f".base "$dir/formats/$e/" 2>/dev/null
        [ -e "$dir/formats/$e/$f.fmt" ] || [ -e "$dir/formats/$e/$f.base" ] && { echo "$e/$f"; return; }
    fi
    echo "$e/$f: failed, with this at the end:"; tail -5 out
}
want=" $* "
grep -v '^#' "$rel/texmf-dist/web2c/fmtutil.cnf" | {
    set -f          # the names of files begin with *
    while read -r f e rest; do
        if [ -z "$e" ] || [ ! -e "$dir/$e" ] || { [ "$want" != "  " ] && [ "${want#* "$f" }" = "$want" ]; }; then continue; fi
        # shellcheck disable=SC2086
        make_one "$f" "$e" $rest &
    done
    wait
}
rm -r "$work"
