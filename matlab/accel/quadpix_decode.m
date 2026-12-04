function [img, info] = quadpix_decode(bytes, T)
%QUADPIX_DECODE  Bit-exact golden model of the accelerator decoder (inverse of quadpix_encode, format v2).
%   Checks the header, Huffman-decodes (value, length) pairs with the fixed ROM tables, expands the runs,
%   undoes the closed-loop predictor/quantizer. Errors carry the hardware error codes as identifiers:
%   QP:BAD_MAGIC (8), QP:BAD_VERSION (9), QP:BAD_MODE (10), QP:BAD_CODE (11), QP:RUN_OVERFLOW (12), QP:TRUNCATED (13).
    bytes = uint8(bytes(:)).';
    if numel(bytes) < 8, error('QP:TRUNCATED', 'stream shorter than the header'); end
    if ~isequal(char(bytes(1:2)), 'QP'), error('QP:BAD_MAGIC', 'bad magic'); end
    if bytes(3) ~= 2, error('QP:BAD_VERSION', 'version %d, expected 2', bytes(3)); end
    w = double(bytes(4)) * 256 + double(bytes(5));
    h = double(bytes(6)) * 256 + double(bytes(7));
    mode = double(bytes(8));
    if mode > 7 || w == 0 || h == 0, error('QP:BAD_MODE', 'bad mode byte or size'); end
    code = bitand(mode, 3); pred = bitshift(mode, -2); step = [1 3 4 0]; step = step(code + 1);
    n = h * w;
    p = bytes(9:end);

    if step == 0                                       % raw
        if numel(p) < n, error('QP:TRUNCATED', 'raw payload too short'); end
        img = reshape(p(1:n), w, h).';
        info = struct('runs', 0, 'pred', pred, 'step', 0, 'bits_read', 8 * n, 'w', w, 'h', h);
        return
    end

    t = T.mode(pred + 1);
    bits = double(bitget(repmat(p, 8, 1), repmat((8:-1:1).', 1, numel(p))));
    bits = bits(:); nbits = numel(bits);
    [fcV, cntV, fiV, symV] = canon(t.Vlen);
    [fcC, cntC, fiC, symC] = canon(t.Clen);
    vals = zeros(1, n); runs = zeros(1, n);
    produced = 0; r = 0; pos = 1;
    while produced < n
        [sv, pos] = getsym(bits, pos, nbits, fcV, cntV, fiV, symV);
        [sc, pos] = getsym(bits, pos, nbits, fcC, cntC, fiC, symC);
        r = r + 1; vals(r) = sv; runs(r) = sc + 1;
        produced = produced + sc + 1;
    end
    if produced > n, error('QP:RUN_OVERFLOW', 'run lengths overshoot the image size'); end
    s = reshape(repelem(vals(1:r), runs(1:r)), w, h).';

    if step == 1                                       % lossless: 8-bit wrap-around, x = (p + s) mod 256
        if pred, s = mod(cumsum(s, 2), 256); end
        img = uint8(s);
    else                                               % near-lossless: q = signed symbol, x^ = clip(p + q*step)
        q = s - 256 * (s > 127);
        out = zeros(h, w); pv = zeros(h, 1);
        for c = 1:w
            xh = min(max(pv + q(:, c) * step, 0), 255);
            out(:, c) = xh;
            if pred, pv = xh; end
        end
        img = uint8(out);
    end
    info = struct('runs', r, 'pred', pred, 'step', step, 'bits_read', pos - 1, 'w', w, 'h', h);
end

function [sym, pos] = getsym(bits, pos, nbits, fc, cnt, fi, symlist)
    c = 0;
    for l = 1:numel(fc)
        if pos > nbits, error('QP:TRUNCATED', 'payload ended inside a code word'); end
        c = 2*c + bits(pos); pos = pos + 1;
        d = c - fc(l);
        if d >= 0 && d < cnt(l), sym = symlist(fi(l) + d); return; end
    end
    error('QP:BAD_CODE', 'no code word within %d bits', numel(fc));
end

function [firstcode, count, firstidx, symlist] = canon(L)
% canonical-code decoding tables (symbols ordered by (length, value), as in canonical_codes)
    L = L(:); maxL = max(L);
    used = find(L > 0);
    [~, o] = sortrows([L(used), used]); symlist = used(o) - 1;   % 0-based symbol values
    count = accumarray(L(used), 1, [maxL 1]);
    firstcode = zeros(maxL, 1); firstidx = zeros(maxL, 1);
    c = 0; idx = 1;
    for l = 1:maxL
        firstcode(l) = c; firstidx(l) = idx;
        c = (c + count(l)) * 2; idx = idx + count(l);
    end
end
