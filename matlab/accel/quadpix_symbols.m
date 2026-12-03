function [vals, cnt] = quadpix_symbols(img, pred, step)
%QUADPIX_SYMBOLS  Front half of the encoder: quantizer -> predictor -> RLE.
%   vals : run values 0..255 (Huffman table V),  cnt : run lengths 1..256 (Huffman table C codes cnt-1)
    x = double(img);
    if step > 1, x = round(x / step); end
    if pred, x = mod([x(:, 1), diff(x, 1, 2)], 256); end
    v    = reshape(x.', 1, []);                          % raster scan, row by row
    last = [find(diff(v) ~= 0), numel(v)];
    lens = diff([0 last]);
    nchk = ceil(lens / 256);
    vals = repelem(v(last), nchk);
    cnt  = repelem(256, sum(nchk));
    cnt(cumsum(nchk)) = lens - 256 * (nchk - 1);         % run lengths 1..256
end
