function [bytes, info] = quadpix_encode(img, pred, step, T)
%QUADPIX_ENCODE  Bit-exact golden model of the accelerator encoder.
%   [bytes, info] = quadpix_encode(img, pred, step, T)
%   img  : HxW uint8 grayscale image (any size, 1x1 .. 65535x65535)
%   pred : 0 = no predictor, 1 = DPCM (difference to the left pixel, mod 256, reset at every row)
%   step : quantizer step 1 (lossless), 2, 4 or 8 (near-lossless, max error = step/2)
%   T    : tables struct from accel_train_tables (fixed ROM tables, one pair per predictor mode)
%
% Pipeline (one pixel per clock in hardware):
%   quantize  q = round(x/step)          (bypassed when step = 1)
%   predict   s = q - left (mod 256)     (bypassed when pred = 0)
%   RLE       runs of equal s, length 1..256
%   Huffman   value symbol (s) with table V, then length symbol (run-1) with table C
%   pack      bits MSB first, zero-padded to a byte
%
% Stream = 8-byte header + payload:
%   'Q' 'P' | version (1) | width (16 bit, big-endian) | height (16 bit) | mode = pred + 2*log2(step)
    assert(isa(img, 'uint8') && ismatrix(img), 'img must be a 2-D uint8 image');
    assert(any(step == [1 2 4 8]) && any(pred == [0 1]), 'bad mode');
    [h, w] = size(img);
    [vals, cnt] = quadpix_symbols(img, pred, step);

    t = T.mode(pred + 1);
    codes = reshape([t.Vcode(vals + 1).'; t.Ccode(cnt).'], [], 1);   % value, length, value, length, ...
    clen  = reshape([t.Vlen(vals + 1).';  t.Clen(cnt).'],  [], 1);
    [payload, nbits] = pack_bits(codes, clen);

    hdr = uint8(['QP', 1, bitshift(w, -8), bitand(w, 255), bitshift(h, -8), bitand(h, 255), pred + 2 * log2(step)]);
    bytes = [hdr, payload];
    info = struct('runs', numel(vals), 'nbits', nbits, 'pixels', h * w);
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
