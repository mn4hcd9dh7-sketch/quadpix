function [bytes, info] = quadpix_encode(img, pred, step, T)
%QUADPIX_ENCODE  Bit-exact golden model of the accelerator encoder (stream format version 2).
%   [bytes, info] = quadpix_encode(img, pred, step, T)
%   img  : HxW uint8 grayscale image (1x1 .. 65535x65535)
%   pred : 0 = no predictor, 1 = DPCM (closed loop, reset at every row)
%   step : 1 (lossless), 3 (max error 1), 4 (max error 2), or 0 = raw (payload = the pixels)
%   T    : tables struct from accel_train_tables (fixed ROM tables, one pair per predictor mode)
%
% Pipeline (one pixel per clock in hardware): closed-loop predict/quantize -> RLE (runs 1..256)
%   -> Huffman: value V[s], then length C[run-1] -> pack MSB first, zero-padded to a byte.
% Header (8 bytes): 'Q' 'P' | 2 | width (16 bit, big-endian) | height | mode
%   mode = [1:0] step code (0 lossless, 1 step 3, 2 step 4, 3 raw), [2] PRED_EN, [7:3] 0
% info.expanded = stream longer than W*H + 8 bytes (STATUS.ENC_EXPANDED: software re-encodes raw).
    assert(isa(img, 'uint8') && ismatrix(img), 'img must be a 2-D uint8 image');
    assert(any(step == [0 1 3 4]) && any(pred == [0 1]), 'bad mode');
    [h, w] = size(img);
    assert(h >= 1 && w >= 1 && h <= 65535 && w <= 65535, 'bad size');
    code = find(step == [1 3 4 0]) - 1;
    hdr = uint8(['QP', 2, bitshift(w, -8), bitand(w, 255), bitshift(h, -8), bitand(h, 255), code + 4 * pred]);
    if step == 0
        payload = reshape(img.', 1, []); nruns = 0; nbits = 8 * numel(img);
    else
        [vals, cnt] = quadpix_symbols(img, pred, step);
        t = T.mode(pred + 1);
        codes = reshape([t.Vcode(vals + 1).'; t.Ccode(cnt).'], [], 1);   % value, length, value, length, ...
        clen  = reshape([t.Vlen(vals + 1).';  t.Clen(cnt).'],  [], 1);
        [payload, nbits] = pack_bits(codes, clen);
        nruns = numel(vals);
    end
    bytes = [hdr, payload];
    info = struct('runs', nruns, 'nbits', nbits, 'pixels', h * w, 'expanded', numel(bytes) > h * w + 8);
end

function [bytes, nb] = pack_bits(codes, lens)
    nb = sum(lens);
    owner = repelem(uint32(1:numel(codes)).', lens);
    startpos = cumsum(lens) - lens;
    k = (1:nb).' - startpos(owner);
    bits = bitand(bitshift(codes(owner), -(lens(owner) - k)), 1);
    bits(end+1:8*ceil(nb/8)) = 0;
    bytes = uint8([128 64 32 16 8 4 2 1] * reshape(bits, 8, []));
end
