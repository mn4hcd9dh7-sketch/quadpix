function img = huff_decode(h)
    bits = double(bitget(repmat(h.bytes, 8, 1), repmat((8:-1:1).', 1, numel(h.bytes))));
    bits = bits(:);
    L = h.L; maxL = max(L);
    [~, o] = sortrows([L(L > 0), find(L > 0)]);
    used = find(L > 0); symlist = used(o);              % symbols sorted by (length, value)
    count = accumarray(L(L > 0), 1, [maxL 1]);
    firstcode = zeros(maxL, 1); firstidx = zeros(maxL, 1);
    c = 0; idx = 1;
    for l = 1:maxL
        firstcode(l) = c; firstidx(l) = idx;
        c = (c + count(l)) * 2; idx = idx + count(l);
    end
    n = prod(h.sz); out = zeros(n, 1, 'uint8'); pos = 1;
    for i = 1:n
        c = 0; l = 0;
        while true
            l = l + 1; c = 2*c + bits(pos); pos = pos + 1;
            d = c - firstcode(l);
            if d < count(l)
                out(i) = symlist(firstidx(l) + d) - 1;
                break;
            end
        end
    end
    img = reshape(out, h.sz(2), h.sz(1)).';
end
