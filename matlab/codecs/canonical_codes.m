function code = canonical_codes(L)
% Canonical Huffman code values from code lengths (same order the decoder assumes).
    code = zeros(numel(L), 1);
    used = find(L > 0);
    [~, o] = sortrows([L(used), used]); used = used(o);
    c = 0;
    for i = 1:numel(used)
        if i > 1, c = (c + 1) * 2^(L(used(i)) - L(used(i-1))); end
        code(used(i)) = c;
    end
end
