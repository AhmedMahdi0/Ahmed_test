#!/usr/bin/env python3
"""Count lines, words and spoken length of Shorts scripts.

Usage:
    python3 count_words.py ideas.md           # a document with one or more scripts
    python3 count_words.py - < script.txt     # or read from standard input
    python3 count_words.py script.md --seconds 45   # another length: 45 or 90 (61 is the default)
    python3 count_words.py script.md --wpm 140      # another language: give its speaking pace in words a minute

What counts as a script: the first run of numbered lines ("1. ...", "2. ...") under each heading. A blank line ends
a script line, so notes written after line 9 are not counted. Sections whose heading starts with "Check", "Sources",
"Notes" or "Alternative" are skipped, and so is any later numbered list under the same heading.

Text in [square brackets] is an aside for the on-screen character: it is reported separately and is not counted as
narration. A number written in digits with four or more digits (a year, a large figure) counts as two spoken words.

For every script it prints the number of lines, the word count and an estimate of the spoken length at a brisk
storyteller's pace (about 178 words a minute, plus a quarter of a second for every written pause "..."), then says
whether it fits the format: 9 lines, 165 to 190 words, 58 to 66 seconds, no line over 30 words, line 1 at most 28.
With --seconds the targets move with the length: 45 seconds is 7 lines and 120 to 140 words, 90 seconds is 13 lines
and 245 to 280 words.

The word limits are for English. With --wpm the script is judged by its nine lines and its seconds only, at the pace
you give (roughly 140 for languages with long words such as Russian or German, 150 to 160 for Spanish or French).
"""
import re
import sys

WPM = 178.0            # measured on finished films of this format, pauses tightened
PAUSE = 0.25           # seconds added per written pause ("...")
LINES = 9
WORDS = (165, 190)
SECONDS = (58, 66)
LINE_MAX = 30
HOOK_MAX = 28          # line 1: the first sentence has to land in the first five seconds

