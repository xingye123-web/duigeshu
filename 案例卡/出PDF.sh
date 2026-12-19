# 用 Edge 把案例卡.html 印成一页 PDF
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless --disable-gpu --no-pdf-header-footer --user-data-dir="$(cygpath -w "${TMPDIR:-/tmp}")\\edge-card" --print-to-pdf="$(cygpath -w "$PWD")\\案例卡.pdf" "file:///$(cygpath -m "$PWD")/案例卡.html" 2>/dev/null
