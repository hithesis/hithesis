"""Check graduate thesis and practice report covers, headings and declarations."""
import argparse
import os
from pathlib import Path
import subprocess
import unicodedata

import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter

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
\backmatter BACKMATTER\end{document}
"""


def compact(text):
    return ''.join(unicodedata.normalize('NFC', text).split()).replace('’', "'")


def compile_case(work, name, options, fields='', error=None, backmatter=r'\authorization'):
    folder = work / name
    folder.mkdir(parents=True, exist_ok=True)
    source = SOURCE.replace('OPTIONS', options).replace('FIELDS', fields).replace('BACKMATTER', backmatter)
    (folder / 'main.tex').write_text(source, encoding='utf-8')
    env = os.environ | {'TEXINPUTS': f'.:{ROOT}:', 'TEXMFLOCAL': str(ROOT / 'build/dependencies/texmf')}
    with (folder / 'build.log').open('w') as output:
        for _ in range(2):
            result = subprocess.run(['xelatex', '-halt-on-error', '-interaction=nonstopmode', 'main.tex'],
                                    cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=120)
            log = (folder / 'main.log').read_text()
            if error:
                assert result.returncode and compact(error) in compact(log), (name, error)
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
    declaration = pages[-1]
    assert '学位论文原创性声明' in declaration and '学位论文使用权限' in declaration
    assert '独立进行学术研究工作或专业实践工作' in declaration and '引用文献、资料' in declaration
    assert '知悉学位论文的使用权限' in declaration and declaration.count('作者签名') == 2
    assert '行业导师签名' not in declaration and '使用AI工具' not in declaration
    assert '实践成果' not in ''.join(pages)
    if 'language=english' not in options:
        header = '哈尔滨工业大学' + chinese + '学位论文'
        assert any(page.startswith(header) and '正文第二页' in page for page in pages), name
    print(name, 'PASS')


def check_practice(work, name, options, degree, report, english):
    fields = f'cpracticetype={{{report}}},csubject={{电子信息}},esubject={{Electronic Information}}'
    pages = compile_case(work, name, options, fields,
                         backmatter=r'\begin{publication}成果列表。\end{publication}\resolution\authorization')
    outer, inner, english_page = pages[:3]
    assert f'{degree}实践成果（专业学位{report}）' in outer, (name, outer)
    assert f'{degree}实践成果' in inner and f'申请学位：专业学位{degree}类别：电子信息' in inner, (name, inner)
    assert 'PracticeReportforthe' in english_page and 'Appliedfor:' + english in english_page, (name, english_page)
    assert 'Engineering' not in english_page and '工学' not in inner
    combined = ''.join(pages)
    assert '学位论文' not in combined and 'Dissertation' not in combined, name
    header = f'哈尔滨工业大学{degree}实践成果'
    assert any(page.startswith(header) and '正文第二页' in page for page in pages), name
    assert f'攻读{degree}学位期间发表的成果' in combined, name
    declaration = pages[-1]
    assert '实践成果原创性声明' in declaration and '独立进行专业实践工作' in declaration
    assert '对使用AI工具的情况均已在文中以明确方式标注' in declaration
    assert '实践成果使用权限' in declaration and '知悉实践成果的使用权限' in declaration
    assert declaration.count('作者签名') == 2 and declaration.count('导师签名') == 2
    assert '行业导师签名' in declaration and declaration.count('日期：') == 4
    bookmarks = {b.title for b in PdfReader(work / name / 'main.pdf').outline if isinstance(b, dict)}
    assert '哈尔滨工业大学实践成果原创性声明和使用权限' in bookmarks
    if degree == '博士':
        assert '实践成果评阅人、答辩委员会名单及答辩决议' in bookmarks
        assert '答辩委员会决议（对实践成果的评语及是否建议授予博士学位等）' in pages[-2]
        toc = (work / name / 'main.toe').read_text()
        assert 'Practice Report Reviewers, Defense Committee and Resolution' in toc
        assert 'Achievements during Doctoral Studies' in toc
    else:
        assert '答辩委员会' not in combined
    print(name, 'PASS')


def check_scans(work):
    name = 'practice-scans'
    folder = work / name
    folder.mkdir(parents=True, exist_ok=True)
    # Reuse two distinct pages to detect lost or replaced scans.
    source = PdfReader(work / 'doctor-default/main.pdf')
    for filename, indices in [('resolution', (0, 1)), ('authorization', (2,))]:
        scan = PdfWriter()
        for index in indices:
            scan.add_page(source.pages[index])
        scan.write(folder / (filename + '.pdf'))
    pages = compile_case(work, name, 'type=doctor,documenttype=practice', 'cpracticetype={软件产品报告}',
                         backmatter=r'\resolution*[resolution.pdf]\authorization[authorization.pdf]')
    assert '（学术学位论文）' in pages[-3] and '国内图书分类号' in pages[-2] and 'Dissertation' in pages[-1]
    toc = (folder / 'main.toc').read_text()
    assert '实践成果评阅人、答辩委员会名单及答辩决议' in toc and '实践成果原创性声明和使用权限' in toc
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
    check_degree(work, 'explicit-thesis', 'documenttype=thesis,degreetype=academic', 'master', False)
    check_practice(work, 'practice-master', 'documenttype=practice,type=master',
                   '硕士', '调研报告', 'ProfessionalMaster')
    check_practice(work, 'practice-shenzhen', 'type=master,campus=shenzhen,degreetype=professional,documenttype=practice',
                   '硕士', '案例分析报告', "ProfessionalMaster'sDegree")
    check_practice(work, 'practice-doctor', 'documenttype=practice,type=doctor,degreetype=professional',
                   '博士', '软件产品报告', 'ProfessionalDoctor')
    check_scans(work)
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
        selected = compile_case(work, level + '-ignored', options + ',degreetype=professional,documenttype=practice')
        assert selected == original and '（专业学位' not in ''.join(selected), level
        # The existing postdoc cover has a fixed-width table. Check its diagnostics too.
        def overfull(case):
            return [s for s in (work / case / 'main.log').read_text().splitlines() if s.startswith('Overfull ')]
        assert overfull(level) == overfull(level + '-ignored')
        print(level, 'unchanged')
    compile_case(work, 'invalid-degree', 'type=master,degreetype=invalid', error='degreetype')
    compile_case(work, 'invalid-document', 'type=doctor,documenttype=invalid', error='documenttype')
    compile_case(work, 'conflict', 'degreetype=academic,documenttype=practice,type=master',
                 error='documenttype=practice requires degreetype=professional')
    for name, fields in [('missing', ''), ('blank', 'cpracticetype={ }')]:
        compile_case(work, name + '-report', 'type=doctor,documenttype=practice', fields,
                     error='Missing cpracticetype for documenttype=practice')
    compile_case(work, 'retired-field', 'type=master', 'cstudenttype={自定义}', error='hit/cstudenttype')


if __name__ == '__main__':
    main()
