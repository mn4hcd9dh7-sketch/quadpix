function h = huff_encode(img)
% Static canonical Huffman over the 256 gray levels, raster scan, bits packed MSB first.
    x    = double(reshape(img.', [], 1)) + 1;          % symbol index 1..256
    freq = accumarray(x, 1, [256 1]);
    L    = huff_code_lengths(freq);
    code = canonical_codes(L);
    lp = L(x);
    nb = sum(lp);
    owner = repelem(uint32(1:numel(x)).', lp);          % which pixel each output bit belongs to
    startpos = cumsum(lp) - lp;
    k = (1:nb).' - startpos(owner);                     % bit position inside the code word (1 = MSB)
    bits = bitand(bitshift(code(x(owner)), -(lp(owner) - k)), 1);
    bits(end+1:8*ceil(nb/8)) = 0;                       % pad to whole bytes
    h.bytes = uint8([128 64 32 16 8 4 2 1] * reshape(bits, 8, []));
    h.nbits = nb; h.L = L; h.sz = size(img);
end
