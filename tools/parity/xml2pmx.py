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
