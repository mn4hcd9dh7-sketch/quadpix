function img = rle_decode(r, sz)
    x   = repelem(r.vals, double(r.cnts));
    img = reshape(x, sz(2), sz(1)).';
end