NUMBERED = re.compile(r'^\s*(\d{1,2})[.)]\s+(.*\S)\s*$')
HEADING = re.compile(r'^\s*#{1,4}\s+(.*\S)\s*$')
SKIP = re.compile(r'^(check|sources?|notes?|alternative|what each|what the|contents)\b', re.I)
WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿĀ-žА-Яа-яЁё0-9]+(?:[’'\-.,][A-Za-zÀ-ÖØ-öø-ÿĀ-žА-Яа-яЁё0-9]+)*")
ASIDE = re.compile(r'\[[^\]]*\]')


def words(text):
    n = 0
    for w in WORD.findall(text):
        digits = sum(ch.isdigit() for ch in w)
        n += 2 if digits >= 4 and digits >= len(w) - 2 else 1     # "1954" is said as two words, "31,720" as more than one
    return n


def parse(text):
    """-> list of (title, [line, ...])"""
    scripts = []
    title, lines, state = None, [], 'open'     # open: waiting for line 1; in: inside the script; done: this heading's script is closed

    def close():
        nonlocal lines
        if lines:
            scripts.append((title or 'Script %d' % (len(scripts) + 1), lines))
        lines = []

    for raw in text.splitlines():
        h = HEADING.match(raw)
        if h:
            close()
            title = h.group(1).strip()
            state = 'skip' if SKIP.match(re.sub(r'^\d+[.)]\s*', '', title)) else 'open'
            continue
        if state == 'skip':
            continue
        m = NUMBERED.match(raw)
        if m and state in ('open', 'in'):
            n = int(m.group(1))
            if state == 'open' and n != 1:
                continue
            if state == 'in' and n != len(lines) + 1:      # numbering restarted or jumped: the script is over
                close(); state = 'done'
                continue
            lines.append(m.group(2)); state = 'in'; wrapped = True
            continue
        if state == 'in':
            if not raw.strip():
                wrapped = False                               # a blank line: the next plain paragraph is not part of the line
            elif wrapped and raw[:1] in (' ', '\t'):
                lines[-1] += ' ' + raw.strip()                # an indented continuation of the same line
            elif not NUMBERED.match(raw):
                close(); state = 'done'                       # plain text right after the list ends the script
    close()
    return scripts


def targets(seconds):
    """-> (lines, (min words, max words), (min seconds, max seconds)) for a script of that length"""
    if seconds == 61:
        return LINES, WORDS, SECONDS
    if seconds == 45:
        return 7, (120, 140), (42, 50)
    if seconds == 90:
        return 13, (245, 280), (87, 95)
    return max(3, round(seconds / 6.8)), (int(round(seconds * 2.7)), int(round(seconds * 3.12))), (seconds - 3, seconds + 5)


def report(title, lines, wpm=None, seconds=61):
    LINES, WORDS, SECONDS = targets(seconds)
    spoken = [ASIDE.sub(' ', x) for x in lines]
    asides = sum(words(' '.join(ASIDE.findall(x))) for x in lines)
    n = sum(words(x) for x in spoken)
    pauses = sum(x.count('...') + x.count('…') for x in spoken)
    secs = n / (wpm or WPM) * 60 + pauses * PAUSE
    k = (wpm / WPM) if wpm else 1.0                  # line limits scale with the pace of the language
    notes = []
    if len(lines) != LINES:
        notes.append('%d lines, the format is %d' % (len(lines), LINES))
    if not wpm and n < WORDS[0]:
        notes.append('%d words short of %d' % (WORDS[0] - n, WORDS[0]))
    elif not wpm and n > WORDS[1]:
        notes.append('%d words over %d' % (n - WORDS[1], WORDS[1]))
    if (wpm or WORDS[0] <= n <= WORDS[1]) and not SECONDS[0] <= round(secs) <= SECONDS[1]:
        notes.append('about %d seconds: aim for %d to %d (%s)' % (round(secs), SECONDS[0], SECONDS[1], 'cut words' if secs > SECONDS[1] else 'add a beat'))
    if spoken and words(spoken[0]) > round(HOOK_MAX * k):
        notes.append('line 1 is %d words: the hook is at most %d' % (words(spoken[0]), round(HOOK_MAX * k)))
    long_lines = [str(i + 1) for i, x in enumerate(spoken) if words(x) > round(LINE_MAX * k)]
    if long_lines:
        notes.append('line %s runs over %d words: split the thought or cut' % (', '.join(long_lines), round(LINE_MAX * k)))
    print('%s' % title)
    print('  %d lines, %d words, about %d seconds read aloud%s' % (len(lines), n, round(secs), (' (+%d words of asides)' % asides) if asides else ''))
    print('  per line: %s' % ' '.join(str(words(x)) for x in spoken))
    print('  %s' % ('OK' if not notes else 'CHECK: ' + '; '.join(notes)))
    return not notes


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    seconds = 61
    if '--seconds' in sys.argv:
        i = sys.argv.index('--seconds')
        try:
            seconds = int(float(sys.argv[i + 1]))
        except (IndexError, ValueError):
            print('--seconds needs a number, for example --seconds 45')
            return 2
        del sys.argv[i:i + 2]
        if not 20 <= seconds <= 180:
            print('--seconds should be between 20 and 180')
            return 2
    wpm = None
    if '--wpm' in sys.argv:
        i = sys.argv.index('--wpm')
        try:
            wpm = float(sys.argv[i + 1])
        except (IndexError, ValueError):
            print('--wpm needs a number, for example --wpm 140')
            return 2
        del sys.argv[i:i + 2]
        if not 80 <= wpm <= 260:
            print('--wpm should be a speaking pace between 80 and 260 words a minute')
            return 2
    text = sys.stdin.read() if sys.argv[1] == '-' else open(sys.argv[1], encoding='utf-8').read()
    scripts = parse(text)
    if not scripts:
        print('No numbered script lines found. Write each script as lines numbered 1. to 9.')
        return 1
    ok = [report(t, ls, wpm, seconds) for t, ls in scripts]
    print('\n%d of %d scripts fit the format.' % (sum(ok), len(ok)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
