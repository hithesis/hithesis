"""Compare complete example PDFs and reject new or more frequent diagnostics."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('compatibility', ROOT / 'tests/compatibility.py')
compatibility = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compatibility)


DIAGNOSTIC = re.compile(r'^(?:LaTeX(?: Font)? Warning:|(?:Package|Class) \S+ Warning:|'
    r'Missing character:|(?:Over|Under)full \\[hv]box)')


def warning_counts(path):
    """Keep message contents/counts; normalize only wrapping and source line numbers."""
    lines = path.read_text(errors='replace').splitlines()
    result = Counter()
    position = 0
    while position < len(lines):
        line = lines[position]
        position += 1
        if not DIAGNOSTIC.match(line):
            continue
        message = [line.strip()]
        if line.startswith('Missing character:'):
            while not message[-1].endswith('!') and position < len(lines):
                if not lines[position].strip() or DIAGNOSTIC.match(lines[position]):
                    break
                message.append(lines[position].strip())
                position += 1
        elif not line.startswith(('Overfull ', 'Underfull ')):
            while position < len(lines) and lines[position].strip():
                if DIAGNOSTIC.match(lines[position]):
                    break
                message.append(lines[position].strip())
                position += 1
        text = ' '.join(message)
        text = re.sub(r'\b((?:input )?line) \d+\b', r'\1 <line>', text)
        text = re.sub(r'\blines \d+--\d+\b', 'lines <range>', text)
        result[text] += 1
    return result


def build_example(folder, job):
    with (folder / 'regression-build.log').open('w') as output:
        subprocess.run(['latexmk', '-g', '-xelatex', '-interaction=nonstopmode',
            '-halt-on-error', job + '.tex'], cwd=folder, stdout=output,
            stderr=subprocess.STDOUT, check=True, timeout=180)


def graduate_reference(old, folder):
    """Render the approved wording with the old Harbin layout, keeping the original intact."""
    shutil.copytree(old, folder, ignore=shutil.ignore_patterns(
        '*.aux', '*.log', '*.fls', '*.fdb_latexmk', '*.synctex.gz'))
    main = folder / 'thesis.tex'
    main.write_text(main.read_text().replace('campus=shenzhen', 'campus=harbin'))
    # The old class hides the doctoral second line for full-time students.
    # Enable it for the outer cover alone. All typography stays in the old runtime.
    with (folder / 'front/cover.tex').open('a') as cover:
        cover.write(r"""
