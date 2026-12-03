function [img, info] = quadpix_decode(bytes, T)
%QUADPIX_DECODE  Bit-exact golden model of the accelerator decoder (inverse of quadpix_encode).
%   Reads the 8-byte header, Huffman-decodes (value, length) pairs with the fixed ROM tables,
%   expands the runs, undoes the predictor and the quantizer.
    assert(numel(bytes) >= 8 && isequal(char(bytes(1:2)), 'QP') && bytes(3) == 1, 'not a QP v1 stream');
    w = double(bytes(4)) * 256 + double(bytes(5));
    h = double(bytes(6)) * 256 + double(bytes(7));
    mode = double(bytes(8)); pred = bitand(mode, 1); step = 2 ^ bitshift(mode, -1);
    n = h * w;
    t = T.mode(pred + 1);

    p = bytes(9:end);
    bits = double(bitget(repmat(p, 8, 1), repmat((8:-1:1).', 1, numel(p))));
    bits = bits(:);

    [fcV, cntV, fiV, symV] = canon(t.Vlen);
    [fcC, cntC, fiC, symC] = canon(t.Clen);
    vals = zeros(1, n); runs = zeros(1, n);
    produced = 0; r = 0; pos = 1;
    while produced < n
        % value symbol
        c = 0; l = 0;
        while true
            l = l + 1; c = 2*c + bits(pos); pos = pos + 1;
            d = c - fcV(l);
            if d < cntV(l), sv = symV(fiV(l) + d); break; end
        end
        % run-length symbol
        c = 0; l = 0;
        while true
            l = l + 1; c = 2*c + bits(pos); pos = pos + 1;
            d = c - fcC(l);
            if d < cntC(l), sc = symC(fiC(l) + d); break; end
        end
        r = r + 1; vals(r) = sv; runs(r) = sc + 1;
        produced = produced + sc + 1;
    end
    assert(produced == n, 'run lengths overshoot the image size');
    s = reshape(repelem(vals(1:r), runs(1:r)), w, h).';
    if pred, s = mod(cumsum(s, 2), 256); end
    img = uint8(min(s * step, 255));
    info = struct('runs', r, 'pred', pred, 'step', step, 'bits_read', pos - 1);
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
