"""Parity suite for xml2pmx."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/xml2pmx/xml2pmx-src/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


SIMPLE_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 2.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="2.0">
  <work>
    <work-title>Mini Piece</work-title>
  </work>
  <identification>
    <creator type="composer">Test Composer</creator>
  </identification>
  <part-list>
    <score-part id="P1">
      <part-name>Violin</part-name>
      <score-instrument id="P1-I1">
        <instrument-name>Violin</instrument-name>
      </score-instrument>
    </score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key>
          <fifths>1</fifths>
        </key>
        <time>
          <beats>4</beats>
          <beat-type>4</beat-type>
        </time>
        <clef>
          <sign>G</sign>
          <line>2</line>
        </clef>
      </attributes>
      <note>
        <pitch>
          <step>C</step>
          <octave>4</octave>
        </pitch>
        <duration>4</duration>
        <voice>1</voice>
        <type>quarter</type>
        <stem>up</stem>
      </note>
      <note>
        <pitch>
          <step>D</step>
          <octave>4</octave>
        </pitch>
        <duration>4</duration>
        <voice>1</voice>
        <type>quarter</type>
        <stem>up</stem>
      </note>
      <note>
        <pitch>
          <step>E</step>
          <octave>4</octave>
        </pitch>
        <duration>8</duration>
        <voice>1</voice>
        <type>half</type>
        <stem>up</stem>
      </note>
    </measure>
  </part>
</score-partwise>
"""


