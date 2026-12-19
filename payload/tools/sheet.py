"""Contact sheet of an export: sheet.py <video> <out.jpg> <t1,t2,...> [cols] [cell_w]"""
import sys, cv2, numpy as np
src, out, times = sys.argv[1], sys.argv[2], [float(t) for t in sys.argv[3].split(",")]
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 6
cw = int(sys.argv[5]) if len(sys.argv) > 5 else 270
cap = cv2.VideoCapture(src); cells = []
for t in times:
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, f = cap.read()
    if not ok: continue
    h = int(f.shape[0] * cw / f.shape[1]); f = cv2.resize(f, (cw, h))
    cv2.rectangle(f, (0, 0), (70, 22), (0, 0, 0), -1)
    cv2.putText(f, f"{t:.2f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cells.append(f)
while len(cells) % cols: cells.append(np.zeros_like(cells[0]))
rows = [np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]
cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 82])
