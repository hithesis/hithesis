"""Compile graduate covers and check the Chinese and English degree fields."""
import argparse
import os
from pathlib import Path
import subprocess
import unicodedata

import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
SOURCE = r"""\documentclass[fontset=fandol,library=true,OPTIONS]{hithesisbook}
\hitsetup{ctitle={学位封面测试},ctitlecover={学位封面测试},etitle={Cover Test},
  cauthor={测试作者},eauthor={Test Author},csupervisor={张三教授},esupervisor={Prof. Zhang},
  caffil={计算学部},eaffil={Faculty of Computing},cxueke={工学},exueke={Engineering},
  cdate={2026-06},edate={2026-06},FIELDS}
\begin{document}\frontmatter
\begin{cabstract}中文摘要。\end{cabstract}
\begin{eabstract}English abstract.\end{eabstract}
\makecover\tableofcontents
\mainmatter\chapter{正文测试}[Body]正文第一页。\clearpage 正文第二页。
\backmatter\authorization\end{document}
"""


def compact(text):
    return ''.join(unicodedata.normalize('NFC', text).split()).replace('’', "'")


def compile_case(work, name, options, fields='', error=None):
    folder = work / name
    folder.mkdir(parents=True, exist_ok=True)
    source = SOURCE.replace('OPTIONS', options).replace('FIELDS', fields)
    (folder / 'main.tex').write_text(source, encoding='utf-8')
    env = os.environ | {'TEXINPUTS': f'.:{ROOT}:', 'TEXMFLOCAL': str(ROOT / 'build/dependencies/texmf')}
    with (folder / 'build.log').open('w') as output:
        for _ in range(2):
            result = subprocess.run(['xelatex', '-halt-on-error', '-interaction=nonstopmode', 'main.tex'],
                                    cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=120)
            log = (folder / 'main.log').read_text()
            if error:
                assert result.returncode and error in log, (name, error)
                print(name, 'rejected as expected')
                return
            assert result.returncode == 0, (name, folder / 'build.log')
    for diagnostic in ('Missing character:', 'Token not allowed in a PDF string',
                       'Unused global option', 'undefined references'):
        assert diagnostic not in log, (name, diagnostic)
    if 'type=postdoc' not in options:
        assert 'Overfull ' not in log, name
    pages = []
    with pdfium.PdfDocument(folder / 'main.pdf') as pdf:
        for page in pdf:
            text = page.get_textpage()
            pages.append(compact(text.get_text_range()))
            text.close()
            page.close()
    return pages


def check_degree(work, name, options, level, professional):
    chinese, english = ('硕士', 'Master') if level == 'master' else ('博士', 'Doctor')
    fields = ('csubject={电子信息},esubject={Electronic Information},'
              'ccosupervisor={李四},ecosupervisor={Li Si}' if professional else
              'csubject={计算机科学与技术},esubject={Computer Science and Technology}')
    pages = compile_case(work, name, options + ',type=' + level, fields)
    outer, inner, english_page = pages[:3]
    line = '专业' if professional else '学术'
    assert chinese + '学位论文（' + line + '学位论文）' in outer, (name, outer)
    assert '学科或类别' not in inner and '()' not in english_page, name
    if professional:
        assert '申请学位：专业学位' + chinese + '类别：电子信息' in inner, (name, inner)
        assert 'IndustrySupervisor:LiSi' in english_page and '行业导师：李四' in inner
        expected = "ProfessionalMaster'sDegree" if level == 'master' and 'campus=shenzhen' in options else 'Professional' + english
        assert 'Appliedfor:' + expected + 'Specialty:ElectronicInformation' in english_page, (name, english_page)
        assert 'Engineering' not in english_page and '工学' not in inner
        assert '专业学位' + chinese + '学位论文' not in ''.join(pages)
    else:
        assert '申请学位：工学' + chinese + '学科：计算机科学与技术' in inner, (name, inner)
        assert english + 'ofEngineering' in english_page and 'ComputerScienceandTechnology' in english_page
        assert '行业导师' not in inner and 'IndustrySupervisor' not in english_page
    assert 'Dissertation' in english_page, name
    if 'language=english' not in options:
        header = '哈尔滨工业大学' + chinese + '学位论文'
        assert any(page.startswith(header) and '正文第二页' in page for page in pages), name
    print(name, 'PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / 'build/graduate')
    work = parser.parse_args().work.resolve()
    for level in ('master', 'doctor'):
        check_degree(work, level + '-default', 'campus=harbin', level, False)
        check_degree(work, level + '-academic', 'degreetype=academic,fulltime=false', level, False)
        check_degree(work, level + '-professional', 'degreetype=professional', level, True)
        for campus in ('shenzhen', 'weihai'):
            check_degree(work, campus + '-' + level, f'campus={campus},degreetype=professional', level, True)
    check_degree(work, 'english', 'campus=shenzhen,language=english,degreetype=professional', 'master', True)
    for mode in ('true', 'false'):
        name = 'fulltime-' + mode
        pages = compile_case(work, name, f'type=master,degreetype=professional,fulltime={mode}',
                             'estudenttype={Part-time},csubject={电子信息},esubject={Electronic Information}')
        assert '（专业学位论文）' in pages[0], name
        assert ('(Part-time)' in pages[2]) == (mode == 'false'), (name, pages[2])
        print(name, 'PASS')
    for level in ('bachelor', 'postdoc'):
        options = 'type=' + level
        original = compile_case(work, level, options)
        selected = compile_case(work, level + '-ignored', options + ',degreetype=professional')
        assert selected == original and '（专业学位' not in ''.join(selected), level
        # The existing postdoc cover has a fixed-width table. Check its diagnostics too.
        def overfull(case):
            return [s for s in (work / case / 'main.log').read_text().splitlines() if s.startswith('Overfull ')]
        assert overfull(level) == overfull(level + '-ignored')
        print(level, 'unchanged')
    compile_case(work, 'invalid-degree', 'type=master,degreetype=invalid', error='degreetype')
    compile_case(work, 'retired-field', 'type=master', 'cstudenttype={自定义}', error='hit/cstudenttype')


if __name__ == '__main__':
    main()