HEAD = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "x">
<score-partwise version="2.0">
<work><work-number>12</work-number><work-title>A &amp; B_c^2</work-title></work>
<identification><creator type="composer">J. S. B.</creator><creator type="lyricist">\u00e9</creator>
<encoding><software>Prog v1</software><encoding-date>2020-01-01</encoding-date></encoding></identification>
<part-list>
"""
FIRST = ('<attributes><divisions>8</divisions><key><fifths>%d</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time>'
         '<clef><sign>%s</sign><line>%d</line></clef></attributes>')
KINDS = {1: '32nd', 2: '16th', 4: 'eighth', 8: 'quarter', 16: 'half', 32: 'whole'}


def note(pitch, dur, more='', voice=1, front='', after=''):
    """A note such as `c4`, a rest `r` or a note of a chord `+c4`."""
    tone = pitch.lstrip('+')
    what = '<rest/>' if tone == 'r' else '<pitch><step>%s</step><octave>%s</octave></pitch>' % (tone[0].upper(), tone[1:])
    lasts = '' if dur is None else '<duration>%d</duration>' % dur
    kind = KINDS.get(dur, KINDS.get((dur or 0) * 2 // 3, 'eighth'))
    return ('<note>\n%s%s%s\n%s\n<voice>%d</voice>\n<type>%s</type>\n%s%s</note>\n' %
            (front, '<chord/>' if pitch[0] == '+' else '', what, lasts, voice, kind, more,
             '<notations>%s</notations>' % after if after else ''))


def tune(text, voice=1):
    """Notes given as `c4/8`."""
    return ''.join(note(t.split('/')[0], int(t.split('/')[1]), voice=voice) for t in text.split())


def score(*parts):
    """A score of parts, each a list of measures."""
    out = HEAD
    for i in range(1, len(parts) + 1):
        out += ('<score-part id="P%d"><part-name>n</part-name><score-instrument id="P%d-I1"><instrument-name>Violin</instrument-name>'
                '</score-instrument></score-part>\n' % (i, i))
    out += '</part-list>\n'
    for i, part in enumerate(parts, 1):
        out += '<part id="P%d">\n' % i
        for m, body in enumerate(part, 1):
            out += '<measure number="%d">\n%s</measure>\n' % (m, body)
        out += '</part>\n'
    return (out + '</score-partwise>\n').replace('><', '>\n<')


def back(n):
    return '<backup><duration>%d</duration></backup>\n' % n


def told(what, tail=''):
    return '<direction placement="above"><direction-type>%s</direction-type>%s</direction>\n' % (what, tail)


def damaged():
    """Scores with what the original does or reports in its own way."""
    G = FIRST % (0, 'G', 2)
    F = FIRST % (-2, 'F', 4)
    whole = tune('c5/8 d5/8 e5/8 f5/8')
    yield 'two-parts', [[G + whole, whole], [F + tune('c3/32'), tune('g3/16 c3/16')]], 'p'
    yield 'voices', [[G + whole + back(32) + tune('e4/12 g4/4 r/8 c4/8', 2), whole + back(32) + tune('c4/32', 2)]], 'l'
    yield 'chords-dots', [[G + tune('c4/12 +e4/12 +g4/12 d4/4 b4/1 a4/1 r/14')]], 'x'
    yield 'forward', [[G + tune('c4/8') + '<forward><duration>12</duration><voice>1</voice></forward>\n' + tune('c4/12')]], 'g'
    yield 'gap', [[G + whole + back(32) + tune('e4/8', 2) + back(8) + '<forward><duration>16</duration></forward>\n' + tune('g4/8', 2)]], ''
    yield 'grace', [[G + note('d5', None, front='<grace/>') + note('e5', None, front='<grace slash="yes"/>') + whole]], ''
    third = '<time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification>'
    yield 'tuplet', [[G + ''.join(note(p, 5, third, after='<tuplet type="%s"/>' % t if t else '')
                                  for p, t in (('c4', 'start'), ('r', ''), ('e4', 'stop'))) + tune('c4/16')]], ''
    tie = '<tied type="%s"/>'
    yield 'ties-slurs', [[G + note('c4', 16, after=tie % 'start' + '<slur number="1" type="start" placement="above"/>') +
                          note('c4', 16, after=tie % 'stop' + tie % 'start'),
                          note('c4', 32, after=tie % 'stop' + '<slur number="1" type="stop"/>')]], ''
    yield 'ties-all-taken', [[G + ''.join(note('c4', 2, after=tie % 'start') for _ in range(16))] * 2], ''
    yield 'tie-other-staff', [[G + whole + back(32) + note('c4', 32, after=tie % 'stop', voice=2)]], ''
    marks = ('<articulations><staccato/><accent/></articulations>', '<fermata type="inverted"/>',
             '<ornaments><trill-mark/></ornaments>', '<arpeggiate/>')
    yield 'marks', [[G + ''.join(note('c5', 8, after=m) for m in marks)]], ''
    yield 'directions', [[G + told('<dynamics><mf/></dynamics>') + whole + told('<words>rit. \u00e9</words>') + whole,
                          told('<wedge type="crescendo"/>') + whole + told('<wedge type="stop"/>')]], ''
    yield 'direction-at-end', [[G + whole + told('<dynamics><p/></dynamics>')]], ''
    yield 'direction-staff', [[G + told('<rehearsal>A1</rehearsal>', '<staff>3</staff>') + whole]], ''
    verse = '<lyric number="1"><syllabic>%s</syllabic><text>%s</text></lyric>'
    yield 'lyrics', [[G + note('c4', 16, verse % ('begin', 'Glo_')) + note('d4', 16, verse % ('end', 'ri\u00e9'))]], 'l'
    yield 'bars', [[G + '<barline location="left"><repeat direction="forward"/></barline>\n' + whole,
                    whole + '<barline location="right"><ending number="1" type="stop"/><repeat direction="backward"/></barline>\n']], ''
    meter = '<attributes><key><fifths>3</fifths></key><time><beats>3</beats><beat-type>8</beat-type></time><clef><sign>C</sign><line>3</line></clef></attributes>\n'
    yield 'changes', [[G + whole, meter + tune('c4/4 d4/4 e4/4')]], ''
    yield 'pickup', [[G + tune('c4/8'), whole]], ''
    yield 'unpitched', [[G + tune('c5/8') + note('+g5', 8, front='<unpitched>') + tune('c5/24')]], ''
    yield 'number-too-long', [[G + tune('c4/100000 d4/8')]], ''
    yield 'no-divisions', [[G.replace('8', '0', 1) + whole]], ''
    yield 'long-type', [[G + whole.replace('quarter', 'quarter' * 3)]], ''


def cases():
    tel = read(os.path.join(TESTS, 'Telemann.xml'))
    yield 'noargs', {}, [], {}
    yield 'opt-help', {}, ['--help'], {}
    yield 'opt-h', {}, ['-h'], {}
    yield 'opt-version', {}, ['--version'], {}
    yield 'opt-v', {}, ['-v'], {}
    yield 'one-arg', {}, ['onlyone.xml'], {}
    yield 'missing-in', {}, ['missing.xml', 'out.pmx'], {}
    yield 'upstream-telemann', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx'], {}
    yield 'upstream-telemann-d', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx', 'd'], {}
    yield 'upstream-telemann-v', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx', 'v'], {}
    yield 'upstream-telemann-a', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx', 'a'], {}
    yield 'upstream-telemann-s', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx', 's'], {}
    yield 'upstream-telemann-t', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx', 't'], {}
    yield 'upstream-telemann-upto5', {'Telemann.xml': tel}, ['Telemann.xml', 'Telemann.pmx', 'n', '5'], {}
    yield 'simple', {'simple.xml': SIMPLE_XML}, ['simple.xml', 'simple.pmx'], {}
    for name, parts, opts in damaged():
        yield 'score-' + name, {'a.xml': score(*parts).encode()}, ['a.xml', 'b.pmx'] + ([opts] if opts else []), {}
    one = SIMPLE_XML
    yield 'latin1', {'a.xml': one.encode().replace(b'Mini', b'M\xefni')}, ['a.xml', 'b.pmx'], {}
    yield 'cut-short', {'a.xml': one[:1200]}, ['a.xml', 'b.pmx'], {}
    yield 'crlf', {'a.xml': one.replace('\n', '\r\n')}, ['a.xml', 'b.pmx'], {}
    yield 'long-tag', {'a.xml': one.replace('<stem>', '<stem x="%s">' % ('y' * 300), 1)}, ['a.xml', 'b.pmx'], {}
    yield 'empty', {'a.xml': ''}, ['a.xml', 'b.pmx'], {}
    yield 'long-name', {'a.xml': one}, ['a.xml', 'b' * 140], {}
    yield 'long-name-prep', {'a.xml': one}, ['a.xml', 'b' * 70], {}
    yield 'no-folder', {'a.xml': one}, ['a.xml', 'none/b.pmx'], {}
    yield 'unknown-options', {'a.xml': one}, ['a.xml', 'b.pmx', 'qz\u00e9'], {}
    yield 'dashes', {'a.xml': one}, ['a.xml', '--', 'b.pmx'], {}
    yield 'opt-prefix', {}, ['--he'], {}
    yield 'opt-value', {}, ['--version=2'], {}
    yield 'opt-unknown', {}, ['a.xml', '-x'], {}
