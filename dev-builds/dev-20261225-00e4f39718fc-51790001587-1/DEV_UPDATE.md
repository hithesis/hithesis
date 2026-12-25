# hiThesis 开发版更新说明 · v3.3a-dev.1225

更新日期：2026-12-25（北京时间）
此预览由 AI 比对生成

## 本次概览

新增哈尔滨本科综合设计类型及新版声明；三校区硕博按学位类型生成封面，移除 cstudenttype；硕博可选择提交实践成果。

## 更新内容

### 新增 · 本科综合设计与新版声明

变化：哈尔滨本科可选择毕业论文（设计）或综合设计（论文），封面、页眉和声明中的名称同步切换。两种声明均补入人工智能工具使用情况须明确标注的文字，深圳本科沿用同一样式。

适用范围：哈尔滨及深圳本科论文；威海本科不受影响。

旧稿处理：可按需调整。毕业论文继续使用默认设置。选择综合设计时，在文档类选项中设置 bachelortype=capstone，写法见示例。

使用示例：

```latex
\documentclass[type=bachelor,campus=harbin,bachelortype=capstone]{hithesisbook}
```

对照结果：

排版前后对照图见同版 PDF 附件。

### 调整 · 硕博封面区分学位类型

变化：三校区硕博论文统一使用本部版式，按 degreetype 自动填写封面学位类型、申请学位和学科或类别栏。学术学位仍显示学科，专业学位显示类别和专业学位名称。移除 cstudenttype，行业导师可用 ccosupervisor 和 ecosupervisor 填写。

适用范围：三校区的硕士和博士学位论文。

旧稿处理：需要修改。删除旧稿中的 cstudenttype 字段或同名命令。专业学位在文档类选项中设置 degreetype=professional，并用 csubject 和 esubject 填写类别；学术学位沿用默认设置和原学科填写方式。

使用示例：

```latex
\documentclass[type=master,degreetype=professional]{hithesisbook}
\hitsetup{csubject={电子信息},esubject={Electronic Information}}
```

对照结果：

排版前后对照图见同版 PDF 附件。

### 新增 · 硕博实践成果选项

变化：硕博默认提交学位论文，也可选择提交实践成果。选择后自动使用专业学位，封面按 cpracticetype 显示报告类型，页眉、原创性声明、使用权限和博士答辩决议空表随之切换。实践成果声明增加行业导师签名栏。

适用范围：选择提交专业学位实践成果的硕士和博士。

旧稿处理：可按需调整。学位论文沿用默认设置。提交实践成果时设置 documenttype=practice，并在生成封面前填写 cpracticetype；不能同时指定学术学位。写法见示例。

使用示例：

```latex
\documentclass[type=master,documenttype=practice]{hithesisbook}
\hitsetup{cpracticetype={调研报告},
  csubject={电子信息},esubject={Electronic Information}}
```

对照结果：

排版前后对照图见同版 PDF 附件。

## 升级提示

按各条目的“旧稿处理”决定是否修改论文；命令和参数以本版用户手册为准。

## 下载与手册

模板下载：
https://hithesis.site/download.html?version=dev

本版用户手册：
https://hithesis.site/dev-builds/dev-20261225-00e4f39718fc-51790001587-1/hithesis.pdf

本次发布记录：
https://hithesis.site/dev-builds/dev-20261225-00e4f39718fc-51790001587-1/
