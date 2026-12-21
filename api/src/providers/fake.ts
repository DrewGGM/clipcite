import type { Embedder } from "./embedder";

/**
 * Deterministic embedder for tests and a local stack without keys: the vector of
 * py/clipcite/providers/fake.py, from the SHAKE-256 digest of the text alone.
 */
export function fakeEmbedder(model: string, dimensions: number): Embedder {
  return {
    space: `fake:${model}`,
    embedQuery(text) {
      const digest = shake256(new TextEncoder().encode(text), 2 * dimensions);
      const raw = Array.from({ length: dimensions }, (_, i) => {
        const high = digest[2 * i] ?? 0;
        const low = digest[2 * i + 1] ?? 0;
        return (high * 256 + low) / 32767.5 - 1;
      });
      const norm = Math.sqrt(raw.reduce((sum, x) => sum + x * x, 0));
      return Promise.resolve(raw.map((x) => x / norm));
    },
  };
}

// Keccak-f[1600] (FIPS 202): round constants, and rotation offsets indexed x + 5y.
const ROUND_CONSTANTS = [
  0x0000000000000001n, 0x0000000000008082n, 0x800000000000808an, 0x8000000080008000n,
  0x000000000000808bn, 0x0000000080000001n, 0x8000000080008081n, 0x8000000000008009n,
  0x000000000000008an, 0x0000000000000088n, 0x0000000080008009n, 0x000000008000000an,
  0x000000008000808bn, 0x800000000000008bn, 0x8000000000008089n, 0x8000000000008003n,
  0x8000000000008002n, 0x8000000000000080n, 0x000000000000800an, 0x800000008000000an,
  0x8000000080008081n, 0x8000000000008080n, 0x0000000080000001n, 0x8000000080008008n,
];
const ROTATIONS = [
  0, 1, 62, 28, 27, 36, 44, 6, 55, 20, 3, 10, 43, 25, 39, 41, 45, 15, 21, 8, 18, 2, 61, 56, 14,
];
// SHAKE-256 absorbs and squeezes 136 bytes per permutation.
const RATE = 136;

const lane = (lanes: BigUint64Array, i: number): bigint => lanes[i] ?? 0n;

function rotate(value: bigint, by: number): bigint {
  return by === 0 ? value : BigInt.asUintN(64, (value << BigInt(by)) | (value >> BigInt(64 - by)));
}

function permute(s: BigUint64Array): void {
  const b = new BigUint64Array(25);
  for (const constant of ROUND_CONSTANTS) {
    const c = [0, 1, 2, 3, 4].map(
      (x) => lane(s, x) ^ lane(s, x + 5) ^ lane(s, x + 10) ^ lane(s, x + 15) ^ lane(s, x + 20),
    );
    for (let i = 0; i < 25; i++) {
      const x = i % 5;
      s[i] = lane(s, i) ^ (c[(x + 4) % 5] ?? 0n) ^ rotate(c[(x + 1) % 5] ?? 0n, 1);
    }
    for (let i = 0; i < 25; i++) {
      const x = i % 5;
      const y = Math.floor(i / 5);
      b[y + 5 * ((2 * x + 3 * y) % 5)] = rotate(lane(s, i), ROTATIONS[i] ?? 0);
    }
    for (let i = 0; i < 25; i++) {
      const row = i - (i % 5);
      s[i] = lane(b, i) ^ (~lane(b, row + ((i + 1) % 5)) & lane(b, row + ((i + 2) % 5)));
    }
    s[0] = lane(s, 0) ^ constant;
  }
}

function xorBlock(state: BigUint64Array, block: Uint8Array): void {
  for (let i = 0; i < RATE; i++) {
    const shift = BigInt(8 * (i % 8));
    const index = Math.floor(i / 8);
    state[index] = lane(state, index) ^ (BigInt(block[i] ?? 0) << shift);
  }
}

/** The first `length` bytes of the SHAKE-256 output for `message`. */
export function shake256(message: Uint8Array, length: number): Uint8Array {
  const state = new BigUint64Array(25);
  const blocks = Math.floor(message.length / RATE) + 1;
  const padded = new Uint8Array(blocks * RATE);
  padded.set(message);
  padded[message.length] = 0x1f;
  padded[padded.length - 1] = (padded[padded.length - 1] ?? 0) | 0x80;
  for (let offset = 0; offset < padded.length; offset += RATE) {
    xorBlock(state, padded.subarray(offset, offset + RATE));
    permute(state);
  }
  const out = new Uint8Array(length);
  for (let offset = 0; offset < length; offset += RATE) {
    if (offset > 0) {
      permute(state);
    }
    for (let i = 0; i < RATE && offset + i < length; i++) {
      out[offset + i] = Number((lane(state, Math.floor(i / 8)) >> BigInt(8 * (i % 8))) & 0xffn);
    }
  }
  return out;
}
