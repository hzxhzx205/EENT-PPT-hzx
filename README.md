# EENT-PPT-hzx

一套用于科研汇报、开题答辩和论文分享的 Codex Skill。它会先整理逐页大纲，生成四套带图预览供你选择，再按选定风格制作可编辑的 PowerPoint。已有模板或截图时，可以直接套用、局部修改或逐页重建。

[使用说明](eent-ppt-hzx/使用说明.txt) · [工作流](eent-ppt-hzx/SKILL.md) · [配图示例](eent-ppt-hzx/references/visual-workflow.md)

## 使用方法

1. 在 GitHub 点击 **Code → Download ZIP** 并解压。
2. 把直接含有 `SKILL.md` 的 [eent-ppt-hzx](eent-ppt-hzx) 文件夹复制到个人技能目录。Windows 使用 `%USERPROFILE%\.agents\skills\`，macOS 和 Linux 使用 `~/.agents/skills/`。也可以放到项目的 `.agents/skills/` 下。
3. 在 Codex 输入 `$eent-ppt-hzx` 并添加论文、原始图表或演示文稿。若列表尚未更新，重启 Codex。

> 请用 $eent-ppt-hzx 将附件论文做成 8 分钟组会汇报。先给逐页大纲和四套配图预览，等我选定风格后再制作可编辑 PPTX。结果页沿用论文原图并保留出处。

## 直接使用空白模板

每套模板都含封面、目录、分节、单栏正文、图文并列、双图对照、通栏图表和结束页。下载后可独立使用。

| 模板 | 适用场景 | 下载 |
| --- | --- | --- |
| A · EENT 医院红 | 医院学术汇报，保留院标与复旦校徽 | [PPTX](eent-ppt-hzx/assets/EENT-Red.pptx) · [POTX](eent-ppt-hzx/assets/EENT-Red.potx) |
| B · 深蓝期刊 | 论文精读与数据展示 | [PPTX](eent-ppt-hzx/assets/Journal-Blue.pptx) |
| C · 松绿图解 | 机制图与研究设计 | [PPTX](eent-ppt-hzx/assets/Research-Green.pptx) |
| D · 紫灰编辑 | 专题报告与图像解读 | [PPTX](eent-ppt-hzx/assets/Editorial-Plum.pptx) |

![EENT 医院红空白封面](eent-ppt-hzx/assets/EENT-Red-cover.png)

## 检查配图

图像生成、PPTX 制作和渲染能力由运行环境提供。附带的只读检查工具仅依赖 Python 3.9 及以上版本的标准库。下例检查第 1、3 至 5 页是否含正文图片或原生图表，并排除院标、校徽。

```sh
python eent-ppt-hzx/scripts/audit_pptx.py talk.pptx --require-visuals 1,3-5 --ignore-image eent-ppt-hzx/assets/eent-wordmark.png --ignore-image eent-ppt-hzx/assets/fudan-emblem.jpeg
```

脚本报告逐页对象数量、失效引用和疑似整页截图。配图是否准确、文字是否遮挡以及原生流程图是否完整，仍需对照导出的页面预览核实。
