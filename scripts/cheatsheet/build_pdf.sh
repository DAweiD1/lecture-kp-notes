#!/bin/bash
# 构建：公式图片缓存 -> docx -> pdf -> QA
# 用法（在 <课程目录>/scripts/ 下）：bash build_pdf.sh [--no-images] [--out 文件名.docx]
# 环境变量：CHEATSHEET_PYTHON（带 python-docx 的解释器）、SOFFICE（LibreOffice 可执行文件）
set -e
cd "$(dirname "$0")/.."                      # -> <课程目录>
PY="${CHEATSHEET_PYTHON:-python3}"
if [ -n "${CHEATSHEET_PYTHONPATH:-}" ]; then
  export PYTHONPATH="$CHEATSHEET_PYTHONPATH${PYTHONPATH:+:$PYTHONPATH}"
fi
SOFFICE="${SOFFICE:-$(command -v soffice || true)}"
[ -n "$SOFFICE" ] || SOFFICE="/Applications/LibreOffice.app/Contents/MacOS/soffice"
IMAGE=1
EXTRA=""
DOCX="cheat_sheet_A4.docx"
while [ $# -gt 0 ]; do
  case "$1" in
    --no-images) IMAGE=0; shift ;;
    --no-ch) EXTRA="$EXTRA --no-ch"; shift ;;
    --no-footer) EXTRA="$EXTRA --no-footer"; shift ;;
    --out) DOCX="$2"; shift 2 ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
done
PDF="${DOCX%.docx}.pdf"
# 1) 公式图片（系统 python3 需有 playwright；只渲染新公式）
if [ "$IMAGE" = "1" ]; then python3 scripts/render_formula_cache.py; fi
# 2) docx（python-docx）
if [ "$IMAGE" = "1" ]; then
  $PY scripts/build_cheatsheet.py --out "$DOCX"$EXTRA
else
  $PY scripts/build_cheatsheet.py --out "$DOCX" --no-images$EXTRA
fi
# 3) docx -> pdf
"$SOFFICE" -env:UserInstallation="file:///tmp/lo_build_cheatsheet_${USER:-u}" \
  --headless --convert-to pdf --outdir . "$DOCX" >/dev/null 2>&1
ls -la "$PDF"
# 4) 版式自检：必须 2 页、无溢栏
python3 scripts/qa_pdf.py "$PDF"
