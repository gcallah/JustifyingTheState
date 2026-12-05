#!/usr/bin/env python3
"""
Report which authors are missing a file in one part of the submission
package (e.g. ./abstracts), and flag files there that match no author.

USAGE: missing.py [--exempt EXEMPT_FILE] AUTHOR_FILE DIR_TO_CHECK [EXT]

AUTHOR_FILE has one author key per line.  An author has the part if
DIR_TO_CHECK contains <key>.<EXT> (EXT defaults to md).

EXEMPT_FILE lists authors who don't need certain parts, one author per
line, followed by the names of the directories they're exempt from:

    # editors write the introduction, not a chapter of their own
    callahan  chapters abstracts keywords

Blank lines and text after '#' are ignored.  A part is matched by the
last component of DIR_TO_CHECK, so './abstracts' matches 'abstracts'.
"""
import argparse
import os

DEF_EXT = 'md'


def read_authors(filenm: str) -> list:
    with open(filenm, encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip()]


def read_exemptions(filenm: str) -> dict:
    """Return {author: set of part names that author doesn't need}."""
    exempt = {}
    if not filenm:
        return exempt
    with open(filenm, encoding='utf-8') as f:
        for line in f:
            fields = line.split('#', 1)[0].split()
            if fields:
                exempt.setdefault(fields[0], set()).update(fields[1:])
    return exempt


def part_name(dir_to_check: str) -> str:
    return os.path.basename(os.path.normpath(dir_to_check))


def check(authors: list, exempt: dict, dir_to_check: str, ext: str):
    part = part_name(dir_to_check)
    found = set()
    for file in sorted(os.listdir(dir_to_check)):
        stripped = file.removesuffix(f'.{ext}')
        if stripped in authors and stripped != file:
            found.add(stripped)
        elif '~' not in file and file != '.DS_Store':
            print(f'Possible extra file: {file}')

    missing = 0
    for author in authors:
        if author in found or part in exempt.get(author, ()):
            continue
        missing += 1
        print(f'{author} is missing in {dir_to_check}')
    if missing == 0:
        print(f'All accounted for in {dir_to_check}, captain!')
    print('\n===================\n')


def main():
    parser = argparse.ArgumentParser(
        description='Report authors missing a file in a submission part.')
    parser.add_argument('--exempt', metavar='EXEMPT_FILE',
                        help='authors and the parts they do not need')
    parser.add_argument('author_file')
    parser.add_argument('dir_to_check')
    parser.add_argument('ext', nargs='?', default=DEF_EXT)
    args = parser.parse_args()

    authors = read_authors(args.author_file)
    exempt = read_exemptions(args.exempt)
    for author in exempt:
        if author not in authors:
            print(f'WARNING: {author} in {args.exempt} is not in '
                  f'{args.author_file}')
    check(authors, exempt, args.dir_to_check, args.ext)


if __name__ == '__main__':
    main()
