"use strict";

/* Zero-dependency ISO/IEC 18004 QR Code encoder (Versions 1-4, Byte mode, ECC Level M).
 * Produces real phone-scannable QR matrices and crisp SVG markup with a 4-module quiet zone.
 */
(function (globalScope) {
  const VERSIONS = [
    null,
    { size: 21, dataBytes: 16, ecPerBlock: 10, blocks: 1, align: [] },
    { size: 25, dataBytes: 28, ecPerBlock: 16, blocks: 1, align: [6, 18] },
    { size: 29, dataBytes: 44, ecPerBlock: 26, blocks: 1, align: [6, 22] },
    { size: 33, dataBytes: 64, ecPerBlock: 18, blocks: 2, align: [6, 26] },
  ];

  // GF(256) log/exp tables with primitive polynomial 0x11D.
  const GF_EXP = new Uint8Array(512);
  const GF_LOG = new Uint8Array(256);
  {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      GF_EXP[i] = x;
      GF_LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];
  }

  function gfMul(a, b) {
    return a === 0 || b === 0 ? 0 : GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  function rsGenerator(degree) {
    let poly = [1];
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const factor = GF_EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsCompute(data, ecCount) {
    const gen = rsGenerator(ecCount);
    const rem = new Uint8Array(ecCount);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ rem[0];
      for (let j = 0; j < ecCount - 1; j++) rem[j] = rem[j + 1];
      rem[ecCount - 1] = 0;
      for (let j = 0; j < ecCount; j++) rem[j] ^= gfMul(gen[j + 1], factor);
    }
    return rem;
  }

  function utf8Bytes(text) {
    if (typeof TextEncoder !== "undefined") {
      return Array.from(new TextEncoder().encode(text));
    }
    const out = [];
    for (let i = 0; i < text.length; i++) out.push(text.charCodeAt(i) & 0xff);
    return out;
  }

  function chooseVersion(byteCount) {
    for (let v = 1; v < VERSIONS.length; v++) {
      // 4-bit mode + 8-bit length + byteCount*8 bits must fit in dataBytes*8.
      if (byteCount <= VERSIONS[v].dataBytes - 2) return v;
    }
    throw new Error("QR payload exceeds Version 4-M capacity (62 bytes)");
  }

  function buildCodewords(bytes, spec) {
    const bits = [];
    const pushBits = (val, len) => {
      for (let i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1);
    };
    pushBits(0b0100, 4); // Byte mode
    pushBits(bytes.length, 8);
    for (const b of bytes) pushBits(b, 8);

    const capacityBits = spec.dataBytes * 8;
    const termLen = Math.min(4, capacityBits - bits.length);
    for (let i = 0; i < termLen; i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    const data = [];
    for (let i = 0; i < bits.length; i += 8) {
      let byte = 0;
      for (let b = 0; b < 8; b++) byte = (byte << 1) | bits[i + b];
      data.push(byte);
    }
    const pads = [0xec, 0x11];
    for (let i = 0; data.length < spec.dataBytes; i++) data.push(pads[i & 1]);

    const blockSize = spec.dataBytes / spec.blocks;
    const dataBlocks = [];
    const ecBlocks = [];
    for (let b = 0; b < spec.blocks; b++) {
      const slice = data.slice(b * blockSize, (b + 1) * blockSize);
      dataBlocks.push(slice);
      ecBlocks.push(rsCompute(slice, spec.ecPerBlock));
    }

    const codewords = [];
    for (let i = 0; i < blockSize; i++) {
      for (let b = 0; b < spec.blocks; b++) codewords.push(dataBlocks[b][i]);
    }
    for (let i = 0; i < spec.ecPerBlock; i++) {
      for (let b = 0; b < spec.blocks; b++) codewords.push(ecBlocks[b][i]);
    }
    return codewords;
  }

  function formatBitsForMask(mask) {
    // EC Level M = 00 (2 bits), followed by 3-bit mask.
    const data = (0b00 << 3) | (mask & 0x7);
    let rem = data << 10;
    for (let i = 14; i >= 10; i--) {
      if ((rem >>> i) & 1) rem ^= 0x537 << (i - 10);
    }
    return ((data << 10) | rem) ^ 0x5412;
  }

  function maskBit(mask, r, c) {
    switch (mask) {
      case 0: return ((r + c) % 2) === 0;
      case 1: return (r % 2) === 0;
      case 2: return (c % 3) === 0;
      case 3: return ((r + c) % 3) === 0;
      case 4: return ((Math.floor(r / 2) + Math.floor(c / 3)) % 2) === 0;
      case 5: return (((r * c) % 2) + ((r * c) % 3)) === 0;
      case 6: return ((((r * c) % 2) + ((r * c) % 3)) % 2) === 0;
      case 7: return ((((r + c) % 2) + ((r * c) % 3)) % 2) === 0;
      default: return false;
    }
  }

  function makeTemplate(version) {
    const spec = VERSIONS[version];
    const size = spec.size;
    const modules = Array.from({ length: size }, () => new Uint8Array(size));
    const isFunc = Array.from({ length: size }, () => new Uint8Array(size));

    const setFunc = (r, c, dark) => {
      if (r < 0 || r >= size || c < 0 || c >= size) return;
      modules[r][c] = dark ? 1 : 0;
      isFunc[r][c] = 1;
    };

    const drawFinder = (top, left) => {
      for (let dr = -1; dr <= 7; dr++) {
        for (let dc = -1; dc <= 7; dc++) {
          const inside = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
          const border = dr === 0 || dr === 6 || dc === 0 || dc === 6;
          const core = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
          setFunc(top + dr, left + dc, inside && (border || core));
        }
      }
    };

    drawFinder(0, 0);
    drawFinder(0, size - 7);
    drawFinder(size - 7, 0);

    // Timing patterns
    for (let i = 8; i < size - 8; i++) {
      setFunc(6, i, (i & 1) === 0);
      setFunc(i, 6, (i & 1) === 0);
    }

    // Alignment patterns
    for (const cr of spec.align) {
      for (const cc of spec.align) {
        if (isFunc[cr][cc]) continue;
        for (let dr = -2; dr <= 2; dr++) {
          for (let dc = -2; dc <= 2; dc++) {
            const dist = Math.max(Math.abs(dr), Math.abs(dc));
            setFunc(cr + dr, cc + dc, dist !== 1);
          }
        }
      }
    }

    // Reserve format information areas + fixed dark module
    for (let i = 0; i <= 8; i++) {
      if (i !== 6) {
        setFunc(8, i, false);
        setFunc(i, 8, false);
      }
    }
    for (let i = 0; i < 8; i++) {
      setFunc(8, size - 1 - i, false);
      if (i < 7) setFunc(size - 1 - i, 8, false);
    }
    setFunc(size - 8, 8, true); // Dark module

    return { size, modules, isFunc };
  }

  function writeFormat(modules, size, mask) {
    const bits = formatBitsForMask(mask);
    const bit = (idx) => (bits >>> idx) & 1;

    // Copy 1 (around top-left finder): MSB bit 14 -> LSB bit 0
    for (let i = 0; i <= 5; i++) modules[8][i] = bit(14 - i);
    modules[8][7] = bit(8);
    modules[8][8] = bit(7);
    modules[7][8] = bit(6);
    for (let i = 0; i <= 5; i++) modules[5 - i][8] = bit(5 - i);

    // Copy 2 (bottom-left vertical + top-right horizontal)
    for (let i = 0; i < 7; i++) modules[size - 1 - i][8] = bit(14 - i);
    for (let i = 0; i < 8; i++) modules[8][size - 8 + i] = bit(7 - i);
  }

  function penaltyScore(modules, size) {
    let score = 0;
    // Rule 1: 5+ consecutive same-color modules in row/col
    for (let r = 0; r < size; r++) {
      let runLen = 1;
      for (let c = 1; c < size; c++) {
        if (modules[r][c] === modules[r][c - 1]) {
          runLen++;
          if (runLen === 5) score += 3;
          else if (runLen > 5) score += 1;
        } else {
          runLen = 1;
        }
      }
    }
    for (let c = 0; c < size; c++) {
      let runLen = 1;
      for (let r = 1; r < size; r++) {
        if (modules[r][c] === modules[r - 1][c]) {
          runLen++;
          if (runLen === 5) score += 3;
          else if (runLen > 5) score += 1;
        } else {
          runLen = 1;
        }
      }
    }
    // Rule 2: 2x2 same-color blocks
    for (let r = 0; r < size - 1; r++) {
      for (let c = 0; c < size - 1; c++) {
        const v = modules[r][c];
        if (v === modules[r][c + 1] && v === modules[r + 1][c] && v === modules[r + 1][c + 1]) {
          score += 3;
        }
      }
    }
    // Rule 4: dark/light balance
    let dark = 0;
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) dark += modules[r][c];
    }
    const pct = (dark * 100) / (size * size);
    score += Math.floor(Math.abs(pct - 50) / 5) * 10;
    return score;
  }

  function encode(text) {
    const bytes = utf8Bytes(String(text));
    const version = chooseVersion(bytes.length);
    const spec = VERSIONS[version];
    const codewords = buildCodewords(bytes, spec);
    const tpl = makeTemplate(version);
    const size = tpl.size;

    // Place data bits in standard zig-zag order
    const base = tpl.modules.map((row) => Uint8Array.from(row));
    let bitIndex = 0;
    const totalBits = codewords.length * 8;
    let upward = true;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let step = 0; step < size; step++) {
        const r = upward ? size - 1 - step : step;
        for (let dx = 0; dx < 2; dx++) {
          const c = right - dx;
          if (tpl.isFunc[r][c]) continue;
          let bit = 0;
          if (bitIndex < totalBits) {
            bit = (codewords[bitIndex >>> 3] >>> (7 - (bitIndex & 7))) & 1;
            bitIndex++;
          }
          base[r][c] = bit;
        }
      }
      upward = !upward;
    }

    // Choose optimal mask
    let bestModules = null;
    let bestPenalty = Infinity;
    let bestMask = 0;
    for (let mask = 0; mask < 8; mask++) {
      const candidate = base.map((row) => Uint8Array.from(row));
      for (let r = 0; r < size; r++) {
        for (let c = 0; c < size; c++) {
          if (!tpl.isFunc[r][c] && maskBit(mask, r, c)) {
            candidate[r][c] ^= 1;
          }
        }
      }
      writeFormat(candidate, size, mask);
      const p = penaltyScore(candidate, size);
      if (p < bestPenalty) {
        bestPenalty = p;
        bestModules = candidate;
        bestMask = mask;
      }
    }

    return { version, size, mask: bestMask, modules: bestModules };
  }

  function renderToSvg(svgElement, text, quietModules = 4) {
    const qr = encode(text);
    const full = qr.size + quietModules * 2;
    const ns = "http://www.w3.org/2000/svg";
    svgElement.setAttribute("viewBox", `0 0 ${full} ${full}`);
    svgElement.setAttribute("shape-rendering", "crispEdges");
    svgElement.replaceChildren();

    const bg = document.createElementNS(ns, "rect");
    bg.setAttribute("x", "0");
    bg.setAttribute("y", "0");
    bg.setAttribute("width", String(full));
    bg.setAttribute("height", String(full));
    bg.setAttribute("fill", "#ffffff");
    svgElement.append(bg);

    let d = "";
    for (let r = 0; r < qr.size; r++) {
      for (let c = 0; c < qr.size; c++) {
        if (qr.modules[r][c]) {
          d += `M${c + quietModules},${r + quietModules}h1v1h-1z`;
        }
      }
    }
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", d);
    path.setAttribute("fill", "#0b1320");
    svgElement.append(path);
    return qr;
  }

  const api = { encode, renderToSvg };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  globalScope.LastLookQR = api;
})(typeof window !== "undefined" ? window : globalThis);