\cstudenttype{学术学位论文}
\makeatletter
\def\hit@csubjecttitle{学科}
\def\hit@ccosupervisortitle{行业导师}
% Section 2.4 of both graduate guides uses the same Chinese heading.
\ifhit@english\else
\def\hit@publication@ctitle{攻读\hit@cxuewei 学位期间发表的成果}
\fi
% Appendix 1 of the graduate thesis writing guide.
\def\hit@declaretext{本人郑重声明：此处所提交的学位论文《\hit@ctitle》，是本人在导师指导下，在哈尔滨工业大学攻读学位期间独立进行学术研究工作或专业实践工作所取得的成果，且学位论文中除已标注引用文献、资料的部分外不包含他人完成或已发表的成果。对本学位论文的学术研究工作或专业实践工作做出重要贡献的个人和集体，均已在文中以明确方式注明。}
\def\hit@authorizationtext{学位论文是研究生在哈尔滨工业大学攻读学位期间完成的成果，知识产权归属哈尔滨工业大学。学位论文的使用权限如下：
\par
（1）学校可以采用影印、缩印或其他复制手段保存研究生上交的学位论文，并向国家图书馆报送学位论文；（2）学校可以将学位论文部分或全部内容编入有关数据库进行检索和提供相应阅览服务；（3）研究生毕业后发表与此学位论文内容相关的学术论文和其他成果时，应征得导师同意，且第一署名单位为哈尔滨工业大学。
\par
保密学位论文在保密期内遵守有关保密规定，解密后适用于此使用权限规定。
\par
本人知悉学位论文的使用权限，并将遵守有关规定。}
\let\OriginalFirstPage\hit@first@titlepage
\def\hit@first@titlepage{\hit@fulltimefalse\OriginalFirstPage\hit@fulltimetrue}
\makeatother
""")
    build_example(folder, 'thesis')
    return compatibility.signature(folder / 'thesis.pdf', require_targets=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    results = []
    work = Path(tempfile.mkdtemp(prefix='example-regression-', dir=ROOT / 'build'))
    # Docker creates it as root; the artifact uploader runs as the host user.
    work.chmod(0o755)
    for family, job in (('hitbook/chinese', 'thesis'), ('hitbook/english', 'thesis'),
                       ('hitart/reports', 'report'), ('hitart/reportplus', 'report')):
        phase = 'baseline'
        result = dict(case=family)
        old = args.baseline / 'examples' / family
        current = ROOT / 'examples' / family
        new = work / family
        try:
            build_example(old, job)
            phase = 'candidate'
            assert (current / (job + '.pdf')).exists(), 'Run make compile-examples first'
            # Migrate only the retired field in the candidate copy of the old book.
            shutil.copytree(old, new, ignore=shutil.ignore_patterns(
                '*.aux', '*.log', '*.fls', '*.fdb_latexmk', '*.synctex.gz'))
            if job == 'thesis':
                cover = new / 'front/cover.tex'
                source, count = re.subn(r'(?m)^  cstudenttype=\{[^}]*\},.*\n', '', cover.read_text())
                assert count == 1
                cover.write_text(source)
            for pattern in ('*.cls', '*.cfg', '*.sty', '*.bst', '*.ist', '*.eps'):
                for path in ROOT.glob(pattern):
                    shutil.copy2(path, new / path.name)
            build_example(new, job)
            old_warnings = warning_counts(old / (job + '.log'))
            new_warnings = warning_counts(new / (job + '.log'))
            introduced = new_warnings - old_warnings
            result.update(baseline_warnings=dict(old_warnings),
                candidate_warnings=dict(new_warnings), new_warnings=dict(introduced))
            assert not introduced, ('New or more frequent diagnostics', dict(introduced))
            before = compatibility.signature(old / (job + '.pdf'), require_targets=False)
            after = compatibility.signature(new / (job + '.pdf'), require_targets=False)
            assert len(before[0]) == len(after[0]), ('Page count changed', len(before[0]), len(after[0]))
            expected = graduate_reference(old, work / 'reference' / family) if job == 'thesis' else before
            assert len(expected[0]) == len(after[0]), 'Reference page count changed'
            different = [i + 1 for i, (a, b) in enumerate(zip(expected[0], after[0])) if a != b]
            if different:
                page = different[0] - 1
                a, b = expected[0][page], after[0][page]
                index = next((i for i, (x, y) in enumerate(zip(a[0], b[0])) if x != y), min(len(a[0]), len(b[0])))
                print('First page difference:', dict(page=page + 1,
                    baseline_text=a[0][max(0, index - 100):index + 300],
                    candidate_text=b[0][max(0, index - 100):index + 300]), flush=True)
            assert not different, ('Changed text/character boxes on pages', different)
            # A shorter TOC heading also shortens its clickable rectangle.
            # Require the reference geometry and preserve every original destination.
            assert expected[1] == after[1], 'Links or destinations differ from reference'
            assert [(p, *dest) for p, _, *dest in before[1]] == [(p, *dest) for p, _, *dest in after[1]], \
                'Link targets changed'
            result.update(status='PASS', pages=len(after[0]), links=len(after[1]),
                candidate_document=str(new / (job + '.pdf')),
                current_examples_pages=len(compatibility.signature(current / (job + '.pdf'), require_targets=False)[0]),
                baseline_unresolved_links=sum(link[4] == 'UNRESOLVED' for link in before[1]))
        except Exception as error:
            result.update(status='BLOCKED_BASELINE' if phase == 'baseline' else 'FAIL',
                phase=phase, error=str(error))
        results.append(result)
        print({key: value for key, value in result.items()
            if key not in ('baseline_warnings', 'candidate_warnings')}, flush=True)
    destination = ROOT / 'build/example-regression.json'
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    raise SystemExit(any(r['status'] != 'PASS' for r in results))


if __name__ == '__main__':
    main()
