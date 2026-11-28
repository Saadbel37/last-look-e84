from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

STUDIO = Path(__file__).resolve().parent
REPO_ROOT = STUDIO.parent
SRC = REPO_ROOT / "assets" / "kit_pse84_eval_contents.jpg"
OUT = STUDIO / "e84_board_cutout.png"


def main():
    img = Image.open(SRC).convert("RGB")
    w, h = img.size
    x0, y0, x1, y1 = int(w * 0.607), int(h * 0.225), int(w * 0.992), int(h * 0.775)
    crop = img.crop((x0, y0, x1, y1))
    arr = np.array(crop, dtype=np.uint8)
    ch, cw, _ = arr.shape

    lum = arr.mean(axis=2)
    sat = arr.max(axis=2) - arr.min(axis=2)
    is_bg_cand = (lum > 218) & (sat < 22)

    visited = np.zeros((ch, cw), dtype=bool)
    q = deque()
    for x in range(cw):
        for y in (0, ch - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(ch):
        for x in (0, cw - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < ch and 0 <= nx < cw and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0, 255).astype(np.uint8)
    alpha_img = Image.fromarray(alpha).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.9))
    alpha_arr = np.array(alpha_img)

    # Keep only the largest 4-connected opaque component (strips floating cable tips)
    mask = alpha_arr > 40
    labels = np.zeros((ch, cw), dtype=np.int32)
    best_lbl = 0
    best_cnt = 0
    cur_lbl = 0
    for y in range(ch):
        for x in range(cw):
            if mask[y, x] and labels[y, x] == 0:
                cur_lbl += 1
                cq = deque([(y, x)])
                labels[y, x] = cur_lbl
                cnt = 0
                while cq:
                    cy, cx = cq.popleft()
                    cnt += 1
                    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < ch and 0 <= nx < cw and mask[ny, nx] and labels[ny, nx] == 0:
                            labels[ny, nx] = cur_lbl
                            cq.append((ny, nx))
                if cnt > best_cnt:
                    best_cnt = cnt
                    best_lbl = cur_lbl

    alpha_arr[labels != best_lbl] = 0
    ys, xs = np.where(alpha_arr > 25)
    by0, by1 = max(0, int(ys.min()) - 6), min(ch, int(ys.max()) + 7)
    bx0, bx1 = max(0, int(xs.min()) - 6), min(cw, int(xs.max()) + 7)

    rgba = np.dstack([arr[by0:by1, bx0:bx1], alpha_arr[by0:by1, bx0:bx1]])
    Image.fromarray(rgba).save(OUT)

    h2, w2, _ = rgba.shape
    red = (rgba[:, :, 3] > 200) & (rgba[:, :, 0] > 125) & (rgba[:, :, 0].astype(int) - rgba[:, :, 1].astype(int) > 50)
    ry, rx = np.where(red)
    print(f"Clean board cutout: {w2}x{h2}, opaque={(rgba[:, :, 3] > 128).mean():.1%}, Red SOM=({rx.mean() / w2:.3f}, {ry.mean() / h2:.3f})")


if __name__ == "__main__":
    main()
